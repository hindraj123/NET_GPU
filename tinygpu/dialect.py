"""TinyGPU target operations. Arithmetic uses the standard arith dialect."""
from xdsl.dialects.builtin import i8
from xdsl.ir import Dialect
from xdsl.irdl import IRDLOperation, irdl_op_definition, operand_def, result_def


@irdl_op_definition
class GlobalId(IRDLOperation):
    name = "tinygpu.global_id"
    value = result_def(i8)


@irdl_op_definition
class Load(IRDLOperation):
    name = "tinygpu.load"
    address = operand_def(i8)
    value = result_def(i8)


@irdl_op_definition
class Store(IRDLOperation):
    name = "tinygpu.store"
    address = operand_def(i8)
    value = operand_def(i8)


TinyGPU = Dialect("tinygpu", [GlobalId, Load, Store], [])
