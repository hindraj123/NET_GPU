// DUT has been lowered by sv2v, including its packed debug buses.
`timescale 1ns/1ps
module word_gpu_tb;
    reg clk=0, reset=1, configure=0, start=0;
    always #5 clk=~clk;
    integer threads, cycle=0, start_cycle, reads=0, writes=0, enabled_bytes=0;
    reg [15:0] rom [0:255];
    reg [7:0] ram [0:255];
    wire [7:0] pc;
    wire done, valid, store;
    wire [5:0] address;
    wire [7:0] base={address,2'b00};
    wire [31:0] payload;
    wire [3:0] strobe;
    wire [31:0] rdata={ram[base+3],ram[base+2],ram[base+1],ram[base]};
    wire ready = !$test$plusargs("stall") || cycle%7==0;
    wire [7:0] lane_reads=dut.lsu_read_valid, lane_writes=dut.lsu_write_valid;
    wire [63:0] lane_read_addresses=dut.lsu_read_address, lane_write_addresses=dut.lsu_write_address;
    wire [7:0] members=dut.data_memory_controller.members;
    gpu dut(.clk(clk),.reset(reset),.start(start),.done(done),
        .device_control_write_enable(configure),.device_control_data(threads[7:0]),
        .program_mem_read_ready(1'b1),.program_mem_read_address(pc),.program_mem_read_data(rom[pc]),
        .word_valid(valid),.word_write(store),.word_address(address),.word_wdata(payload),
        .word_strobe(strobe),.word_ready(ready),.word_rdata(rdata));
    always @(posedge clk) begin
        cycle <= cycle+1;
        if (valid && ready) begin
            if (store) begin
                writes <= writes+1;
                enabled_bytes <= enabled_bytes+$countones(strobe);
                for(integer i=0;i<4;i++)
                    if(strobe[i]) ram[base+i] <= payload[8*i+:8];
            end else reads <= reads+1;
        end
    end
    initial begin
        if ($test$plusargs("vcd")) begin
            $dumpfile("execution.vcd");
            $dumpvars(1,word_gpu_tb);
        end
        if (!$value$plusargs("threads=%d",threads)) $fatal;
        $readmemh("program.hex",rom);
        $readmemh("memory.hex",ram);
        repeat(3) @(negedge clk);
        reset=0; configure=1;
        @(negedge clk);
        configure=0; start_cycle=cycle; start=1;
        wait(done);
        @(negedge clk);
        $writememh("returned.hex",ram);
        $display("RESULT %0d %0d %0d %0d",cycle-start_cycle,reads,writes,enabled_bytes);
        $finish;
    end
    initial #1000000 $fatal(1,"GPU timed out");
endmodule
