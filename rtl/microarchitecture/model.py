"""Versioned instruction timing model; baseline remains performance/model.py."""
from performance.model import cycles as baseline_cycles


def estimate(analysis, threads, port, latency, period, architecture,
             instruction_latency=0, instruction_period=1):
    if architecture=="baseline" and instruction_latency==0 and instruction_period==1:
        return baseline_cycles(analysis,threads,port,latency,period)
    if architecture not in ("baseline","direct_skip"):
        raise ValueError("cost model calibrated only for baseline and selected hardware")
    blocks=(threads+3)//4
    # Baseline: FETCH=5 plus DECODE,REQUEST,WAIT,EXECUTE,UPDATE.
    # Selected: FETCH=3 plus DECODE,REQUEST,EXECUTE,UPDATE; WAIT only for memory.
    base, memory_extra = (10,6) if architecture=="baseline" else (7,7)
    fetch_wait=instruction_latency+(instruction_period-1)/2
    costs=[(base+fetch_wait)*analysis["instructions"] for _ in range(blocks)]
    for access in analysis["accesses"]:
        beats=(access["min_words"]+access["max_words"])/2 if port=="word" else 1
        costs[access["block"]]+=memory_extra+2*(beats-1)+beats*(latency+(period-1)/2)
    return round(sum(4+max(costs[i:i+2]) for i in range(0,blocks,2)),1)
