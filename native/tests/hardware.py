"""Checks for the native hardware analysis and safe arithmetic optimization."""
import json
from pathlib import Path
import subprocess
import sys

opt = Path(sys.argv[1]) / "tinygpu-opt"


def run(body, flag, ok=True):
    result = subprocess.run([opt, flag], input="module {\n"+body+"\n}", text=True, capture_output=True)
    assert (result.returncode==0)==ok, result.stderr
    return result


def analyze(body, threads=4):
    return json.loads(run(body,f"--tinygpu-analyze=threads={threads}").stderr)


source = """
%t = tinygpu.global_id
%c = tinygpu.const 2
%p = tinygpu.mul %t, %c
%a = tinygpu.load %p
%b = tinygpu.load %a
tinygpu.store %c, %b
"""
info = analyze(source,5)
assert info["instructions"]==8 and info["scalar_transactions"]==15
first,tail,gather,_,store,_ = info["accesses"]
assert first["affine_mod256"]==dict(scale=2,bias=0) and first["addresses"]==[0,2,4,6]
assert first["pattern"]=="strided" and first["min_words"]==first["max_words"]==2
assert tail["pattern"]=="single" and tail["addresses"]==[8]
assert gather["pattern"]=="unknown" and (gather["min_words"],gather["max_words"])==(1,4)
assert store["min_words"]==4
constant = "%a = tinygpu.const 255\n%b = tinygpu.const 2\n%c = tinygpu.add %a, %b\n"
folded = run(constant+"tinygpu.store %c, %c","--tinygpu-optimize").stdout
assert "tinygpu.const 1\n" in folded and "tinygpu.add" not in folded
access = "%a = tinygpu.const 0\n%x = tinygpu.load %a\ntinygpu.store %a, %x\n"
ordered = run(access+"%y = tinygpu.load %a\ntinygpu.store %a, %y","--tinygpu-optimize").stdout
assert [line.split("tinygpu.")[1].split()[0] for line in ordered.splitlines() if "tinygpu." in line
        and "const" not in line]==["load","store","load","store","ret"]
assert "unsupported" in run("%a = arith.constant 3 : i8\n%x = arith.divsi %a, %a : i8",
                            "--tinygpu-optimize",False).stderr
assert "threads" in run(source,"--tinygpu-analyze=threads=256",False).stderr

table = """func.func @f(%ram: memref<16xi8>, %id: i8) {
  %index = arith.index_castui %id : i8 to index
  %v = memref.load %ram[%index] : memref<16xi8>
  memref.store %v, %ram[%index] : memref<16xi8>
  return
}"""
converted = run(table,"--tinygpu-aos-to-soa=fields=4")
assert json.loads(converted.stderr)["logical_to_physical"]==[(i%4)*4+i//4 for i in range(16)]
assert "whole records" in run(table,"--tinygpu-aos-to-soa=fields=3",False).stderr
assert "single-table" in run(source,"--tinygpu-aos-to-soa=fields=2",False).stderr
mixed = table.replace("  return","  %raw = tinygpu.load %id\n  return")
assert "table ownership" in run(mixed,"--tinygpu-aos-to-soa=fields=4",False).stderr
padded=run(table.replace("16xi8","15xi8"),"--tinygpu-aos-to-soa=fields=3 align-fields=true")
mapping=json.loads(padded.stderr)
assert mapping["physical_bytes"]==24 and mapping["plane_pitch"]==8
assert "exceed 256" in run(table.replace("16xi8","255xi8"),
                           "--tinygpu-aos-to-soa=fields=3 align-fields=true",False).stderr
