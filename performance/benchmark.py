"""Run from repository root with PYTHONPATH=.:tests."""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import json
import os
from pathlib import Path
import subprocess
import tempfile

from xdsl.context import Context
from xdsl.dialects.builtin import Builtin
from xdsl.parser import Parser
from inet import Inet, prepare
from inet.snapshot import decode, graph_of
from performance.layout import choose_layout
from performance.model import cycles as predict_cycles
from rtl.coalescer.check import ROOT, PIN
from test_inet_compiler import fixture, reference, topology
from tinygpu.emulator import execute
from tinygpu.frontend import lower_matmul


def build_sims(work):
    rtl = work / "rtl"
    subprocess.run(["git","clone","-q","--no-hardlinks",os.environ["TINYGPU_RTL"],rtl],check=True)
    subprocess.run(["git","checkout","-q",PIN],cwd=rtl,check=True)
    subprocess.run(["git","apply",ROOT/"rtl/scheduler/scheduler.patch"],cwd=rtl,check=True)
    for port in ("scalar","word"):
        sources = sorted((rtl/"src").glob("*.sv"))
        if port == "word":
            subprocess.run(["git","apply",ROOT/"rtl/coalescer/gpu.patch"],cwd=rtl,check=True)
            sources.append(ROOT/"rtl/coalescer/word_coalescer.sv")
        with (work/"gpu.v").open("w") as f:
            subprocess.run([os.environ.get("SV2V","sv2v"),*sources],stdout=f,check=True)
        subprocess.run(["iverilog","-g2012",*(["-DWORD"] if port=="word" else []),
                        "-s","perf_tb","-o",port,"gpu.v",ROOT/"performance/perf_tb.sv"],cwd=work,check=True)


def summarize(trace):
    occupancy, metrics = Counter(), Counter()
    req, grant, accepted, fetch_requests = {}, {}, {}, {}
    lines = defaultdict(list)
    for line in trace.splitlines():
        tag,cycle,*vals = line.split()
        lines[int(cycle)].append((tag,[int(v) for v in vals]))
    for cycle, events in sorted(lines.items()):
        busy = False
        for tag, vals in sorted(events):
            if tag == "S":
                core,state,opcode,lanes,lsus = vals
                occupancy[str(state)] += 1
                if state not in range(1,7): continue
                metrics["enabled_lane_slots"] += lanes
                metrics["disabled_lane_slots"] += 4-lanes
                if state==5 and 3<=opcode<=6:
                    metrics["alu_execute_core_cycles"] += 1
                if state==4:
                    for i in range(lanes):
                        lsu=lsus>>(2*i)&3
                        if lsu==1: metrics["lsu_requesting_lane_cycles"]+=1
                        if lsu==2: metrics["lsu_waiting_lane_cycles"]+=1
                if state==4 and any((lsus>>(2*i)&3) in (1,2) for i in range(lanes)):
                    metrics["lsu_blocking_core_cycles"] += 1
            elif tag == "F":
                valid,external,owner=vals
                for i in range(2):
                    if valid>>i&1: fetch_requests.setdefault(i,cycle)
                    else: fetch_requests.pop(i,None)
                if external:
                    metrics["fetch_transactions"]+=1
                    metrics["fetch_valid_to_port_lane_cycles"]+=cycle-fetch_requests[owner]
            elif tag == "L":
                valid,relay,core_ready = vals
                for i in range(8):
                    if valid>>i&1: req.setdefault(i,cycle)
                    else: req.pop(i,None)
                    if i in accepted and core_ready>>i&1:
                        metrics["accept_to_core_ready_lane_cycles"] += cycle-accepted.pop(i)
            else:
                channel,store,ready,owners,mask = vals
                busy=True
                metrics["valid_channel_cycles"]+=1
                for i in range(8):
                    if owners>>i&1:
                        if i not in grant:
                            metrics["lsu_valid_to_port_valid_lane_cycles"]+=cycle-req[i]
                            grant[i]=cycle
                        if ready:
                            metrics["port_valid_to_accept_lane_cycles"]+=cycle-grant.pop(i)
                            accepted[i]=cycle
                            metrics["completed_lanes"]+=1
                if ready:
                    metrics["writes" if store else "reads"]+=1
                    if store: metrics["enabled_store_bytes"]+=mask.bit_count()
        metrics["busy_port_cycles"]+=busy
    assert not grant and not accepted
    metrics["arbitration_excess_lane_cycles"] = (
        metrics["lsu_valid_to_port_valid_lane_cycles"]-metrics["completed_lanes"])
    return dict(occupancy=occupancy,**metrics)


def graph(name):
    if name=="partial": return fixture(5,shift=2)
    ctx=Context()
    for d in (Builtin,Inet): ctx.load_dialect(d)
    source=ROOT/"artifacts/phase3a"/("permuted.mlir" if name=="permuted" else "ordered.mlir")
    snap=decode(graph_of(Parser(ctx,source.read_text()).parse_module()))
    return snap.net, [(a,b) for _,a,b,_ in snap.records]


def run(build,out,work):
    build_sims(work)
    @lru_cache(maxsize=None)
    def compile_ir(source,optimized,threads):
        opt=build/"tinygpu-opt"
        process=subprocess.run([opt,"--tinygpu-optimize=report=true" if optimized else "--lower-to-tinygpu"],
                               input=source,text=True,capture_output=True,check=True)
        ir=process.stdout
        analysis=subprocess.run([opt,f"--tinygpu-analyze=threads={threads}"],input=ir,text=True,
                                capture_output=True,check=True)
        asm,rom=[subprocess.check_output([build/"tinygpu-translate",f"--emit={fmt}"],input=ir,text=True)
                 for fmt in ("asm","hex")]
        info=json.loads(analysis.stderr)
        if optimized: info["optimization_candidates"]=json.loads(process.stderr)
        return ir,asm,rom,info

    results=[]
    for name in ("arithmetic","vector","ordered","ordered_aos","permuted","partial","matmul"):
        for optimized in (False,True):
            launch=None
            if name in ("ordered","permuted","partial","ordered_aos"):
                net,pairs=graph(name)
                threads=len(pairs)
                baseline="aos" if name in ("partial","ordered_aos") else "soa"
                def cost(source):
                    a=compile_ir(source,True,threads)[3]
                    return a["instructions"],a["registers"]
                launch=(choose_layout(net,pairs,baseline,cost) if optimized else prepare(net,pairs,layout=baseline))
                memory,source=launch.memory,str(launch.target)
                expected=bytearray(memory)
                execute(launch.words,expected,threads)
            else:
                memory=bytes((239+5*i)%256 for i in range(256))
                expected=bytearray(memory)
                threads=16 if name=="matmul" else 7
                if name=="matmul":
                    source=str(lower_matmul(4,4,4))
                    for i in range(16):
                        expected[32+i]=sum(memory[4*(i//4)+k]*memory[16+4*k+i%4] for k in range(4))%256
                else:
                    source=(ROOT/f"native/tests/{name}.mlir").read_text()
                    for i in range(7):
                        if name=="vector": expected[32+i]=(memory[i]+memory[16+i])%256
                        else: expected[i]=((3*(i-8)-i)%256)//3
            ir,asm,rom,a=compile_ir(source,optimized,threads)
            config="after" if optimized else "before"
            folder=out/name/config
            folder.mkdir(parents=True,exist_ok=True)
            for filename,data in (("target.mlir",ir),("program.asm",asm),("program.hex",rom),
                                  ("analysis.json",json.dumps(a,indent=2))):
                (folder/filename).write_text(data)
            if launch:
                (folder/"layout.json").write_text(json.dumps(dict(fields=launch.layout.fields,
                    node_order=launch.provenance.get("node_order","source-id"),
                    slot_to_agent=launch.provenance.get("slot_to_agent",sorted(a.id for pair in launch.pairs for a in pair)),
                    lanes=[dict(thread=l["thread"],agents=l["source_agents"],records=l["record_addresses"])
                           for l in launch.provenance["lanes"]],memory_hex=memory.hex()),indent=2))
            words=[int(w,16) for w in rom.splitlines()]
            (work/"program.hex").write_text(rom+"0000\n"*(256-len(words)))
            (work/"memory.hex").write_text("".join(f"{b:02x}\n" for b in memory))
            for port in ("scalar","word"):
                for latency,period in ((0,1),(3,1),(0,7)):
                    log=subprocess.check_output(["vvp",port,f"+threads={threads}",f"+latency={latency}",
                                                 f"+period={period}"],cwd=work,text=True)
                    cycles=int(next(l.split()[1] for l in log.splitlines() if l.startswith("CYCLES")))
                    returned=bytes(int(s,16) for s in (work/"returned.hex").read_text().splitlines()
                                   if not s.startswith("//"))
                    assert returned==expected,(name,config,port)
                    stats=summarize((work/"trace.txt").read_text())
                    if name=="ordered" and not optimized and (latency,period)==(0,1):
                        (folder/(port+".trace")).write_text((work/"trace.txt").read_text())
                    transfers=stats.get("reads",0)+stats.get("writes",0)
                    assert (a["min_words"]<=transfers<=a["max_words"] if port=="word"
                            else transfers==a["scalar_transactions"])
                    row=dict(name=name,config=config,port=port,latency=latency,period=period,cycles=cycles,
                             threads=threads,rom=len(words),registers=a["registers"],transactions=transfers,
                             bytes=transfers*(4 if port=="word" else 1),verified_bytes=len(returned),**stats)
                    assert sum(stats["occupancy"].values())==2*cycles
                    row.update(data_channel_utilization=transfers/(cycles*(4 if port=="scalar" else 1)),
                               physical_lane_utilization=stats["enabled_lane_slots"]/(8*cycles))
                    prediction=predict_cycles(a,threads,port,latency,period)
                    row.update(predicted_cycles=prediction,cycle_error=round(prediction-cycles,1),
                               transaction_min=a["min_words"] if port=="word" else a["scalar_transactions"],
                               transaction_max=a["max_words"] if port=="word" else a["scalar_transactions"])
                    results.append(row)
            if launch:
                launch.commit(net,returned)
                assert topology(net)==reference(*graph(name))
    # Exercise the explicit homogeneous-table ABI on real RTL independently of
    # the multi-table graph optimization. A nonuniform full image checks the
    # permutation, untouched bytes and duplicate read/write address handling.
    source=(ROOT/"native/tests/vector.mlir").read_text().replace("256xi8","42xi8")
    converted=subprocess.run([build/"tinygpu-opt","--tinygpu-aos-to-soa=fields=6 align-fields=true"],
                             input=source,text=True,capture_output=True,check=True)
    mapping=json.loads(converted.stderr)["logical_to_physical"]
    ir,asm,rom,analysis=compile_ir(converted.stdout,True,7)
    logical=bytes((239+5*i)%256 for i in range(256))
    physical=bytearray(logical)
    for i,p in enumerate(mapping): physical[p]=logical[i]
    expected=bytearray(logical)
    for i in range(7): expected[32+i]=(logical[i]+logical[16+i])%256
    (work/"program.hex").write_text(rom+"0000\n"*(256-analysis["instructions"]))
    (work/"memory.hex").write_text("".join(f"{b:02x}\n" for b in physical))
    check={}
    for port in ("scalar","word"):
        log=subprocess.check_output(["vvp",port,"+threads=7","+latency=3","+period=7"],cwd=work,text=True)
        returned=bytes(int(s,16) for s in (work/"returned.hex").read_text().splitlines()
                       if not s.startswith("//"))
        expected_ram=physical.copy()
        for i,p in enumerate(mapping): expected_ram[p]=expected[i]
        assert returned==expected_ram
        assert bytes(returned[p] for p in mapping)==expected[:len(mapping)]
        check[port]=dict(cycles=int(next(l.split()[1] for l in log.splitlines() if l.startswith("CYCLES"))),
                         logical_bytes_verified=len(mapping),physical_bytes_verified=len(expected_ram))
    (out/"single-table-check.json").write_text(json.dumps(check,indent=2)+"\n")
    (out/"results.json").write_text(json.dumps(results,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("build",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        run(args.build.resolve(),args.output.resolve(),Path(tmp))
