`default_nettype none
// Single external instruction port. ready completes a read on the same edge
// at both ends. Lock the selected address/owner while memory is stalled.
module program_arbiter #(
    parameter ADDR_BITS = 8, DATA_BITS = 16, NUM_CONSUMERS = 2,
    parameter BROADCAST = 0,
    localparam OWNER_BITS = NUM_CONSUMERS > 1 ? $clog2(NUM_CONSUMERS) : 1
)(
    input wire clk, reset,
    input wire [NUM_CONSUMERS-1:0] consumer_read_valid,
    input wire [ADDR_BITS-1:0] consumer_read_address [NUM_CONSUMERS-1:0],
    output reg [NUM_CONSUMERS-1:0] consumer_read_ready,
    output reg [DATA_BITS-1:0] consumer_read_data [NUM_CONSUMERS-1:0],
    output reg mem_read_valid,
    output reg [ADDR_BITS-1:0] mem_read_address [0:0],
    input wire mem_read_ready,
    input wire [DATA_BITS-1:0] mem_read_data [0:0]
);
    reg locked;
    reg [OWNER_BITS-1:0] owner;
    reg [ADDR_BITS-1:0] held_address;
    reg found;
    reg [OWNER_BITS-1:0] current_consumer;

    always @* begin
        found = locked;
        current_consumer = owner;
        for (integer i = 0; i < NUM_CONSUMERS; i++) begin
            if (!found && consumer_read_valid[i]) begin
                current_consumer = i;
                found = 1;
            end
        end
        mem_read_valid = found && !reset;
        mem_read_address[0] = locked ? held_address : consumer_read_address[current_consumer];
        consumer_read_ready = 0;
        for (integer i = 0; i < NUM_CONSUMERS; i++) begin
            consumer_read_data[i] = mem_read_data[0];
            if (mem_read_valid && mem_read_ready && consumer_read_valid[i] &&
                (i == current_consumer ||
                 (BROADCAST && consumer_read_address[i] == mem_read_address[0])))
                consumer_read_ready[i] = 1;
        end
    end

    always @(posedge clk) begin
        if (reset) begin
            locked <= 0;
            owner <= 0;
            held_address <= 0;
        end else if (mem_read_valid) begin
            locked <= !mem_read_ready;
            owner <= current_consumer;
            held_address <= mem_read_address[0];
        end
    end
endmodule
