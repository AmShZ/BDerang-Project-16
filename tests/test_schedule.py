from rt_ea_scheduler.io import load_problem
from rt_ea_scheduler.priority import compute_priorities
from rt_ea_scheduler.schedule import schedule_initial
from rt_ea_scheduler.workload import expand_workload


def _no_overlap(intervals):
    intervals = sorted(intervals, key=lambda x: x[0])
    for (s0, f0, _), (s1, f1, _) in zip(intervals, intervals[1:]):
        if f0 > s1 + 1e-9:
            return False
    return True


def test_initial_schedule_has_no_resource_overlap():
    problem = load_problem("examples/small.yaml")
    workload = expand_workload(problem)
    pr = compute_priorities(problem, workload)
    sch = schedule_initial(problem, workload, pr)

    for pid, intervals in sch.proc_intervals.items():
        assert _no_overlap(intervals)

    for bid, intervals in sch.bus_intervals.items():
        assert _no_overlap(intervals)
