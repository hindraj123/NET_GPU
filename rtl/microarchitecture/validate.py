"""Directed control-flow, dependency, reset, stall and held-out launch checks."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import tempfile

from inet import prepare
from test_inet_compiler import fixture, reference, topology
from tinygpu.emulator import execute
from tinygpu.frontend import lower_matmul
from tinygpu.backend import encode
from rtl.microarchitecture.experiment import build_sims, standard_trace, decorate
from performance.benchmark import summarize
from rtl.microarchitecture.prepare import VARIANTS


def run_rom(work, words, memory, threads, port, expected, extra=()):
    (work/"program.hex").write_text("".join(f"{w:04x}\n" for w in list(words)+[0]*(256-len(words))))
    (work/"memory.hex").write_text("".join(f"{b:02x}\n" for b in memory))
    log=subprocess.check_output(["vvp",port,f"+threads={threads}",*extra],cwd=work,text=True)
    returned=bytes(int(s,16) for s in (work/"returned.hex").read_text().splitlines() if not s.startswith("//"))
    assert returned==expected,(port,threads,extra)
    cycles=[int(l.split()[1]) for l in log.splitlines() if l.startswith("CYCLES")]
    return returned,cycles,(work/"trace.txt").read_text()


# No signed CMP assumptions. Z branches and always-positive comparisons test
# both paths and a backwards loop. Each lane accesses its own addresses.
CONTROL = [
    0x50de,0x300f,        # 0..1 global ID in r0
    0x9105,0x9207,        # 2..3 r1=5, r2=7
    0x3312,              # 4 r3=12 (dependent arithmetic)
    0x8003,              # 5 RAM[tid]=12
    0x7400,0x7500,        # 6..7 consecutive loads from tid
    0x3645,              # 8 r6=24 (load-use)
    0x9701,0x3807,        # 9..10 r8=tid+1
    0x8006,0x8006,        # 11..12 consecutive stores, value 24
    0x2045,              # 13 CMP equal -> Z
    0x1411,              # 14 BRz 17 (taken)
    0x91ee,0x8001,        # 15..16 poison value/store (must be skipped)
    0x1814,              # 17 BRp 20 (not taken)
    0x9103,              # 18 loop count=3
    0x9200,              # 19 zero
    0x4117,              # 20 r1=r1-1
    0x2012,              # 21 CMP r1,0
    0x1814,              # 22 BRp 20 while count>0 (taken twice, then fall through)
    0x9000,              # 23 constant address zero (same writes across cores disallowed below)
    0xf000,              # 24 RET
    0x8002,              # 25 poison after RET
]
# Stores only address tid before r0 is changed. Repeated launches are idempotent.
EXPECTED_PC = list(range(15))+list(range(17,23))+[20,21,22,20,21,22,23,24]


def write_trace(path,trace):
    columns=["edge","core","state","pc","instruction","next_pc_packed","fetcher_state",
             "fetch_valid","fetch_ready","lsu_states","block"]
    rows=[]
    for l in trace.splitlines():
        fields=l.split()
        if fields[0]=="T": rows.append(fields[1:])
    with path.open("w") as f:
        writer=csv.writer(f); writer.writerow(columns); writer.writerows(rows)



def check_different_paths(work):
    results=[]
    # Cores follow different uniform paths. This prevents a broadcast
    # implementation from treating unequal PCs as compatible requests.
    split=[0x50de,0x300f,0x9100,0x20d1,0x1408,0x9222,0x8002,0xf000,
           0x9244,0x8002,0xf000,0x8001]
    memory=bytes((17*i+5)%256 for i in range(256))
    expected=bytearray(memory)
    expected[:4]=bytes([0x44])*4
    expected[4:8]=bytes([0x22])*4
    for port in ("scalar","word"):
        _,cycles,trace=run_rom(work,split,memory,8,port,expected,
                              ["+instruction_latency=3","+instruction_period=7","+latency=3","+period=7"])
        results.append(dict(test="different_core_paths",threads=8,port=port,cycles=cycles,bytes_verified=256))
    # A new ROM and launch size are installed between consecutive launches,
    # while RAM survives reset. The second program increments the first result.
    next_rom=[0x50de,0x300f,0x7100,0x9201,0x3112,0x8001,0xf000]
    (work/"program2.hex").write_text("".join(f"{w:04x}\n" for w in next_rom+[0]*(256-len(next_rom))))
    expected=bytearray(memory)
    expected[:8]=bytes([24])*8
    expected[:5]=bytes([25])*5
    for port in ("scalar","word"):
        _,cycles,trace=run_rom(work,CONTROL,memory,8,port,expected,
                              ["+instruction_latency=3","+instruction_period=7","+latency=3","+period=7",
                               "+launches=2","+switch_program","+threads_next=5"])
        pcs={}
        launch=0
        for line in trace.splitlines():
            f=line.split()
            if f[0]=="T" and int(f[3])==6:
                pcs.setdefault(int(f[11]),[]).append(int(f[4]))
            if f[0]=="END":
                for block in range(2):
                    assert pcs[block]==(EXPECTED_PC if launch==0 else list(range(7)))
                pcs={}
                launch+=1
        assert launch==2 and not pcs
        results.append(dict(test="changed_program_relaunch",threads=[8,5],port=port,cycles=cycles,
                            bytes_verified=256,retire_sequence_verified=True))
    return results

def check_variant(out,variant,build):
    out.mkdir(parents=True,exist_ok=True)
    results=[]
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)
        build_sims(work,variant)
        # Combined instruction and data stalls, reset during blocked fetch,
        # then two launches sharing the same memory image.
        for n in (1,2,3,5,8,25):
            memory=bytes((13*i+37)%256 for i in range(256))
            expected=bytearray(memory)
            expected[:n]=bytes([24])*n
            for port in ("scalar","word"):
                for stalls in (False,True):
                    extra=(["+instruction_latency=5","+instruction_period=7","+latency=3","+period=7",
                            "+launches=2","+abort_fetch"] if stalls and variant!="local_bram"
                           else ["+latency=3","+period=7","+launches=2"] if stalls else [])
                    returned,cycles,trace=run_rom(work,CONTROL,memory,n,port,expected,extra)
                    # Every block must retire exactly the branch-selected PC
                    # sequence on every launch, even if the fetch buffer is full.
                    retired={}
                    for line in trace.splitlines():
                        f=line.split()
                        if f[0]=="END":
                            for block in range((n+3)//4): assert retired[block]==EXPECTED_PC,(variant,block,retired)
                            retired={}
                        if f[0]=="T" and int(f[3])==6:
                            retired.setdefault(int(f[11]),[]).append(int(f[4]))
                    assert not retired
                    results.append(dict(test="control",threads=n,port=port,stalls=stalls,cycles=cycles,
                                        bytes_verified=256,retire_sequence_verified=True))
                    if n==5 and port=="word":
                        write_trace(out/("control-stalled.csv" if stalls else "control.csv"),trace)
        results.extend(check_different_paths(work))
        # Held-out straight-line workloads for model evaluation.
        for n in (1,3,9,17,25):
            for layout in ("aos","soa"):
                net,pairs=fixture(n,shift=1)
                launch=prepare(net,pairs,layout=layout)
                expected=bytearray(launch.memory)
                execute(launch.words,expected,n)
                for port in ("scalar","word"):
                    for timing in ((0,1,0,1),(3,1,0,1),(0,7,0,1),(0,1,3,1),(0,1,0,7)):
                        lat,period,ilat,iperiod=timing
                        extra=[f"+latency={lat}",f"+period={period}",f"+instruction_latency={ilat}",
                               f"+instruction_period={iperiod}"]
                        returned,cycles,trace=run_rom(work,launch.words,launch.memory,n,port,expected,extra)
                        stats=summarize(standard_trace(trace))
                        analysis=subprocess.run([build/"tinygpu-opt",f"--tinygpu-analyze=threads={n}"],
                                                input=str(launch.target),text=True,capture_output=True,check=True)
                        results.append(dict(test="heldout_graph",threads=n,layout=layout,port=port,timing=timing,
                                            cycles=cycles[0],bytes_verified=256,analysis=json.loads(analysis.stderr),
                                            **stats))
                launch.commit(net,returned)
                assert topology(net)==reference(*fixture(n,shift=1))
        # The next run must see an entirely different uploaded ROM after reset.
        for shape in ((2,3,3),(3,2,5)):
            words=encode(lower_matmul(*shape))
            m,k,n=shape
            memory=bytes((19*i+1)%256 for i in range(256))
            expected=bytearray(memory)
            for i in range(m*n):
                expected[m*k+k*n+i]=sum(memory[(i//n)*k+j]*memory[m*k+j*n+i%n] for j in range(k))%256
            for port in ("scalar","word"):
                _,cycles,trace=run_rom(work,words,memory,m*n,port,expected,
                                      ["+latency=3","+period=7","+instruction_latency=3"])
                stats=summarize(standard_trace(trace))
                a=subprocess.run([build/"tinygpu-opt",f"--tinygpu-analyze=threads={m*n}"],
                                 input=str(lower_matmul(*shape)),text=True,capture_output=True,check=True)
                results.append(dict(test="heldout_matmul",shape=shape,threads=m*n,port=port,timing=[3,7,3,1],
                                    cycles=cycles[0],bytes_verified=256,analysis=json.loads(a.stderr),**stats))
    (out/"validation.json").write_text(json.dumps(results,indent=2)+"\n")
    print(variant,len(results),"directed and held-out runs passed")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("build",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--variant",choices=VARIANTS,default="direct_skip")
    a=p.parse_args()
    check_variant(a.output.resolve(),a.variant,a.build.resolve())
