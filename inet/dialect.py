"""SSA values identify graph entities. An inet.graph is one reduction snapshot."""
from xdsl.dialects.builtin import ArrayAttr, IntegerAttr, StringAttr
from xdsl.ir import Dialect, ParametrizedAttribute, TypeAttribute
from xdsl.irdl import (IRDLOperation, attr_def, irdl_attr_definition, irdl_op_definition,
                       operand_def, opt_attr_def, region_def, result_def, traits_def, var_operand_def)
from xdsl.traits import NoTerminator
from xdsl.utils.exceptions import VerifyException


@irdl_attr_definition
class AgentType(ParametrizedAttribute, TypeAttribute):
    name = "inet.agent_ref"


@irdl_attr_definition
class EndpointType(ParametrizedAttribute, TypeAttribute):
    name = "inet.endpoint"


@irdl_attr_definition
class RuleType(ParametrizedAttribute, TypeAttribute):
    name = "inet.rule_ref"


@irdl_attr_definition
class PairType(ParametrizedAttribute, TypeAttribute):
    name = "inet.pair_ref"


@irdl_op_definition
class AgentOp(IRDLOperation):
    name = "inet.agent"
    symbol = attr_def(StringAttr)
    arity = attr_def(IntegerAttr)
    source_id = attr_def(IntegerAttr)
    ref = result_def(AgentType)


@irdl_op_definition
class PortOp(IRDLOperation):
    name = "inet.port"
    agent = operand_def(AgentType)
    index = attr_def(IntegerAttr)
    ref = result_def(EndpointType)


@irdl_op_definition
class BoundaryOp(IRDLOperation):
    name = "inet.boundary"
    label = attr_def(StringAttr)
    ref = result_def(EndpointType)


@irdl_op_definition
class WireOp(IRDLOperation):
    name = "inet.wire"
    left = operand_def(EndpointType)
    right = operand_def(EndpointType)


@irdl_op_definition
class RuleOp(IRDLOperation):
    name = "inet.rule"
    kind = attr_def(StringAttr)
    ref = result_def(RuleType)


@irdl_op_definition
class PairOp(IRDLOperation):
    name = "inet.active_pair"
    rule = operand_def(RuleType)
    left = operand_def(AgentType)
    right = operand_def(AgentType)
    ref = result_def(PairType)


@irdl_op_definition
class BatchOp(IRDLOperation):
    name = "inet.batch"
    pairs = var_operand_def(PairType)


@irdl_op_definition
class RecordOp(IRDLOperation):
    name = "inet.rewrite_record"
    pair = operand_def(PairType)
    fresh = attr_def(ArrayAttr[StringAttr])
    joins = attr_def(ArrayAttr[StringAttr])


@irdl_op_definition
class GraphOp(IRDLOperation):
    name = "inet.graph"
    body = region_def("single_block")
    loops = attr_def(IntegerAttr)
    memory_layout = opt_attr_def(ArrayAttr[StringAttr])
    traits = traits_def(NoTerminator())

    def verify_(self):
        from .snapshot import decode
        try:
            if self.memory_layout is not None:
                fields = [attr.data for attr in self.memory_layout]
                if len(fields) != 3 or any(v not in ("aos", "soa") for v in fields):
                    raise ValueError("expected descriptor, adjacency and record layouts")
            decode(self)
        except (ValueError, KeyError, IndexError) as error:
            raise VerifyException(f"invalid inet graph: {error}") from error


Inet = Dialect("inet", [GraphOp, AgentOp, PortOp, BoundaryOp, WireOp, RuleOp,
                        PairOp, BatchOp, RecordOp], [AgentType, EndpointType, RuleType, PairType])
