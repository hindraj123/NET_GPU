# Partial-block scheduler experiment

The baseline is adam-maj/tiny-gpu at 02b6c2ce223f606051a6d3a35ca942fbb1dffde2.
The runner checks out that exact revision in a temporary clone, first reproduces
the unmodified one-thread timeout, then applies scheduler.patch only to the clone.

At UPDATE the scheduler reads the last physical lane's next PC. Lane enable in
core.sv is lane_index < thread_count. In a partial block the disabled last lane's
PC unit keeps its reset value. In baseline-one.vcd, core0_next_pc becomes
0x00000001 (lane zero proposes 1), core0_pc remains zero, and done stays low.
The patched scheduler selects lane zero, which participates in every nonempty
block. This preserves the upstream assumption of lockstep control flow. In
corrected-one.vcd the PC advances and done rises. The testbench checks each
inactive lane's LSU write-valid signal on every rising edge during core execution.

From NET_GPU with the documented Python environment, Icarus and sv2v installed:

```sh
git clone https://github.com/adam-maj/tiny-gpu.git /tmp/tiny-gpu
export TINYGPU_RTL=/tmp/tiny-gpu
git -C "$TINYGPU_RTL" checkout --detach 02b6c2ce223f606051a6d3a35ca942fbb1dffde2
PYTHONPATH=.:tests .venv/bin/python rtl/scheduler/scheduler_check.py /tmp/scheduler-results
```

The runner compares all 256 returned bytes to ISA emulation and the committed
graph to the independent reference evaluator for each requested size. Measured
cycles and accepted byte transfers are in artifacts/scheduler/results.json.
For Phase 3A rerun the original snapshots against the pristine checkout:

```sh
for input in ordered permuted; do
  for layout in aos soa auto; do
    wave=
    if [ "$layout" = soa ]; then wave=--vcd; fi
    .venv/bin/python -m inet.profile "artifacts/phase3a/$input.mlir" "/tmp/netgpu-results/$input-$layout" --layout "$layout" --rtl "$TINYGPU_RTL" $wave
  done
done
```

## Proposed four-byte coalescer

Group active lanes from one core, block and memory instruction by direction and
aligned byte address (address >> 2). Track a lane mask and byte offset per group.
Broadcast a single returned byte to all lanes requesting it. Assemble disjoint
stores into a 32-bit word with four byte enables. Serialize overlapping stores
according to the scalar arbitration order. Split unaligned spans by word.
Retain the transaction and routing information until the external handshake;
hold address, data and enables stable during stalls. Track acknowledgments per
lane and retire the instruction only after every participating LSU completes.
A first implementation can use one outstanding word per core with an arbiter
that retains its response owner. Compare against scalar traces under delayed
ready, partial masks, duplicate reads, overlapping writes and competing cores.
