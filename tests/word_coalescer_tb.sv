`timescale 1ns/1ps
module word_coalescer_tb;
    reg clk=0,reset=1,ready=0;
    always #5 clk=~clk;
    reg [3:0] rv=0,wv=0;
    reg [7:0] ra[3:0],wa[3:0],wd[3:0],ram[0:255],expected[0:255];
    wire [3:0] rr,wr,strobe;
    wire [7:0] rd[3:0];
    wire valid,store;
    wire [5:0] address;
    wire [31:0] payload;
    wire [7:0] base={address,2'b00};
    wire [31:0] response={ram[base+3],ram[base+2],ram[base+1],ram[base]};
    word_coalescer #(.CORES(1)) dut(.clk(clk),.reset(reset),.rv(rv),.wv(wv),
        .ra(ra),.wa(wa),.wd(wd),.rr(rr),.wr(wr),.rd(rd),.word_valid(valid),
        .word_write(store),.word_address(address),.word_wdata(payload),
        .word_strobe(strobe),.word_ready(ready),.word_rdata(response));
    integer count=0;
    always @(posedge clk) if(valid && ready) begin
        count=count+1;
        if(store) for(integer j=0;j<4;j++)
            if(strobe[j]) ram[base+j] <= payload[8*j+:8];
    end
    task automatic access(input bit writing,input logic [3:0] mask,
                          input logic [31:0] addresses,input integer transactions);
        integer before_count;
        reg [42:0] saved;
        begin
            before_count=count;
            for(integer i=0;i<4;i++) begin
                ra[i]=addresses[i*8+:8]; wa[i]=ra[i]; wd[i]=32+i;
                if(writing && mask[i]) expected[wa[i]]=wd[i];
            end
            rv=writing?0:mask; wv=writing?mask:0;
            while (((writing?wr:rr)&mask)!==mask) begin
                @(negedge clk);
                if(valid) begin
                    saved={store,address,strobe,payload};
                    repeat(3) begin
                        @(negedge clk);
                        if(!valid || {store,address,strobe,payload}!==saved)
                            $fatal(1,"stalled request changed");
                    end
                    ready=1; @(negedge clk); ready=0;
                end
            end
            if(count-before_count!=transactions || (writing?wr:rr)!==mask)
                $fatal(1,"incorrect grouping or acknowledgement");
            for(integer i=0;i<4;i++)
                if(!writing && mask[i] && rd[i]!==expected[ra[i]]) $fatal(1,"return routing");
            for(integer i=0;i<256;i++) if(ram[i]!==expected[i]) $fatal(1,"store at %d",i);
            rv=0; wv=0; repeat(2) @(negedge clk);
        end
    endtask
    initial begin
        for(integer i=0;i<256;i++) begin ram[i]=255-i; expected[i]=ram[i]; end
        repeat(2) @(negedge clk); reset=0;
        for(integer w=0;w<2;w++) begin
            access(w,15,'h03020100,1); access(w,15,'h04030201,2);
            access(w,15,'hff821008,4); access(w,15,'h08080808,w?4:1);
            access(w,1,'h03020100,1); access(w,3,'h03020100,1);
            access(w,7,'h03020100,1); access(w,10,'h43424140,1);
        end
        $display("directed RTL PASS"); $finish;
    end
    initial #100000 $fatal(1,"timeout");
endmodule
