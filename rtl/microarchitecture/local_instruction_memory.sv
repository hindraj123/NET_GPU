`default_nettype none
// Upload only while the GPU is held in reset. The RAM itself has no reset.
module local_instruction_memory(
    input wire clk, reset, write_enable,
    input wire [7:0] write_address, address,
    input wire [15:0] write_data,
    input wire valid,
    output reg ready,
    output reg [15:0] data
);
    (* ram_style = "block" *) reg [15:0] memory [0:255];
    always @(posedge clk) begin
        if (write_enable) memory[write_address] <= write_data;
        data <= memory[address];
        if (reset) ready <= 0;
        else ready <= valid;
    end
endmodule
