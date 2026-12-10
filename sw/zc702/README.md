# ZC702 ARM host runtime

`tinygpu_host.c` is a freestanding C driver for the AXI4-Lite register and
upload windows. It has no dependency on Xilinx BSP headers; set `TINYGPU_BASE`
to the address assigned in Vivado, compile it with the Zynq ARM toolchain, and
link it into the board application's startup/BSP.

The intended first demonstration is the compiler-generated vector program:

1. call `tinygpu_load_program()` with `artifacts/performance/vector/after/program.hex` converted to `uint16_t` words;
2. pack the input vector into a 256-byte array and call `tinygpu_load_data()`;
3. call `tinygpu_launch(thread_count)` and `tinygpu_wait(timeout)`;
4. call `tinygpu_read_data()` and compare the output bytes on ARM.

The runtime includes a timeout abort path and a barrier before launch. Cache
maintenance is intentionally not hidden here: if the data image is backed by
cached shared memory rather than direct MMIO, the board application must clean
and invalidate its cache lines around the transfer.
