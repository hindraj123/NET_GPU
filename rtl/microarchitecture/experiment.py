"""Microarchitecture variants run identical compiler artifacts and RAM checks."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import performance.benchmark as reference
from rtl.coalescer.check import ROOT, PIN
from rtl.microarchitecture.prepare import HERE, VARIANTS, prepare


def build_sims(work, variant):
    rtl=work/"rtl"
    subprocess.run(["git","clone","-q","--no-hardlinks",os.environ["TINYGPU_RTL"],rtl],check=True)
    subprocess.run(["git","checkout","-q",PIN],cwd=rtl,check=True)
    subprocess.run(["git","apply",ROOT/"rtl/scheduler/scheduler.patch"],cwd=rtl,check=True)
    originals={p:p.read_bytes() for p in (rtl/"src").glob("*.sv")}
    for port in ("scalar","word"):
        for path,data in originals.items(): path.write_bytes(data)
        if port=="word":
            subprocess.run(["git","apply",ROOT/"rtl/coalescer/gpu.patch"],cwd=rtl,check=True)
            shutil.copy(ROOT/"rtl/coalescer/word_coalescer.sv",rtl/"src")
        prepare(rtl,variant)
        with (work/(port+".v")).open("w") as f:
            subprocess.run([os.environ.get("SV2V","sv2v"),*sorted((rtl/"src").glob("*.sv"))],stdout=f,check=True)
        subprocess.run(["iverilog","-g2012",*(["-DWORD"] if port=="word" else []),
                        *(["-DLOCAL"] if variant=="local_bram" else []),
                        "-s","perf_tb","-o",port,port+".v",HERE/"micro_tb.sv"],cwd=work,check=True)


def standard_trace(trace):
    return "\n".join(line for line in trace.splitlines() if line.split()[0] in ("F","L","M","S"))


def decorate(rows,variant):
    for row in rows:
        row["architecture"]=variant
        row["retired"]=row["occupancy"].get("6",0)
        active=sum(row["occupancy"].get(str(i),0) for i in range(1,7))
        row["core_cpi"]=active/row["retired"]
        row["launch_cycles_per_retired"]=row["cycles"]/row["retired"]
        row["fetch_cycles"]=row["occupancy"].get("1",0)
        row["wait_cycles"]=row["occupancy"].get("4",0)
    return rows


def run_suite(build,out,variant):
    original_build=reference.build_sims
    original=reference.summarize
    reference.summarize=lambda trace: original(standard_trace(trace))
    reference.build_sims=lambda work: build_sims(work,variant)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            reference.run(build,out,Path(tmp))
    finally:
        reference.summarize=original
        reference.build_sims=original_build
    path=out/"results.json"
    rows=decorate(json.loads(path.read_text()),variant)
    path.write_text(json.dumps(rows,indent=2)+"\n")
    return rows


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("build",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--variant",choices=VARIANTS,default="direct_skip")
    a=p.parse_args()
    run_suite(a.build.resolve(),a.output.resolve(),a.variant)
