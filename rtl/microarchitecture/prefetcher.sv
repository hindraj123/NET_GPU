`default_nettype none
// Experiment: one sequential instruction buffer. No prefetched instruction
// becomes architectural until its address matches the actual current PC.
module fetcher #(
    parameter PROGRAM_MEM_ADDR_BITS=8, PROGRAM_MEM_DATA_BITS=16
)(
    input wire clk, reset,
    input wire [2:0] core_state,
    input wire [7:0] current_pc,
    output reg mem_read_valid,
    output reg [PROGRAM_MEM_ADDR_BITS-1:0] mem_read_address,
    input wire mem_read_ready,
    input wire [PROGRAM_MEM_DATA_BITS-1:0] mem_read_data,
    output reg [2:0] fetcher_state,
    output reg [PROGRAM_MEM_DATA_BITS-1:0] instruction
);
    reg buffered, outstanding;
    reg [7:0] buffered_pc;
    reg [15:0] buffered_instruction;
    always @(posedge clk) begin
        if (reset) begin
            buffered <= 0;
            outstanding <= 0;
            mem_read_valid <= 0;
            mem_read_address <= 0;
            fetcher_state <= 0;
            instruction <= 0;
        end else begin
            if (mem_read_valid && mem_read_ready) begin
                mem_read_valid <= 0;
                outstanding <= 0;
                buffered <= 1;
                buffered_pc <= mem_read_address;
                buffered_instruction <= mem_read_data;
            end
            // ready is held by the baseline controller until valid falls;
            // wait for it to fall before reusing this consumer.
            if (core_state == 3'b001 && fetcher_state != 2) begin
                if (buffered && buffered_pc == current_pc) begin
                    instruction <= buffered_instruction;
                    buffered <= 0;
                    fetcher_state <= 2;
                end else if (!outstanding && !mem_read_ready) begin
                    buffered <= 0;
                    outstanding <= 1;
                    mem_read_valid <= 1;
                    mem_read_address <= current_pc;
                end
            end
            if (core_state == 3'b010) begin
                fetcher_state <= 0;
                if (!outstanding && !mem_read_ready && instruction[15:12] != 4'hf) begin
                    outstanding <= 1;
                    mem_read_valid <= 1;
                    mem_read_address <= current_pc + 1'b1;
                end
            end
        end
    end
endmodule
