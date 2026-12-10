// Simulation-only probes. Both variants use identical launch timing.
`timescale 1ns/1ps
module perf_tb;
  reg clk=0, reset=1, configure=0, start=0;
  always #5 clk=~clk;
  integer threads, cycle=0, first, latency=0, period=1, trace;
  reg [15:0] rom[0:255];
  reg [7:0] ram[0:255];
  wire [7:0] pc;
  wire done;
`ifdef WORD
  localparam C=1, B=4;
`else
  localparam C=4, B=1;
`endif
  wire [C-1:0] rv,wv,ready;
  wire [C*8-1:0] ra,wa;
  wire [C*B*8-1:0] rd,wd;
  wire [C*B-1:0] mask;
  wire [7:0] owners[C-1:0];
`ifdef WORD
  wire valid,store;
  wire [5:0] addr;
  assign ra={addr,2'b00}; assign wa=ra;
  assign rv=valid&&!store; assign wv=valid&&store;
  assign owners[0]=dut.data_memory_controller.members;
`endif
  gpu dut(.clk(clk),.reset(reset),.start(start),.done(done),
    .device_control_write_enable(configure),.device_control_data(threads[7:0]),
    .program_mem_read_ready(1'b1),.program_mem_read_address(pc),.program_mem_read_data(rom[pc]),
`ifdef WORD
    .word_valid(valid),.word_write(store),.word_address(addr),.word_wdata(wd),
    .word_strobe(mask),.word_ready(ready),.word_rdata(rd)
`else
    .data_mem_read_valid(rv),.data_mem_write_valid(wv),.data_mem_read_address(ra),
    .data_mem_write_address(wa),.data_mem_read_ready(ready),.data_mem_write_ready(ready),
    .data_mem_read_data(rd),.data_mem_write_data(wd)
`endif
  );
  for(genvar c=0;c<C;c++) begin
    integer age=0;
    assign ready[c]=age>=latency && cycle%period==0;
`ifndef WORD
    assign mask[c]=1'b1;
    assign owners[c]=8'b1 << dut.data_memory_controller.current_consumer[c*3+:3];
`endif
    always @(posedge clk) begin
      if ((rv[c]||wv[c])&&!ready[c]) age<=age+1;
      else age<=0;
    end
    for(genvar b=0;b<B;b++) begin
      assign rd[8*(c*B+b)+:8]=ram[ra[c*8+:8]+b];
      always @(posedge clk)
        if(wv[c]&&ready[c]&&mask[c*B+b]) ram[wa[c*8+:8]+b]<=wd[8*(c*B+b)+:8];
    end
    always @(posedge clk) if(start && (rv[c]||wv[c]))
      $fdisplay(trace,"M %0d %0d %0d %0d %0d %0d",cycle,c,wv[c],ready[c],owners[c],mask[c*B+:B]);
  end
  for(genvar k=0;k<2;k++) begin
    wire [2:0] state=dut.cores[k].core_instance.core_state;
    wire [7:0] ip=dut.cores[k].core_instance.current_pc;
    always @(posedge clk) if(start)
      $fdisplay(trace,"S %0d %0d %0d %0d %0d %0d",cycle,k,state,rom[ip][15:12],
                dut.core_thread_count[3*k+:3],dut.cores[k].core_instance.lsu_state);
  end
  always @(posedge clk) begin
    cycle<=cycle+1;
    if(start) $fdisplay(trace,"F %0d %0d %0d %0d",cycle,dut.fetcher_read_valid,
                       dut.program_mem_read_valid,dut.program_memory_controller.current_consumer);
    if(start) $fdisplay(trace,"L %0d %0d %0d %0d",cycle,dut.lsu_read_valid|dut.lsu_write_valid,
                       dut.lsu_read_ready|dut.lsu_write_ready,
                       {dut.cores[1].core_lsu_read_ready|dut.cores[1].core_lsu_write_ready,
                        dut.cores[0].core_lsu_read_ready|dut.cores[0].core_lsu_write_ready});
  end
  initial begin
    if(!$value$plusargs("threads=%d",threads)) $fatal;
    if(!$value$plusargs("latency=%d",latency)) latency=0;
    if(!$value$plusargs("period=%d",period)) period=1;
    trace=$fopen("trace.txt","w");
    $readmemh("program.hex",rom); $readmemh("memory.hex",ram);
    repeat(3) @(negedge clk); reset=0; configure=1;
    @(negedge clk); configure=0; first=cycle; start=1;
    wait(done); @(negedge clk);
    $writememh("returned.hex",ram); $fclose(trace);
    $display("CYCLES %0d",cycle-first); $finish;
  end
  initial #1000000 $fatal(1,"timeout");
endmodule
