# Four-byte data memory port

The experiment targets adam-maj/tiny-gpu revision
`02b6c2ce223f606051a6d3a35ca942fbb1dffde2`, two cores, four lanes per
block, eight-bit LSU addresses and byte operands. The runner uses a disposable
checkout and applies the lane-zero scheduler patch to both variants. The GPU
integration patch replaces only the external data ports and data controller.
Instruction fetch, dispatch, core, LSU, and all ISA encodings are shared.

## Request and response

The coalescer scans LSUs in ascending scalar consumer priority. The first
eligible request selects a core, direction, and word. Other requesting lanes
in that core can join if their byte address shifted right by two equals the
selected word. Lockstep scheduling gives these requests a common instruction
and block. Only asserted LSU valid bits participate. A split across words
takes additional transactions. There is one registered outstanding word
globally. This limits throughput for scattered or competing requests.

The rising edge with word_valid and word_ready completes a transaction.
word_address is a word index. Word byte zero occupies bits 7:0. Reads capture
word_rdata at completion and route each member's byte using its saved low two
address bits. Duplicate reads can share an offset. Stores drive word_wdata
and four active-high byte enables. The lowest requesting lane wins each byte
in the current transaction. Later conflicting lanes issue subsequent stores,
so all writes occur in ascending lane order for a simultaneous same-core
collision. The upstream scalar controller grants simultaneous requests in
ascending consumer order. Its independent external channels can complete in
different orders under arbitrary stalls. Software requiring a deterministic
result across channels or cores must avoid data races. There are no atomics.

Membership, offsets and the external request stay registered through stalls.
The controller holds each LSU completion until its valid falls, matching the
registered paths in gpu.sv. Acknowledged lanes cannot be issued twice. Lower
indices have fixed priority. No cross-core merging or fairness guarantee is
provided.

## Measurements

The four-thread ordered snapshot used SoA for descriptors, adjacency and
records. The scalar baseline used four always-ready byte channels and the
coalescer used one always-ready word port. Both benches counted rising edges
from launch to completion and excluded program fetches.

| Ordered kernel | Reads | Writes | Transactions | Bus bytes | Enabled store bytes | Cycles |
|---|---:|---:|---:|---:|---:|---:|
| Scalar | 24 | 16 | 40 | 40 | 16 | 334 |
| Coalesced | 6 | 4 | 10 | 40 | 16 | 334 |

The transaction reduction was 75% and the cycle speedup was 1.00×. Four scalar
channels can already serve the four aligned lanes concurrently. Both runs
matched the ISA emulator over all 256 bytes. For the separate five-pair
scheduler fixture the corrected scalar result was 380 cycles. Stalled results
in results.json use a word completion opportunity every seventh cycle and
should be compared only under that timing model. Bus bytes count full beat
width, including masked bytes. Enabled store bytes count actual byte updates.

In coalesced.vcd inspect lane_read_addresses, lane_reads, members, address,
valid, ready and rdata together. The first descriptor read gathers 0,1,2,3
with a single accepted word at index zero. For stores inspect strobe and payload.
scalar.vcd records the corresponding byte-channel run.

## Reproduce

Install the repository Python dependencies, sv2v, Icarus Verilog and vvp.
Set TINYGPU_RTL to a local Git clone containing the pinned revision. From
NET_GPU run the following commands. Supply a fresh output directory to
retain previous artifacts.

```sh
PYTHONPATH=.:tests .venv/bin/python rtl/scheduler/scheduler_check.py /tmp/netgpu-scalar
PYTHONPATH=.:tests .venv/bin/python rtl/coalescer/check.py /tmp/netgpu-word
```

The word runner tests contiguous, unaligned, scattered, duplicate and masked
lane accesses in both directions, including delayed responses. It runs both
saved interaction-net snapshots, checks partial and multicore launches against
the emulator and graph evaluator, and checks a four-block matmul against an
independent matrix product. Add `--synth` with Yosys installed for a
7-series technology mapping and structural check of the integrated GPU.

## Compiler and ZC702 integration

A future MLIR layout pass can score the distinct aligned words touched by
each core's lanes for one load or store. Align field-array bases to four
bytes, then map adjacent lanes to consecutive field elements. Account for
table sizes that shift the next base off alignment. Repeated read addresses
share one word. Scattered gathers depend on runtime indices. For stores,
count repeated writes to the same byte as separate rounds and preserve alias
ordering when transforming instructions. These optimizations use the current
byte ISA and require no special coalescing opcode.

For ZC702, drive four BRAM byte write enables from word_strobe and use
word_address as the BRAM word index. A synchronous BRAM adapter must launch
each operation once and assert ready when read data is available or the
write has completed. An AXI adapter must convert the index to a byte address
by appending two zero bits, latch channel handshakes independently, and
signal completion on R or B. AXI error propagation, clock constraints,
placement, timing closure and board measurements remain deployment work.
