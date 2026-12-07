"""Profile an encoded Gamma/Gamma launch. RTL cycles exist only in RTL results."""
import argparse
import csv
import json
import os
import shutil
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

from tinygpu.emulator import execute
from .layout import classify


def _json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def emulate_profile(launch):
    image = bytearray(launch.memory)
    trace = execute(launch.words, image, launch.threads)
    n = launch.threads
    groups = []
    counts = Counter()
    predicted = Counter()
    for (block, pc), addresses in sorted(trace.items()):
        direction = "read" if launch.words[pc] >> 12 == 7 else "write"
        a = addresses[0]
        table = "descriptors" if a < 2*n else ("adjacency" if a < 6*n else "records")
        group = classify(addresses, direction)
        group.update(block=block, pc=pc, table=table, indirect=table == "adjacency",
                     direction=direction, addresses=addresses)
        groups.append(group)
        counts[direction] += len(addresses)
        predicted[direction] += group["predicted_words"]
    return image, dict(byte_transactions=dict(counts), lane_groups=groups,
                       predicted_aligned_word_transactions=dict(predicted))


def _viewer(path):
    signals = ["clk","start","done","core_start[1:0]","core_done[1:0]","core_blocks[15:0]",
               "lane_reads[7:0]","lane_writes[7:0]","lane_read_addresses[63:0]",
               "lane_write_addresses[63:0]","read_valid[3:0]","write_valid[3:0]",
               "read_addr[31:0]","write_addr[31:0]","read_data[31:0]","write_data[31:0]"]
    path.write_text('[dumpfile] "execution.vcd"\n@28\n' +
                    "\n".join("inet_tb." + signal for signal in signals) + "\n")


def _rtl(launch, work, rtl, sv2v, waveform):
    tb = Path(__file__).resolve().parents[1] / "tests" / "inet_tb.sv"
    sources = sorted((Path(rtl)/"src").glob("*.sv"))
    if not sources:
        raise ValueError("missing upstream RTL checkout")
    with (work/"gpu.v").open("w") as f:
        subprocess.run([sv2v,*sources],stdout=f,check=True)
    subprocess.run(["iverilog","-g2012","-s","inet_tb","-o","sim","gpu.v",tb],cwd=work,check=True)
    rom = launch.words + (0,)*(256-len(launch.words))
    (work/"program.hex").write_text("".join(f"{v:04x}\n" for v in rom))
    (work/"memory.hex").write_text("".join(f"{v:02x}\n" for v in launch.memory))
    args = ["vvp","sim",f"+threads={launch.threads}","+trace"]
    if waveform:
        args.append("+vcd")
    run = subprocess.run(args,cwd=work,text=True,capture_output=True,timeout=60)
    if run.returncode:
        raise RuntimeError(f"RTL execution failed: {run.stdout.strip()} {run.stderr.strip()}")
    cycles = next(int(line.split()[1]) for line in run.stdout.splitlines()
                  if line.startswith("LAUNCH_CYCLES "))
    events = []
    with (work/"transactions.csv").open() as f:
        for cycle,channel,direction,address,value in csv.reader(f):
            events.append(dict(cycle=int(cycle), channel=int(channel), direction=direction,
                               address=int(address), value=int(value)))
    image = bytes(int(line,16) for line in (work/"returned.hex").read_text().splitlines()
                  if not line.startswith("//"))
    return image, dict(launch_cycles=cycles, transactions=events,
                       byte_transactions=dict(Counter(e["direction"] for e in events)))


def profile(launch, output, *, rtl=None, sv2v="sv2v", waveform=False):
    """Write a fresh per-run directory and return its JSON-serializable report."""
    if waveform and rtl is None:
        raise ValueError("waveforms require RTL")
    output = Path(output)
    if output.exists() and any(output.iterdir()):
        raise ValueError("profile output directory must be empty")
    output.mkdir(parents=True, exist_ok=True)
    image, emulator = emulate_profile(launch)
    report = dict(layout=launch.layout.fields, threads=launch.threads, words=len(launch.words),
                  emulator=emulator, static_predicted_words=launch.provenance["predicted_word_transactions"])
    if rtl is not None:
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            returned, measured = _rtl(launch,work,rtl,sv2v,waveform)
            if returned != image:
                raise ValueError("RTL and emulator returned different memory images")
            logical = Counter((g["direction"],a) for g in emulator["lane_groups"] for a in g["addresses"])
            external = Counter((e["direction"],e["address"]) for e in measured["transactions"])
            if logical != external:
                raise ValueError("RTL and emulator address histograms differ")
            report["rtl"] = measured
            if waveform:
                shutil.copyfile(work/"execution.vcd", output/"execution.vcd")
                _viewer(output/"execution.gtkw")
    launch.export(output/"provenance.json")
    _json(output/"profile.json",report)
    return report


def main():
    from xdsl.context import Context
    from xdsl.dialects.builtin import Builtin
    from xdsl.parser import Parser
    from . import Inet, prepare
    from .snapshot import decode, graph_of

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path, help="inet MLIR snapshot with selected pairs")
    parser.add_argument("output", type=Path)
    parser.add_argument("--layout", default="auto", help="auto, aos, soa or comma-separated table layouts")
    parser.add_argument("--rtl", help="path to upstream tiny-gpu")
    parser.add_argument("--vcd", action="store_true")
    args = parser.parse_args()
    ctx = Context()
    for dialect in (Builtin,Inet):
        ctx.load_dialect(dialect)
    snap = decode(graph_of(Parser(ctx,args.snapshot.read_text()).parse_module()))
    launch = prepare(snap.net, [(a,b) for _,a,b,_ in snap.records], layout=args.layout)
    launch.provenance["imported_source_ids"] = {str(agent.id):original
                                              for original,agent in snap.agents.items()}
    report = profile(launch,args.output,rtl=args.rtl,sv2v=os.environ.get("SV2V","sv2v"),waveform=args.vcd)
    print(json.dumps({k: report[k] for k in ("threads","words","layout","static_predicted_words")}))
    print("emulator bytes", report["emulator"]["byte_transactions"])
    if "rtl" in report:
        print("RTL bytes", report["rtl"]["byte_transactions"], "launch cycles",report["rtl"]["launch_cycles"])


if __name__ == "__main__":
    main()
