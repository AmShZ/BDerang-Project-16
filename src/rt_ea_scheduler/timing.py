from __future__ import annotations

from statistics import fmean

from .model import ProblemSpec


def task_exec_time(problem: ProblemSpec, graph: str, task: str, proc: str, level: int) -> float:
    g = problem.graphs[graph]
    t = g.tasks[task]
    p = problem.system.processors[proc]
    if level < 1 or level > len(p.freq_factors):
        raise ValueError("Invalid DVFS level")
    base = t.wcet[proc]
    f = p.freq_factors[level - 1]
    return float(base) / float(f)


def task_energy(problem: ProblemSpec, graph: str, task: str, proc: str, level: int) -> float:
    p = problem.system.processors[proc]
    e = task_exec_time(problem, graph, task, proc, level)
    power = p.power_factors[level - 1]
    return float(e) * float(power)


def message_comm_time(problem: ProblemSpec, graph: str, msg: str, bus: str) -> float:
    g = problem.graphs[graph]
    m = g.messages[msg]
    return float(m.comm[bus])


def avg_task_exec_time_level1(problem: ProblemSpec, graph: str, task: str) -> float:
    proc_ids = sorted(problem.system.processors.keys())
    times = [task_exec_time(problem, graph, task, p, 1) for p in proc_ids]
    return float(fmean(times))


def avg_message_comm_time(problem: ProblemSpec, graph: str, msg: str) -> float:
    bus_ids = sorted(problem.system.buses.keys())
    times = [message_comm_time(problem, graph, msg, b) for b in bus_ids]
    return float(fmean(times))
