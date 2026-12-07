"""Expand a homogeneous snapshot batch into one explicit RHS construction per pair."""
from xdsl.context import Context
from xdsl.dialects.builtin import ArrayAttr, StringAttr
from xdsl.passes import ModulePass
from .dialect import BatchOp, RecordOp
from .recipes import RECIPES
from .snapshot import graph_of


class LowerBatches(ModulePass):
    name = "inet-lower-batches"

    def apply(self, ctx, op):
        block = graph_of(op).body.block
        for batch in list(block.ops):
            if isinstance(batch, BatchOp):
                for ref in batch.pairs:
                    recipe = RECIPES[ref.owner.rule.owner.kind.data]
                    record = RecordOp.create(operands=[ref], attributes={
                        "fresh": ArrayAttr(StringAttr(s.name) for s in recipe.fresh),
                        "joins": ArrayAttr(StringAttr(j) for j in recipe.joins)})
                    block.insert_op_before(record, batch)
                block.erase_op(batch)
        op.verify()


def lower(module):
    result = module.clone()
    LowerBatches().apply(Context(), result)
    return result
