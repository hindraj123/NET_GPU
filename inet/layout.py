"""Byte layouts and a snapshot-specific aligned-word cost model."""
from dataclasses import dataclass
from itertools import product
from xdsl.dialects.builtin import ArrayAttr, StringAttr
from xdsl.passes import ModulePass

from .dialect import BatchOp, RecordOp
from .snapshot import graph_of


@dataclass(frozen=True)
class Layout:
    descriptors: str = "aos"
    adjacency: str = "aos"
    records: str = "aos"

    def __post_init__(self):
        if any(field not in ("aos", "soa") for field in self.fields):
            raise ValueError("each table requires aos or soa")

    @property
    def fields(self):
        return self.descriptors, self.adjacency, self.records

    @staticmethod
    def offset(kind, item, field, count, width):
        return item * width + field if kind == "aos" else field * count + item

    def descriptor(self, n, thread, side):
        return self.offset(self.descriptors, thread, side, n, 2)

    def peer(self, n, slot, port):
        return 2*n + self.offset(self.adjacency, slot, port, 2*n, 2)

    def record(self, n, thread, field):
        return 6*n + self.offset(self.records, thread, field, n, 4)


def classify(addresses, direction="read"):
    """Classify in lane order. The idealized model never merges across instructions."""
    steps = [b-a for a,b in zip(addresses, addresses[1:])]
    if not addresses:
        raise ValueError("empty lane group")
    if not steps:
        pattern = "single"
    elif all(step == 0 for step in steps) and direction == "read":
        pattern = "broadcast"
    elif all(step == 1 for step in steps):
        pattern = "contiguous"
    elif steps[0] and all(step == steps[0] for step in steps):
        pattern = "strided"
    else:
        pattern = "irregular"
    # Per-word byte enables for stores; overlapping writes cannot be collapsed.
    words = len({a // 4 for a in addresses})
    if direction == "write" and len(set(addresses)) != len(addresses):
        words = len(addresses)
    return dict(pattern=pattern, predicted_words=words,
                broadcast_addresses=sorted({a for a in addresses if addresses.count(a)>1})
                if direction == "read" else [])


def lane_groups(layout, pairs):
    n = len(pairs)
    slots = {agent: i for i,agent in enumerate(sorted(a for pair in pairs for a in pair))}
    for start in range(0,n,4):
        tids = range(start,min(start+4,n))
        for side in range(2):
            yield "descriptors", [layout.descriptor(n,t,side) for t in tids]
        for field,(side,port) in enumerate(((0,0),(1,1),(0,1),(1,0))):
            yield "adjacency", [layout.peer(n,slots[pairs[t][side]],port) for t in tids]
            yield "records", [layout.record(n,t,field) for t in tids]


def cost(layout, pairs):
    return sum(classify(addresses, "write" if table == "records" else "read")["predicted_words"]
               for table, addresses in lane_groups(layout,pairs))


@dataclass(frozen=True)
class SelectLayout(ModulePass):
    """Annotate lowered GG records. Fixed AoS-first tie order preserves the legacy ABI."""
    name = "inet-select-layout"
    requested: str = "auto"

    def apply(self, ctx, op):
        graph = graph_of(op)
        pairs = []
        for record in graph.body.block.ops:
            if isinstance(record, BatchOp):
                raise ValueError("lower inet.batch operations before selecting a layout")
            if isinstance(record, RecordOp):
                pair = record.pair.owner
                if pair.rule.owner.kind.data != "gg":
                    raise ValueError("GPU lowering supports only Gamma/Gamma batches")
                pairs.append(tuple(ref.owner.source_id.value.data for ref in (pair.left,pair.right)))
        if not 1 <= len(pairs) <= 25:
            raise ValueError("GPU launch requires 1..25 pairs (10 bytes per thread)")
        if self.requested == "auto":
            candidates = (Layout(*fields) for fields in product(("aos","soa"), repeat=3))
            layout = min(candidates, key=lambda layout: cost(layout,pairs))
        else:
            fields = self.requested.split(",")
            if len(fields) == 1:
                fields *= 3
            if len(fields) != 3:
                raise ValueError("specify one layout or three table layouts")
            layout = Layout(*fields)
        graph.attributes["memory_layout"] = ArrayAttr(StringAttr(v) for v in layout.fields)
        op.verify()
