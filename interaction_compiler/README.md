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
