# NetGPU interaction-net compiler

An `inet.graph` is a single verified snapshot. `inet.agent` carries the source
agent ID, symbol and arity. `inet.port` binds index 0 (principal) or an ordered
auxiliary index to an agent SSA handle. Named `inet.boundary` endpoints and
`inet.wire` operations form a complete reciprocal matching. The graph also
carries the number of closed wire loops. Verification checks complete incidence,
unique source IDs, and the principal wire and symbol orientation of every
supported active pair.

`inet.rule` refers to one of six built-in Lafont rules. `inet.active_pair`
refers to that rule and its two agents. A nonempty `inet.batch` requires a
single rule and disjoint footprints, including external neighbor endpoints.
All batches in one snapshot must also be mutually independent. To perform
another reduction round, construct a new snapshot of the resulting host net.

`LowerBatches` is an xDSL module pass. It expands each batch into one
`inet.rewrite_record` computation per pair. The record specifies agents to
remove through its pair operand, fresh agent symbols, and ordered endpoint
joins. L1, L2, R1 and R2 refer to old auxiliary seams. A name such as 2.0
refers to the principal port of fresh agent 2. The interpreter executes these
recipes on a reconstructed graph using Phase 2A's seam contraction primitive.
The Python reference evaluator supplies a separate implementation of the six
rule bodies.

## GPU launch ABI

The first device path accepts 1–25 Gamma/Gamma pairs with external auxiliary
neighbors. Endpoints can be interface endpoints or live ports on other agents.
The host assigns compact, batch-local endpoint IDs. Its full graph can be larger
than device memory. A launch uses the following byte ranges for N threads.

| Range, end exclusive | Meaning |
|---|---|
| 0 to 2N | Two absolute byte pointers per thread, one for each Gamma agent |
| 2N to 6N | Two peer IDs per agent in auxiliary port order |
| 6N to 10N | Four output bytes per thread, initially 255 |
| 10N to 256 | Unused |

The host packs the actual incidence table in agent order. A thread reads both
pointers and gathers four peer IDs. Its record describes wires (L1,R2) and
(L2,R1). Only the record base depends on launch size at compile time. Different
graphs of the same batch size reuse the same machine words. The host checks
all records, immutable memory ranges and live neighborhoods before applying
any change. Only verified output IDs supply the two new wires. Other Lafont
rules and Gamma pairs with internal auxiliary wires use the IR interpreter.

## Python entry points

```python
from inet import from_net, interpret, lower, prepare

module = from_net(net, pairs)      # net and pairs come from Phase 2A
record_module = lower(module)     # original module remains available
expected_graph = interpret(record_module)

launch = prepare(net, pairs)
# Load launch.words and launch.memory, then run launch.threads threads.
# Read back the complete 256-byte image from the simulator.
launch.commit(net, returned_memory)
launch.export("provenance.json")
```

The JSON contains source IDs, graph SSA operations, lowered records, endpoint
IDs, per-thread mappings, target SSA operations, and each encoded instruction's
PC, machine word and originating target operation. PC ranges are half-open.
A single shared kernel serves the entire batch.

Run `scripts/smoke_test.sh` for compiler and emulator tests. Set `TINYGPU_RTL`
to the upstream checkout to include the two-input RTL rewrite test. Set
`SV2V` if sv2v is outside PATH. The existing `scripts/rtl_smoke.sh` runs the
separate matrix multiplication baseline.
