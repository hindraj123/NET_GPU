"""Compare native ROMs with xDSL, independent references and the verified RTL."""
import argparse
from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import tempfile

from xdsl.context import Context
from xdsl.dialects import arith
from xdsl.dialects.builtin import Builtin
from xdsl.parser import Parser

from inet import prepare
from inet.profile import _rtl
from rtl.coalescer.check import PIN, ROOT, run_word, snapshot
from test_inet_compiler import fixture, reference, topology
from tinygpu.backend import encode
from tinygpu.dialect import TinyGPU
from tinygpu.emulator import execute
from tinygpu.frontend import lower_matmul


def reference_ir(source):
    ctx = Context()
    for dialect in (Builtin, arith.Arith, TinyGPU):
        ctx.load_dialect(dialect)
    return Parser(ctx, "builtin.module {\n" + source + "\n}").parse_module()


def check(build, output, work):
    rtl = work / "rtl"
    subprocess.run(["git", "clone", "-q", "--no-hardlinks", os.environ["TINYGPU_RTL"], rtl], check=True)
    subprocess.run(["git", "checkout", "-q", PIN], cwd=rtl, check=True)
    subprocess.run(["git", "apply", ROOT / "rtl/scheduler/scheduler.patch"], cwd=rtl, check=True)
    sv2v = os.environ.get("SV2V", "sv2v")
    rows = {}

    def compile_kernel(source):
        data = subprocess.check_output([build / "tinygpu-translate"], input=source, text=True)
        return tuple(int(line, 16) for line in data.splitlines())

    ordered = snapshot("ordered")
    native = compile_kernel(str(ordered.target))
    image, scalar = _rtl(replace(ordered, words=native), work, rtl, sv2v, False)
    expected = bytearray(ordered.memory)
    execute(ordered.words, expected, ordered.threads)
    assert image == expected and scalar["byte_transactions"] == {"read": 24, "write": 16}
    rows["ordered_scalar"] = dict(cycles=scalar["launch_cycles"], **scalar["byte_transactions"])
    subprocess.run(["git", "apply", ROOT / "rtl/coalescer/gpu.patch"], cwd=rtl, check=True)
    with (work / "word.v").open("w") as out:
        subprocess.run([sv2v, *sorted((rtl / "src").glob("*.sv")),
                        ROOT / "rtl/coalescer/word_coalescer.sv"], stdout=out, check=True)
    subprocess.run(["iverilog", "-g2012", "-s", "word_gpu_tb", "-o", "word_sim", "word.v",
                    ROOT / "tests/word_gpu_tb.sv"], cwd=work, check=True)

    def exercise(name, source, ref_ir, memory, threads, expected, stall=True):
        words = compile_kernel(source)
        assert words == tuple(encode(ref_ir)), name
        emulated = bytearray(memory)
        execute(words, emulated, threads)
        assert emulated == expected, name
        image, stats = run_word(work, words, memory, threads, expected, *(["+stall"] if stall else []))
        rows[name] = dict(words=len(words), threads=threads, stalled=stall, xdsl_rom_equal=True, **stats)
        return image

    tid = '%t = "tinygpu.global_id"() : () -> i8'
    vector_ref = reference_ir(tid + """
      %b = arith.constant 16 : i8
      %c = arith.constant 32 : i8
      %y = arith.addi %t, %b : i8
      %z = arith.addi %t, %c : i8
      %a0 = "tinygpu.load"(%t) : (i8) -> i8
      %b0 = "tinygpu.load"(%y) : (i8) -> i8
      %sum = arith.addi %a0, %b0 : i8
      "tinygpu.store"(%z, %sum) : (i8, i8) -> ()""")
    arithmetic_ref = reference_ir(tid + """
      %base = arith.constant -8 : i8
      %three = arith.constant 3 : i8
      %s = arith.addi %t, %base : i8
      %p = arith.muli %s, %three : i8
      %d = arith.subi %p, %t : i8
      %q = arith.divui %d, %three : i8
      "tinygpu.store"(%t, %q) : (i8, i8) -> ()""")
    memory = bytes((239 + i * 5) % 256 for i in range(256))
    for name, ref in (("arithmetic", arithmetic_ref), ("vector", vector_ref)):
        source = Path(__file__).with_name(name + ".mlir")
        expected = bytearray(memory)
        for i in range(7):
            if name == "vector":
                expected[32+i] = (memory[i] + memory[16+i]) % 256
            else:
                expected[i] = ((3*(i-8)-i) % 256)//3
        exercise(name, source.read_text(), ref, memory, 7, expected)
        if name == "vector":
            for suffix, tool, args in (("mlir", "tinygpu-opt", ["--lower-to-tinygpu"]),
                                       ("asm", "tinygpu-translate", ["--emit=asm"]),
                                       ("hex", "tinygpu-translate", ["--emit=hex"])):
                subprocess.run([build / tool, source, *args, "-o", output / ("vector." + suffix)], check=True)

    for name in ("ordered", "permuted"):
        launch = snapshot(name)
        expected = bytearray(launch.memory)
        execute(launch.words, expected, launch.threads)
        exercise(name, str(launch.target), launch.target, launch.memory, launch.threads, expected, False)
    assert (rows["ordered"]["reads"], rows["ordered"]["writes"]) == (6, 4)
    for n in (1, 2, 3, 5, 25):
        net, pairs = fixture(n, shift=2)
        launch = prepare(net, pairs)
        expected = bytearray(launch.memory)
        execute(launch.words, expected, n)
        image = exercise(f"pairs_{n}", str(launch.target), launch.target, launch.memory, n, expected)
        launch.commit(net, image)
        assert topology(net) == reference(*fixture(n, shift=2))
    matmul = lower_matmul(4, 4, 4)
    expected = bytearray(memory)
    for i in range(16):
        expected[32+i] = sum(memory[4*(i//4)+k]*memory[16+4*k+i%4] for k in range(4)) % 256
    exercise("matmul", str(matmul), matmul, memory, 16, expected)
    (output / "results.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("build", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        check(args.build.resolve(), args.output.resolve(), Path(tmp))
