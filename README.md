# Interaction-net compiler for TinyGPU

Compile a row-major unsigned-byte matrix product A[M,K] × B[K,N] to a TinyGPU kernel.
Each thread computes one output byte with arithmetic modulo 256. The host packs
A, B, and C consecutively in data memory starting at address zero and launches
M × N threads. Program memory holds one 16-bit instruction per address.

## Run

Use Python 3.12 and an isolated environment.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m tinygpu 4 4 4 --emit mlir
.venv/bin/python -m tinygpu 4 4 4 --emit hex > program.hex
scripts/smoke_test.sh
```

The frontend specializes a linear Dot/Cons/Nil net for one symbolic output.
It reduces each active pair into a multiply-add on indexed loads, then writes
the final accumulator. The xDSL module uses standard MLIR arithmetic and three
registered TinyGPU operations for global thread ID, byte load, and byte store.
The backend reuses registers at their last use and emits a straight-line kernel.
It checks both the 256-byte data limit and the 256-word program limit.
The unrolled inner dimension can hit the program limit first.

## RTL smoke test

With sv2v, Icarus Verilog and vvp on PATH, run against an upstream checkout.

```sh
TINYGPU_RTL=/path/to/tiny-gpu scripts/rtl_smoke.sh
```

The synthetic 4×4 test launches 16 threads, compares every output byte and counts
external data-memory handshakes. With upstream revision
`02b6c2ce223f606051a6d3a35ca942fbb1dffde2`, simulation observed 128 byte reads
and 16 byte writes. Within a four-lane block the A addresses coincide while
the B and C addresses are consecutive. The upstream controller services these
as individual requests. Hardware request merging and ZC702 integration remain
future stages.

[Upstream TinyGPU](https://github.com/adam-maj/tiny-gpu/tree/02b6c2ce223f606051a6d3a35ca942fbb1dffde2)

### Four-byte RTL memory coalescer

The ordered SoA interaction-net kernel completed in 334 cycles on both RTL
variants. Four scalar byte channels accepted 40 transactions. The coalesced
word port accepted 10 transactions carrying the same 40 bytes. Both returned
all 256 RAM bytes correctly. The compiler emits the same ROM for both runs.

[Architecture and regression commands](rtl/coalescer/README.md) ·
[Measured results](artifacts/coalescer/results.json) ·
[Coalesced waveform](artifacts/coalescer/coalesced.vcd)

### Native C++ MLIR backend

Build `tinygpu-opt` and `tinygpu-translate` out of tree to lower a straight-line
byte kernel and emit assembly, hexadecimal ROM, or little-endian machine code.
The native RTL regression compares the emitted words with the xDSL reference
and runs them on the existing scheduler and coalesced memory port.

[Build instructions, kernel ABI and ISA](native/README.md) ·
[Native RTL measurements](artifacts/native/results.json)

### Hardware-aware optimization and RTL characterization

The ordered SoA launch spent 135 of 334 cycles fetching instructions and 87
in the scheduler WAIT state. Four scalar byte channels and one coalesced word
channel each completed the aligned accesses in ten busy cycles. The measured
transaction reduction from 40 to 10 left launch latency at 334 cycles.

The optimized native matmul took 919 coalesced cycles, down from 1,019, at
six registers and 36 word transactions. Side-major node packing cut the
permuted interaction-net launch from 346 to 338 cycles. The evaluation covers
84 runs with always-ready data memory, fixed latency, and periodic backpressure.

[Compiler passes, counters and reproduction](performance/README.md) ·
[Benchmark table](artifacts/performance/measurements.csv) ·
[Performance plots](artifacts/performance/rtl-comparison.png)

### Instruction-path and scheduler optimization

The selected RTL uses direct instruction arbitration and enters WAIT only
for memory instructions. Ordered SoA now takes **263 cycles**, down from 334,
with the same 27 instructions and ten data-word transactions. FETCH fell from
135 to 81 cycles. The compiler-optimized matmul takes **695 cycles**, down
from 919 on the original hardware.

Eight independently selectable configurations each passed all 84 benchmark
configurations, plus control-flow, reset, stall and held-out workload checks.
Xilinx 7-series mapping reduced the coalesced GPU from 3,153 to 3,105 LUTs and
from 2,215 to 2,176 flip-flops. FPGA timing remains unmeasured.

[Architecture, traces, validation and reproduction](rtl/microarchitecture/README.md) ·
[Benchmark CSV](artifacts/microarchitecture/benchmarks.csv) ·
[Hardware/compiler comparison](artifacts/microarchitecture/hardware-compiler.png) ·
[ZC702 interface requirements](rtl/microarchitecture/ZC702.md)

### ZC702 FPGA shell

The FPGA deployment shell now contains synthesizable synchronous 256×16
instruction BRAM, 64×32 byte-write-enabled data BRAM, and an AXI4-Lite control
slave with independent AW/W capture, held responses, launch/status registers,
program upload, data upload and readback windows. The selected architecture is
the `direct_skip` scheduler plus the word coalescer; the prefetch and local-BRAM
variants remain comparison configurations.

The shell testbench passes with Icarus and covers synchronous instruction
readback, masked data writes, and host/GPU ownership exclusion. It does not yet
instantiate the full upstream `gpu.sv`: the required upstream checkout is not
available in this workspace. Vivado is also not installed, so synthesis,
implementation, timing closure, bitstream generation and physical ZC702
execution remain unverified. The AXI register map and integration contract are
documented in [the FPGA README](rtl/fpga/README.md), with a Tcl project
skeleton in `scripts/vivado_zc702.tcl` and a freestanding ARM host API in
`sw/zc702/`.
