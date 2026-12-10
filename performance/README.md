# TinyGPU architectural characterization

All cycle counts below are RTL rising edges from launch to completion, using the
pinned two-core TinyGPU, four lanes per core, and the existing lane-zero patch.
Only the simulation bench has new probes. The 84-run experiment crosses seven
workloads/starting layouts, two compiler configurations, two ports, and three
data-memory timing settings. Each run compared the complete 256-byte RAM with a
reference. Graph results were also committed and checked against the independent
host graph evaluator for each layout. The separate homogeneous-layout test ran
on both ports with latency and backpressure together.

## Why the ordered kernel takes 334 cycles

| Active-core state | Scalar cycles | Word cycles |
|---|---:|---:|
| FETCH | 135 | 135 |
| DECODE | 27 | 27 |
| REQUEST | 27 | 27 |
| WAIT | 87 | 87 |
| EXECUTE | 27 | 27 |
| UPDATE | 27 | 27 |

The 27 instructions consumed 330 executing-core cycles, with four additional
launch/completion edges. Each fetch took five scheduler cycles, including one
edge from fetcher-valid to external fetch-valid. Nine EXECUTE edges belonged
to arithmetic opcodes. The other instructions also traversed EXECUTE. Every
instruction visited WAIT for at least one edge. LSUs blocked progress on 60
additional WAIT edges. Across the four enabled lanes this was 40 REQUESTING
lane-cycles and 200 WAITING lane-cycles.

The scalar port accepted 24 reads and 16 writes across four concurrent channels.
The word port accepted six reads and four writes on one channel. Both occupied
the external data port for ten cycles, transferred 40 bus bytes, and used
2.99% of available channel/edge slots. All 40 logical lane requests took one
edge from registered LSU-valid to external-valid, zero additional stalled edges
to acceptance, and two edges from external acceptance to core-side ready.
Coalescer selection therefore added zero *incremental registered cycles* for
this aligned case. These counters measure latency in clocks. Combinational
delay and maximum FPGA clock frequency require a timing analysis.

All four lanes were enabled during the active block. Across both physical
cores and the full launch, enabled-lane utilization was 1320/(334×8) = 49.4%.
In the five-thread optimized word run there were 1,724 enabled and 1,044
disabled lane-slots on executing cores, and 26 lane-cycles of excess arbitration
delay. The probes count arbitration excess as time from first registered
LSU-valid to first external-valid above the one-edge uncontended pickup cost.
That includes waiting for another outstanding word. Valid-to-accept counts
external stalls separately. Overlapping lane-cycles must not be added to
launch cycles. The JSON includes all eight scheduler states summed across both
cores, distinct busy edges, accepted channel slots, byte enables, and response
latency sums. Data transactions exclude instruction fetches.

[Scalar edge trace](../artifacts/performance/ordered/before/scalar.trace) ·
[Word edge trace](../artifacts/performance/ordered/before/word.trace) ·
[Counter definitions in the bench and collector](benchmark.py)

## Compiler passes

* **tinygpu-analyze** runs on a clone, queries the real allocator for physical
  register demand and encoded word count, and evaluates the byte SSA for each
  lane and active block. It tracks affine (scale × tid + bias) forms modulo 256.
  Exact enumerated addresses remain available for known nonlinear expressions.
  Each access reports the lane addresses, byte offsets, pattern, and aligned
  word bounds. Duplicate reads broadcast. For same-word overlapping stores the
  transaction count is the largest byte multiplicity in that word. A load
  result is unknown. An unknown address group has bounds from one word to one
  word per active lane. The generic analysis never reads the benchmark RAM.
* **tinygpu-optimize** verifies the source first, exposes pure arithmetic to
  the stock arith folders, and scores MLIR canonicalization, canonicalization
  plus CSE, and local constant rematerialization. This enables folding, DCE,
  and sharing of repeated address expressions. Loads and stores stay opaque
  and in source order. The actual encoder scores each candidate. The default
  policy accepts fewer words at equal or lower register demand, or equal
  words with fewer registers. It retains the baseline on a tie. An already
  encodable kernel is required. For matmul, baseline was 45 words/6 registers,
  canonicalization 40/12, CSE 39/12, and rematerialization 40/6. The policy
  intentionally leaves the 39-word candidate available in the report. The
  performance of that higher-pressure candidate was not benchmarked.
* **tinygpu-aos-to-soa** is an opt-in ABI transformation for one typed,
  homogeneous table. It rewrites each logical byte address i to
  (i modulo fields) × pitch + floor(i / fields). Optional four-byte field
  alignment rounds the plane pitch up to a multiple of four. The pass emits
  the host packing map on stderr. The host applies it on upload and readback.
  This bijection preserves equal addresses and store order. The pass rejects
  mixed raw accesses, ambiguous ownership, incomplete records, and layouts
  exceeding RAM. The caller must obey the source memref bounds. The mapping
  applies to valid logical indices; padding is outside the logical buffer.
  Explicit address conversion has an instruction cost. The 42-byte, six-field
  test exercised seven-row planes padded to eight bytes, verified all physical
  bytes including padding, and serves as a correctness test.
* **Interaction-net layout selection** runs at the existing typed launch/host
  boundary, where logical ownership and host packing are available. It tries
  eight compact descriptor/adjacency/record AoS–SoA combinations and two node
  slot orders. Side-major placement puts nodes accessed by neighboring lanes
  together and fixes each descriptor pointer. Thread-to-pair assignment and
  write order stay fixed. The selector verifies a complete table-address
  bijection and uses the verified Gamma/Gamma preparation and commit paths.
  It ranks legal candidates by snapshot word count, then native optimized ROM
  size and register demand. Alignment is evaluated at actual byte addresses.
  Graph layouts retain the existing compact ABI. Arbitrary pointer-bearing
  programs cannot enter this transformation. Each result directory records
  the selected fields, slot-to-agent map, record addresses and initial RAM.

## Measured compiler comparison

| Workload | Scalar before | Scalar after | Word before | Word after | Word transactions before → after |
|---|---:|---:|---:|---:|---:|
| Arithmetic, 7 threads | 116 | 116 | 114 | 114 | 2 → 2 |
| Vector addition, 7 threads | 138 | 138 | 136 | 136 | 6 → 6 |
| Ordered, SoA start | 334 | 334 | 334 | 334 | 10 → 10 |
| Ordered, AoS start | 374 | 334 | 410 | 334 | 28 → 10 |
| Permuted, SoA start | 340 | 340 | 346 | 338 | 28 → 20 |
| Five-pair partial block, AoS start | 380 | 340 | 418 | 352 | 40 → 27 |
| 4×4 matrix multiply | 1021 | 921 | 1019 | 919 | 36 → 36 |

The table uses always-ready memory. Ordered AoS benefited from both four fewer
instructions and fewer word transfers. Permuted retained its 27-word ROM and
five registers while repacking the nodes reduced word transfers. Matmul saved
five ROM words and 100 launch cycles with identical memory traffic.

[All measurements and predictions](../artifacts/performance/measurements.csv) ·
[Cycle and transaction plots](../artifacts/performance/rtl-comparison.png) ·
[Matmul before](../artifacts/performance/matmul/before) ·
[Matmul after](../artifacts/performance/matmul/after)

## Timing model and error

The ordered single-block trace calibrated four launch edges, ten base cycles
per instruction and six additional cycles per memory instruction. For a word
group the estimator adds two edges per additional serialized beat (registered
issue and completion). Unknown gathers use the midpoint of their word bounds.
Scalar groups use one parallel round. A fixed response latency adds that many
edges per beat. Periodic ready contributes half the gap, an approximation of
the phase at issue. The model overlaps two blocks using the larger predicted
duration and sums successive waves. It omits arbitration between cores,
fetch contention, exact ready phase, and overlap between successive dispatches.

For ordered SoA, the generic analysis predicted 10–22 word transfers and 346
cycles using the midpoint; RTL measured 10 and 334. Graph-specific host
information resolves the indirect addresses for layout selection. The same
ordered ROM took 364 cycles on both ports with a three-edge response delay,
and 385 on both ports with ready asserted every seventh edge. Mean absolute
percentage error was 2.00% always-ready, 4.22% with fixed latency, and 4.93%
under periodic backpressure. These are descriptive errors on this suite,
including the calibration workload. The largest error was 70 cycles under
backpressure. They do not establish accuracy for other architectures.

[Model implementation](model.py) ·
[Prediction error summary](../artifacts/performance/prediction-errors.json) ·
[Predicted versus measured plot](../artifacts/performance/cost-model.png)

## Reproduce

Use the pinned toolchain and native build instructions in native/README.md,
the project Python environment, sv2v, Icarus and vvp. Plot generation uses
Python with Matplotlib. From the repository root run:

```sh
BUILD=/tmp/netgpu-native
export TINYGPU_RTL=/tmp/netgpu-upstream PYTHONPATH=.:tests
cmake --build "$BUILD"
ctest --test-dir "$BUILD" --output-on-failure
.venv/bin/python performance/test_layout.py
.venv/bin/python rtl/scheduler/scheduler_check.py /tmp/perf-scheduler
.venv/bin/python rtl/coalescer/check.py /tmp/perf-word
.venv/bin/python native/tests/run_rtl.py "$BUILD" /tmp/perf-native
.venv/bin/python performance/benchmark.py "$BUILD" /tmp/perf-results
python3 performance/report.py /tmp/perf-results
"$BUILD/tinygpu-opt" --tinygpu-analyze='threads=7' native/tests/vector.mlir -o /dev/null
"$BUILD/tinygpu-opt" --tinygpu-optimize='report=true' native/tests/vector.mlir
"$BUILD/tinygpu-opt" --tinygpu-aos-to-soa='fields=4 align-fields=true' \
    native/tests/vector.mlir -o /tmp/table.mlir 2>/tmp/table-map.json
```

The benchmark builds both variants from a disposable pinned checkout. Each
workload directory has before/after target MLIR, assembly, ROM, and analysis
including candidate allocator scores. The CSV carries read/write counts,
full bus bytes, registers, ROM length, verified bytes, timing and model error.
