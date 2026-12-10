`default_nettype none
// Host-loaded 64 x 32 data BRAM. Byte lane zero is bits [7:0].
// GPU transfers have one synchronous read cycle and byte-masked writes.
module tinygpu_data_bram #(
    parameter ADDR_BITS = 6
)(
    input wire clk, input wire reset,
    input wire host_valid, input wire host_write,
    input wire [ADDR_BITS+1:0] host_byte_address,
    input wire [31:0] host_wdata, input wire [3:0] host_wstrb,
    output wire host_ready, output reg [31:0] host_rdata,
    input wire gpu_valid, input wire gpu_write,
    input wire [ADDR_BITS-1:0] gpu_word_address,
    input wire [31:0] gpu_wdata, input wire [3:0] gpu_strobe,
    output reg gpu_ready, output reg [31:0] gpu_rdata,
    input wire gpu_busy
);
    (* ram_style = "block" *) reg [31:0] memory [0:(1<<ADDR_BITS)-1];
    reg pending;
    reg [ADDR_BITS-1:0] pending_address;
    reg pending_write;
    reg [31:0] pending_wdata;
    reg [3:0] pending_strobe;
    wire [ADDR_BITS-1:0] host_word_address = host_byte_address[ADDR_BITS+1:2];

    assign host_ready = !gpu_busy && !pending && !gpu_valid;

    always @(posedge clk) begin
        gpu_ready <= 1'b0;
        if (reset) begin
            pending <= 1'b0;
        end else begin
            if (host_valid && host_ready) begin
                if (host_write) begin
                    if (host_wstrb[0]) memory[host_word_address][7:0] <= host_wdata[7:0];
                    if (host_wstrb[1]) memory[host_word_address][15:8] <= host_wdata[15:8];
                    if (host_wstrb[2]) memory[host_word_address][23:16] <= host_wdata[23:16];
                    if (host_wstrb[3]) memory[host_word_address][31:24] <= host_wdata[31:24];
                end else host_rdata <= memory[host_word_address];
            end
            if (gpu_valid && !pending && !gpu_busy) begin
                pending <= 1'b1;
                pending_address <= gpu_word_address;
                pending_write <= gpu_write;
                pending_wdata <= gpu_wdata;
                pending_strobe <= gpu_strobe;
            end else if (pending) begin
                if (pending_write) begin
                    if (pending_strobe[0]) memory[pending_address][7:0] <= pending_wdata[7:0];
                    if (pending_strobe[1]) memory[pending_address][15:8] <= pending_wdata[15:8];
                    if (pending_strobe[2]) memory[pending_address][23:16] <= pending_wdata[23:16];
                    if (pending_strobe[3]) memory[pending_address][31:24] <= pending_wdata[31:24];
                end else begin
                    gpu_rdata <= memory[pending_address];
                end
                gpu_ready <= 1'b1;
                pending <= 1'b0;
            end
        end
    end
endmodule
