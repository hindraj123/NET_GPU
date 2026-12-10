#include "Backend.h"
#include "mlir/Dialect/Arith/IR/Arith.h"
#include "mlir/Dialect/Func/IR/FuncOps.h"
#include "mlir/Dialect/MemRef/IR/MemRef.h"
#include "mlir/IR/OpImplementation.h"
#include "mlir/IR/Verifier.h"
#include "mlir/Pass/Pass.h"

using namespace mlir;
#include "Dialect.cpp.inc"
#define GET_OP_CLASSES
#include "Ops.cpp.inc"

namespace tg {
void TinyGPU::initialize() {
  addOperations<
#define GET_OP_LIST
#include "Ops.cpp.inc"
      >();
}

LogicalResult DivOp::verify() {
  auto divisor = getRhs().getDefiningOp<ConstOp>();
  if (!divisor || divisor.getValue() == 0)
    return emitOpError("requires a statically nonzero tinygpu.const divisor");
  return success();
}

void registerDialects(DialectRegistry &registry) {
  registry.insert<TinyGPU, arith::ArithDialect, memref::MemRefDialect,
                  func::FuncDialect>();
}

// The kernel ABI binds one flat RAM and one optional hardware global ID.
// Convert inside the entry block, then splice the resulting target ops out.
static LogicalResult flatten(func::FuncOp func, ModuleOp module) {
  if (!llvm::hasSingleElement(func.getBody()) || func.getNumResults() ||
      !isa<func::ReturnOp>(func.getBody().front().getTerminator()))
    return func.emitOpError("requires one void block ending in func.return");
  if (func.getArgAttrsAttr() || func.getResAttrsAttr() || func.getNoInline())
    return func.emitOpError("unsupported ABI attributes");
  Block &block = func.getBody().front();
  OpBuilder builder(func.getContext());
  builder.setInsertionPointToStart(&block);
  Value ram, tid;
  for (auto arg : block.getArguments()) {
    if (auto type = dyn_cast<MemRefType>(arg.getType())) {
      if (ram || type.getRank() != 1 || !type.hasStaticShape() ||
          type.getDimSize(0) < 1 || type.getDimSize(0) > 256 ||
          !type.getElementType().isSignlessInteger(8) ||
          !type.getLayout().isIdentity() || type.getMemorySpace())
        return func.emitOpError("requires one flat 1..256-byte RAM in default memory space");
      ram = arg;
    } else if (!tid && arg.getType().isSignlessInteger(8)) {
      tid = GlobalIdOp::create(builder, func.getLoc(), builder.getI8Type());
      arg.replaceAllUsesWith(tid);
    } else {
      return func.emitOpError("unsupported argument (expected RAM or i8 global ID)");
    }
  }
  for (Operation &op : llvm::make_early_inc_range(block)) {
    auto load = dyn_cast<memref::LoadOp>(op);
    auto store = dyn_cast<memref::StoreOp>(op);
    if (!load && !store) continue;
    if ((load ? load.getMemRef() : store.getMemRef()) != ram ||
        (load && load.getInvariant()) ||
        (load ? load.getNontemporal() : store.getNontemporal()) ||
        (load ? load.getAlignment() : store.getAlignment()).value_or(1) > 1)
      return op.emitError("unsupported memory object or access attributes");
    Value index = (load ? load.getIndices() : store.getIndices()).front();
    builder.setInsertionPoint(&op);
    Value address;
    int64_t capacity = mlir::cast<MemRefType>(ram.getType()).getDimSize(0);
    if (auto cast = index.getDefiningOp<arith::IndexCastUIOp>()) {
      address = cast.getIn();
      if (!address.getType().isSignlessInteger(8))
        return cast.emitOpError("address requires unsigned extension from i8");
      IntegerAttr literal;
      if (auto c = address.getDefiningOp<arith::ConstantOp>())
        literal = mlir::cast<IntegerAttr>(c.getValue());
      else if (auto c = address.getDefiningOp<ConstOp>())
        literal = c.getValueAttr();
      if (literal && literal.getValue().getZExtValue() >= static_cast<uint64_t>(capacity))
        return cast.emitOpError("index outside declared data memory");
    } else if (auto c = index.getDefiningOp<arith::ConstantIndexOp>()) {
      if (c.value() < 0 || c.value() >= capacity)
        return c.emitOpError("index outside declared data memory");
      address = ConstOp::create(builder, op.getLoc(), builder.getI8Type(),
                                builder.getI8IntegerAttr(c.value()));
    } else {
      return op.emitError("requires constant index or arith.index_castui from i8");
    }
    if (load)
      load.getResult().replaceAllUsesWith(LoadOp::create(builder, op.getLoc(), builder.getI8Type(), address));
    else
      StoreOp::create(builder, op.getLoc(), address, store.getValue());
    op.erase();
  }
  for (Operation &op : llvm::make_early_inc_range(block)) {
    if (isa<arith::IndexCastUIOp, arith::ConstantIndexOp>(op) && op.use_empty()) {
      if (auto c = dyn_cast<arith::IndexCastUIOp>(op))
        if (!c.getIn().getType().isSignlessInteger(8) || !c.getType().isIndex())
          return op.emitError("unsupported index conversion");
      op.erase();
    }
  }
  if (ram && !ram.use_empty()) return func.emitOpError("unsupported use of RAM");
  block.getTerminator()->erase();
  module.getBody()->getOperations().splice(func->getIterator(), block.getOperations());
  func.erase();
  return success();
}

LogicalResult lower(ModuleOp module) {
  if (module.getBody()->getNumArguments())
    return module.emitError("module-level kernel cannot take block arguments");
  WalkResult attrs = module.walk([](Operation *op) {
    if (!op->getDiscardableAttrDictionary().empty()) {
      op->emitError("unsupported operation attributes");
      return WalkResult::interrupt();
    }
    return WalkResult::advance();
  });
  if (attrs.wasInterrupted()) return failure();
  module.getContext()->getOrLoadDialect<TinyGPU>();
  if (auto it = module.getOps<func::FuncOp>(); !it.empty()) {
    if (!llvm::hasSingleElement(*module.getBody()))
      return module.emitError("expected one entry function");
    if (failed(flatten(*it.begin(), module))) return failure();
  }
  OpBuilder builder(module.getContext());
  for (Operation &op : llvm::make_early_inc_range(*module.getBody())) {
    builder.setInsertionPoint(&op);
    if (op.getDialect() == module.getContext()->getLoadedDialect<TinyGPU>()) {
      if (isa<RetOp>(op) && &op != &module.getBody()->back())
        return op.emitError("ret must end kernel");
      continue;
    }
    if (op.getNumResults() != 1 || !op.getResult(0).getType().isSignlessInteger(8))
      return op.emitError("expected supported scalar i8 operation");
    Value result;
    if (auto c = dyn_cast<arith::ConstantOp>(op)) {
      result = ConstOp::create(builder, op.getLoc(), builder.getI8Type(), cast<IntegerAttr>(c.getValue()));
    } else {
      StringRef name;
      if (isa<arith::AddIOp>(op)) name = AddOp::getOperationName();
      else if (isa<arith::SubIOp>(op)) name = SubOp::getOperationName();
      else if (isa<arith::MulIOp>(op)) name = MulOp::getOperationName();
      else if (isa<arith::DivUIOp>(op)) name = DivOp::getOperationName();
      else return op.emitError("unsupported operation");
      for (auto attr : op.getAttrs()) {
        if (auto flags = dyn_cast<arith::IntegerOverflowFlagsAttr>(attr.getValue()))
          if (flags.getValue() == arith::IntegerOverflowFlags::none) continue;
        return op.emitError("unsupported arithmetic attribute ") << attr.getName();
      }
      OperationState state(op.getLoc(), name);
      state.addOperands(op.getOperands());
      state.addTypes(builder.getI8Type());
      result = builder.create(state)->getResult(0);
    }
    op.getResult(0).replaceAllUsesWith(result);
    op.erase();
  }
  Block *block = module.getBody();
  if (block->empty() || !isa<RetOp>(block->back())) {
    builder.setInsertionPointToEnd(block);
    RetOp::create(builder, module.getLoc());
  }
  return verify(module);
}

struct LowerPass : PassWrapper<LowerPass, OperationPass<ModuleOp>> {
  MLIR_DEFINE_EXPLICIT_INTERNAL_INLINE_TYPE_ID(LowerPass)
  StringRef getArgument() const final { return "lower-to-tinygpu"; }
  StringRef getDescription() const final { return "Lower one byte-addressed kernel to TinyGPU"; }
  void getDependentDialects(DialectRegistry &r) const final { r.insert<TinyGPU>(); }
  void runOnOperation() final { if (failed(lower(getOperation()))) signalPassFailure(); }
};
void registerPass() { PassRegistration<LowerPass>(); }

} // namespace tg
