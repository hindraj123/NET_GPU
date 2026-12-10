#include "Backend.h"
#include "mlir/Parser/Parser.h"
#include "mlir/Support/FileUtilities.h"
#include "llvm/Support/CommandLine.h"
#include "llvm/Support/ToolOutputFile.h"

int main(int argc, char **argv) {
  namespace cl = llvm::cl;
  cl::opt<std::string> input(cl::Positional, cl::init("-"));
  cl::opt<std::string> output("o", cl::init("-"));
  cl::opt<std::string> format("emit", cl::desc("asm, hex or bin"), cl::init("hex"));
  cl::ParseCommandLineOptions(argc, argv);
  mlir::DialectRegistry registry;
  tg::registerDialects(registry);
  mlir::MLIRContext context(registry);
  auto module = mlir::parseSourceFile<mlir::ModuleOp>(input, &context);
  if (!module || failed(tg::lower(*module))) return 1;
  std::string buffer;
  llvm::raw_string_ostream stream(buffer);
  if (failed(tg::emit(*module, format, stream))) return 1;
  std::string error;
  auto file = mlir::openOutputFile(output, &error);
  if (!file) { llvm::errs() << error << "\n"; return 1; }
  file->os() << buffer;
  file->keep();
  return 0;
}
