"""Execute one IR snapshot. Replacement semantics are defined by inet records."""
from interaction_net import Net

from .dialect import RecordOp
from .lowering import lower
from .recipes import RECIPES
from .snapshot import decode, graph_of


def interpret(module):
    graph = graph_of(lower(module))
    snapshot = decode(graph)
    ops = (op for op in graph.body.block.ops if isinstance(op, RecordOp))
    for op, (kind, a, b, _) in zip(ops, snapshot.records, strict=True):
        # Use the reference graph's seam contraction primitive, but independently
        # construct the RHS from IR rather than dispatch to Lafont's Python rules.
        rhs = Net()
        ports, seams = {}, []
        for side, agent in (("L", a), ("R", b)):
            for p in agent.auxiliary:
                name = f"{side}{p.index}"
                ports[name] = rhs.interface(name)
                seams.append((p, ports[name]))
        symbols = {s.name: s for s in RECIPES[kind].fresh}
        for i, attr in enumerate(op.fresh):
            agent = rhs.agent(symbols[attr.data])
            for p in (agent.principal, *agent.auxiliary):
                ports[f"{i}.{p.index}"] = p
        for join in op.joins:
            x, y = join.data.split()
            rhs.connect(ports[x], ports[y])
        rhs.verify()
        snapshot.net._splice(a, b, rhs, seams)
    snapshot.net.verify()
    return snapshot.net
