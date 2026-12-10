#include "Backend.h"
#include "mlir/Dialect/Arith/IR/Arith.h"
#include "mlir/Pass/PassManager.h"
#include "mlir/Pass/Pass.h"
#include "mlir/Transforms/Passes.h"
#include "llvm/Support/JSON.h"
#include <map>
#include <optional>
#include <tuple>

using namespace mlir;
namespace tg {
namespace {
// Expose pure arithmetic to the stock arith folders. Keep target loads and
// stores opaque to generic memory optimizations, including across threads.
void exposeArithmetic(ModuleOp m) {
  OpBuilder b(m.getContext());
  for (Operation &op : llvm::make_early_inc_range(*m.getBody())) {
    b.setInsertionPoint(&op);
    Value result;
    auto loc = op.getLoc();
    if (auto c = dyn_cast<ConstOp>(op))
      result = arith::ConstantOp::create(b, loc, c.getValueAttr());
    else if (auto a = dyn_cast<AddOp>(op))
      result = arith::AddIOp::create(b,loc,a.getLhs(),a.getRhs());
    else if (auto a = dyn_cast<SubOp>(op))
      result = arith::SubIOp::create(b,loc,a.getLhs(),a.getRhs());
    else if (auto a = dyn_cast<MulOp>(op))
      result = arith::MulIOp::create(b,loc,a.getLhs(),a.getRhs());
    else if (auto a = dyn_cast<DivOp>(op))
      result = arith::DivUIOp::create(b,loc,a.getLhs(),a.getRhs());
    else continue;
    op.getResult(0).replaceAllUsesWith(result);
    op.erase();
  }
}

struct Optimize : PassWrapper<Optimize, OperationPass<ModuleOp>> {
  MLIR_DEFINE_EXPLICIT_INTERNAL_INLINE_TYPE_ID(Optimize)
  Optimize() = default;
  Optimize(const Optimize &other) : PassWrapper(other) {}
  Option<bool> report{*this,"report",llvm::cl::desc("Report candidate ROM and register usage"),
                      llvm::cl::init(false)};
  StringRef getArgument() const final { return "tinygpu-optimize"; }
  void getDependentDialects(DialectRegistry &r) const final { registerDialects(r); }
  void runOnOperation() final {
    ModuleOp input = getOperation();
    if (failed(lower(input))) return signalPassFailure();
    Usage before, after;
    llvm::raw_null_ostream discard;
    if (failed(emit(input,"hex",discard,&before))) return signalPassFailure();
    OwningOpRef<ModuleOp> candidate = input.clone();
    exposeArithmetic(*candidate);
    PassManager pm(input.getContext());
    pm.addPass(createCanonicalizerPass());
    // All speculative forms are optional. Keep the original when generic
    // rewrites introduce an unsupported op or exceed either hardware budget.
    ScopedDiagnosticHandler speculative(input.getContext(), [](Diagnostic &) { return success(); });
    if (failed(pm.run(*candidate))) return;
    Usage best = before;
    llvm::json::Object scores;
    auto record = [&](StringRef label, Usage u) {
      scores[label] = llvm::json::Object{{"rom",u.words},{"registers",u.registers}};
    };
    record("baseline",before);
    std::string selected="baseline";
    auto consider = [&](StringRef label, ModuleOp form) {
      after = {};
      if (failed(emit(form,"hex",discard,&after))) {
        scores[label]=nullptr;
        return;
      }
      record(label,after);
      if (after.registers > before.registers ||
          std::tie(after.words,after.registers) >= std::tie(best.words,best.registers))
        return;
      best = after;
      selected=label.str();
      OwningOpRef<ModuleOp> copy = form.clone();
      input.getBodyRegion().takeBody(copy->getBodyRegion());
    };
    OwningOpRef<ModuleOp> canonical = candidate->clone();
    if (succeeded(lower(*canonical))) consider("canonicalize",*canonical);
    PassManager cse(input.getContext());
    cse.addPass(createCSEPass());
    if (failed(cse.run(*candidate)) || failed(lower(*candidate))) return;
    consider("canonicalize_cse",*candidate);
    OpBuilder builder(input.getContext());
    SmallVector<ConstOp> constants(candidate->getOps<ConstOp>());
    for (ConstOp c : constants) {
        while (!c->use_empty()) {
          Operation *user = c->use_begin()->getOwner();
          builder.setInsertionPoint(user);
          auto local = ConstOp::create(builder,c.getLoc(),builder.getI8Type(),c.getValueAttr());
          user->replaceUsesOfWith(c.getResult(),local.getResult());
        }
        c.erase();
    }
    consider("rematerialize_constants",*candidate);
    if (report) {
      scores["selected"]=selected;
      llvm::errs()<<llvm::json::Value(std::move(scores))<<"\n";
    }
  }
};

struct Analyze : PassWrapper<Analyze, OperationPass<ModuleOp>> {
  MLIR_DEFINE_EXPLICIT_INTERNAL_INLINE_TYPE_ID(Analyze)
  Analyze() = default;
  Analyze(const Analyze &other) : PassWrapper(other) {}
  Option<unsigned> threads{*this,"threads",llvm::cl::desc("Launch size"),llvm::cl::init(4)};
  StringRef getArgument() const final { return "tinygpu-analyze"; }
  void getDependentDialects(DialectRegistry &r) const final { registerDialects(r); }
  void runOnOperation() final {
    OwningOpRef<ModuleOp> m = getOperation().clone();
    if (threads < 1 || threads > 255) {
      m->emitError("threads must be 1..255"); return signalPassFailure();
    }
    if (failed(lower(*m))) return signalPassFailure();
    Usage u;
    llvm::raw_null_ostream discard;
    if (failed(emit(*m,"hex",discard,&u))) return signalPassFailure();
    llvm::json::Array accesses;
    unsigned lo=0, hi=0, scalar=0, pc=0;
    llvm::DenseMap<Value,SmallVector<int>> values;
    // Each pair denotes (coefficient * global_id + bias) modulo 256.
    using Affine = std::pair<unsigned,unsigned>;
    llvm::DenseMap<Value,std::optional<Affine>> affine;
    for (Operation &op : *m->getBody()) {
      bool store = isa<StoreOp>(op);
      if (store || isa<LoadOp>(op)) {
        auto &addresses = values.at(op.getOperand(0));
        for (unsigned first=0; first<threads; first+=4) {
          unsigned lanes=std::min(4u,threads-first);
          scalar+=lanes;
          auto group = ArrayRef<int>(addresses).slice(first,lanes);
          bool unknown = llvm::is_contained(group,-1);
          unsigned lower=1, upper=lanes;
          std::string pattern="unknown";
          llvm::json::Array offsets;
          if (!unknown) {
            std::map<int,unsigned> frequency, rounds;
            for (int addr : group) {
              unsigned n=++frequency[addr];
              auto &word=rounds[addr>>2];
              word=std::max(word,store?n:1u);
              offsets.push_back(addr & 3);
            }
            lower=0;
            for (auto entry : rounds) lower+=entry.second;
            upper=lower;
            pattern="single";
            if (lanes>1) {
              int stride=group[1]-group[0];
              pattern=stride==0?"duplicate":stride==1?"contiguous":"strided";
              for (unsigned i=2;i<lanes;++i)
                if (group[i]-group[i-1]!=stride) pattern="irregular";
            }
          }
          llvm::json::Array bytes;
          for (int a : group) if (a>=0) bytes.push_back(a); else bytes.push_back(nullptr);
          llvm::json::Value form(nullptr);
          if (auto f = affine.lookup(op.getOperand(0)))
            form = llvm::json::Object{{"scale",f->first},{"bias",f->second}};
          accesses.push_back(llvm::json::Object{{"pc",pc},{"block",first/4},{"store",store},
              {"affine_mod256",std::move(form)},{"pattern",pattern},{"addresses",std::move(bytes)},{"byte_offsets",std::move(offsets)},
              {"min_words",lower},{"max_words",upper}});
          lo+=lower; hi+=upper;
        }
      }
      if (op.getNumResults()) {
        auto &form = affine[op.getResult(0)];
        if (isa<GlobalIdOp>(op)) form = Affine{1,0};
        else if (auto c=dyn_cast<ConstOp>(op))
          form = Affine{0,c.getValueAttr().getValue().getZExtValue()};
        else if (op.getNumOperands()==2) {
          auto l=affine.lookup(op.getOperand(0)), r=affine.lookup(op.getOperand(1));
          if (l && r) {
            auto [a,b]=*l;
            auto [c,d]=*r;
            if (isa<AddOp>(op)) form=Affine{(a+c)&255,(b+d)&255};
            if (isa<SubOp>(op)) form=Affine{(a-c)&255,(b-d)&255};
            if (isa<MulOp>(op) && (!a || !c)) form=Affine{(a*d+b*c)&255,(b*d)&255};
            if (isa<DivOp>(op) && !a && !c) form=Affine{0,b/d};
          }
        }
        auto &result=values[op.getResult(0)];
        for (unsigned t=0;t<threads;++t) {
          int v=-1;
          if (isa<GlobalIdOp>(op)) v=t;
          else if (auto c=dyn_cast<ConstOp>(op)) v=c.getValueAttr().getValue().getZExtValue();
          else if (!isa<LoadOp>(op)) {
            int a=values.at(op.getOperand(0))[t], b=values.at(op.getOperand(1))[t];
            if (a>=0 && b>=0) {
              if (isa<AddOp>(op)) v=(a+b)&255;
              else if (isa<SubOp>(op)) v=(a-b)&255;
              else if (isa<MulOp>(op)) v=(a*b)&255;
              else v=a/b;
            }
          }
          result.push_back(v);
        }
      }
      pc+=isa<GlobalIdOp>(op)?2:1;
    }
    llvm::errs()<<llvm::json::Value(llvm::json::Object{{"instructions",u.words},
        {"registers",u.registers},{"scalar_transactions",scalar},{"min_words",lo},
        {"max_words",hi},{"accesses",std::move(accesses)}})<<"\n";
  }
};
}
void registerHardwarePasses() { PassRegistration<Analyze>(); PassRegistration<Optimize>(); }
}
