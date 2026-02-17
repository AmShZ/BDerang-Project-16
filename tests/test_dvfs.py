from rt_ea_scheduler.analysis import check_deadlines
from rt_ea_scheduler.dvfs import optimize_dvfs
from rt_ea_scheduler.io import load_problem
from rt_ea_scheduler.priority import compute_priorities
from rt_ea_scheduler.schedule import schedule_initial
from rt_ea_scheduler.workload import expand_workload


def test_dvfs_reduces_or_keeps_energy_and_keeps_deadlines():
    problem = load_problem("examples/small.yaml")
    workload = expand_workload(problem)
    pr = compute_priorities(problem, workload)
    initial = schedule_initial(problem, workload, pr)
    final, report = optimize_dvfs(problem, workload, initial)

    assert not check_deadlines(problem, workload, final)
    assert report.energy_after <= report.energy_before + 1e-9
