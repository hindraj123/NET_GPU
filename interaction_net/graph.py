"""Finite port graphs with explicit interface endpoints and portless wire loops."""
from dataclasses import dataclass, field
from itertools import count
from types import MappingProxyType


@dataclass(frozen=True)
class Symbol:
    name: str
    arity: int

    def __post_init__(self):
        if not self.name or type(self.arity) is not int or self.arity < 0:
            raise ValueError("a symbol requires a name and a nonnegative integer arity")


_ids = count()


@dataclass(frozen=True)
class Agent:
    symbol: Symbol
    id: int = field(default_factory=lambda: next(_ids), init=False)

    @property
    def principal(self):
        return Port(self, 0)

    @property
    def auxiliary(self):
        return tuple(Port(self, i) for i in range(1, self.symbol.arity + 1))


@dataclass(frozen=True)
class Port:
    agent: Agent
    index: int

    def __post_init__(self):
        if type(self.index) is not int or not 0 <= self.index <= self.agent.symbol.arity:
            raise ValueError("invalid port index")


@dataclass(frozen=True, eq=False)
class Boundary:
    """A named free endpoint. Equal names in different graphs are independent."""
    name: str


Endpoint = Port | Boundary


class Net:
    def __init__(self):
        self._agents = set()
        self._boundary = {}
        self._wires = {}
        self._loops = 0

    @property
    def agents(self):
        return frozenset(self._agents)

    @property
    def boundary(self):
        return MappingProxyType(self._boundary)

    @property
    def wires(self):
        return MappingProxyType(self._wires)

    @property
    def loops(self):
        return self._loops

    def add_loop(self):
        self._loops += 1

    def agent(self, symbol):
        agent = Agent(symbol)
        self._agents.add(agent)
        return agent

    def interface(self, name):
        if name in self._boundary:
            raise ValueError(f"duplicate interface endpoint {name}")
        endpoint = Boundary(name)
        self._boundary[name] = endpoint
        return endpoint

    def _owns(self, endpoint):
        if isinstance(endpoint, Port):
            return endpoint.agent in self._agents
        return isinstance(endpoint, Boundary) and self._boundary.get(endpoint.name) is endpoint

    def connect(self, a: Endpoint, b: Endpoint):
        if not self._owns(a) or not self._owns(b):
            raise ValueError("endpoint outside net")
        if a == b or a in self._wires or b in self._wires:
            raise ValueError("wire requires two distinct unoccupied endpoints")
        self._wires[a] = b
        self._wires[b] = a

    def verify(self):
        """Require a complete matching over all agent ports and interface endpoints."""
        endpoints = set(self._boundary.values())
        for agent in self._agents:
            endpoints.add(agent.principal)
            endpoints.update(agent.auxiliary)
        if endpoints != self._wires.keys():
            raise ValueError("missing or foreign wire endpoint")
        for a, b in self._wires.items():
            if a == b or self._wires.get(b) != a:
                raise ValueError("wire is not reciprocal")

    def active_pairs(self):
        """Discover principal-to-principal wires, once each, in creation order."""
        pairs = []
        for agent in sorted(self._agents, key=lambda a: a.id):
            peer = self._wires.get(agent.principal)
            if isinstance(peer, Port) and peer.index == 0 and agent.id < peer.agent.id:
                pairs.append((agent, peer.agent))
        return pairs

    def _splice(self, left, right, rhs, seams):
        """Compose the old neighbourhood and RHS matchings, then commit once."""
        removed = {left.principal, right.principal, *left.auxiliary, *right.auxiliary}
        touched = removed | {self._wires[p] for p in removed}
        patch = {p: self._wires[p] for p in touched - {left.principal, right.principal}}
        patch.update(rhs.wires)
        loops = rhs.loops
        for old, boundary in seams:
            # Contract the two ends of this seam. Earlier contractions may
            # have joined them already, closing a wire with no endpoints.
            a, b = patch.pop(old), patch.pop(boundary)
            if a == boundary:
                loops += 1
            else:
                patch[a], patch[b] = b, a
        for p in touched:
            del self._wires[p]
        self._agents.difference_update((left, right))
        self._agents.update(rhs.agents)
        self._wires.update(patch)
        self._loops += loops
