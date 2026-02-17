# Real-time, Energy-Aware Scheduling for Multiple Task Graphs on Heterogeneous Systems

This repository implements a three-phase scheduler for **multiple periodic DAG task-graphs** on a **heterogeneous multiprocessor + shared-bus** platform, with a final **DVFS-based energy reduction** step.

## What is scheduled

- **Task nodes** run non-preemptively on processors.
- **Message nodes** (communications) run non-preemptively on buses.
- Each application graph `g` has:
  - a **period** `D_g`
  - a number of **instances** `I_g` inside a hyper-period
  - an instance index `q ∈ {1..I_g}` with **arrival time** `(q-1) * D_g` and (assumed) **deadline** `q * D_g`.

## Algorithm overview

### Phase 1: Priority (Rank) generation

A numeric priority `PG(node)` is computed bottom-up on the DAG:

- **Sink tasks** (no outgoing messages):

`PG(T_i^{gq}) = avg_exec_time(T_i^g) + (I_g - q) * D_g`

- **Other tasks**:

`PG(T_i^{gq}) = avg_exec_time(T_i^g) + max_{M ∈ succ(T_i^{gq})} PG(M)`

- **Messages**:

`PG(M_k^{gq}) = avg_comm_time(M_k^g) + PG(receiver_task)`

This biases toward critical-path nodes and older instances.

### Phase 2: Task + message scheduling (initial schedule)

A priority-driven list scheduler assigns each ready node to the resource that minimizes its **earliest finish time**:

- For tasks: choose the processor with minimum `EEFT = EEST + exec_time(level=1)`.
- For messages: choose the bus with minimum `EEFT = EEST + comm_time`.

This implementation uses **insertion-based placement** on each resource (it can place nodes into idle gaps), which prevents a future-arrival instance from “blocking” earlier work.

### Phase 3: DVFS (energy reduction)

After the initial schedule, tasks are slowed down by lowering their DVFS level when slack exists.

- Slack is computed as:

`slack(T) = ALAP(T) - S(T)`

Where `ALAP` is computed by a reverse pass on a constraint DAG that includes:
- precedence edges (task → message → task)
- resource-order edges (to preserve non-overlap on each processor/bus)
- instance deadline nodes.

Candidate DVFS moves are ranked by:

`cost = (energy_saved) / (extra_time)`

The algorithm greedily applies the best feasible move and repeats until no further reductions are possible without violating deadlines.

## Install

Python 3.10+ is required.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e .
```

## Run

```bash
rt-ea-scheduler run examples/small.yaml
```

To export JSON:

```bash
rt-ea-scheduler run examples/small.yaml --format json --output schedule.json
```

To disable DVFS (only Phases 1–2):

```bash
rt-ea-scheduler run examples/small.yaml --no-dvfs
```

## Input format (YAML)

Minimal schema:

```yaml
system:
  processors:
    - id: P0
      dvfs_levels: [1.0, 0.8, 0.6]
      power_factors: [1.0, 0.7, 0.5]   # optional; if omitted, power ~ (freq)^3
    - id: P1
      dvfs_levels: [1.0, 0.75]
  buses:
    - id: B0
    - id: B1

graphs:
  - id: G0
    period: 50
    instances: 3
    tasks:
      - id: T0
        wcet:
          P0: 10
          P1: 14
      - id: T1
        wcet:
          P0: 6
          P1: 7
    messages:
      - id: M0
        from: T0
        to: T1
        comm:
          B0: 3
          B1: 2
```

Notes:
- `wcet` is the execution time at max frequency (`dvfs_levels[0]`) for each processor.
- Message `comm` is the communication time for each bus.
- `power_factors` is optional. If not provided, a default cubic scaling is used.

## Output

The CLI prints:
- makespan
- energy (tasks) before/after DVFS
- deadline violations (if any)
- a schedule table with: start, finish, duration, type, node-id, resource, dvfs level

The JSON output contains all schedule entries and DVFS changes.

## Tests

```bash
pip install -e .[dev]
pytest
```

## License

MIT
