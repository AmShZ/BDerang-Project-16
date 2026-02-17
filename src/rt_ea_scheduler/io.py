from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Tuple, Union

import yaml

from .errors import InputError
from .model import Bus, GraphSpec, MessageSpec, ProblemSpec, Processor, SystemSpec, TaskSpec


Number = Union[int, float]


def load_problem(path: str | Path) -> ProblemSpec:
    p = Path(path)
    if not p.exists():
        raise InputError(f"Input file not found: {p}")
    raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise InputError("Root of YAML must be a mapping")
    system = _parse_system(raw.get("system"))
    graphs = _parse_graphs(raw.get("graphs"), system)
    return ProblemSpec(system=system, graphs=graphs)


def dump_problem(problem: ProblemSpec) -> Dict[str, Any]:
    return {
        "system": {
            "processors": [asdict(problem.system.processors[k]) for k in sorted(problem.system.processors)],
            "buses": [asdict(problem.system.buses[k]) for k in sorted(problem.system.buses)],
        },
        "graphs": [asdict(problem.graphs[k]) for k in sorted(problem.graphs)],
    }


def _parse_system(raw: Any) -> SystemSpec:
    if not isinstance(raw, dict):
        raise InputError("system must be a mapping")
    processors_raw = raw.get("processors")
    buses_raw = raw.get("buses")
    if not isinstance(processors_raw, list) or not processors_raw:
        raise InputError("system.processors must be a non-empty list")
    if not isinstance(buses_raw, list) or not buses_raw:
        raise InputError("system.buses must be a non-empty list")

    processors: Dict[str, Processor] = {}
    for item in processors_raw:
        if not isinstance(item, dict):
            raise InputError("Each processor must be a mapping")
        pid = _require_str(item.get("id"), "processor.id")
        dvfs = item.get("dvfs_levels")
        if not isinstance(dvfs, list) or not dvfs:
            raise InputError(f"processor {pid}: dvfs_levels must be a non-empty list of numbers")
        freq_factors = [_require_pos_number(x, f"processor {pid}: dvfs_levels") for x in dvfs]
        power = item.get("power_factors")
        if power is None:
            power_factors = [float(f) ** 3 for f in freq_factors]
        else:
            if not isinstance(power, list) or len(power) != len(freq_factors):
                raise InputError(f"processor {pid}: power_factors must be a list with same length as dvfs_levels")
            power_factors = [_require_pos_number(x, f"processor {pid}: power_factors") for x in power]
        if pid in processors:
            raise InputError(f"Duplicate processor id: {pid}")
        processors[pid] = Processor(id=pid, freq_factors=freq_factors, power_factors=power_factors)

    buses: Dict[str, Bus] = {}
    for item in buses_raw:
        if not isinstance(item, dict):
            raise InputError("Each bus must be a mapping")
        bid = _require_str(item.get("id"), "bus.id")
        if bid in buses:
            raise InputError(f"Duplicate bus id: {bid}")
        buses[bid] = Bus(id=bid)

    return SystemSpec(processors=processors, buses=buses)


def _parse_graphs(raw: Any, system: SystemSpec) -> Dict[str, GraphSpec]:
    if not isinstance(raw, list) or not raw:
        raise InputError("graphs must be a non-empty list")
    graphs: Dict[str, GraphSpec] = {}
    for g in raw:
        if not isinstance(g, dict):
            raise InputError("Each graph must be a mapping")
        gid = _require_str(g.get("id"), "graph.id")
        if gid in graphs:
            raise InputError(f"Duplicate graph id: {gid}")
        period = float(_require_pos_number(g.get("period"), f"graph {gid}: period"))
        instances = int(_require_pos_int(g.get("instances"), f"graph {gid}: instances"))
        tasks = _parse_tasks(g.get("tasks"), gid, system)
        messages = _parse_messages(g.get("messages"), gid, system, tasks)
        graphs[gid] = GraphSpec(id=gid, period=period, instances=instances, tasks=tasks, messages=messages)
    return graphs


def _parse_tasks(raw: Any, gid: str, system: SystemSpec) -> Dict[str, TaskSpec]:
    if not isinstance(raw, list) or not raw:
        raise InputError(f"graph {gid}: tasks must be a non-empty list")
    tasks: Dict[str, TaskSpec] = {}
    proc_ids = set(system.processors.keys())
    for t in raw:
        if not isinstance(t, dict):
            raise InputError(f"graph {gid}: each task must be a mapping")
        tid = _require_str(t.get("id"), f"graph {gid}: task.id")
        if tid in tasks:
            raise InputError(f"graph {gid}: duplicate task id: {tid}")
        wcet_raw = t.get("wcet")
        wcet = _expand_number_or_map(wcet_raw, f"graph {gid}: task {tid}: wcet", proc_ids)
        tasks[tid] = TaskSpec(id=tid, wcet={k: float(wcet[k]) for k in sorted(wcet)})
    return tasks


def _parse_messages(raw: Any, gid: str, system: SystemSpec, tasks: Dict[str, TaskSpec]) -> Dict[str, MessageSpec]:
    if raw is None:
        raw_list: List[Any] = []
    elif isinstance(raw, list):
        raw_list = raw
    else:
        raise InputError(f"graph {gid}: messages must be a list")
    messages: Dict[str, MessageSpec] = {}
    bus_ids = set(system.buses.keys())
    for m in raw_list:
        if not isinstance(m, dict):
            raise InputError(f"graph {gid}: each message must be a mapping")
        mid = _require_str(m.get("id"), f"graph {gid}: message.id")
        if mid in messages:
            raise InputError(f"graph {gid}: duplicate message id: {mid}")
        src = _require_str(m.get("from"), f"graph {gid}: message {mid}: from")
        dst = _require_str(m.get("to"), f"graph {gid}: message {mid}: to")
        if src not in tasks:
            raise InputError(f"graph {gid}: message {mid}: unknown from task {src}")
        if dst not in tasks:
            raise InputError(f"graph {gid}: message {mid}: unknown to task {dst}")
        comm_raw = m.get("comm")
        comm = _expand_number_or_map(comm_raw, f"graph {gid}: message {mid}: comm", bus_ids)
        messages[mid] = MessageSpec(id=mid, src=src, dst=dst, comm={k: float(comm[k]) for k in sorted(comm)})
    return messages


def _expand_number_or_map(value: Any, ctx: str, keys: set[str]) -> Dict[str, float]:
    if isinstance(value, (int, float)):
        return {k: float(value) for k in keys}
    if isinstance(value, dict):
        out: Dict[str, float] = {}
        for k in keys:
            if k in value:
                out[k] = float(_require_pos_number(value[k], f"{ctx}[{k}]"))
        missing = [k for k in keys if k not in out]
        if missing:
            raise InputError(f"{ctx}: missing entries for {', '.join(sorted(missing))}")
        return out
    raise InputError(f"{ctx} must be a number or a mapping")


def _require_str(v: Any, ctx: str) -> str:
    if not isinstance(v, str) or not v.strip():
        raise InputError(f"{ctx} must be a non-empty string")
    return v.strip()


def _require_pos_number(v: Any, ctx: str) -> float:
    if not isinstance(v, (int, float)):
        raise InputError(f"{ctx} must be a positive number")
    x = float(v)
    if x <= 0:
        raise InputError(f"{ctx} must be a positive number")
    return x


def _require_pos_int(v: Any, ctx: str) -> int:
    if not isinstance(v, int):
        raise InputError(f"{ctx} must be a positive integer")
    if v <= 0:
        raise InputError(f"{ctx} must be a positive integer")
    return v
