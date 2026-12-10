# ZC702 FPGA shell

The selected deployment configuration is the verified `direct_skip` scheduler
with the 32-bit word coalescer. Existing Yosys characterization measured 3,105
LUTs and 2,176 flip-flops for the GPU logic, and the ordered SoA launch measured
263 RTL cycles. Those are synthesis/simulation results only; no FPGA timing or
board execution has been performed.

## Memory map

The AXI4-Lite control slave uses offsets from its peripheral base:

| Offset | Meaning |
|---:|---|
| `0x000` | CONTROL: bit 0 launch, bit 1 abort/reset |
| `0x008` | THREAD_COUNT, low byte |
| `0x00c`–`0x038` | cycle, occupancy, retirement, and memory counters |
| `0x100`–`0x1ff` | 16-bit instruction upload, two bytes per word |
| `0x200`–`0x2ff` | 32-bit data upload/readback, four bytes per word |

The RTL currently exposes the program and data host ports separately so a block
design can connect them to true dual-port BRAMs or to an AXI BRAM controller.
The wrappers reject host traffic while the GPU owns the corresponding memory.
Instruction reads are synchronous with one outstanding request. Data reads and
writes are synchronous and preserve disabled byte lanes.

## Integration contract

Connect `tinygpu_instruction_bram` to the selected GPU's instruction port and
`tinygpu_data_bram` to the coalescer's `word_*` port. Connect the AXI control
slave's `gpu_start`, `gpu_abort`, and `thread_count` to the existing device
control, and expose the measured counters from the GPU wrapper. Hold the GPU in
reset during program/data upload. The current shell does not claim the exact
upstream `gpu.sv` top-level integration until the upstream RTL checkout is
available in the environment.

## Verification

```sh
iverilog -g2012 -s fpga_shell_tb -o /tmp/fpga_shell_tb \
  rtl/fpga/tinygpu_instruction_bram.sv \
  rtl/fpga/tinygpu_data_bram.sv rtl/fpga/tinygpu_axi4lite.sv \
  tests/fpga_shell_tb.sv
vvp /tmp/fpga_shell_tb
```

The testbench models an ARM host, exercises independent AXI AW/W handshakes,
WSTRB byte writes, response backpressure, synchronous instruction reads,
masked data writes/readback, and GPU/host ownership exclusion. It is not a
physical ZC702 test.

## Vivado status

Vivado was not found on the development machine. The reproducible project Tcl
script is therefore prepared but synthesis, implementation, timing closure and
bitstream generation remain pending on a machine with Vivado and the ZC702
board files installed.
