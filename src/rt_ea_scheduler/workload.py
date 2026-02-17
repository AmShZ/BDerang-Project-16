from __future__ import annotations

from typing import Dict, List, Tuple

from .model import ExpandedWorkload, NodeRef, ProblemSpec, message_node_id, task_node_id


def expand_workload(problem: ProblemSpec) -> ExpandedWorkload:
    nodes: Dict[str, NodeRef] = {}
    predecessors: Dict[str, List[str]] = {}
    successors: Dict[str, List[str]] = {}
    sink_tasks: Dict[Tuple[str, int], List[str]] = {}
    source_tasks: Dict[Tuple[str, int], List[str]] = {}

    def add_node(nid: str, ref: NodeRef) -> None:
        nodes[nid] = ref
        predecessors.setdefault(nid, [])
        successors.setdefault(nid, [])

    def add_edge(u: str, v: str) -> None:
        successors.setdefault(u, []).append(v)
        predecessors.setdefault(v, []).append(u)

    for gid, graph in problem.graphs.items():
        for q in range(1, graph.instances + 1):
            key = (gid, q)
            for tid in graph.tasks:
                nid = task_node_id(gid, q, tid)
                add_node(nid, NodeRef(kind="task", graph=gid, instance=q, name=tid))
            for mid, msg in graph.messages.items():
                mnid = message_node_id(gid, q, mid)
                add_node(mnid, NodeRef(kind="message", graph=gid, instance=q, name=mid))
                src = task_node_id(gid, q, msg.src)
                dst = task_node_id(gid, q, msg.dst)
                add_edge(src, mnid)
                add_edge(mnid, dst)

            stasks: List[str] = []
            itasks: List[str] = [task_node_id(gid, q, tid) for tid in graph.tasks]
            for t in itasks:
                incoming = predecessors.get(t, [])
                if not incoming:
                    stasks.append(t)
            source_tasks[key] = sorted(stasks)

            sinks: List[str] = []
            for t in itasks:
                outgoing = successors.get(t, [])
                if not outgoing:
                    sinks.append(t)
            sink_tasks[key] = sorted(sinks)

    for nid in list(nodes):
        predecessors.setdefault(nid, [])
        successors.setdefault(nid, [])

    return ExpandedWorkload(
        nodes=nodes,
        predecessors={k: list(v) for k, v in predecessors.items()},
        successors={k: list(v) for k, v in successors.items()},
        sink_tasks=sink_tasks,
        source_tasks=source_tasks,
    )
