"""One scalar GPU thread gathers four live peer IDs and writes two wire records."""
from dataclasses import dataclass
import json
from pathlib import Path
from xdsl.context import Context
from xdsl.dialects import arith
from xdsl.dialects.builtin import ModuleOp, i8

from interaction_net import Net
from tinygpu.backend import encode
from tinygpu.dialect import GlobalId, Load, Store
from . import dialect as d
from .lowering import lower
from .layout import Layout, SelectLayout, cost
from .snapshot import endpoint_key, from_net, graph_of


def _kernel(count, joins, layout):
    ops, roles = [], []
    role = "locate descriptors and output slot"

    def emit(op):
        ops.append(op)
        roles.append(role)
        return op.results[0] if op.results else None

    def const(n):
        return emit(arith.ConstantOp.from_int_and_width(n, i8))

    def add(a, b):
        return emit(arith.AddiOp(a, b))

    def load(addr):
        return emit(Load.create(operands=[addr], result_types=[i8]))

    tid = emit(GlobalId.create(result_types=[i8]))
    descriptor = emit(arith.MuliOp(tid, const(2))) if layout.descriptors == "aos" else tid
    record_index = emit(arith.MuliOp(tid, const(4))) if layout.records == "aos" else tid
    output = add(record_index, const(count * 6))
    bases = {"L": load(descriptor),
             "R": load(add(descriptor, const(layout.descriptor(count, 0, 1))))}
    for index, name in enumerate(token for join in joins for token in join.split()):
        role = f"record byte {index} from {name}"
        field = int(name[1:]) - 1
        peer_offset = layout.peer(count, 0, field) - layout.peer(count, 0, 0)
        record_offset = layout.record(count, 0, index) - layout.record(count, 0, 0)
        ptr = bases[name[0]]
        value = load(add(ptr, const(peer_offset)) if peer_offset else ptr)
        dest = add(output, const(record_offset)) if record_offset else output
        emit(Store.create(operands=[dest, value]))
    module = ModuleOp(ops)
    words = encode(module)
    pc = 0
    instructions = []
    for i, (op, role) in enumerate(zip(ops, roles)):
        length = 2 if isinstance(op, GlobalId) else 1
        for _ in range(length):
            instructions.append(dict(pc=pc, word=words[pc], target_op=i, op=op.name, role=role))
            pc += 1
    if pc != len(words) - 1:
        raise ValueError("unexpected encoder expansion")
    instructions.append(dict(pc=pc, word=words[pc], target_op=None, op="RET", role="finish"))
    return module, tuple(words), instructions


@dataclass(frozen=True)
class Launch:
    module: ModuleOp
    lowered: ModuleOp
    target: ModuleOp
    words: tuple
    layout: Layout
    memory: bytes
    pairs: tuple
    peers: tuple
    endpoints: tuple
    provenance: dict

    @property
    def threads(self):
        return len(self.pairs)

    def export(self, path):
        Path(path).write_text(json.dumps(self.provenance, indent=2) + "\n")

    def commit(self, net, memory):
        """Validate every result and the entire touched footprint before mutation."""
        net.verify()
        n = self.threads
        if (len(memory) != 256 or memory[:6*n] != self.memory[:6*n]
                or memory[10*n:] != self.memory[10*n:]):
            raise ValueError("corrupt or incomplete memory image")
        plans = []
        for t, ((a,b), original) in enumerate(zip(self.pairs, self.peers)):
            aux = a.auxiliary + b.auxiliary
            if (net.wires.get(a.principal) != b.principal
                    or tuple(net.wires.get(p) for p in aux) != original):
                raise ValueError("stale launch")
            ids = [memory[self.layout.record(n,t,f)] for f in range(4)]
            if any(i >= len(self.endpoints) for i in ids):
                raise ValueError("invalid record endpoint")
            ends = tuple(self.endpoints[i] for i in ids)
            if ends != (original[0], original[3], original[1], original[2]):
                raise ValueError("invalid Gamma/Gamma record")
            # Assemble the patch using the returned IDs after validation. All
            # plans are ready before commit, including the final thread's plan.
            rhs = Net()
            slots = {peer: rhs.interface(str(i)) for i, peer in enumerate(original)}
            rhs.connect(slots[ends[0]], slots[ends[1]])
            rhs.connect(slots[ends[2]], slots[ends[3]])
            rhs.verify()
            plans.append((a,b,rhs,tuple((p, slots[q]) for p,q in zip(aux,original))))
        for plan in plans:
            net._splice(*plan)


def prepare(net, pairs=None, *, layout="aos"):
    """Compile one nonempty Gamma/Gamma snapshot batch against the live host net."""
    module = from_net(net, pairs)
    lowered = lower(module)
    requested = ",".join(layout.fields) if isinstance(layout, Layout) else layout
    SelectLayout(requested).apply(Context(), lowered)
    graph = graph_of(lowered)
    layout = Layout(*(v.data for v in graph.memory_layout))
    ops = list(graph.body.block.ops)
    records = [op for op in ops if isinstance(op, d.RecordOp)]
    n = len(records)
    if not 1 <= n <= 25:
        raise ValueError("GPU launch requires 1..25 pairs (10 bytes per thread)")
    agents = {a.id: a for a in net.agents}
    active, peers = [], []
    for record in records:
        pair = record.pair.owner
        if pair.rule.owner.kind.data != "gg":
            raise ValueError("GPU lowering supports only Gamma/Gamma batches")
        a,b = (agents[v.owner.source_id.value.data] for v in (pair.left, pair.right))
        ports = a.auxiliary + b.auxiliary
        adjacent = tuple(net.wires[p] for p in ports)
        if set(adjacent).intersection(ports):
            raise ValueError("GPU kernel requires four external neighbors")
        active.append((a,b))
        peers.append(adjacent)
    ends = tuple(sorted((p for group in peers for p in group), key=endpoint_key))
    ids = {p:i for i,p in enumerate(ends)}
    mem = bytearray(256)
    # Node slots follow agent ID, independently of the scheduled pair order.
    nodes = sorted((a for pair in active for a in pair), key=lambda a:a.id)
    slots = {a:i for i,a in enumerate(nodes)}
    for t, pair in enumerate(active):
        for side,node in enumerate(pair):
            base = layout.peer(n,slots[node],0)
            mem[layout.descriptor(n,t,side)] = base
            for f,port in enumerate(node.auxiliary):
                mem[layout.peer(n,slots[node],f)] = ids[net.wires[port]]
    mem[6*n:10*n] = bytes([255]) * (4*n)
    target, words, pcs = _kernel(n, [s.data for s in records[0].joins], layout)
    meta = _provenance(module, ops, records, active, ends, target, pcs)
    meta["memory_layout"] = dict(zip(("descriptors","adjacency","records"), layout.fields))
    meta["layout_request"] = requested
    meta["predicted_word_transactions"] = cost(layout, [(a.id,b.id) for a,b in active])
    for t,lane in enumerate(meta["lanes"]):
        offsets = [layout.record(n,t,f) for f in range(4)]
        lane.update(record_offset=offsets[0], record_addresses=offsets)
    return Launch(module, lowered, target, words, layout, bytes(mem), tuple(active), tuple(peers), ends, meta)


def _describe(ops):
    index = {op: i for i, op in enumerate(ops)}
    return [
        dict(ir=index[op], op=op.name, operands=[index[v.owner] for v in op.operands],
             attributes={k: str(v) for k, v in op.attributes.items()})
        for op in ops
    ]


def _provenance(module, lowered_ops, records, pairs, ends, target, pcs):
    graph = graph_of(module)
    graph_ops = list(graph.body.block.ops)
    graph_indices = {op: i for i, op in enumerate(graph_ops)}
    batch_for_pair = {ref.owner: batch for batch in graph_ops if isinstance(batch, d.BatchOp)
                      for ref in batch.pairs}
    pair_by_ids = {(op.left.owner.source_id.value.data, op.right.owner.source_id.value.data): op
                   for op in graph_ops if isinstance(op, d.PairOp)}
    lanes = []
    for t, (record, (a, b)) in enumerate(zip(records, pairs)):
        pair = pair_by_ids[a.id, b.id]
        lanes.append(dict(thread=t, source_agents=[a.id, b.id], pair_ir=graph_indices[pair],
                          batch_ir=graph_indices[batch_for_pair[pair]],
                          record_ir=lowered_ops.index(record), record_offset=6*len(pairs)+4*t,
                          shared_pc_range=[0, len(pcs)]))
    return dict(format_version=1, loops=graph.loops.value.data, graph_ir=_describe(graph_ops),
                record_ir=_describe(lowered_ops), lanes=lanes, endpoint_ids=list(map(endpoint_key, ends)),
                target_ir=_describe(list(target.ops)), shared_kernel_pcs=pcs)
