"""Archive evidence, compare compiler/hardware factors and render figures."""
import argparse
import csv
import gzip
import json
from pathlib import Path
import shutil
from statistics import mean

from rtl.microarchitecture.model import estimate
from rtl.microarchitecture.prepare import VARIANTS


def error_summary(rows):
    return dict(runs=len(rows),
                mape=mean(abs(r["error"])/r["actual"]*100 for r in rows),
                mae_cycles=mean(abs(r["error"]) for r in rows),
                max_absolute_cycles=max(abs(r["error"]) for r in rows),
                max_absolute_percent=max(abs(r["error"])/r["actual"]*100 for r in rows))


def instruction_traces(out):
    states=["IDLE","FETCH","DECODE","REQUEST","WAIT","EXECUTE","UPDATE","DONE"]
    for arch in ("baseline","direct_skip"):
        source=list(csv.DictReader((out/arch/"control.csv").open()))
        rows=[]
        for name,pc in [("ADD",4),("LDR",6),("STR",5),("BR_taken",14),("BR_not_taken",17),("RET",24)]:
            seq=[r for r in source if r["core"]=="0" and r["block"]=="0" and int(r["pc"])==pc
                 and int(r["state"]) in range(1,7)]
            for r in seq:
                rows.append(dict(instruction=name,relative_edge=int(r["edge"])-int(seq[0]["edge"]),
                                 edge=r["edge"],state=states[int(r["state"])],pc=pc,
                                 latched_instruction=f"{int(r['instruction']):04x}",
                                 fetch_valid=r["fetch_valid"],fetch_ready=r["fetch_ready"],
                                 fetcher_state=r["fetcher_state"],lsu_states=r["lsu_states"]))
        with (out/arch/"instruction-cycles.csv").open("w") as f:
            w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)


def report(source,out):
    out.mkdir(parents=True,exist_ok=True)
    rows=[]
    models=[]
    for variant in VARIANTS:
        inp=source/variant
        dest=out/variant
        dest.mkdir(exist_ok=True)
        suite=json.loads((inp/"results.json").read_text())
        validation=json.loads((inp/"validation.json").read_text())
        shutil.copy(inp/"results.json",dest/"results.json")
        with gzip.open(dest/"validation.json.gz","wt") as f: json.dump(validation,f)
        for file in ("control.csv","control-stalled.csv","single-table-check.json"):
            shutil.copy(inp/file,dest/file)
        if variant in ("baseline","direct_skip"):
            for port in ("scalar","word"):
                shutil.copy(inp/"ordered/before"/(port+".trace"),dest/(port+"-ordered.trace"))
        for row in suite:
            base=next(r for r in json.loads((source/"baseline/results.json").read_text())
                      if all(r[k]==row[k] for k in ("name","config","port","latency","period")))
            row["hardware_speedup"]=base["cycles"]/row["cycles"]
            rows.append(row)
            if variant in ("baseline","direct_skip"):
                analysis=json.loads((inp/row["name"]/row["config"]/"analysis.json").read_text())
                pred=estimate(analysis,row["threads"],row["port"],row["latency"],row["period"],variant)
                models.append(dict(architecture=variant,name=row["name"],compiler=row["config"],port=row["port"],
                                   set="calibration" if row["name"]=="ordered" and row["config"]=="before" else "suite",
                                   timing=[row["latency"],row["period"],0,1],actual=row["cycles"],
                                   prediction=pred,error=round(pred-row["cycles"],1)))
        if variant in ("baseline","direct_skip"):
            for case in validation:
                if "analysis" not in case: continue
                lat,period,ilat,iperiod=case["timing"]
                pred=estimate(case["analysis"],case["threads"],case["port"],lat,period,variant,ilat,iperiod)
                models.append(dict(architecture=variant,name=case["test"],threads=case["threads"],
                                   layout=case.get("layout"),shape=case.get("shape"),port=case["port"],
                                   set="heldout",timing=case["timing"],actual=case["cycles"],prediction=pred,
                                   error=round(pred-case["cycles"],1)))
    fields=["architecture","name","config","port","latency","period","threads","cycles","fetch_cycles",
            "wait_cycles","retired","core_cpi","launch_cycles_per_retired","transactions","reads","writes",
            "bytes","fetch_transactions","rom","registers","physical_lane_utilization","hardware_speedup"]
    with (out/"benchmarks.csv").open("w") as f:
        writer=csv.DictWriter(f,fields,extrasaction="ignore",restval=0)
        writer.writeheader();writer.writerows(rows)
    summary={}
    for variant in ("baseline","direct_skip"):
        summary[variant]={key:error_summary([r for r in models if r["architecture"]==variant and r["set"]==key])
                          for key in ("calibration","suite","heldout")}
    (out/"model-errors.json").write_text(json.dumps(summary,indent=2)+"\n")
    (out/"model-predictions.json").write_text(json.dumps(models,indent=2)+"\n")
    (out/"verification-summary.json").write_text(json.dumps({
        variant:dict(benchmark_runs=84,directed_heldout_runs=len(json.loads((source/variant/"validation.json").read_text())),
                     full_ram_bytes_per_run=256,
                     padded_layout_runs=2)
        for variant in VARIANTS},indent=2)+"\n")
    instruction_traces(out)
    return rows


def plots(out,rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    names=list(dict.fromkeys(r["name"] for r in rows))
    labels=["Arithmetic","Vector add","Ordered SoA","Ordered AoS","Permuted","Five pairs","Matmul"]
    fig,ax=plt.subplots(2,1,figsize=(10,8),layout="constrained")
    for i,(arch,compiler) in enumerate((("baseline","before"),("baseline","after"),
                                        ("direct_skip","before"),("direct_skip","after"))):
        for axis,port in zip(ax,("scalar","word")):
            chosen=[r for r in rows if (r["architecture"],r["config"],r["port"],r["latency"],r["period"])
                    ==(arch,compiler,port,0,1)]
            axis.bar([n+(i-1.5)*.2 for n in range(len(names))],[r["cycles"] for r in chosen],.2,
                     label=f"{'Original' if arch=='baseline' else 'Selected'} hardware / compiler {compiler}")
            axis.set_xticks(range(len(names)),labels)
            axis.set_ylabel(f"{port} data port · launch cycles")
            axis.spines[["top","right"]].set_visible(False)
    ax[0].legend(fontsize=8,ncols=2)
    fig.suptitle("Hardware and compiler effects measured independently")
    fig.savefig(out/"hardware-compiler.png",dpi=160)
    fig,ax=plt.subplots(figsize=(10,5),layout="constrained")
    bottom=[0]*len(VARIANTS)
    for state,name in [(1,"FETCH"),(2,"DECODE"),(3,"REQUEST"),(4,"WAIT"),(5,"EXECUTE"),(6,"UPDATE")]:
        values=[next(r["occupancy"].get(str(state),0) for r in rows if
                     (r["architecture"],r["name"],r["config"],r["port"],r["latency"],r["period"])
                     ==(variant,"ordered","before","word",0,1)) for variant in VARIANTS]
        ax.bar(VARIANTS,values,bottom=bottom,label=name)
        bottom=[a+b for a,b in zip(bottom,values)]
    ax.set(ylabel="Executing core cycles",title="Independent architectural alternatives · ordered SoA")
    ax.tick_params(axis="x",rotation=25);ax.legend(ncols=6,fontsize=8)
    fig.savefig(out/"alternatives.png",dpi=160)
    predictions=json.loads((out/"model-predictions.json").read_text())
    fig,ax=plt.subplots(figsize=(7,5),layout="constrained")
    for arch in ("baseline","direct_skip"):
        selected=[r for r in predictions if r["architecture"]==arch and r["set"]=="heldout"]
        ax.scatter([r["actual"] for r in selected],[r["prediction"] for r in selected],label=arch,s=15,alpha=.6)
    limit=max(r["actual"] for r in predictions)*1.05
    ax.plot([0,limit],[0,limit],color="#333333",linewidth=1)
    ax.set(xlabel="Measured cycles",ylabel="Estimated cycles",title="Held-out graph sizes and matrix shapes")
    ax.legend();fig.savefig(out/"heldout-model.png",dpi=160)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--plots-only",action="store_true")
    args=p.parse_args()
    if args.plots_only:
        rows=[]
        for variant in VARIANTS: rows+=json.loads((args.output/variant/"results.json").read_text())
    else: rows=report(args.source,args.output)
    plots(args.output,rows)
