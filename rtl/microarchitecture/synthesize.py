"""Yosys Xilinx 7-series mapping with identical options on every variant."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from rtl.microarchitecture.experiment import build_sims


def synthesize(out,variants):
    out.mkdir(parents=True,exist_ok=True)
    rows=[]
    version=subprocess.check_output(["yosys","-V"],text=True).strip()
    for variant in variants:
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp)
            build_sims(work,variant)
            for port in ("scalar","word"):
                dest=out/f"{variant}-{port}"
                dest.mkdir(exist_ok=True)
                commands=(f"read_verilog {port}.v; synth_xilinx -family xc7 -top gpu -flatten "
                          "-noiopad -noclkbuf; check -assert; tee -o stats.json stat -json; "
                          "write_json netlist.json")
                with (dest/"synthesis.log").open("w") as log:
                    subprocess.run(["yosys","-Q","-T","-p",commands],cwd=work,stdout=log,stderr=subprocess.STDOUT,check=True)
                log_path=dest/"synthesis.log"
                with gzip.open(dest/"synthesis.log.gz","wb") as compressed:
                    compressed.write(log_path.read_bytes())
                log_path.unlink()
                stats=json.loads((work/"stats.json").read_text())
                counts=stats["design"]["num_cells_by_type"]
                row=dict(architecture=variant,port=port,
                         lut=sum(n for c,n in counts.items() if c in [f"LUT{i}" for i in range(1,7)]),
                         ff=sum(n for c,n in counts.items() if c.startswith("FD")),
                         bram=sum(n for c,n in counts.items() if c.startswith("RAMB")),
                         dsp=sum(n for c,n in counts.items() if c.startswith("DSP")),
                         structural_check="passed",cells=counts,tool=version,
                         source_sha256=hashlib.sha256((work/(port+".v")).read_bytes()).hexdigest(),
                         timing="unavailable; no place-and-route or device speed grade")
                shutil.copy(work/"stats.json",dest/"stats.json")
                rows.append(row)
                print(variant,port,row["lut"],row["ff"],row["bram"],row["dsp"],flush=True)
    (out/"comparison.json").write_text(json.dumps(rows,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--variants",nargs="+",default=["baseline","direct_skip","local_bram"])
    a=p.parse_args()
    synthesize(a.output.resolve(),a.variants)
