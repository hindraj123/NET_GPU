"""Lafont (1997), Fig. 2. Auxiliary ports are ordered by number, 1 then 2."""
from .graph import Symbol
from .reduction import RuleBook


Gamma = Symbol("Gamma", 2)
Delta = Symbol("Delta", 2)
Epsilon = Symbol("Epsilon", 0)


def _gamma_gamma(net, left, right):
    net.connect(left[0], right[1])
    net.connect(left[1], right[0])


def _delta_delta(net, left, right):
    net.connect(left[0], right[0])
    net.connect(left[1], right[1])


def _epsilon_epsilon(net, left, right):
    pass  # Empty interface and empty replacement.


def _erase(net, binary, eraser):
    for end in binary:
        net.connect(end, net.agent(Epsilon).principal)


def _commute(net, gamma, delta):
    deltas = [net.agent(Delta) for _ in gamma]
    gammas = [net.agent(Gamma) for _ in delta]
    for end, agent in zip(gamma, deltas):
        net.connect(end, agent.principal)
    for end, agent in zip(delta, gammas):
        net.connect(end, agent.principal)
    for i, d in enumerate(deltas):
        for j, g in enumerate(gammas):
            net.connect(d.auxiliary[j], g.auxiliary[i])


def lafont_rules():
    rules = RuleBook()
    rules.register(Gamma, Gamma, _gamma_gamma)
    rules.register(Delta, Delta, _delta_delta)
    rules.register(Epsilon, Epsilon, _epsilon_epsilon)
    rules.register(Gamma, Epsilon, _erase)
    rules.register(Delta, Epsilon, _erase)
    rules.register(Gamma, Delta, _commute)
    return rules
