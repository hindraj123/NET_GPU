"""Run from the repo root with PYTHONPATH=.:tests and TINYGPU_RTL set."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from xdsl.context import Context
from xdsl.dialects.builtin import Builtin
from xdsl.parser import Parser
from inet import Inet, prepare
from inet.snapshot import decode, graph_of
from inet.profile import _rtl, emulate_profile
from test_inet_compiler import fixture, topology, reference
from tinygpu.backend import encode
from tinygpu.frontend import lower_matmul

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PIN = "02b6c2ce223f606051a6d3a35ca942fbb1dffde2"


def snapshot(name):
    ctx = Context()
    for dialect in (Builtin, Inet):
        ctx.load_dialect(dialect)
    path = ROOT / "artifacts/phase3a" / (name + ".mlir")
    graph = decode(graph_of(Parser(ctx, path.read_text()).parse_module()))
    return prepare(graph.net, [(a, b) for _, a, b, _ in graph.records], layout="soa")


def run_word(work, words, memory, threads, expected, *flags):
    (work / "program.hex").write_text("".join(f"{w:04x}\n" for w in list(words) + [0]*(256-len(words))))
    (work / "memory.hex").write_text("".join(f"{b:02x}\n" for b in memory))
    result = subprocess.check_output(["vvp", "word_sim", f"+threads={threads}", *flags],
                                     cwd=work, text=True)
    line = next(s for s in result.splitlines() if s.startswith("RESULT "))
    cycles, reads, writes, enabled = map(int, line.split()[1:])
    returned = bytes(int(s, 16) for s in (work / "returned.hex").read_text().splitlines()
                     if not s.startswith("//"))
    assert returned == expected
    return returned, dict(cycles=cycles, reads=reads, writes=writes, bus_bytes=4*(reads+writes),
                          enabled_store_bytes=enabled, memory_bytes_verified=len(returned))


def check(work, output, synthesize):
    rtl = work / "upstream"
    subprocess.run(["git", "clone", "-q", "--no-hardlinks", os.environ["TINYGPU_RTL"], rtl], check=True)
    subprocess.run(["git", "checkout", "-q", "--detach", PIN], cwd=rtl, check=True)
    subprocess.run(["git", "apply", HERE.parent / "scheduler/scheduler.patch"], cwd=rtl, check=True)
    sv2v = os.environ.get("SV2V", "sv2v")
    ordered = snapshot("ordered")
    expected, _ = emulate_profile(ordered)
    returned, scalar = _rtl(ordered, work, rtl, sv2v, True)
    assert returned == expected
    shutil.copy(work / "execution.vcd", output / "scalar.vcd")
    counts = scalar["byte_transactions"]
    assert counts == dict(read=24, write=16)
    rows = {"upstream": PIN, "ordered_scalar": dict(cycles=scalar["launch_cycles"],
            reads=counts["read"], writes=counts["write"], bus_bytes=sum(counts.values()),
            enabled_store_bytes=counts["write"], memory_bytes_verified=len(returned))}
    subprocess.run(["git", "apply", HERE / "gpu.patch"], cwd=rtl, check=True)
    with (work / "word.v").open("w") as out:
        subprocess.run([sv2v, *sorted((rtl / "src").glob("*.sv")), HERE / "word_coalescer.sv"],
                       stdout=out, check=True)
    if synthesize:
        subprocess.run(["yosys", "-Q", "-q", "-p",
                        "read_verilog word.v; synth_xilinx -family xc7 -top gpu; "
                        "check -assert; tee -o synthesis.json stat -json"],
                       cwd=work, check=True)
        shutil.copy(work / "synthesis.json", output / "synthesis.json")
    subprocess.run(["iverilog", "-g2012", "-s", "word_gpu_tb", "-o", "word_sim", "word.v",
                    ROOT / "tests/word_gpu_tb.sv"], cwd=work, check=True)
    subprocess.run(["iverilog", "-g2012", "-s", "word_coalescer_tb", "-o", "directed",
                    HERE / "word_coalescer.sv", ROOT / "tests/word_coalescer_tb.sv"], cwd=work, check=True)
    subprocess.run(["vvp", "directed"], cwd=work, check=True)
    for name in ("ordered", "permuted"):
        launch = snapshot(name)
        expected, _ = emulate_profile(launch)
        _, rows[name] = run_word(work, launch.words, launch.memory, launch.threads, expected, "+vcd")
        if name == "ordered":
            shutil.copy(work / "execution.vcd", output / "coalesced.vcd")
            assert (rows[name]["reads"], rows[name]["writes"]) == (6, 4)
    rows["speedup"] = scalar["launch_cycles"] / rows["ordered"]["cycles"]
    for n in (1, 2, 3, 5, 7, 8, 25):
        net, pairs = fixture(n, shift=2)
        launch = prepare(net, pairs)
        expected, _ = emulate_profile(launch)
        returned, rows[f"stalled_pairs_{n}"] = run_word(work, launch.words, launch.memory, n, expected, "+stall")
        launch.commit(net, returned)
        assert topology(net) == reference(*fixture(n, shift=2))
    memory = bytearray(256)
    for i in range(16):
        memory[i], memory[16+i] = (13*i+2)%256, (5*i+7)%256
    expected = memory.copy()
    for i in range(16):
        expected[32+i] = sum(memory[4*(i//4)+k]*memory[16+4*k+i%4] for k in range(4))%256
    _, rows["stalled_matmul"] = run_word(work, encode(lower_matmul(4, 4, 4)), memory, 16, expected, "+stall")
    (output / "results.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--synth", action="store_true", help="also map the GPU to Xilinx 7-series cells")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp), output, args.synth)
