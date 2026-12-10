# Native TinyGPU backend

The standalone C++ tools read MLIR text and emit ROM for the existing eight-bit,
four-lane TinyGPU. Both tools link the TableGen-generated dialect and the same
lowering library. Neither executable invokes Python. The existing xDSL frontend
remains the producer of interaction-net target kernels, and its encoder serves
as an independent ROM oracle in tests.

## Build and run

Tested on arm64 macOS with the existing CIRCT build of LLVM/MLIR **24.0.0git**
at llvm-project commit **a17069fea5b271c6824ea773874b007116de9644**.
The local build provides mlir-tblgen, generated headers, static libraries,
and CMake exports. It has assertions enabled and RTTI disabled. The build used
AppleClang 21, CMake 4.4.4, Ninja 1.13.2, and C++17. The host reported ten
logical CPUs and about 265 GiB of available disk at inspection.

From the repository root, point SDK at a configured LLVM build containing MLIR.
The same commands work with an installation exposing these two CMake packages.

```sh
SDK="$HOME/rtl-compiler/circt/build"
BUILD=/tmp/netgpu-native
cmake -S native -B "$BUILD" -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DMLIR_DIR="$SDK/lib/cmake/mlir" -DLLVM_DIR="$SDK/lib/cmake/llvm"
cmake --build "$BUILD"
ctest --test-dir "$BUILD" --output-on-failure
"$BUILD/tinygpu-opt" --lower-to-tinygpu native/tests/vector.mlir -o /tmp/vector.target.mlir
"$BUILD/tinygpu-translate" /tmp/vector.target.mlir --emit=hex
"$BUILD/tinygpu-translate" native/tests/vector.mlir --emit=asm
"$BUILD/tinygpu-translate" native/tests/vector.mlir --emit=bin -o /tmp/vector.bin
```

Hex emits one four-digit instruction per line. Binary emits two bytes per
instruction, low byte first, without header or padding. The simulation loader
pads unused instruction slots. Program output is buffered until validation
and encoding succeed.

## Source and target IR

The lowering pass accepts a single void, single-block func.func ending in
func.return. Its optional i8 argument is the global thread ID. Its optional
rank-one static identity-layout memref of 1–256 i8 elements starts at byte
zero in default RAM. Argument order is immaterial. The host supplies the RAM
image and thread count at launch. A memref index can be a checked index
constant or arith.index_castui from i8. For dynamic indices the caller must
respect the declared memref bounds. Literal i8 indices passed through
index_castui are checked at compile time using their unsigned byte value. There are no runtime bounds checks.

Alternatively, supply a flat builtin.module of the existing xDSL target
operations and arith instructions. For example, export a reference matmul
and feed it directly to the native translator.

```sh
.venv/bin/python -c 'from tinygpu.frontend import lower_matmul; print(lower_matmul(4,4,4))' > /tmp/matmul.mlir
"$BUILD/tinygpu-translate" /tmp/matmul.mlir
```

For an interaction-net launch from inet.prepare, serialize str(launch.target)
and retain launch.memory and launch.threads. The graph snapshot and its host
commit step stay with the existing frontend. The native pass maps supported
standard operations to the following target operations, flattens the kernel,
and inserts a final tinygpu.ret. The opt tool supports both generic MLIR
syntax and the generated short assembly forms.

| Target operation | Operand/result semantics | 16-bit instruction |
|---|---|---|
| global_id | i8 block ID × block size + lane ID | MUL d,13,14 then ADD d,d,15 |
| const | i8 bit pattern | 9 d imm8 |
| add / sub / mul | two i8 inputs, low eight result bits | 3 / 4 / 5, then d s t |
| divu | unsigned byte quotient, constant nonzero divisor | 6 d s t |
| load | i8 byte address, i8 result | 7 d s 0 |
| store | i8 byte address followed by i8 value | 8 0 s t |
| ret | end execution | F000 |

The entries are hexadecimal nibbles except imm8, which occupies the low byte.
TableGen constrains operand/result types and generates parsers, printers, and
structural verifiers. The division verifier requires a constant nonzero RHS.
The native pass rejects signed division, unproven variable divisors, exact
division, overflow flags, unsupported access attributes, calls, branches,
loops, dynamic shapes, and wider arithmetic. The supported arithmetic
operations are arith.constant, addi, subi, muli and divui.

## Instruction selection and allocation

Codegen walks the straight-line block in SSA order. A first pass counts each
operand use, including repeated uses within the same instruction. Selection
captures source registers before releasing those at their last use. The
lowest available R0–R12 becomes the destination, including when it aliases a
dying source. A dead result occupies a destination only for its instruction.
R13–R15 are read-only hardware registers. Excess register pressure or more
than 256 encoded words, including expanded global ID and RET, produces a
diagnostic. The allocator has no spilling. Flat i8 address arithmetic wraps
modulo 256. The compiler has no external data-section allocator or linker.

## RTL regression

Use the repository Python environment, sv2v, Icarus, vvp, and a local clone
of adam-maj/tiny-gpu containing commit 02b6c2ce223f606051a6d3a35ca942fbb1dffde2.
The runners clone it into temporary directories before applying the existing
scheduler and data-port patches.

```sh
export TINYGPU_RTL=/tmp/netgpu-upstream
export PYTHONPATH=.:tests
.venv/bin/python rtl/scheduler/scheduler_check.py /tmp/native-scheduler
.venv/bin/python rtl/coalescer/check.py /tmp/native-baseline
.venv/bin/python native/tests/run_rtl.py "$BUILD" /tmp/native-results
```

The native regression compares complete ROMs with the xDSL encoder, executes
the words on the ISA emulator and RTL, and compares the entire 256-byte RAM
image. Independent arithmetic, vector, matrix and graph references cover
the observable results. The ordered SoA launch measured 24 scalar reads
and 16 writes against 6 word reads and 4 writes, both in 334 cycles. The
separate corrected five-pair scalar scheduler fixture took 380 cycles. The
stalled word-port bench allows completion every seventh cycle.

[Measured workloads](../artifacts/native/results.json) ·
[Lowered vector IR](../artifacts/native/vector.mlir) ·
[Vector assembly](../artifacts/native/vector.asm) ·
[Vector ROM](../artifacts/native/vector.hex)

## Hardware-aware passes

Use `--tinygpu-analyze='threads=7'` to inspect lane addresses, aligned word
counts, and physical register demand. Use `--tinygpu-optimize='report=true'`
to compare baseline, canonicalization, CSE, and rematerialization candidates.
For a homogeneous host-owned table, `--tinygpu-aos-to-soa` emits the transformed
kernel and its logical-to-physical ABI map. The typed interaction-net launch
selector can also repack node slots and descriptors together.

[Legality, cost model, RTL evaluation and examples](../performance/README.md)
