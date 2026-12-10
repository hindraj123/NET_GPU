#include "Backend.h"
#include "mlir/Tools/mlir-opt/MlirOptMain.h"
int main(int argc, char **argv) {
  mlir::DialectRegistry registry;
  tg::registerDialects(registry);
  tg::registerPass();
  tg::registerHardwarePasses();
  tg::registerLayoutPass();
  return mlir::failed(mlir::MlirOptMain(argc, argv, "TinyGPU optimizer\n", registry));
}
