`default_nettype none
module word_coalescer #(
    parameter ADDR_BITS = 8, CORES = 2, LANES = 4,
    localparam N = CORES * LANES
)(
    input wire clk, reset,
    input wire [N-1:0] rv, wv,
    input wire [ADDR_BITS-1:0] ra [N-1:0], wa [N-1:0],
    input wire [7:0] wd [N-1:0],
    output reg [N-1:0] rr, wr,
    output reg [7:0] rd [N-1:0],
    output reg word_valid, word_write,
    output reg [ADDR_BITS-3:0] word_address,
    output reg [31:0] word_wdata,
    output reg [3:0] word_strobe,
    input wire word_ready,
    input wire [31:0] word_rdata
);
    reg [N-1:0] members, selected;
    reg [1:0] offsets [N-1:0], next_offsets [N-1:0];
    reg [3:0] strobe;
    reg [31:0] payload;
    reg store, found;
    integer owner;
    reg [ADDR_BITS-3:0] address;
    reg [ADDR_BITS-1:0] candidate;

    always @* begin
        found = 0;
        store = 0;
        owner = 0;
        address = 0;
        selected = 0;
        strobe = 0;
        payload = 0;
        for (integer i = 0; i < N; i++) begin
            if (!found && !rr[i] && !wr[i] && (rv[i] || wv[i])) begin
                found = 1;
                owner = i / LANES;
                store = !rv[i];
                address = (store ? wa[i] : ra[i]) >> 2;
            end
            candidate = store ? wa[i] : ra[i];
            next_offsets[i] = candidate[1:0];
            if (found && i / LANES == owner && !rr[i] && !wr[i] &&
                (store ? wv[i] : rv[i]) && (candidate >> 2) == address) begin
                // One owner per written byte. Retry later lanes in priority order.
                if (!store || !strobe[candidate[1:0]]) begin
                    selected[i] = 1;
                    if (store) begin
                        strobe[candidate[1:0]] = 1;
                        payload[8*candidate[1:0] +: 8] = wd[i];
                    end
                end
            end
        end
    end

    always @(posedge clk) begin
        if (reset) begin
            word_valid <= 0;
            rr <= 0;
            wr <= 0;
        end else begin
            // LSUs hold valid through the registered return path.
            rr <= rr & rv;
            wr <= wr & wv;
            if (!word_valid && found) begin
                word_valid <= 1;
                word_write <= store;
                word_address <= address;
                word_strobe <= strobe;
                word_wdata <= payload;
                members <= selected;
                for (integer i = 0; i < N; i++)
                    offsets[i] <= next_offsets[i];
            end else if (word_valid && word_ready) begin
                word_valid <= 0;
                for (integer i = 0; i < N; i++) begin
                    if (members[i]) begin
                        if (word_write) wr[i] <= 1;
                        else begin
                            rd[i] <= word_rdata[8*offsets[i] +: 8];
                            rr[i] <= 1;
                        end
                    end
                end
            end
        end
    end
endmodule
