#include "Backend.h"
#include "mlir/Dialect/Func/IR/FuncOps.h"
#include "mlir/Pass/Pass.h"
#include "llvm/Support/JSON.h"

using namespace mlir;
namespace tg {
namespace {
// Opt-in ABI transformation of one homogeneous table. Every load/store
// computes P(i); the host applies the same bijection when packing RAM.
struct TableLayout : PassWrapper<TableLayout, OperationPass<ModuleOp>> {
  MLIR_DEFINE_EXPLICIT_INTERNAL_INLINE_TYPE_ID(TableLayout)
  TableLayout() = default;
  TableLayout(const TableLayout &other) : PassWrapper(other) {}
  Option<unsigned> fields{*this,"fields",llvm::cl::desc("Byte fields per logical record"),llvm::cl::init(0)};
  Option<bool> alignFields{*this,"align-fields",llvm::cl::desc("Align each field plane to a word"),
                           llvm::cl::init(false)};
  StringRef getArgument() const final { return "tinygpu-aos-to-soa"; }
  void getDependentDialects(DialectRegistry &r) const final { registerDialects(r); }

  void runOnOperation() final {
    ModuleOp module = getOperation();
    auto funcs = module.getOps<func::FuncOp>();
    if (!llvm::hasSingleElement(funcs)) {
      module.emitError("layout conversion requires a typed single-table kernel");
      return signalPassFailure();
    }
    unsigned size=0;
    func::FuncOp entry = *funcs.begin();
    for (Type t : entry.getArgumentTypes()) {
      if (auto mem=dyn_cast<MemRefType>(t)) {
        if (size || mem.getRank()!=1 || !mem.hasStaticShape() ||
            mem.getDimSize(0)<1 || mem.getDimSize(0)>256) {
          module.emitError("requires one static byte table"); return signalPassFailure();
        }
        size=mem.getDimSize(0);
      }
    }
    if (fields<2 || fields>128 || size%fields || size/fields<2) {
      module.emitError("requires at least two whole records of 2..128 fields");
      return signalPassFailure();
    }
    if (module.walk([](Operation *op) {
          return isa<LoadOp,StoreOp>(op)?WalkResult::interrupt():WalkResult::advance();
        }).wasInterrupted()) {
      module.emitError("cannot establish table ownership for raw byte accesses");
      return signalPassFailure();
    }
    // lower verifies the single-memory ABI, bounds of literal indices and
    // access semantics. All resulting byte accesses belong to this table.
    if (failed(lower(module))) return signalPassFailure();
    auto rows=size/fields;
    unsigned pitch = alignFields ? (rows+3)&~3u : rows;
    if (pitch*fields>256) {
      module.emitError("aligned field planes exceed 256-byte RAM");
      return signalPassFailure();
    }
    OpBuilder b(module.getContext());
    b.setInsertionPointToStart(module.getBody());
    auto constant=[&](unsigned n) {
      return ConstOp::create(b,module.getLoc(),b.getI8Type(),b.getI8IntegerAttr(n)).getResult();
    };
    Value width=constant(fields), height=constant(pitch);
    for (Operation &op : llvm::make_early_inc_range(*module.getBody())) {
      if (!isa<LoadOp,StoreOp>(op)) continue;
      b.setInsertionPoint(&op);
      Value x=op.getOperand(0);
      auto loc=op.getLoc();
      Value row=DivOp::create(b,loc,b.getI8Type(),x,width);
      Value start=MulOp::create(b,loc,b.getI8Type(),row,width);
      Value col=SubOp::create(b,loc,b.getI8Type(),x,start);
      Value base=MulOp::create(b,loc,b.getI8Type(),col,height);
      op.setOperand(0,AddOp::create(b,loc,b.getI8Type(),base,row));
    }
    llvm::json::Array mapping;
    for (unsigned i=0;i<size;++i) mapping.push_back((i%fields)*pitch+i/fields);
    llvm::errs()<<llvm::json::Value(llvm::json::Object{{"rows",rows},{"fields",unsigned(fields)},
                     {"plane_pitch",pitch},{"physical_bytes",pitch*fields},
                     {"logical_to_physical",std::move(mapping)}})<<"\n";
  }
};
}
void registerLayoutPass() { PassRegistration<TableLayout>(); }
}
