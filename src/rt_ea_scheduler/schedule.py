from __future__ import annotations

import heapq
from typing import Dict, List, Tuple

from .errors import SchedulingError
from .model import Assignment, ExpandedWorkload, Schedule
from .timing import message_comm_time, task_exec_time


def _earliest_start(intervals: List[Tuple[float, float, str]], ready: float, duration: float) -> float:
    if not intervals:
        return float(ready)
    t = float(ready)
    for s, f, _ in sorted(intervals, key=lambda x: x[0]):
        if t + duration <= s:
            return t
        if t < f:
            t = f
    return t


def _insert_interval(intervals: List[Tuple[float, float, str]], start: float, finish: float, nid: str) -> None:
    intervals.append((float(start), float(finish), nid))
    intervals.sort(key=lambda x: x[0])


def schedule_initial(problem, workload: ExpandedWorkload, priority: Dict[str, float]) -> Schedule:
    proc_ids = sorted(problem.system.processors.keys())
    bus_ids = sorted(problem.system.buses.keys())

    start: Dict[str, float] = {}
    finish: Dict[str, float] = {}
    assignment: Dict[str, Assignment] = {}

    proc_intervals: Dict[str, List[Tuple[float, float, str]]] = {p: [] for p in proc_ids}
    bus_intervals: Dict[str, List[Tuple[float, float, str]]] = {b: [] for b in bus_ids}

    remaining_preds: Dict[str, int] = {nid: len(workload.predecessors.get(nid, [])) for nid in workload.nodes}
    heap: List[Tuple[float, str]] = []
    for nid, c in remaining_preds.items():
        if c == 0:
            heapq.heappush(heap, (-float(priority[nid]), nid))

    scheduled = set()

    while heap:
        _, nid = heapq.heappop(heap)
        if nid in scheduled:
            continue
        ref = workload.nodes[nid]
        if ref.kind == "task":
            g = problem.graphs[ref.graph]
            arrival = (ref.instance - 1) * g.period
            preds = workload.predecessors.get(nid, [])
            ready = float(arrival)
            for p in preds:
                ready = max(ready, float(finish[p]))
            best = None
            for pid in proc_ids:
                dur = task_exec_time(problem, ref.graph, ref.name, pid, 1)
                s = _earliest_start(proc_intervals[pid], ready, dur)
                f = s + dur
                cand = (f, s, pid, dur)
                if best is None or cand < best:
                    best = cand
            if best is None:
                raise SchedulingError("No processor available")
            f, s, pid, _ = best
            start[nid] = float(s)
            finish[nid] = float(f)
            assignment[nid] = Assignment(resource=pid, level=1)
            _insert_interval(proc_intervals[pid], s, f, nid)

        elif ref.kind == "message":
            preds = workload.predecessors.get(nid, [])
            if not preds:
                raise SchedulingError(f"Message has no producer: {nid}")
            producer = preds[0]
            ready = float(finish[producer])
            best = None
            for bid in bus_ids:
                dur = message_comm_time(problem, ref.graph, ref.name, bid)
                s = _earliest_start(bus_intervals[bid], ready, dur)
                f = s + dur
                cand = (f, s, bid, dur)
                if best is None or cand < best:
                    best = cand
            if best is None:
                raise SchedulingError("No bus available")
            f, s, bid, _ = best
            start[nid] = float(s)
            finish[nid] = float(f)
            assignment[nid] = Assignment(resource=bid, level=None)
            _insert_interval(bus_intervals[bid], s, f, nid)
        else:
            raise SchedulingError(f"Unsupported node kind in scheduling: {ref.kind}")

        scheduled.add(nid)
        for succ in workload.successors.get(nid, []):
            remaining_preds[succ] -= 1
            if remaining_preds[succ] == 0:
                heapq.heappush(heap, (-float(priority[succ]), succ))

    if len(scheduled) != len(workload.nodes):
        missing = sorted(set(workload.nodes) - scheduled)
        raise SchedulingError(f"Not all nodes scheduled, missing: {missing[:10]}")

    return Schedule(
        start=start,
        finish=finish,
        assignment=assignment,
        proc_intervals=proc_intervals,
        bus_intervals=bus_intervals,
    )
