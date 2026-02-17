from __future__ import annotations

from typing import Dict

from .errors import SchedulingError
from .model import ExpandedWorkload
from .timing import avg_message_comm_time, avg_task_exec_time_level1


def compute_priorities(problem, workload: ExpandedWorkload) -> Dict[str, float]:
    cache: Dict[str, float] = {}

    def pg(nid: str) -> float:
        if nid in cache:
            return cache[nid]
        ref = workload.nodes[nid]
        if ref.kind == "task":
            g = problem.graphs[ref.graph]
            base = avg_task_exec_time_level1(problem, ref.graph, ref.name)
            succs = workload.successors.get(nid, [])
            if not succs:
                val = base + (g.instances - ref.instance) * g.period
            else:
                val = base + max(pg(s) for s in succs)
        elif ref.kind == "message":
            succs = workload.successors.get(nid, [])
            if not succs:
                raise SchedulingError(f"Message node has no receiver: {nid}")
            receiver = succs[0]
            base = avg_message_comm_time(problem, ref.graph, ref.name)
            val = base + pg(receiver)
        else:
            raise SchedulingError(f"Unsupported node kind in priority: {ref.kind}")
        cache[nid] = float(val)
        return cache[nid]

    for nid in workload.nodes:
        pg(nid)
    return cache
