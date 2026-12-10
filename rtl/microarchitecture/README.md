# TinyGPU instruction path and scheduler optimization

The selected configuration is **direct_skip**. It replaces the program
controller's registered request/return relays with a combinational arbiter
that locks its owner and address during stalls. The scheduler proceeds from
REQUEST to EXECUTE for non-memory instructions. Loads and stores retain WAIT.
The existing lane-zero next-PC correction is included.

The ordered SoA kernel completes in **263 cycles**, down from **334**,
with the same 27 instructions and ten coalesced data transactions.
FETCH drops from 135 to 81 cycles and WAIT from 87 to 70. The design has
three FETCH edges per uncontended instruction with always-ready program
memory. With an added synchronous-memory response edge it needs four.

The prior worktree is checkpointed with its Git HEAD, tracked diff, complete
nonignored untracked-file archive and SHA-256 checksums. This archive covers
the earlier native compiler, performance, and coalescer work without changing
the user's index. All 84 baseline rows were reproduced exactly. The archive
can be inspected or extracted into a separate directory.

[Checkpoint manifest](../../artifacts/microarchitecture/checkpoint.json) ·
[Baseline regression log](../../artifacts/microarchitecture/baseline-regression.log) ·
[Selected regression log](../../artifacts/microarchitecture/selected-regression.log)

## What the original fetch path does

The instruction port is a completion handshake. The bench supplies
combinational ROM data and always-ready responses in the base experiment.
The following rows describe values sampled at rising edges. Registered
updates become visible after that edge.

| FETCH edge | Original action | Selected action |
|---|---|---|
| 0 | Fetcher asserts its registered request | Fetcher asserts its registered request |
| 1 | Program controller registers request/address/owner | External acceptance and fetcher captures instruction |
| 2 | External acceptance; controller registers data/ready | Scheduler sees FETCHED and moves to DECODE |
| 3 | Fetcher captures instruction and clears request | Already in DECODE |
| 4 | Scheduler sees FETCHED and moves to DECODE | Already in REQUEST |

The baseline spends zero additional edges waiting on physical memory in this
setting. Two of its five FETCH edges come from controller request/response
register boundaries. Arbitration can add cycles when both cores request.
Neither the baseline nor the selected fetcher overlaps a new fetch with
current execution. A new request starts when the scheduler reaches FETCH.

Both cores fetch the same program independently. The matmul before compiler
optimization retires and fetches 180 instructions across four blocks. There
are 45 ROM words. The broadcast experiment shares requests only when both
cores currently request the same PC. Core phase differences often prevent
that condition, which limits its benefit.

The register file captures operands in REQUEST, the ALU and PC calculate in
EXECUTE, and register/NZP writeback happens in UPDATE. Those boundaries are
preserved. The removed non-memory WAIT edge performs no required operand or
result transfer. RET and branches take the same non-memory path. The upstream
NZP arithmetic semantics and uniform-within-block branch assumption remain
the ISA behavior used in these tests.

[Original per-instruction cycles](../../artifacts/microarchitecture/baseline/instruction-cycles.csv) ·
[Selected per-instruction cycles](../../artifacts/microarchitecture/direct_skip/instruction-cycles.csv) ·
[Full control-flow trace](../../artifacts/microarchitecture/direct_skip/control.csv)

## Before and after

Original program path:

```mermaid
flowchart LR
  S[Scheduler enters FETCH] --> F[Registered fetcher request]
  F --> A[Registered controller request and owner]
  A --> M[Program memory]
  M --> R[Registered controller data and ready]
  R --> I[Fetcher instruction register]
  I --> D[Scheduler enters DECODE]
```

Selected program path:

```mermaid
flowchart LR
  S[Scheduler enters FETCH] --> F[Registered fetcher request]
  F --> A[Combinational arbitration]
  A --> M[Program memory]
  M --> I[Fetcher captures completion]
  A --- L[Owner and address lock during stalls]
  I --> D[Scheduler enters DECODE]
```

Selected scheduler:

```mermaid
flowchart LR
  F[FETCH] --> D[DECODE]
  D --> R[REQUEST]
  R -->|load or store| W[WAIT until LSUs finish]
  R -->|non-memory| E[EXECUTE]
  W --> E
  E --> U[UPDATE]
  U -->|RET| X[DONE]
  U -->|next PC from lane zero| F
```

## Independent alternatives

Each of the eight variants ran the same 84 configurations and 132 directed
or held-out launch cases. Each also ran the two padded-layout checks inherited
from the performance suite. The table uses the original ordered SoA ROM and
the optimized matmul ROM, with a coalesced data port and always-ready memories.
The expected reductions are derived from state transitions before accounting
for multicore contention.

| Experiment | Expected single-block change | Ordered cycles | Optimized matmul cycles | Additional mechanism |
|---|---|---:|---:|---|
| baseline | Reference | 334 | 919 | Registered program controller |
| direct | Save two FETCH edges per instruction | 280 | 757 | Combinational completion path, one stalled-owner register |
| skip_wait | Save one edge for each non-memory instruction | 317 | 857 | One scheduler next-state mux |
| direct_skip | Combine the two savings | **263** | **695** | Selected configuration |
| local_bram | Save one FETCH edge; independent cores avoid arbitration | 307 | 837 | Two 256×16 synchronous instruction banks and shared upload |
| prefetch | Hide sequential fetch during execution; misses still pay refill | 257 | 731 | One 16-bit buffer, 8-bit PC tag, valid/outstanding bits per core |
| overlap | Start the resolved next-PC request at UPDATE, saving one edge after the first instruction | 308 | 841 | Resolved lane-zero PC and RET inputs to fetcher |
| broadcast | Direct path plus same-address completion to both cores | 280 | 757 | Address equality checks and response fanout |

Local BRAM requires an explicit upload interface and replicated storage.
It mapped to two RAMB18E1 primitives. Its request/data registers add a
synchronous read edge. Host writes must finish while reset is asserted.
External instruction-memory stall settings have no effect on local banks;
its data-memory stall tests are still active.

The sequential buffer fetches during DECODE and stores the response without
executing it. At the next FETCH it compares the saved PC with the actual PC.
A mismatch is discarded, and an outstanding wrong-path read drains before
the actual target request. RET suppresses the next sequential request.
Reset clears the buffer and outstanding state. Instruction memory must
therefore permit side-effect-free reads. Buffer comparison/refill logic and
wrong-path traffic are its principal correctness and hardware costs.

The UPDATE overlap experiment uses the next PC already computed in EXECUTE.
It issues neither a predicted branch target nor a read after RET. It needs an
additional address mux and coupling to the PC datapath.

Broadcast combines requests only when addresses match on the completing edge.
It increases address-compare and ready/data fanout, and must preserve the
locked address if another core arrives while stalled. Differing-core branch
tests explicitly exercise unequal PCs. The direct arbiter holds a granted
request until completion. Fixed priority matches the original grant policy;
it provides no general starvation bound.

For the default two-core configuration, the direct arbiter holds ten bits
of request state (one owner bit, eight address bits and one lock bit).
Broadcast adds no storage beyond that arbiter. Conditional WAIT adds no
registers. UPDATE overlap adds no new storage but adds an eight-bit resolved
PC route and mux. The prefetch experiment requires a 16-bit payload, eight-bit
tag and two buffer/request control bits per core, alongside its existing
instruction register. Local memories store 8,192 logical instruction bits
across two banks, with ready/data registers and upload wiring.

The main scheduler correctness risk is using register or NZP outputs before
their producing edge. Keeping REQUEST, EXECUTE and UPDATE intact avoids that
change. The prefetch path instead adds invalidation and outstanding-read
risks; the branch and relaunch tests cover those cases. For broadcast, unequal
addresses and a new requester arriving during a stall must never replace the
locked owner. All arbitration and state logic uses fixed-size synthesizable
registers, comparisons and muxes. Local memory is a synchronous-read BRAM
inference template, with the payload array intentionally outside reset.

The selected path is six cycles slower than prefetch on this single-block
ordered kernel, but is 36 cycles faster on optimized matmul. It removes
registers and needs neither a buffer, tag, upload ABI nor additional
fetch-to-PC control. The choice prioritizes a small effective implementation.
The longest new combinational path runs from request selection through
memory data/ready to the fetcher capture. A synchronous memory adapter can
break that path at the cost of its specified latency. Routed timing is open.

The local memory and selected design were technology-mapped for Xilinx
7-series. The other experiments use synthesizable RTL constructs and pass
simulation; their target resource use and timing have not been measured.

## Verification and counting conventions

The 31 original Python/RTL tests pass on the selected scalar hardware.
Both native CLI suites, graph-layout negative tests, and the matrix RTL smoke
test pass. The benchmark ROMs remain the existing native/xDSL reference
outputs. Every data-memory comparison covers 256 bytes.

Directed machine-code tests cover dependent arithmetic, load-use hazards,
consecutive loads/stores, taken and not-taken branches, a backwards loop, RET,
poison instructions on skipped paths, differing core PCs, and 1/2/3/5/8/25
threads. They check the exact retirement PC sequence for every block. Under
combined instruction and data stalls, tests reset during a blocked fetch and
then run two kernels with reset between launches. The upstream dispatcher
requires this per-launch reset. The suite also uploads different subsequent
programs to the local-memory experiment. A monitor checks instruction
address and valid stability throughout stalls.

The original 84-run timing grid varies the data port among always ready,
three-edge response latency, and ready once every seven cycles. Held-out
runs add the same two instruction-memory delay patterns. They use 1/3/9/17/25
graph pairs in AoS and SoA and 2×3×3 / 3×2×5 matrix shapes. The aligned local
memory check adds fixed latency and periodic data backpressure together.

An instruction is retired on an UPDATE edge of a core. A four-lane block
therefore contributes one retirement per SIMD instruction. A second block
contributes another retirement. FETCH and WAIT counts sum occupied core
edges across cores, so they can exceed wall-clock launch duration.
core_cpi divides all executing-state core edges by total retirements.
launch_cycles_per_retired is wall-clock cycles divided by retirements,
which measures throughput across cores. They agree only for appropriate
single-core intervals. Broadcast external fetch transactions and local-bank
reads are reported separately by variant; local-bank counts describe reads
completed to fetchers, while local external-port traffic is zero.

[All benchmark columns](../../artifacts/microarchitecture/benchmarks.csv) ·
[Verification counts](../../artifacts/microarchitecture/verification-summary.json) ·
[Hardware/compiler plot](../../artifacts/microarchitecture/hardware-compiler.png) ·
[State occupancy plot](../../artifacts/microarchitecture/alternatives.png)

## Measured hardware and compiler effects

Coalesced data port, always ready:

| Workload | Original HW / baseline compiler | Original HW / optimized compiler | Selected HW / baseline compiler | Selected HW / optimized compiler |
|---|---:|---:|---:|---:|
| Arithmetic | 114 | 114 | 83 | 83 |
| Vector addition | 136 | 136 | 104 | 104 |
| Ordered SoA | 334 | 334 | 263 | 263 |
| Ordered AoS | 410 | 334 | 327 | 263 |
| Permuted | 346 | 338 | 275 | 265 |
| Five-pair partial block | 418 | 352 | 333 | 279 |
| Matmul | 1019 | 919 | 765 | 695 |

The ordered hardware speedup is 1.270×. Matmul hardware speedup with the
optimized compiler is 919/695 = 1.322×. Combining compiler and hardware
changes gives 1019/695 = 1.466×. These are cycle ratios at a common clock,
not measured wall-time ratios on FPGA.

With three-edge data response latency, selected ordered SoA takes 293
cycles versus 364. With ready once every seventh cycle it takes 263 versus
385. Its new instruction spacing happens to align the memory requests with
that periodic ready phase. This result does not predict arbitrary backpressure.

## FPGA resource results

Yosys 0.71+post, XC7-family mapping, flattened design with identical
no-I/O-pad and no-clock-buffer options. LUT counts sum LUT1 through LUT6.
BRAM counts are physical RAMB18E1 cells. These counts cover the GPU logic;
external program and data memories are supplied by the host wrapper except
for the local-BRAM experiment.

| Configuration | LUTs | Flip-flops | BRAM | DSP |
|---|---:|---:|---:|---:|
| Original scalar | 3615 | 2283 | 0 | 0 |
| Selected scalar | 3564 | 2244 | 0 | 0 |
| Original coalesced | 3153 | 2215 | 0 | 0 |
| Selected coalesced | 3105 | 2176 | 0 | 0 |
| Local instruction BRAM, coalesced | 3103 | 2168 | 2 | 0 |

All six mappings passed Yosys structural checks. Vivado was absent from PATH
and the inspected application/tool directories. No XC7Z020 placement,
routing, timing closure or maximum clock frequency was obtained. The
combinational ready path is the principal timing tradeoff to check in an
out-of-context Vivado run with the intended memory adapter and speed grade.

[Resource comparison and source hashes](../../artifacts/microarchitecture/synthesis/comparison.json)

## Updated cost model

The original model remains in performance/model.py. The new version uses
seven base cycles per instruction and seven extra cycles per memory
instruction for the selected configuration. The calibrated ordered equation
with exact one-word accesses is 4 + 7×27 + 7×10 = 263. For generic indirect
loads the analysis supplies bounds and the model uses their midpoint. The
external data-serialization term remains two cycles per extra beat. Fixed
instruction latency and half the periodic-ready gap are added per instruction.

The parameters came from ordered single-block state traces, and were frozen
before evaluating the separate graph sizes and matrix shapes. The model
still approximates intercore arbitration, dispatch overlap, unknown addresses,
and the ready phase. The grid below reports all memory timing settings.

| Model | Calibration workload MAPE | Remaining suite MAPE | Held-out MAPE | Held-out maximum absolute error |
|---|---:|---:|---:|---:|
| Original | 3.27% | 3.75% | 3.52% | 240 cycles |
| Selected | 8.17% | 4.27% | 4.30% | 128 cycles |

The selected model's largest held-out percentage error is 31.96%. The
periodic-ready midpoint approximation misses favorable phase alignment,
including the ordered result above. These are launch estimates, not
cycle-exact scheduling predictions.

[Versioned model](model.py) ·
[Every prediction and split](../../artifacts/microarchitecture/model-predictions.json) ·
[Error summaries](../../artifacts/microarchitecture/model-errors.json) ·
[Held-out plot](../../artifacts/microarchitecture/heldout-model.png)

## Reproduce

Use the existing native SDK/build, project Python environment, sv2v, Icarus,
vvp and Yosys. Matplotlib is required only to regenerate plots.

```sh
export TINYGPU_RTL=/tmp/netgpu-upstream
export PYTHONPATH=.:tests
BUILD=/tmp/netgpu-native
.venv/bin/python rtl/microarchitecture/run_all.py "$BUILD" /tmp/micro-results
.venv/bin/python rtl/microarchitecture/synthesize.py /tmp/micro-synthesis
python3 rtl/microarchitecture/report.py /tmp/micro-results /tmp/micro-report
```

To run only the two production comparison configurations, add
`--variants baseline direct_skip` to run_all.py. The report command expects
the complete eight-variant directory. prepare.py transforms only a disposable
checkout. The harness applies the lane-zero patch first, the chosen scalar
or coalesced data interface second, then the architectural experiment.

The selected source can also be assembled from a clean pinned checkout by
applying direct_skip.patch and copying program_arbiter.sv into src. That patch
already includes lane-zero selection. For the word port, apply the existing
coalescer patch before direct_skip.patch and copy word_coalescer.sv as well.
The default supported configuration has two four-lane cores and one
instruction channel. Source files under the existing reference compiler,
RTL patches and original benchmark reports remain the comparison inputs.
