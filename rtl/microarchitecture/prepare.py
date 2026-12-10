"""Apply independently selectable experiments to a disposable pinned checkout."""
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
VARIANTS = ("baseline", "direct", "skip_wait", "direct_skip", "broadcast",
            "overlap", "prefetch", "local_bram")


def prepare(rtl, variant):
    if variant not in VARIANTS:
        raise ValueError(variant)
    # Caller applies the verified lane-zero fix first, plus either data port.
    if variant in ("direct", "direct_skip", "broadcast"):
        p = rtl / "src/gpu.sv"
        s = p.read_text()
        start = s.index("    // Program Memory Controller")
        end = s.index("    // Dispatcher", start)
        s = s[:start] + f"""
    program_arbiter #(
        .ADDR_BITS(PROGRAM_MEM_ADDR_BITS),
        .DATA_BITS(PROGRAM_MEM_DATA_BITS),
        .NUM_CONSUMERS(NUM_FETCHERS),
        .BROADCAST({int(variant == "broadcast")})
    ) program_memory_controller (
        .clk(clk), .reset(reset),
        .consumer_read_valid(fetcher_read_valid),
        .consumer_read_address(fetcher_read_address),
        .consumer_read_ready(fetcher_read_ready),
        .consumer_read_data(fetcher_read_data),
        .mem_read_valid(program_mem_read_valid),
        .mem_read_address(program_mem_read_address),
        .mem_read_ready(program_mem_read_ready),
        .mem_read_data(program_mem_read_data)
    );

""" + s[end:]
        p.write_text(s)
        shutil.copy(HERE / "program_arbiter.sv", rtl / "src")
    if variant in ("skip_wait", "direct_skip"):
        p = rtl / "src/scheduler.sv"
        s = p.read_text().replace(
            "// Request is synchronous so we move on after one cycle\n                    core_state <= WAIT;",
            """// Register operands are available after REQUEST. Only loads
                    // and stores need the LSU wait phase.
                    core_state <= (decoded_mem_read_enable || decoded_mem_write_enable)
                                  ? WAIT : EXECUTE;""")
        p.write_text(s)
    if variant == "overlap":
        p = rtl / "src/core.sv"
        s = p.read_text().replace(".current_pc(current_pc),", 
            ".current_pc(current_pc),\n        .resolved_pc(next_pc[0]), .decoded_ret(decoded_ret),",1)
        p.write_text(s)
        p = rtl / "src/fetcher.sv"
        s = p.read_text().replace("input reg [7:0] current_pc,", 
                                  "input reg [7:0] current_pc,\n    input wire [7:0] resolved_pc,\n    input wire decoded_ret,")
        s = s.replace("if (core_state == 3'b001) begin", 
                      "if (core_state == 3'b001 || (core_state == 3'b110 && !decoded_ret)) begin")
        s = s.replace("mem_read_address <= current_pc;", 
                      "mem_read_address <= core_state == 3'b110 ? resolved_pc : current_pc;")
        p.write_text(s)
    if variant == "prefetch":
        shutil.copy(HERE / "prefetcher.sv", rtl / "src/fetcher.sv")
    if variant == "local_bram":
        p = rtl / "src/gpu.sv"
        s = p.read_text().replace("    // Program Memory\n", """    // Shared instruction upload, replicated synchronous memories.
    input wire instruction_write_enable,
    input wire [7:0] instruction_write_address,
    input wire [15:0] instruction_write_data,
    // Program Memory
""",1)
        start = s.index("    // Program Memory Controller")
        end = s.index("    // Dispatcher",start)
        s = s[:start] + """
    assign program_mem_read_valid = 0;
    assign program_mem_read_address[0] = 0;
    for (genvar k = 0; k < NUM_CORES; k++) begin : instruction_banks
        local_instruction_memory memory(
            .clk(clk), .reset(reset),
            .write_enable(instruction_write_enable),
            .write_address(instruction_write_address),
            .write_data(instruction_write_data),
            .valid(fetcher_read_valid[k]), .address(fetcher_read_address[k]),
            .ready(fetcher_read_ready[k]), .data(fetcher_read_data[k])
        );
    end

""" + s[end:]
        p.write_text(s)
        shutil.copy(HERE / "local_instruction_memory.sv",rtl / "src")
