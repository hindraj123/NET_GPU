`default_nettype none
// Host-loaded, synchronous 256 x 16 instruction memory.
// A GPU request is accepted only when no previous request is outstanding.
module tinygpu_instruction_bram #(
    parameter ADDR_BITS = 8
)(
    input wire clk, input wire reset,
    input wire host_write_valid,
    input wire [ADDR_BITS-1:0] host_write_address,
    input wire [15:0] host_write_data,
    output wire host_write_ready,
    input wire gpu_read_valid,
    input wire [ADDR_BITS-1:0] gpu_read_address,
    output reg gpu_read_ready,
    output reg [15:0] gpu_read_data,
    input wire gpu_busy
);
    (* ram_style = "block" *) reg [15:0] memory [0:(1<<ADDR_BITS)-1];
    reg pending;
    reg [ADDR_BITS-1:0] pending_address;

    assign host_write_ready = !gpu_busy && !pending && !gpu_read_valid;

    always @(posedge clk) begin
        gpu_read_ready <= 1'b0;
        if (reset) begin
            pending <= 1'b0;
        end else begin
            if (host_write_valid && host_write_ready)
                memory[host_write_address] <= host_write_data;
            if (gpu_read_valid && !pending && !gpu_busy) begin
                pending <= 1'b1;
                pending_address <= gpu_read_address;
            end else if (pending) begin
                gpu_read_data <= memory[pending_address];
                gpu_read_ready <= 1'b1;
                pending <= 1'b0;
            end
        end
    end
endmodule
