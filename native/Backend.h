#pragma once
#include "mlir/IR/BuiltinOps.h"
#include "mlir/IR/Builders.h"
#include "mlir/Bytecode/BytecodeOpInterface.h"
#include "mlir/Interfaces/SideEffectInterfaces.h"
#include "Dialect.h.inc"
#define GET_OP_CLASSES
#include "Ops.h.inc"

namespace tg {
void registerDialects(mlir::DialectRegistry &registry);
void registerPass();
void registerHardwarePasses();
void registerLayoutPass();
struct Usage { unsigned words = 0, registers = 0; };
mlir::LogicalResult lower(mlir::ModuleOp module);
mlir::LogicalResult emit(mlir::ModuleOp module, llvm::StringRef format,
                         llvm::raw_ostream &out, Usage *usage = nullptr);
}
