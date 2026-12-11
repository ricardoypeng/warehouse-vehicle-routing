# Shared algorithm protocols and development

[简体中文](../../docs_zh/algorithms/common.md)

[Algorithm index](README.md). The individual algorithm pages describe their implementations, parameters, and limitations.

See the [contracts](../../framework/backend/contracts.py), [AlgorithmSpec](../../algorithms/spec.py) for declarations, and [Registry](../../framework/registry.py) for discovery and self-checks.

## Organization and discovery

Add plugins under their category in [algorithms](../../algorithms/). A plugin can be a Python file or a directory containing `__init__.py`. The entry point exports an `ALGORITHMS` list. A package is probed as a single plugin. Prefix implementation files and subdirectories with underscores to prevent separate discovery. Factories named in `ALGORITHMS` must be importable from the package module, for example by re-exporting them from `__init__.py`. The reference template `example.py` is skipped even if explicitly named. It is excluded from imports, self-checks, and selection. Discovery scans files and packages immediately under each category. It imports and exercises each candidate in a spawn subprocess with a default 10-second budget per module. Exceptions, missing returns, illegal plans, lack of progress, and timeouts exclude a module. Plugins with a duplicate category and ID are both excluded.

The kernel currently invokes assignment and planning categories. A new category needs its own kernel call site and execution semantics.

Factories receive the keyword arguments `backend` and `options`. Each world creates its own algorithm instances. Keep world-specific state on the instance, outside module-level mutable variables.

## Reference templates

The [assignment template](../../algorithms/assignment/example.py) and [planning template](../../algorithms/planning/example.py) document their interfaces, parameter declarations, inputs, and outputs. Copy the appropriate template to a differently named module in the same category and update the class name, algorithm ID, and implementation.

## Task assignment

```python
from algorithms.spec import AlgorithmSpec
from framework.backend.contracts import Algorithm, AssignmentUpdates
from framework.backend.domain import TaskState

class MyAllocator(Algorithm):
    def assign(self, world):
        cars = [v for v in world.vehicles.values() if v.available]
        tasks = [t for t in world.tasks.values() if t.state == TaskState.PENDING]
        return AssignmentUpdates({v.id: t.id for v, t in zip(cars, tasks)})

ALGORITHMS = [AlgorithmSpec('assignment', 'my_allocator', 'My allocator', 'MyAllocator')]
```

Return a mapping from vehicle ID to task ID. The kernel checks vehicle eligibility, task release, and uniqueness on both sides. Any validation failure prevents the whole batch from being committed. Assignment preemption is unsupported.

## Updating movement plans

```python
from algorithms.spec import AlgorithmSpec
from algorithms.common import path
from framework.backend.contracts import Algorithm, PlanUpdates
from framework.backend.domain import MovementPlan, ExecutionState

class MyPlanner(Algorithm):
    def update(self, world):
        updates = {}
        active = (ExecutionState.TO_PICKUP, ExecutionState.TO_DROPOFF,
                  ExecutionState.RETURNING)
        for car in world.vehicles.values():
            if car.cell is not None and car.goal is not None:
                if car.execution_state in active and not car.plan:
                    updates[car.id] = MovementPlan(path(car.cell, car.goal))
        return PlanUpdates(updates)

ALGORITHMS = [AlgorithmSpec('planning', 'my_planner', 'My planner', 'MyPlanner')]
```

A new plan replaces the remaining steps, an empty plan clears them, and an omitted vehicle keeps its current plan. A plan is data, and the vehicle executes the head of its queue. The snapshot exposes waiting time, existing plans, occupancy, `last_results`, and each vehicle's structured `movement_state`. Prefer that kernel-written state over parsing reason strings.

`PlanUpdates` accepts optional `claim_scores: dict[int, float]`, with a complete arbitration score per vehicle. A planner can read wait ticks, junction position, and other state from the snapshot, apply its own feature weights, and submit the full score. The kernel compares submitted scores directly. Vehicles without a submitted score use the kernel's default wait and position formula. Scores must be finite and refer to existing vehicles.

Algorithms can maintain shared vehicle reservations and learned models within their own instance. Actual positions, occupancy, and task associations remain under kernel control. Use `self.backend` for compute to keep the plugin interface independent of CPU or CUDA selection. When tensor computation is needed, `self.backend.tensor_entry()` supplies the runtime and device. The algorithm owns routing, fallback, and state.

## Checks

### Startup self-check

```shell
python -B main.py algorithms
python -B main.py self-test
```

The CPU self-check runs the plugin with a reference counterpart on a small map with two vehicles, four tasks, and up to 300 ticks. It checks calls, return values, plan legality, consistency, and completion. The backend detects CUDA support. Tests compare CPU and CUDA trajectories when CUDA is available and use a CPU control otherwise. This scenario has limited coverage of large-map performance and deadlock behavior.

### Runtime isolation

Plugins run in the [world worker process](../../framework/process_engine.py), which is terminated after 30 seconds without a completed tick by default. The 10-second startup import and scenario budget is independent. Plugins can pass startup and still time out in a full scenario. Recovery requires terminating and reaping the worker process.

## Configurable parameters

Declare `ParameterSpec` entries in `AlgorithmSpec.parameters`, including the name, display label, type, default, description, numeric range, and allowed values as applicable. Supported types are `int`, `float`, `bool`, and `str`. Both reference templates illustrate declarations. The algorithm catalog exposes this metadata, and the frontend uses it to render controls or an empty state.

Pass algorithm settings in `assignment_options` and `planning_options` when creating a world. Missing keys use defaults and unknown names are ignored. Wrong types, non-finite numbers, out-of-range values, and unsupported choices fall back to the declared default for that key. Valid fields are retained. Algorithms read validated settings through `self.options`. Learned model state stays on each instance.

```json
{
  "planning": "matrix_routes",
  "planning_options": {
    "candidate_count": 6,
    "replan_wait": 3,
    "diversity_penalty": 1.0,
    "distance_weight": 1.0,
    "occupancy_weight": 0.25
  }
}
```

See [MatrixRoutes](planning/matrix_routes.md) for these parameters.

The frontend keeps separate drafts when switching algorithms and displays both default and effective values. Apply the configuration or reset to create a new scenario with the edits. The full JSON editor and CLI configuration use the same fields. Batch results record each job's effective parameters.

### CLI parameter overrides

Both `run` and `batch` accept repeatable `--planning-param NAME=VALUE` and `--assignment-param NAME=VALUE` arguments. The same parameter metadata validates these values before they enter the algorithm instance.

```shell
python -B main.py run --planning matrix_routes --planning-param distance_weight=2.5 --planning-param occupancy_weight=12 --planning-param candidate_count=6
python -B main.py batch --planning matrix_routes --planning-param occupancy_weight=6 --seeds 0 1 2 --workers 3
```

`--config` also reads files containing `assignment_options` and `planning_options`. Explicit CLI values override the corresponding keys, while unspecified keys retain the file value or the algorithm default. Repeated keys use the last value. Numbers and booleans parse as JSON types and plain text as strings. The declared type and range govern validation. Invalid values fall back to defaults.

The `algorithms` command exposes each selectable algorithm and its parameter names, defaults, and ranges for headless scripts. Each run records the complete effective parameters for reproducibility.

### Fallback and effective values

Unknown parameter names are ignored. Known parameters with an invalid type, non-finite value, out-of-range value, or unsupported option fall back to their defaults. Input handling leaves misspelled names unmatched and keeps numeric strings as strings.

CLI output groups `parameters` by category with the `algorithm`, complete `effective` values, and `adjustments`. Each adjustment includes the parameter name, a textual representation of the input, a reason, and an `ignored`, `default`, or `defaults` action. Fallback records include the actual default. The run-directory report, batch summary, job results, and API creation response use the same structure. The frontend shows adjustments and updates its controls to the effective values.

Invalid developer declarations, such as a bad type or default, fail plugin self-checks. An invalid parameter container at the lower-level normalization interface produces a `defaults` action with the full default object as `effective`. The `default` action applies to one field. HTTP and CLI validate that parameter containers are objects before normalization.

## Plan limits and progress

The [resource setting](../../config/resources.py) `MAX_PLAN_STEPS` limits each submitted vehicle plan to 50,000 steps by default. The kernel validates state, length, canonical Cell identity, and adjacent moves before committing a whole batch.

Partial routes, waits on the same cell, and legal repeated cells are allowed. The algorithm is responsible for progressing toward the goal. A vehicle can circle indefinitely with successful movement and regular tick heartbeats. `stalled_ticks` measures the lack of movement, and the worker timeout measures the lack of completed ticks. Run and batch enforce a tick budget, while HTTP clients decide how many steps to request.

The shared `path` function counts entered cells in \(g\) and adds penalties only to heuristic \(h\). Penalties, `penalties_scale`, `heuristic_scale`, and values from the optional `distance` callback are checked for finite nonnegative values before search or use, with `+inf` from `distance` indicating an unreachable target. Unreachable targets raise an error. Optional `heuristic_penalties` are added separately to \(h\) for plugins or ablations. Built-in planners leave them unused. Nonzero penalties yield a feasible route under a biased heuristic, without guarantees of minimum steps or minimum penalty-weighted cost. The `distance` estimate must be admissible for shortest-path guarantees.
