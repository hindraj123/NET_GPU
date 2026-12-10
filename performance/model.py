"""Launch estimate using static lane groups and single-block calibration."""


def cycles(analysis, threads, port, latency, period):
    # Ordered, always-ready calibration: 135/27 fetch cycles plus 5 other
    # scheduler states, 60/10 additional LSU cycles, four launch edges.
    blocks = (threads+3)//4
    block_cost = [10*analysis["instructions"] for _ in range(blocks)]
    for access in analysis["accesses"]:
        # Midpoint for unknown gathers. No RAM contents or RTL traces as inputs.
        beats = ((access["min_words"]+access["max_words"])/2 if port=="word" else 1)
        wait = latency + (period-1)/2
        block_cost[access["block"]] += 6 + 2*(beats-1) + beats*wait
    return round(sum(4+max(block_cost[i:i+2]) for i in range(0,blocks,2)), 1)
