from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

from .analysis import check_deadlines, compute_alap
from .evaluation import resource_orders_from_intervals, resimulate
from .model import Assignment, ExpandedWorkload, Schedule
from .timing import task_energy, task_exec_time


@dataclass(frozen=True)
class DVFSChange:
    node: str
    old_level: int
    new_level: int
    delta_time: float
    delta_energy: float
    score: float


@dataclass(frozen=True)
class DVFSReport:
    energy_before: float
    energy_after: float
    changes: List[DVFSChange]


def total_task_energy(problem, workload: ExpandedWorkload, schedule: Schedule) -> float:
    total = 0.0
    for nid, ref in workload.nodes.items():
        if ref.kind != "task":
            continue
        a = schedule.assignment[nid]
        if a.level is None:
            continue
        total += task_energy(problem, ref.graph, ref.name, a.resource, a.level)
    return float(total)


def optimize_dvfs(problem, workload: ExpandedWorkload, initial: Schedule) -> Tuple[Schedule, DVFSReport]:
    proc_order, bus_order = resource_orders_from_intervals(initial)

    assignment: Dict[str, Assignment] = dict(initial.assignment)
    base_schedule = resimulate(problem, workload, assignment, proc_order, bus_order)
    energy_before = total_task_energy(problem, workload, base_schedule)

    changes: List[DVFSChange] = []

    while True:
        schedule = resimulate(problem, workload, assignment, proc_order, bus_order)
        violations = check_deadlines(problem, workload, schedule)
        if violations:
            break

        alap = compute_alap(problem, workload, schedule, proc_order, bus_order)
        slack: Dict[str, float] = {}
        for nid, a in alap.items():
            slack[nid] = float(a) - float(schedule.start[nid])

        actions: List[Tuple[float, str, int, DVFSChange]] = []

        for nid, ref in workload.nodes.items():
            if ref.kind != "task":
                continue
            a = assignment[nid]
            if a.level is None:
                continue
            pid = a.resource
            curr = a.level
            max_level = len(problem.system.processors[pid].freq_factors)
            if curr >= max_level:
                continue

            for target in (curr + 1, max_level):
                if target <= curr or target > max_level:
                    continue
                t0 = task_exec_time(problem, ref.graph, ref.name, pid, curr)
                t1 = task_exec_time(problem, ref.graph, ref.name, pid, target)
                dt = float(t1) - float(t0)
                if dt <= 0:
                    continue
                if dt > float(slack.get(nid, 0.0)) + 1e-9:
                    continue
                e0 = task_energy(problem, ref.graph, ref.name, pid, curr)
                e1 = task_energy(problem, ref.graph, ref.name, pid, target)
                de = float(e0) - float(e1)
                if de <= 0:
                    continue
                score = de / dt
                change = DVFSChange(
                    node=nid,
                    old_level=curr,
                    new_level=target,
                    delta_time=dt,
                    delta_energy=de,
                    score=score,
                )
                actions.append((-score, nid, target, change))

        actions.sort()

        applied = False
        for _, nid, target, change in actions:
            old = assignment[nid]
            assignment[nid] = Assignment(resource=old.resource, level=target)
            trial = resimulate(problem, workload, assignment, proc_order, bus_order)
            if not check_deadlines(problem, workload, trial):
                changes.append(change)
                applied = True
                break
            assignment[nid] = old

        if not applied:
            break

    final_schedule = resimulate(problem, workload, assignment, proc_order, bus_order)
    energy_after = total_task_energy(problem, workload, final_schedule)
    return final_schedule, DVFSReport(energy_before=energy_before, energy_after=energy_after, changes=changes)
