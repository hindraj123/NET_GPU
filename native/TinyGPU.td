include "mlir/IR/OpBase.td"
include "mlir/Interfaces/SideEffectInterfaces.td"
def TinyGPU : Dialect {
  let name = "tinygpu";
  let cppNamespace = "::tg";
}
class TG<string mnemonic> : Op<TinyGPU, mnemonic>;
class Binary<string mnemonic> : TG<mnemonic> {
  let arguments = (ins I8:$lhs, I8:$rhs);
  let results = (outs I8:$result);
  let assemblyFormat = "$lhs `,` $rhs attr-dict";
}
def AddOp : Binary<"add">;
def SubOp : Binary<"sub">;
def MulOp : Binary<"mul">;
def DivOp : Binary<"divu"> { let hasVerifier = 1; }
def ConstOp : TG<"const"> {
  let arguments = (ins I8Attr:$value);
  let results = (outs I8:$result);
  let assemblyFormat = "$value attr-dict";
}
def GlobalIdOp : Op<TinyGPU, "global_id", [Pure]> {
  let results = (outs I8:$result);
  let assemblyFormat = "attr-dict";
}
def LoadOp : TG<"load"> {
  let arguments = (ins I8:$address);
  let results = (outs I8:$result);
  let assemblyFormat = "$address attr-dict";
}
def StoreOp : TG<"store"> {
  let arguments = (ins I8:$address, I8:$value);
  let assemblyFormat = "$address `,` $value attr-dict";
}
def RetOp : TG<"ret"> { let assemblyFormat = "attr-dict"; }
