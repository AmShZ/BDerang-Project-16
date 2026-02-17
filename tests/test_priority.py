import pytest

from rt_ea_scheduler.io import load_problem
from rt_ea_scheduler.priority import compute_priorities
from rt_ea_scheduler.workload import expand_workload
from rt_ea_scheduler.model import task_node_id


def test_sink_priority_biases_older_instances():
    problem = load_problem("examples/small.yaml")
    workload = expand_workload(problem)
    pr = compute_priorities(problem, workload)

    g = problem.graphs["G0"]
    t1_q1 = task_node_id("G0", 1, "T1")
    t1_q2 = task_node_id("G0", 2, "T1")

    diff = pr[t1_q1] - pr[t1_q2]
    assert diff == pytest.approx(g.period)
