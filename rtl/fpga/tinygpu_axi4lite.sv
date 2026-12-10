`default_nettype none
// Minimal AXI4-Lite slave for control, program upload, and data upload/readback.
// Register offsets are documented in rtl/fpga/README.md. AW and W are captured
// independently and B/R remain asserted until the host accepts the response.
module tinygpu_axi4lite #(
    parameter ADDR_WIDTH = 12
)(
    input wire clk, input wire reset,
    input wire [ADDR_WIDTH-1:0] s_axi_awaddr, input wire s_axi_awvalid,
    output wire s_axi_awready,
    input wire [31:0] s_axi_wdata, input wire [3:0] s_axi_wstrb,
    input wire s_axi_wvalid, output wire s_axi_wready,
    output reg [1:0] s_axi_bresp, output reg s_axi_bvalid, input wire s_axi_bready,
    input wire [ADDR_WIDTH-1:0] s_axi_araddr, input wire s_axi_arvalid,
    output wire s_axi_arready,
    output reg [31:0] s_axi_rdata, output reg [1:0] s_axi_rresp,
    output reg s_axi_rvalid, input wire s_axi_rready,
    output reg gpu_start, output reg gpu_abort, output reg [7:0] thread_count,
    input wire gpu_busy, input wire gpu_done, input wire gpu_error,
    input wire [31:0] cycle_count, input wire [31:0] retired,
    input wire [31:0] fetch_occupancy, input wire [31:0] wait_occupancy,
    input wire [31:0] instruction_reads, input wire [31:0] data_reads,
    input wire [31:0] data_writes, input wire [31:0] enabled_lane_slots,
    input wire [31:0] disabled_lane_slots, input wire [31:0] data_stall_cycles,
    input wire [31:0] instruction_stall_cycles,
    output reg program_write_valid, output reg [7:0] program_write_address,
    output reg [15:0] program_write_data, input wire program_write_ready,
    output reg data_host_valid, output reg data_host_write,
    output reg [7:0] data_host_address, output reg [31:0] data_host_wdata,
    output reg [3:0] data_host_wstrb, input wire data_host_ready,
    input wire [31:0] data_host_rdata
);
    reg aw_hold, w_hold, ar_hold;
    reg [ADDR_WIDTH-1:0] awaddr_hold, araddr_hold;
    reg [31:0] wdata_hold; reg [3:0] wstrb_hold;
    assign s_axi_awready = !aw_hold && !s_axi_bvalid;
    assign s_axi_wready = !w_hold && !s_axi_bvalid;
    assign s_axi_arready = !ar_hold && !s_axi_rvalid;
    wire write_fire = aw_hold && w_hold && !s_axi_bvalid;
    wire [ADDR_WIDTH-1:0] write_addr = awaddr_hold;
    wire [31:0] write_data = wdata_hold;
    wire [3:0] write_strb = wstrb_hold;
    wire program_window = write_addr[11:8] == 4'h1;
    wire data_window = write_addr[11:8] == 4'h2;
    wire control_window = write_addr[11:8] == 4'h0;
    integer i;

    function automatic [31:0] read_register(input [ADDR_WIDTH-1:0] a);
        begin
            read_register = 32'b0;
            case (a[7:2])
              6'h00: read_register = {29'b0,gpu_error,gpu_done,gpu_busy};
              6'h02: read_register = {24'b0,thread_count};
              6'h03: read_register = cycle_count;
              6'h04: read_register = retired;
              6'h05: read_register = fetch_occupancy;
              6'h06: read_register = wait_occupancy;
              6'h08: read_register = instruction_reads;
              6'h09: read_register = data_reads;
              6'h0a: read_register = data_writes;
              6'h0b: read_register = enabled_lane_slots;
              6'h0c: read_register = disabled_lane_slots;
              6'h0d: read_register = data_stall_cycles;
              6'h0e: read_register = instruction_stall_cycles;
              6'h20: read_register = data_host_rdata;
              default: read_register = 32'b0;
            endcase
        end
    endfunction

    always @(posedge clk) begin
        gpu_start <= 0; gpu_abort <= 0; program_write_valid <= 0; data_host_valid <= 0;
        if (reset) begin
            aw_hold <= 0; w_hold <= 0; ar_hold <= 0; s_axi_bvalid <= 0; s_axi_rvalid <= 0;
            s_axi_bresp <= 0; s_axi_rresp <= 0; thread_count <= 0;
        end else begin
            if (s_axi_awvalid && s_axi_awready) begin aw_hold <= 1; awaddr_hold <= s_axi_awaddr; end
            if (s_axi_wvalid && s_axi_wready) begin w_hold <= 1; wdata_hold <= s_axi_wdata; wstrb_hold <= s_axi_wstrb; end
            if (write_fire) begin
                aw_hold <= 0; w_hold <= 0; s_axi_bvalid <= 1; s_axi_bresp <= 0;
                if (program_window && program_write_ready) begin
                    // Program writes are 32-bit AXI beats containing one 16-bit
                    // instruction at each even byte offset in the 0x100 window.
                    program_write_valid <= 1; program_write_address <= write_addr[8:1];
                    program_write_data <= write_data[15:0];
                end else if (data_window && data_host_ready) begin
                    data_host_valid <= 1; data_host_write <= 1; data_host_address <= write_addr[7:0];
                    data_host_wdata <= write_data; data_host_wstrb <= write_strb;
                end else if (control_window && write_addr[7:2] == 6'h00) begin
                    if (write_strb[0] && write_data[0] && !gpu_busy) gpu_start <= 1;
                    if (write_strb[0] && write_data[1]) gpu_abort <= 1;
                end else if (control_window && write_addr[7:2] == 6'h02 && write_strb[0])
                    thread_count <= write_data[7:0];
            end
            if (s_axi_bvalid && s_axi_bready) s_axi_bvalid <= 0;
            if (s_axi_arvalid && s_axi_arready) begin
                ar_hold <= 1; araddr_hold <= s_axi_araddr;
            end
            if (ar_hold && !s_axi_rvalid) begin
                ar_hold <= 0; s_axi_rvalid <= 1; s_axi_rresp <= 0;
                if (araddr_hold[11:8] == 4'h2) begin
                    data_host_valid <= 1; data_host_write <= 0; data_host_address <= araddr_hold[7:0];
                    s_axi_rdata <= data_host_rdata;
                end else if (araddr_hold[11:8] == 4'h1) s_axi_rdata <= 0;
                else s_axi_rdata <= read_register(araddr_hold);
            end
            if (s_axi_rvalid && s_axi_rready) s_axi_rvalid <= 0;
        end
    end
endmodule
