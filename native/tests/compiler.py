"""CLI regressions, using only Python's standard library."""
from pathlib import Path
import subprocess
import sys

build = Path(sys.argv[1]).resolve()
translate = build / "tinygpu-translate"
opt = build / "tinygpu-opt"
vector = Path(__file__).with_name("vector.mlir").read_bytes()


def run(tool, source, *args):
    return subprocess.check_output([tool, *args], input=source)


def reject(source, diagnostic):
    result = subprocess.run([translate], input=source.encode(), capture_output=True)
    assert result.returncode and diagnostic in result.stderr.decode(), result.stderr
    assert not result.stdout


def module(body):
    return "module {\n" + body + "\n}"


target = run(opt, vector, "--lower-to-tinygpu")
assert target == run(opt, target, "--lower-to-tinygpu")
hex_rom = run(translate, vector)
assert hex_rom == run(translate, target)
binary = run(translate, target, "--emit=bin")
assert binary == b"".join(int(w, 16).to_bytes(2, "little") for w in hex_rom.split())
assert hex_rom.split() == b"50de 300f 9110 9220 3101 3202 7000 7110 3001 8020 f000".split()
reject(module("%x = arith.constant 1 : i32"), "scalar i8")
for op in ["arith.divsi", "arith.xori"]:
    reject(module(f"%a = arith.constant 4 : i8\n%b = {op} %a, %a : i8"), "unsupported operation")
for rhs in ["tinygpu.const 0", "tinygpu.global_id"]:
    reject(module(f"%a = {rhs}\n%b = tinygpu.divu %a, %a"), "statically nonzero")
reject(module("%a = tinygpu.const 2\n%b = arith.addi %a, %a overflow<nuw> : i8"), "attribute")
reject(module("%a = arith.constant 2 : i8\n%b = arith.divui %a, %a exact : i8"), "attribute")
reject(module("func.func @f() {func.return}\nfunc.func @g() {func.return}"), "one entry")
reject(module("func.func @f(%a: memref<4xi8, strided<[2]>>) {return}"), "flat")
reject(module("tinygpu.ret\n%a = tinygpu.const 2"), "end kernel")
reject(module("func.func @large(%ram: memref<257xi8>) {return}"), "256-byte")
reject(module("func.func @bad(%r: memref<16xi8>) {\n%i = arith.constant 16 : index\n"
              "%x = memref.load %r[%i] : memref<16xi8>\nreturn}"), "outside declared")
for constant in ("arith.constant -1 : i8", "tinygpu.const -1"):
    access = module(f"func.func @last(%r: memref<256xi8>) {{\n"
                    f"%a = {constant}\n%i = arith.index_castui %a : i8 to index\n"
                    "%v = memref.load %r[%i] : memref<256xi8>\nreturn}")
    run(translate, access.encode())
    reject(access.replace("256xi8", "255xi8"), "outside declared")
defs = [f"%v{i} = tinygpu.const {i}" for i in range(14)]
stores = [f"tinygpu.store %v{i}, %v{i}" for i in range(14)]
reject(module("\n".join(defs + stores)), "13 writable")
run(translate, module("\n".join(defs[:13] + stores[:13])).encode())
long_body = "\n".join(f"%v{i} = tinygpu.const 0" for i in range(255))
assert len(run(translate, module(long_body).encode()).split()) == 256
reject(module(long_body + "\n%last = tinygpu.const 0"), "256 instruction")
print("Native CLI regressions passed")
