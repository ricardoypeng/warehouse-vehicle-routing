# Framework architecture and state boundaries

[简体中文](../docs_zh/architecture.md)

See the [domain model](../framework/backend/domain.py), [algorithm contracts](../framework/backend/contracts.py), and [CPU kernel](../framework/backend/cpu/engine.py).

## Entities and references

- `Map` owns the `Cell`, `Road`, and depot objects. Cells reference adjacent cells through read-only `neighbors` and their one-way road through `road`.
- `Vehicle.cell` references the current cell and `Vehicle.current_task` the current task. The task's `assigned_vehicle` references its vehicle.
- `Task.pickup`, `Task.dropoff`, and plan steps use the canonical Cells owned by the world's map.
- `World.occupancy[cell_id]` references the occupying vehicle directly. Occupancy has a single mutable source of truth.
- `MovementPlan` holds a `deque[Cell]`. The head is the next step. An ordinary route omits the current cell, while a head equal to the current cell explicitly waits one tick. Planning and decision logic live outside the plan.
- `Shelf` and `AccessPoint` are static map display entities. A shelf references its cells, and an access point references its parent shelf and the actual road cell. Inventory is outside the simulation.
- The kernel maintains `execution_state` for parked, en route to pickup, loading, en route to drop-off, unloading, idle, and returning stages.

The map structure is frozen and shareable. Each world has independent vehicles, tasks, occupancy, and algorithm state.

## Movement commits

The kernel validates the entire batch of plan updates before installation. Each vehicle receives a separate copy of the proposed step queue.

Each tick executes in this order.

1. Increment the tick, release tasks, validate the allocator's matches, and commit them.
2. Set depot goals for taskless idle vehicles and park vehicles already at the entrance.
3. Record the vehicles already loading or unloading.
4. Pass a read-only snapshot to the planner and collect proposals to replace or clear plans.
5. Read the first step of each vehicle's plan. Vehicles with empty plans wait.
6. Arbitrate in two phases. First, `_settle_free_moves()` accepts uncontested claims on empty cells or cells freed by accepted vehicles, resolving following chains outward from an empty target. Next, compare competing claims using the planner's full `claim_scores`. For vehicles without a score, the kernel uses `junction_wait_weight × consecutive waiting ticks + junction_position_bonus × whether the current cell is a junction`. The planner decides how to score the state it reads, and the kernel compares the numbers directly. Ties go to the first claimant in request order. `Engine` creates requests in vehicle ID order, while a direct `resolve_moves` call uses its input mapping order. The kernel then rejects swaps, propagates blockage from stopped vehicles, releases all approved origins, and writes all approved destinations and vehicle positions.
7. Consume successful movement or explicit wait steps. A rejected move stays at the head of the plan.
8. Decrement service time for vehicles already in service. Other vehicles that reach a goal start service.
9. Dispatch vehicles according to depot queues and intervals. A newly dispatched vehicle moves starting the next tick.
10. Update movement feedback and the consecutive no-movement counter, then check reference and occupancy consistency.

Service completion clears the old plan. A delivered task retains its historical `assigned_vehicle` while the vehicle clears `current_task` and becomes eligible at the next tick. After loading finishes, the planner updates the route to drop-off on the next tick. Zero-duration service transitions immediately on arrival. For a task assigned to a vehicle already at pickup, arrival is recorded at the current assignment tick and loading service can consume time in that tick.

The default map has 29×14 cells, 48 directed roads, 126 access points, and four unlimited corner depots. Directed road capacity totals 216 cells, excluding junctions. Each vehicle may advance one legal directed edge per tick, and each cell holds at most one vehicle. Following chains and legal simultaneous cycles of length at least three are permitted. Two-vehicle swaps are rejected.

## Read-only algorithm input

`WorldView` uses read-only mappings, immutable `VehicleView` and `TaskView` objects, and the static map. Plans are exposed as tuples, and `last_results` contains the previous request, actual movement, and reason for blockage. The per-vehicle `movement_state` contains a structured result for movement, waiting, missing plans, or traffic rejection. Its `is_traffic_blocked` flag covers three traffic rejection states and gives planners a stable way to branch on them.

Actual updates go through `AssignmentUpdates`, `PlanUpdates`, and the kernel. The Python read-only interfaces prevent accidental changes. Plugins still require a trusted code boundary.

## Metrics and completion

A world is finished when all tasks are delivered and every vehicle is parked. Consecutive ticks without movement are counted only for on-map transport vehicles during the move phase. Depot queues, entry, and dispatch do not contribute. The counter resets when no transport vehicles are on the map or at least one moves. This counter alone cannot establish deadlock.

Road occupancy is sampled before movement. If at least one transport vehicle on a road fails to move, the road accrues a congestion tick, including planned waits. Loading or unloading occupies a cell without counting that vehicle as traffic waiting. Initial dispatch queueing is recorded separately from cumulative wait. Subsequent dispatch queues contribute to cumulative wait.

Define the measurement scope for new metrics and capacity criteria. Batch output includes `finished`, completed tasks, ticks, task hash, and the effective backend. Use completion status when comparing execution times.

## CPU and CUDA

The [CPU compute interface](../framework/backend/cpu/compute.py) and [CUDA compute interface](../framework/backend/cuda/compute.py) provide the same scoring operation. Available CUDA runs float64 matrix scoring and falls back to CPU on startup or runtime failure. Status always includes `requested`, `effective`, and `fallback_reason`.

The [compute backend protocol](../framework/backend/contracts.py) specifies validation, scoring, backend information, device metadata, and optional `tensor_entry()`. The kernel and algorithms depend on the protocol, and the factory selects a concrete backend. Implementations need no inheritance from CPUBackend. `tensor_entry()` supplies a runtime and device for algorithm-owned routing and matrix solving. CPU returns `None`. CUDA supplies the entry only on an effective CUDA device. MatrixRoutes creates a default CPU scorer if it has no external backend.

The registry builds a parameter parsing report from the original input and passes it into the engine, preserving reasons for ignored keys and default fallbacks. An engine constructed directly without a report has `parameter_report=None`. The final configuration alone cannot reconstruct the parse history.

Simulation runs on the CPU with optional accelerated compute operations. Measure end-to-end performance independently of scoring performance. New CUDA operations require CPU semantics and consistency tests.

## Cargo and display data

`Vehicle.is_loaded` and `cargo_state` are derived from the current task and execution stage. A vehicle is empty during pickup service, loaded on entering `to_dropoff` and during `dropoff` service, and empty again after unloading. The completed task keeps its historical cargo state `delivered` even if the vehicle takes a new task.

Static map output contains shelf extents, shelf IDs, and access point IDs. Dynamic snapshots contain cargo states, remaining service times and plan steps, depot counts, and task timestamps. The frontend draws from these actual values.

Batch steps aggregate all events and preserve their original ticks in `event_records`. Only the final state snapshot is generated. Headless CLI runs serialize state at the end.

## Runtime isolation and recovery

[ProcessEngine](../framework/process_engine.py) owns a complete world, its canonical entities, and its algorithm instances in a dedicated spawn process. HTTP, run, and batch use it. Direct construction of a CPU Engine provides the synchronous lower-level interface.

The controller terminates and reaps a worker after 30 seconds without a report of a completed tick by default. The same limit applies to initialization. Long batches regularly report progress, so a progressing batch can run longer than this threshold. Set `--runtime-timeout` to change it.

On failure, HTTP keeps the last complete snapshot and failure reason, and later steps return 409. Reset creates a new worker. Deletion, reset, and shutdown reap old workers. A management lock protects first-world selection and snapshot creation, and a session lock protects snapshots and steps. The requested world is revalidated after lock acquisition. When another tab replaces the world, a stale tab receiving 404 reconnects to the first world.

Unchanged immutable task views can be reused. State or association changes create new task views. Vehicle and occupancy mappings are built separately. The task mapping is reused when unchanged and cloned before changed entries are replaced, preserving old snapshots. HTTP returns the full task list, so network and rendering costs need separate measurement for large scenarios.

## Shared utilities

[framework/utils](../framework/utils/) contains [graph search and bounded distance caching](../framework/utils/graph.py), [static junction distances and route expansion](../framework/utils/junction.py), and [task fingerprints](../framework/utils/fingerprint.py). The kernel imports these utilities directly. The algorithm [compatibility exports](../algorithms/common.py) preserve existing `path` and `distances_to` imports. Task grouping, candidate heaps, route diversity, and scoring remain algorithm concerns. MatrixRoutes builds a compressed junction graph and private min-plus distance matrix independently of the shared cache.

The static junction cache shares V×V distance and route expansion tables per map, with rows in compact arrays. Built-in planners use `distance()`. `route()` is available for callers and tests that need complete routes. The tables use 12·V² bytes plus row overhead, bounded by the scenario row and column limits. The largest map uses about 5.2 MiB, and the upper bound at the maximum number of resident sessions is about 670 MiB of extra memory outside configurable budgets. MatrixRoutes' separate private V×V matrix can consume about 3.5 MiB per maximum-map instance, outside the shared cache bound. Tables are built lazily on the first planning query, so `serve` and `run` incur this one-time cost in their first tick. Benchmarks and comparison tools build them during initialization.

Each tick scans tasks before assignment and reuses unchanged immutable task views. Planning reuses that mapping, cloning it and replacing entries only if assignments have changed tasks. Vehicle positions, execution stages, and plans are snapped again to incorporate assignment and depot transitions. Older snapshots stay independent. Every tick still checks all invariants. Measure snapshot, validation, and routing costs before optimizing, preserving snapshot isolation and atomic proposal validation.

The framework imports resource budgets and runtime defaults from the [root configuration directory](../config/README.md). Scenario dataclasses handle validation and serialization using its defaults and bounds. The settings API supplies the same scenario bounds to the frontend.
