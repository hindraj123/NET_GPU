#include "Backend.h"
#include "llvm/Support/Format.h"
#include <bitset>

using namespace mlir;
namespace tg {
LogicalResult emit(ModuleOp module, StringRef format, llvm::raw_ostream &out, Usage *usage) {
  if (format != "asm" && format != "hex" && format != "bin")
    return module.emitError("expected --emit=asm, hex or bin");
  llvm::DenseMap<Value, unsigned> remaining, registers;
  for (Operation &op : *module.getBody())
    for (Value operand : op.getOperands()) ++remaining[operand];
  std::bitset<13> occupied;
  unsigned pc = 0;
  auto instruction = [&](unsigned word, const char *mnemonic,
                         std::initializer_list<unsigned> operands, bool immediate = false) {
    ++pc;
    if (format == "hex") out << llvm::format("%04x\n", word);
    else if (format == "bin") { out << char(word & 255) << char(word >> 8); }
    else {
      out << mnemonic;
      unsigned i = 0;
      for (unsigned v : operands) {
        out << (i++ ? ", " : " ");
        if (!immediate || i != operands.size()) out << 'r';
        out << v;
      }
      out << '\n';
    }
  };
  for (Operation &op : *module.getBody()) {
    SmallVector<unsigned, 2> src;
    for (Value operand : op.getOperands()) {
      unsigned reg = registers.at(operand);
      src.push_back(reg);
      if (--remaining[operand] == 0) occupied.reset(reg);
    }
    unsigned d = 0;
    if (op.getNumResults()) {
      while (d < occupied.size() && occupied[d]) ++d;
      if (d == occupied.size()) return op.emitError("exceeds 13 writable registers");
      if (usage) usage->registers = std::max(usage->registers, d + 1);
      Value result = op.getResult(0);
      if (!result.use_empty()) { occupied.set(d); registers[result] = d; }
    }
    if (isa<GlobalIdOp>(op)) {
      instruction(0x50de | d<<8, "MUL", {d,13,14});
      instruction(0x300f | d<<8 | d<<4, "ADD", {d,d,15});
    } else if (auto c = dyn_cast<ConstOp>(op)) {
      unsigned imm = c.getValueAttr().getValue().getZExtValue();
      instruction(0x9000 | d<<8 | imm, "CONST", {d,imm}, true);
    } else if (isa<LoadOp>(op)) instruction(0x7000 | d<<8 | src[0]<<4, "LDR", {d,src[0]});
    else if (isa<StoreOp>(op)) instruction(0x8000 | src[0]<<4 | src[1], "STR", {src[0],src[1]});
    else if (isa<RetOp>(op)) instruction(0xf000, "RET", {});
    else {
      unsigned code = isa<AddOp>(op) ? 3 : isa<SubOp>(op) ? 4 : isa<MulOp>(op) ? 5 : 6;
      static const char *names[] = {"ADD","SUB","MUL","DIV"};
      if (code == 6 && !isa<DivOp>(op)) return op.emitError("missing instruction selection");
      instruction(code<<12 | d<<8 | src[0]<<4 | src[1], names[code-3], {d,src[0],src[1]});
    }
    if (pc > 256) return op.emitError("exceeds 256 instruction words");
  }
  if (usage) usage->words = pc;
  return success();
}
} // namespace tg
