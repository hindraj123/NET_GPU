"""Rule registration, local substitution, and deterministic reduction strategies."""
from collections.abc import Callable
from dataclasses import dataclass

from .graph import Agent, Boundary, Net, Symbol


Builder = Callable[[Net, tuple[Boundary, ...], tuple[Boundary, ...]], None]
Pair = tuple[Agent, Agent]


@dataclass(frozen=True)
class Rule:
    left: Symbol
    right: Symbol
    build: Builder


class RuleBook:
    def __init__(self):
        self._rules = {}

    def register(self, left: Symbol, right: Symbol, build: Builder):
        key = frozenset((left, right))
        if key in self._rules:
            raise ValueError("duplicate rule for unordered symbol pair")
        self._rules[key] = Rule(left, right, build)

    def lookup(self, a, b):
        return self._rules.get(frozenset((a.symbol, b.symbol)))


def rewrite(net: Net, pair: Pair, rules: RuleBook):
    """Apply one registered rule. Malformed or stale substitutions leave net intact."""
    net.verify()
    left, right = pair
    if left == right or net.wires.get(left.principal) != right.principal:
        raise ValueError("pair is no longer active in this net")
    rule = rules.lookup(left, right)
    if rule is None:
        raise ValueError("no rule for this pair")
    if left.symbol != rule.left or (left.symbol == right.symbol and left.id > right.id):
        left, right = right, left

    rhs = Net()
    lhs_axes = left.auxiliary, right.auxiliary
    interfaces = [tuple(rhs.interface(f"{side}{p.index}") for p in ports)
                  for side, ports in zip(("L", "R"), lhs_axes)]
    rule.build(rhs, *interfaces)
    rhs.verify()
    if len(rhs.boundary) != sum(map(len, interfaces)):
        raise ValueError("replacement changed the interface")
    seams = [(p, end) for ports, ends in zip(lhs_axes, interfaces)
             for p, end in zip(ports, ends)]
    net._splice(left, right, rhs, seams)


def plan_batch(net: Net, rules: RuleBook) -> list[Pair]:
    """Greedy maximal set with disjoint wire endpoints, relative to this snapshot."""
    net.verify()
    occupied = set()
    batch = []
    for pair in net.active_pairs():
        if rules.lookup(*pair) is None:
            continue
        ports = {p for agent in pair for p in (agent.principal, *agent.auxiliary)}
        footprint = ports | {net.wires[p] for p in ports}
        if occupied.isdisjoint(footprint):
            batch.append(pair)
            occupied.update(footprint)
    return batch


def reduce_sequential(net: Net, rules: RuleBook, *, max_steps: int) -> int:
    """Return steps at rule-relative normal form. On exhaustion keep completed steps."""
    if max_steps < 0:
        raise ValueError("negative step budget")
    net.verify()
    steps = 0
    while True:
        pair = next((p for p in net.active_pairs() if rules.lookup(*p)), None)
        if pair is None:
            return steps
        if steps >= max_steps:
            raise RuntimeError("interaction reduction step limit reached")
        rewrite(net, pair, rules)
        steps += 1
