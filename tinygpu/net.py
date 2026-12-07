"""Specialized linear interaction net for one symbolic dot product."""
from dataclasses import dataclass
from typing import Callable, Generic, TypeVar

Value = TypeVar("Value")


@dataclass(frozen=True)
class Cons:
    """A term agent. Its tail port connects to the next Cons or Nil (None)."""
    a_offset: int
    b_offset: int
    tail: "Cons | None"


@dataclass(frozen=True)
class Dot(Generic[Value]):
    """A fold agent whose principal port connects to the remaining terms."""
    acc: Value
    principal: Cons | None


def dot_terms(inner: int, cols: int, base_b: int) -> Cons | None:
    tail = None
    for k in reversed(range(inner)):
        tail = Cons(k, base_b + k * cols, tail)
    return tail


def reduce_dot(pair: Dot[Value], multiply_add: Callable[[Value, int, int], Value]) -> Value:
    # Dot(acc) >< Cons(a,b,tail) -> Dot(acc + A[a]*B[b]) >< tail.
    while pair.principal is not None:
        term = pair.principal
        updated = multiply_add(pair.acc, term.a_offset, term.b_offset)
        pair = Dot(updated, term.tail)
    # Dot(acc) >< Nil forwards the accumulated value to the result port.
    return pair.acc
