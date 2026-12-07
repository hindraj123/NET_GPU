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

    integer cycle = 0, start_cycle, trace_fd;
    wire [1:0] core_start = dut.core_start, core_done = dut.core_done;
    wire [15:0] core_blocks = dut.core_block_id;
    wire [7:0] lane_reads = dut.lsu_read_valid, lane_writes = dut.lsu_write_valid;
    wire [63:0] lane_read_addresses = dut.lsu_read_address;
    wire [63:0] lane_write_addresses = dut.lsu_write_address;

    wire [7:0] core0_pc = dut.cores[0].core_instance.current_pc;
    wire [31:0] core0_next_pc = dut.cores[0].core_instance.next_pc;
    wire [2:0] core0_state = dut.cores[0].core_instance.core_state;
    for (genvar core = 0; core < 2; core++) begin
        for (genvar lane = 0; lane < 4; lane++) begin
            always @(posedge clk)
                if (!reset && dut.core_start[core] &&
                    lane >= dut.core_thread_count[core*3 +: 3] &&
                    lane_writes[4*core+lane] !== 1'b0)
                    $fatal(1, "inactive lane write");
        end
    end
    initial if ($test$plusargs("short_watchdog")) #10000 $fatal(1,"partial block timeout");
    initial begin
        if ($test$plusargs("vcd")) begin
            $dumpfile("execution.vcd");
            $dumpvars(1, inet_tb);
        end
        if ($test$plusargs("trace")) begin
            trace_fd = $fopen("transactions.csv", "w");
            if (!trace_fd) $fatal(1, "cannot open trace");
        end
    end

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
        cycle = cycle + 1;
        for (integer ch = 0; ch < 4; ch++) begin
            // The testbench ties all external ready lines high.
            if (trace_fd && read_valid[ch])
                $fdisplay(trace_fd,"%0d,%0d,read,%0d,%0d",cycle,ch,
                          read_addr[ch*8 +: 8],read_data[ch*8 +: 8]);
            if (trace_fd && write_valid[ch])
                $fdisplay(trace_fd,"%0d,%0d,write,%0d,%0d",cycle,ch,
                          write_addr[ch*8 +: 8],write_data[ch*8 +: 8]);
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
        start_cycle = cycle;
        start = 1;
        wait (done);
        @(negedge clk);
        if (trace_fd) $fclose(trace_fd);
        $writememh("returned.hex", ram);
        $display("INET RTL: %0d byte reads, %0d byte writes", reads, writes);
        $display("LAUNCH_CYCLES %0d", cycle - start_cycle);
        $finish;
    end
    initial #1000000 $fatal(1, "kernel timed out");
endmodule
