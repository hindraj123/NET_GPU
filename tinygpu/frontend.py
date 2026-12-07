"""Specialize a row-major byte matmul and lower its dot product to SSA."""

from xdsl.dialects import arith
from xdsl.dialects.builtin import ModuleOp, i8

from .dialect import GlobalId, Load, Store
from .net import Dot, dot_terms, reduce_dot


def lower_matmul(rows: int, inner: int, cols: int) -> ModuleOp:
    if min(rows, inner, cols) < 1:
        raise ValueError("matrix dimensions must be positive")
    base_b = rows * inner
    base_c = base_b + inner * cols
    if base_c + rows * cols > 256:
        raise ValueError("matrices exceed the 256-byte data memory")

    ops = []

    def emit(op):
        ops.append(op)
        return op.results[0]

    def const(value):
        return emit(arith.ConstantOp.from_int_and_width(value, i8))

    thread = emit(GlobalId.create(result_types=[i8]))
    width = const(cols)
    row = emit(arith.DivUIOp(thread, width))
    col = emit(arith.SubiOp(thread, emit(arith.MuliOp(row, width))))
    a_row = emit(arith.MuliOp(row, const(inner)))

    def multiply_add(acc, a_offset, b_offset):
        a = emit(arith.AddiOp(a_row, const(a_offset)))
        b = emit(arith.AddiOp(col, const(b_offset)))
        lhs = emit(Load.create(operands=[a], result_types=[i8]))
        rhs = emit(Load.create(operands=[b], result_types=[i8]))
        product = emit(arith.MuliOp(lhs, rhs))
        return emit(arith.AddiOp(acc, product))

    pair = Dot(const(0), dot_terms(inner, cols, base_b))
    acc = reduce_dot(pair, multiply_add)
    address = emit(arith.AddiOp(thread, const(base_c)))
    ops.append(Store.create(operands=[address, acc]))
    module = ModuleOp(ops)
    module.verify()
    return module
