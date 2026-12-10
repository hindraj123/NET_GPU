"""Render tables and plots from measured runs; no simulator dependency."""
import csv
import json
from pathlib import Path
import sys
from statistics import mean
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def report(out):
    rows=json.loads((out/"results.json").read_text())
    columns=["name","config","port","latency","period","threads","rom","registers",
             "reads","writes","transactions","bytes","cycles","predicted_cycles","cycle_error",
             "verified_bytes","data_channel_utilization","physical_lane_utilization"]
    with (out/"measurements.csv").open("w") as f:
        writer=csv.DictWriter(f,columns,extrasaction="ignore",restval=0)
        writer.writeheader()
        writer.writerows(rows)
    names=list(dict.fromkeys(r["name"] for r in rows))
    labels=["Arithmetic","Vector add","Ordered SoA","Ordered AoS","Permuted","Partial (5)","Matmul"]
    fig,ax=plt.subplots(2,1,figsize=(10,8),layout="constrained")
    for i,(port,config) in enumerate((("scalar","before"),("scalar","after"),("word","before"),("word","after"))):
        data=[r for r in rows if (r["port"],r["config"],r["period"],r["latency"])==(port,config,1,0)]
        x=[j+(i-1.5)*.19 for j in range(len(names))]
        for axis,metric in zip(ax,["cycles","transactions"]):
            axis.bar(x,[r[metric] for r in data],.18,label=f"{port} / {config}")
            axis.set_xticks(range(len(names)),labels)
            axis.set_ylabel("Launch cycles" if metric=="cycles" else "Accepted data transactions")
            axis.spines[["top","right"]].set_visible(False)
    ax[0].legend(ncols=4)
    ax[0].set_title("TinyGPU RTL · always-ready data memory")
    fig.savefig(out/"rtl-comparison.png",dpi=160)
    fig,ax=plt.subplots(figsize=(7,5),layout="constrained")
    summary={}
    for latency,period,label in ((0,1,"Always ready"),(3,1,"Three-cycle latency"),(0,7,"Periodic backpressure")):
        sample=[r for r in rows if (r["latency"],r["period"])==(latency,period)]
        ax.scatter([r["cycles"] for r in sample],[r["predicted_cycles"] for r in sample],label=label,alpha=.65)
        summary[label]={"runs":len(sample),"mean_absolute_cycles":mean(abs(r["cycle_error"]) for r in sample),
                        "mean_absolute_pct":mean(100*abs(r["cycle_error"])/r["cycles"] for r in sample),
                        "max_absolute_cycles":max(abs(r["cycle_error"]) for r in sample)}
    limit=max(r["cycles"] for r in rows)*1.05
    ax.plot([0,limit],[0,limit],color="#444444",linewidth=1)
    ax.set(xlabel="Measured RTL cycles",ylabel="Estimated cycles",title="Static cost model against RTL launches")
    ax.legend()
    fig.savefig(out/"cost-model.png",dpi=160)
    (out/"prediction-errors.json").write_text(json.dumps(summary,indent=2)+"\n")


if __name__=="__main__":
    report(Path(sys.argv[1]))
