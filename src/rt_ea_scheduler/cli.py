from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

from .analysis import check_deadlines
from .dvfs import DVFSReport, optimize_dvfs, total_task_energy
from .io import load_problem
from .priority import compute_priorities
from .schedule import schedule_initial
from .workload import expand_workload


def main() -> None:
    parser = argparse.ArgumentParser(prog="rt-ea-scheduler")
    sub = parser.add_subparsers(dest="cmd", required=True)

    run_p = sub.add_parser("run")
    run_p.add_argument("input", type=str)
    run_p.add_argument("--no-dvfs", action="store_true")
    run_p.add_argument("--output", type=str, default="")
    run_p.add_argument("--format", choices=["table", "json"], default="table")

    args = parser.parse_args()
    if args.cmd == "run":
        _cmd_run(args)


def _cmd_run(args: argparse.Namespace) -> None:
    problem = load_problem(args.input)
    workload = expand_workload(problem)
    priorities = compute_priorities(problem, workload)
    initial = schedule_initial(problem, workload, priorities)

    if args.no_dvfs:
        schedule = initial
        report = None
    else:
        schedule, report = optimize_dvfs(problem, workload, initial)

    violations = check_deadlines(problem, workload, schedule)

    if args.format == "json":
        out = _schedule_to_json(problem, workload, schedule, report, violations)
        text = json.dumps(out, indent=2, sort_keys=True)
        if args.output:
            Path(args.output).write_text(text + "\n", encoding="utf-8")
        else:
            print(text)
        return

    _print_summary(problem, workload, initial, schedule, report, violations)
    _print_table(problem, workload, schedule)

    if args.output:
        out = _schedule_to_json(problem, workload, schedule, report, violations)
        Path(args.output).write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _print_summary(problem, workload, initial, final, report: DVFSReport | None, violations) -> None:
    n_tasks = sum(1 for r in workload.nodes.values() if r.kind == "task")
    n_msgs = sum(1 for r in workload.nodes.values() if r.kind == "message")
    n_procs = len(problem.system.processors)
    n_buses = len(problem.system.buses)
    makespan = max(final.finish.values()) if final.finish else 0.0
    print(f"Processors: {n_procs} | Buses: {n_buses} | Tasks: {n_tasks} | Messages: {n_msgs}")
    print(f"Makespan: {makespan:.6g}")
    e0 = total_task_energy(problem, workload, initial)
    e1 = total_task_energy(problem, workload, final)
    if report is None:
        print(f"Energy (tasks): {e1:.6g}")
    else:
        print(f"Energy (tasks) before DVFS: {report.energy_before:.6g}")
        print(f"Energy (tasks) after  DVFS: {report.energy_after:.6g}")
        if report.energy_before > 0:
            pct = 100.0 * (report.energy_before - report.energy_after) / report.energy_before
        else:
            pct = 0.0
        print(f"Energy reduction: {pct:.3f}%")
        print(f"DVFS changes applied: {len(report.changes)}")
    if violations:
        print(f"Deadline violations: {len(violations)}")
        for nid, ft, dl in violations[:10]:
            print(f"  {nid} finished {ft:.6g} > deadline {dl:.6g}")
    else:
        print("Deadlines: OK")


def _print_table(problem, workload, schedule) -> None:
    rows: List[List[str]] = []
    for nid, s in schedule.start.items():
        f = schedule.finish[nid]
        ref = workload.nodes[nid]
        a = schedule.assignment[nid]
        if ref.kind == "task":
            level = str(a.level) if a.level is not None else ""
            kind = "TASK"
        else:
            level = ""
            kind = "MSG"
        dur = f - s
        rows.append([f"{s:.6g}", f"{f:.6g}", f"{dur:.6g}", kind, nid, a.resource, level])
    rows.sort(key=lambda r: float(r[0]))
    headers = ["start", "finish", "dur", "type", "node", "resource", "level"]
    widths = [max(len(h), max(len(r[i]) for r in rows) if rows else 0) for i, h in enumerate(headers)]
    line = "  ".join(h.ljust(widths[i]) for i, h in enumerate(headers))
    print("")
    print(line)
    print("  ".join("-" * w for w in widths))
    for r in rows:
        print("  ".join(r[i].ljust(widths[i]) for i in range(len(headers))))


def _schedule_to_json(problem, workload, schedule, report, violations) -> Dict[str, Any]:
    entries: List[Dict[str, Any]] = []
    for nid in schedule.start:
        ref = workload.nodes[nid]
        a = schedule.assignment[nid]
        entries.append(
            {
                "node": nid,
                "kind": ref.kind,
                "graph": ref.graph,
                "instance": ref.instance,
                "name": ref.name,
                "resource": a.resource,
                "level": a.level,
                "start": schedule.start[nid],
                "finish": schedule.finish[nid],
                "duration": schedule.finish[nid] - schedule.start[nid],
            }
        )
    entries.sort(key=lambda e: e["start"])
    out: Dict[str, Any] = {
        "entries": entries,
        "violations": [{"node": n, "finish": ft, "deadline": dl} for n, ft, dl in violations],
    }
    if report is not None:
        out["dvfs"] = {
            "energy_before": report.energy_before,
            "energy_after": report.energy_after,
            "changes": [
                {
                    "node": c.node,
                    "old_level": c.old_level,
                    "new_level": c.new_level,
                    "delta_time": c.delta_time,
                    "delta_energy": c.delta_energy,
                    "score": c.score,
                }
                for c in report.changes
            ],
        }
    return out
