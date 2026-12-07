// Synthetic rewrite-record test against upstream TinyGPU.
`timescale 1ns/1ps
module inet_tb;
    reg clk = 0, reset = 1, start = 0, configure = 0;
    always #5 clk = ~clk;
    wire done;
    reg [15:0] rom [0:255];
    reg [7:0] ram [0:255];
    integer threads;
    wire [7:0] pc;
    wire [3:0] read_valid, write_valid;
    wire [31:0] read_addr, write_addr, read_data, write_data;
    integer reads = 0, writes = 0;

    gpu dut(.clk(clk), .reset(reset), .start(start), .done(done),
        .device_control_write_enable(configure), .device_control_data(threads[7:0]),
        .program_mem_read_valid(), .program_mem_read_address(pc),
        .program_mem_read_ready(1'b1), .program_mem_read_data(rom[pc]),
        .data_mem_read_valid(read_valid), .data_mem_read_address(read_addr),
        .data_mem_read_ready(4'hf), .data_mem_read_data(read_data),
        .data_mem_write_valid(write_valid), .data_mem_write_address(write_addr),
        .data_mem_write_ready(4'hf), .data_mem_write_data(write_data));

    for (genvar ch = 0; ch < 4; ch++) begin
        assign read_data[ch*8 +: 8] = ram[read_addr[ch*8 +: 8]];
    end
    always @(posedge clk) begin
        for (integer ch = 0; ch < 4; ch++) begin
            if (read_valid[ch]) reads = reads + 1;
            if (write_valid[ch]) begin
                if (write_addr[ch*8 +: 8] < 6*threads || write_addr[ch*8 +: 8] >= 10*threads)
                    $fatal(1, "write outside record buffer");
                ram[write_addr[ch*8 +: 8]] <= write_data[ch*8 +: 8];
                writes = writes + 1;
            end
        end
    end

    initial begin
        $readmemh("program.hex", rom);
        $readmemh("memory.hex", ram);
        if (!$value$plusargs("threads=%d", threads)) $fatal(1, "missing launch size");
        repeat (3) @(negedge clk);
        reset = 0;
        configure = 1;
        @(negedge clk);
        configure = 0;
        start = 1;
        wait (done);
        @(negedge clk);
        $writememh("returned.hex", ram);
        $display("INET RTL: %0d byte reads, %0d byte writes", reads, writes);
        $finish;
    end
    initial #1000000 $fatal(1, "kernel timed out");
endmodule
