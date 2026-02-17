from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Literal, Optional, Tuple


NodeKind = Literal["task", "message", "finish"]


@dataclass(frozen=True)
class Processor:
    id: str
    freq_factors: List[float]
    power_factors: List[float]


@dataclass(frozen=True)
class Bus:
    id: str


@dataclass(frozen=True)
class TaskSpec:
    id: str
    wcet: Dict[str, float]


@dataclass(frozen=True)
class MessageSpec:
    id: str
    src: str
    dst: str
    comm: Dict[str, float]


@dataclass(frozen=True)
class GraphSpec:
    id: str
    period: float
    instances: int
    tasks: Dict[str, TaskSpec]
    messages: Dict[str, MessageSpec]


@dataclass(frozen=True)
class SystemSpec:
    processors: Dict[str, Processor]
    buses: Dict[str, Bus]


@dataclass(frozen=True)
class ProblemSpec:
    system: SystemSpec
    graphs: Dict[str, GraphSpec]


@dataclass(frozen=True)
class NodeRef:
    kind: NodeKind
    graph: str
    instance: int
    name: str


@dataclass
class ExpandedWorkload:
    nodes: Dict[str, NodeRef]
    predecessors: Dict[str, List[str]]
    successors: Dict[str, List[str]]
    sink_tasks: Dict[Tuple[str, int], List[str]]
    source_tasks: Dict[Tuple[str, int], List[str]]


@dataclass(frozen=True)
class Assignment:
    resource: str
    level: Optional[int]


@dataclass
class Schedule:
    start: Dict[str, float]
    finish: Dict[str, float]
    assignment: Dict[str, Assignment]
    proc_intervals: Dict[str, List[Tuple[float, float, str]]]
    bus_intervals: Dict[str, List[Tuple[float, float, str]]]


def task_node_id(graph: str, instance: int, task: str) -> str:
    return f"{graph}:{instance}:T:{task}"


def message_node_id(graph: str, instance: int, msg: str) -> str:
    return f"{graph}:{instance}:M:{msg}"


def finish_node_id(graph: str, instance: int) -> str:
    return f"{graph}:{instance}:F:FINISH"
