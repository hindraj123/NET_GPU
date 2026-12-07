"""Conversion, cross-operation verification, and stable source identities."""
from dataclasses import dataclass
from xdsl.dialects.builtin import IntegerAttr, ModuleOp, StringAttr, i64
from xdsl.ir import Block, Region

from interaction_net import Boundary, Net, Port, Symbol, lafont_rules, plan_batch
from . import dialect as d
from .recipes import RECIPES


def endpoint_key(p):
    return ("boundary", p.name) if isinstance(p, Boundary) else ("port", p.agent.id, p.index)


def from_net(net, pairs=None):
    net.verify()
    selected = plan_batch(net, lafont_rules()) if pairs is None else list(pairs)
    ops, agents, ports, rules, redexes = [], {}, {}, {}, {}

    def emit(cls, operands=(), attrs=None, typ=None):
        op = cls.create(operands=operands, attributes=attrs or {},
                        result_types=[typ()] if typ else [])
        ops.append(op)
        return op.results[0] if typ else None

    for a in sorted(net.agents, key=lambda x: x.id):
        agents[a] = emit(d.AgentOp, attrs={"symbol": StringAttr(a.symbol.name),
                         "arity": IntegerAttr(a.symbol.arity, i64), "source_id": IntegerAttr(a.id, i64)},
                         typ=d.AgentType)
        for p in (a.principal, *a.auxiliary):
            ports[p] = emit(d.PortOp, [agents[a]], {"index": IntegerAttr(p.index, i64)}, d.EndpointType)
    for name, end in sorted(net.boundary.items()):
        ports[end] = emit(d.BoundaryOp, attrs={"label": StringAttr(name)}, typ=d.EndpointType)
    for p, q in net.wires.items():
        if endpoint_key(p) < endpoint_key(q):
            emit(d.WireOp, [ports[p], ports[q]])
    for name in RECIPES:
        rules[name] = emit(d.RuleOp, attrs={"kind": StringAttr(name)}, typ=d.RuleType)
    for a, b in net.active_pairs():
        for name, recipe in RECIPES.items():
            if {a.symbol, b.symbol} == set(recipe.lhs):
                if a.symbol != recipe.lhs[0]:
                    a, b = b, a
                redexes[frozenset((a,b))] = (name, emit(d.PairOp, [rules[name], agents[a], agents[b]],
                                                        typ=d.PairType))
                break
    groups = {}
    for pair in selected:
        item = redexes.get(frozenset(pair))
        if item is None:
            raise ValueError("unrecognized or inactive pair")
        name, ref = item
        groups.setdefault(name, []).append(ref)
    for refs in groups.values():
        emit(d.BatchOp, refs)
    graph = d.GraphOp.create(attributes={"loops": IntegerAttr(net.loops, i64)},
                             regions=[Region(Block(ops))])
    module = ModuleOp([graph])
    module.verify()
    return module


@dataclass
class Snapshot:
    net: Net
    agents: dict
    records: list


def decode(graph):
    net = Net()
    refs, sources, endpoints, pair_refs, rule_refs = {}, {}, {}, {}, {}
    seen_ports, seen_pairs, occupied = set(), set(), set()
    records = []
    loops = graph.loops.value.data
    if loops < 0 or graph.body.block.args:
        raise ValueError("invalid graph header")
    for _ in range(loops):
        net.add_loop()

    def schedule(ref):
        kind, a, b = pair_refs[ref]
        ports = {p for agent in (a,b) for p in (agent.principal, *agent.auxiliary)}
        touched = ports | {net.wires[p] for p in ports}
        if occupied & touched:
            raise ValueError("conflicting snapshot reductions")
        occupied.update(touched)
        records.append((kind, a, b, ref.owner))
        return kind

    for op in graph.body.block.ops:
        if isinstance(op, d.AgentOp):
            source = op.source_id.value.data
            if source in sources or source < 0:
                raise ValueError("duplicate or negative source id")
            a = net.agent(Symbol(op.symbol.data, op.arity.value.data))
            refs[op.ref] = sources[source] = a
        elif isinstance(op, d.PortOp):
            p = Port(refs[op.agent], op.index.value.data)
            if p in seen_ports:
                raise ValueError("duplicate port")
            seen_ports.add(p)
            endpoints[op.ref] = p
        elif isinstance(op, d.BoundaryOp):
            endpoints[op.ref] = net.interface(op.label.data)
        elif isinstance(op, d.WireOp):
            net.connect(endpoints[op.left], endpoints[op.right])
        elif isinstance(op, d.RuleOp):
            if op.kind.data not in RECIPES or op.kind.data in rule_refs.values():
                raise ValueError("unknown or duplicate rule")
            rule_refs[op.ref] = op.kind.data
        elif isinstance(op, d.PairOp):
            a, b = refs[op.left], refs[op.right]
            kind = rule_refs[op.rule]
            key = frozenset((a, b))
            if (net.wires.get(a.principal) != b.principal or key in seen_pairs
                    or (a.symbol, b.symbol) != RECIPES[kind].lhs):
                raise ValueError("invalid active pair or rule orientation")
            seen_pairs.add(key)
            pair_refs[op.ref] = kind, a, b
        elif isinstance(op, d.BatchOp):
            if len({schedule(ref) for ref in op.pairs}) != 1:
                raise ValueError("batch must be nonempty and homogeneous")
        elif isinstance(op, d.RecordOp):
            recipe = RECIPES[schedule(op.pair)]
            if (tuple(v.data for v in op.fresh) != tuple(s.name for s in recipe.fresh)
                    or tuple(v.data for v in op.joins) != recipe.joins):
                raise ValueError("invalid record computation for rule")
        else:
            raise ValueError(f"unexpected {op.name} inside graph")
    net.verify()
    expected = {frozenset((a,b)) for a,b in net.active_pairs()
                if any({a.symbol,b.symbol} == set(r.lhs) for r in RECIPES.values())}
    if seen_pairs != expected:
        raise ValueError("missing supported active pair")
    return Snapshot(net, sources, records)


def graph_of(module):
    module.verify()
    ops = list(module.ops)
    if len(ops) != 1 or not isinstance(ops[0], d.GraphOp):
        raise ValueError("expected one inet.graph")
    return ops[0]
