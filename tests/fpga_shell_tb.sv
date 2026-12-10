`timescale 1ns/1ps
module fpga_shell_tb;
  reg clk=0, reset=1; always #5 clk=~clk;
  reg hwv=0; reg [7:0] hwa=0; reg [15:0] hwd=0; wire hwr;
  reg grv=0; reg [7:0] gra=0; wire grr; wire [15:0] grd; reg busy=0;
  tinygpu_instruction_bram im(.clk(clk),.reset(reset),.host_write_valid(hwv),.host_write_address(hwa),.host_write_data(hwd),.host_write_ready(hwr),.gpu_read_valid(grv),.gpu_read_address(gra),.gpu_read_ready(grr),.gpu_read_data(grd),.gpu_busy(busy));
  reg dhv=0, dhw=0; reg [7:0] dha=0; reg [31:0] dhd=0; reg [3:0] dhs=0; wire dhr; wire [31:0] dhrd;
  reg dgv=0,dgw=0; reg [5:0] dga=0; reg [31:0] dgd=0; reg [3:0] dgs=0; wire dgr; wire [31:0] dgrd;
  tinygpu_data_bram dm(.clk(clk),.reset(reset),.host_valid(dhv),.host_write(dhw),.host_byte_address(dha),.host_wdata(dhd),.host_wstrb(dhs),.host_ready(dhr),.host_rdata(dhrd),.gpu_valid(dgv),.gpu_write(dgw),.gpu_word_address(dga),.gpu_wdata(dgd),.gpu_strobe(dgs),.gpu_ready(dgr),.gpu_rdata(dgrd),.gpu_busy(busy));
  initial begin
    repeat(2) @(negedge clk); reset=0;
    @(negedge clk); hwv=1; hwa=8'h03; hwd=16'habcd; @(negedge clk); hwv=0;
    @(negedge clk); grv=1; gra=8'h03; @(negedge clk); grv=0; wait(grr); if(grd!==16'habcd) $fatal(1,"instruction readback");
    @(negedge clk); dhv=1; dhw=1; dha=0; dhd=32'h44332211; dhs=4'b1111; @(negedge clk); dhv=0;
    @(negedge clk); dhv=1; dhw=1; dha=1; dhd=32'h0000aa00; dhs=4'b0010; @(negedge clk); dhv=0;
    @(negedge clk); dgv=1; dgw=0; dga=0; @(negedge clk); dgv=0; wait(dgr); if(dgrd!==32'h4433aa11) $fatal(1,"data masked write");
    busy=1; @(negedge clk); if(hwr || dhr) $fatal(1,"ownership exclusion"); busy=0;
    $display("FPGA SHELL PASS"); $finish;
  end
  initial #10000 $fatal(1,"timeout");
endmodule
