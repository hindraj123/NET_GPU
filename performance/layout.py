"""Legal layout alternatives at the verified Gamma/Gamma launch boundary."""
from dataclasses import replace
from itertools import product

from inet import prepare
from inet.layout import Layout


def map_nodes(launch, side_major):
    """Relocate two-byte node payloads and fix every runtime descriptor."""
    layout, n = launch.layout, launch.threads
    nodes = sorted((a for pair in launch.pairs for a in pair), key=lambda a:a.id)
    ordered = ([pair[side] for side in range(2) for pair in launch.pairs]
               if side_major else nodes)
    if len(set(ordered)) != 2*n:
        raise ValueError("a node belongs to multiple scheduled pairs")
    slots = {node:i for i,node in enumerate(ordered)}
    ram = bytearray(launch.memory)
    for old,node in enumerate(nodes):
        for f in range(2):
            ram[layout.peer(n,slots[node],f)] = launch.memory[layout.peer(n,old,f)]
    for t,pair in enumerate(launch.pairs):
        for side,node in enumerate(pair):
            ram[layout.descriptor(n,t,side)] = layout.peer(n,slots[node],0)

    # Trusted typed records fix the four gathers to L1,R2,L2,R1. Counts
    # use actual slot assignments and account for unaligned partial groups.
    words = 0
    for start in range(0,n,4):
        tids = range(start,min(start+4,n))
        def beats(addresses):
            return len({address//4 for address in addresses})
        for side in range(2):
            words += beats(layout.descriptor(n,t,side) for t in tids)
        for field,(side,port) in enumerate(((0,0),(1,1),(0,1),(1,0))):
            words += beats(layout.peer(n,slots[launch.pairs[t][side]],port) for t in tids)
            words += beats(layout.record(n,t,field) for t in tids)
    meta = dict(launch.provenance, predicted_word_transactions=words,
                node_order="side-major" if side_major else "source-id",
                slot_to_agent=[a.id for a in ordered])
    return replace(launch,memory=bytes(ram),provenance=meta)


def choose_layout(net, pairs, baseline, compile_cost):
    # prepare verifies typed records, pair independence, ownership and capacity.
    best = map_nodes(prepare(net,pairs,layout=baseline),False)
    n = best.threads

    def score(launch):
        rom, pressure = compile_cost(str(launch.target))
        return launch.provenance["predicted_word_transactions"], rom, pressure

    best_score = score(best)
    for fields in product(("soa", "aos"), repeat=3):
        layout = Layout(*fields)
        addresses = [layout.descriptor(n,t,f) for t in range(n) for f in range(2)]
        addresses += [layout.peer(n,t,f) for t in range(2*n) for f in range(2)]
        addresses += [layout.record(n,t,f) for t in range(n) for f in range(4)]
        if sorted(addresses) != list(range(10*n)):
            raise ValueError("layout does not bijectively cover the launch")
        base = prepare(net, pairs, layout=layout)
        if base.pairs != best.pairs or base.peers != best.peers:
            raise ValueError("layout changed logical scheduling")
        for side_major in (False,True):
            candidate = map_nodes(base,side_major)
            cost = score(candidate)
            if cost < best_score:
                best, best_score = candidate, cost
    return best
