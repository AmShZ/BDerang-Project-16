from __future__ import annotations

from collections import deque
from math import inf
from typing import Dict, List, Tuple

from .errors import SchedulingError
from .model import ExpandedWorkload, NodeRef, Schedule, finish_node_id
from .timing import message_comm_time, task_exec_time


def check_deadlines(problem, workload: ExpandedWorkload, schedule: Schedule) -> List[Tuple[str, float, float]]:
    violations: List[Tuple[str, float, float]] = []
    for (gid, q), sinks in workload.sink_tasks.items():
        deadline = q * problem.graphs[gid].period
        for t in sinks:
            ft = schedule.finish.get(t)
            if ft is None:
                continue
            if ft > deadline + 1e-9:
                violations.append((t, float(ft), float(deadline)))
    violations.sort(key=lambda x: x[1], reverse=True)
    return violations


def compute_alap(
    problem,
    workload: ExpandedWorkload,
    schedule: Schedule,
    proc_order: Dict[str, List[str]],
    bus_order: Dict[str, List[str]],
) -> Dict[str, float]:
    nodes: Dict[str, NodeRef] = dict(workload.nodes)
    preds: Dict[str, List[str]] = {nid: list(workload.predecessors.get(nid, [])) for nid in workload.nodes}
    succs: Dict[str, List[str]] = {nid: list(workload.successors.get(nid, [])) for nid in workload.nodes}

    def add_node(nid: str, ref: NodeRef) -> None:
        nodes[nid] = ref
        preds.setdefault(nid, [])
        succs.setdefault(nid, [])

    def add_edge(u: str, v: str) -> None:
        succs.setdefault(u, []).append(v)
        preds.setdefault(v, []).append(u)

    for pid, order in proc_order.items():
        for a, b in zip(order, order[1:]):
            add_edge(a, b)

    for bid, order in bus_order.items():
        for a, b in zip(order, order[1:]):
            add_edge(a, b)

    finish_nodes: List[str] = []
    for (gid, q), sinks in workload.sink_tasks.items():
        fn = finish_node_id(gid, q)
        add_node(fn, NodeRef(kind="finish", graph=gid, instance=q, name="FINISH"))
        finish_nodes.append(fn)
        for t in sinks:
            add_edge(t, fn)

    indeg: Dict[str, int] = {nid: len(preds.get(nid, [])) for nid in nodes}
    q = deque([nid for nid, d in indeg.items() if d == 0])
    topo: List[str] = []
    while q:
        nid = q.popleft()
        topo.append(nid)
        for v in succs.get(nid, []):
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)

    if len(topo) != len(nodes):
        raise SchedulingError("Constraint graph has a cycle")

    def duration(nid: str) -> float:
        ref = nodes[nid]
        if ref.kind == "finish":
            return 0.0
        a = schedule.assignment[nid]
        if ref.kind == "task":
            if a.level is None:
                raise SchedulingError("Task must have a DVFS level")
            return task_exec_time(problem, ref.graph, ref.name, a.resource, a.level)
        if ref.kind == "message":
            return message_comm_time(problem, ref.graph, ref.name, a.resource)
        raise SchedulingError("Unknown node kind")

    latest_start: Dict[str, float] = {nid: inf for nid in nodes}
    for fn in finish_nodes:
        ref = nodes[fn]
        latest_start[fn] = ref.instance * problem.graphs[ref.graph].period

    for nid in reversed(topo):
        ref = nodes[nid]
        if ref.kind == "finish":
            continue
        s = succs.get(nid, [])
        if not s:
            continue
        lf = min(latest_start[v] for v in s)
        latest_start[nid] = float(lf) - float(duration(nid))

    for nid in list(latest_start):
        if latest_start[nid] is inf:
            latest_start[nid] = schedule.start.get(nid, 0.0)

    alap: Dict[str, float] = {}
    for nid, ref in nodes.items():
        if ref.kind == "task":
            alap[nid] = float(latest_start[nid])
    return alap
