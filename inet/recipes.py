"""L/R address old auxiliary ports. n.p addresses port p on fresh agent n."""
from dataclasses import dataclass

from interaction_net import Delta, Epsilon, Gamma, Symbol


@dataclass(frozen=True)
class Recipe:
    lhs: tuple[Symbol, Symbol]
    fresh: tuple[Symbol, ...]
    joins: tuple[str, ...]


RECIPES = {
    "gg": Recipe((Gamma, Gamma), (), ("L1 R2", "L2 R1")),
    "dd": Recipe((Delta, Delta), (), ("L1 R1", "L2 R2")),
    "ee": Recipe((Epsilon, Epsilon), (), ()),
    "ge": Recipe((Gamma, Epsilon), (Epsilon, Epsilon), ("L1 0.0", "L2 1.0")),
    "de": Recipe((Delta, Epsilon), (Epsilon, Epsilon), ("L1 0.0", "L2 1.0")),
    "gd": Recipe((Gamma, Delta), (Delta, Delta, Gamma, Gamma),
                 ("L1 0.0", "L2 1.0", "R1 2.0", "R2 3.0",
                  "0.1 2.1", "0.2 3.1", "1.1 2.2", "1.2 3.2")),
}
