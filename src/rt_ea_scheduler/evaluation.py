from __future__ import annotations

from collections import deque
from typing import Dict, List, Tuple

from .errors import SchedulingError
from .model import Assignment, ExpandedWorkload, Schedule
from .timing import message_comm_time, task_exec_time


def resource_orders_from_intervals(schedule: Schedule) -> Tuple[Dict[str, List[str]], Dict[str, List[str]]]:
    proc_order: Dict[str, List[str]] = {}
    for pid, intervals in schedule.proc_intervals.items():
        proc_order[pid] = [nid for _, _, nid in sorted(intervals, key=lambda x: x[0])]
    bus_order: Dict[str, List[str]] = {}
    for bid, intervals in schedule.bus_intervals.items():
        bus_order[bid] = [nid for _, _, nid in sorted(intervals, key=lambda x: x[0])]
    return proc_order, bus_order


def resimulate(
    problem,
    workload: ExpandedWorkload,
    assignment: Dict[str, Assignment],
    proc_order: Dict[str, List[str]],
    bus_order: Dict[str, List[str]],
) -> Schedule:
    preds: Dict[str, List[str]] = {nid: list(workload.predecessors.get(nid, [])) for nid in workload.nodes}
    succs: Dict[str, List[str]] = {nid: list(workload.successors.get(nid, [])) for nid in workload.nodes}

    def add_edge(u: str, v: str) -> None:
        succs.setdefault(u, []).append(v)
        preds.setdefault(v, []).append(u)

    for pid, order in proc_order.items():
        for a, b in zip(order, order[1:]):
            add_edge(a, b)

    for bid, order in bus_order.items():
        for a, b in zip(order, order[1:]):
            add_edge(a, b)

    indeg: Dict[str, int] = {nid: len(preds.get(nid, [])) for nid in workload.nodes}
    q = deque([nid for nid, d in indeg.items() if d == 0])
    topo: List[str] = []
    while q:
        nid = q.popleft()
        topo.append(nid)
        for v in succs.get(nid, []):
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)

    if len(topo) != len(workload.nodes):
        raise SchedulingError("Constraint graph has a cycle")

    start: Dict[str, float] = {}
    finish: Dict[str, float] = {}
    proc_intervals: Dict[str, List[Tuple[float, float, str]]] = {p: [] for p in sorted(problem.system.processors)}
    bus_intervals: Dict[str, List[Tuple[float, float, str]]] = {b: [] for b in sorted(problem.system.buses)}

    for nid in topo:
        ref = workload.nodes[nid]
        ready = 0.0
        if ref.kind == "task":
            g = problem.graphs[ref.graph]
            ready = (ref.instance - 1) * g.period
        for p in preds.get(nid, []):
            ready = max(ready, float(finish[p]))
        a = assignment[nid]
        if ref.kind == "task":
            if a.level is None:
                raise SchedulingError("Task must have a DVFS level")
            dur = task_exec_time(problem, ref.graph, ref.name, a.resource, a.level)
            s = float(ready)
            f = s + dur
            start[nid] = s
            finish[nid] = f
            proc_intervals[a.resource].append((s, f, nid))
        elif ref.kind == "message":
            dur = message_comm_time(problem, ref.graph, ref.name, a.resource)
            s = float(ready)
            f = s + dur
            start[nid] = s
            finish[nid] = f
            bus_intervals[a.resource].append((s, f, nid))
        else:
            raise SchedulingError(f"Unsupported node kind: {ref.kind}")

    for pid in proc_intervals:
        proc_intervals[pid].sort(key=lambda x: x[0])
    for bid in bus_intervals:
        bus_intervals[bid].sort(key=lambda x: x[0])

    return Schedule(
        start=start,
        finish=finish,
        assignment=assignment,
        proc_intervals=proc_intervals,
        bus_intervals=bus_intervals,
    )
