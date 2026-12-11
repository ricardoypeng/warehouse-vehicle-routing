# MatrixRoutes candidate generation and scoring

[简体中文](../../../docs_zh/algorithms/planning/matrix_routes.md)

Category `planning`, selection ID `matrix_routes`.

[Algorithm index](../README.md) · [Shared protocols and parameters](../common.md)

The [matrix_routes package](../../../algorithms/planning/matrix_routes/__init__.py) contains the [compressed junction graph](../../../algorithms/planning/matrix_routes/_graph.py), [private matrix distance table](../../../algorithms/planning/matrix_routes/_distance.py), [CPU matrix solver](../../../algorithms/planning/matrix_routes/_solver.py), [tensor solver](../../../algorithms/planning/matrix_routes/_tensor.py), [fleet move diagnosis](../../../algorithms/planning/matrix_routes/_diagnosis.py), and [planner](../../../algorithms/planning/matrix_routes/_planner.py). The compute backend exposes the CUDA device through `tensor_entry()`, and the algorithm performs matrix routing.

## When routes are selected

The vehicle must be on the map, have a goal, and be in TO_PICKUP, TO_DROPOFF, or RETURNING. Select a route when its plan is empty or its consecutive wait reaches `replan_wait`. Other vehicles keep their routes, with a wait prepended if the diagnosis excludes them from the move set.

## Candidate generation and caching

Candidate sets are cached by (start cell ID, goal cell ID). Repeat queries on the same map reuse entries still in the LRU. A map change clears the candidate cache and compressed graph.

Generate new candidates as follows.

1. Greedily reconstruct the first static shortest route from the private min-plus matrix distance table. This query is independent of the shared [JunctionCache](../../../framework/utils/junction.py).
2. For each subsequent round, convert the current penalty matrix \(p\) to compressed junction edge costs and run a batched min-plus value iteration. For each junction \(j\) and row \(r\), update synchronously:

\[
V_r(j) \leftarrow \min_{(j\to k)\in E}\bigl(V_r(k) + \text{steps}(j\to k) + \text{penalty}_r(j\to k)\bigr),
\]

   where `penalty_r(j→k)` sums penalties in \(p\) over the cells entered by the edge. A road edge charges its road cells and exit junction, and an intra-junction move charges the target cell. A goal on a road adds a fixed prefix edge. The target's value is zero. Iteration stops at convergence after at most as many synchronous sweeps as there are junction nodes.
3. Trace the node path forward from the start using the `argmin` backpointer matrix. Expand road cells and join the starting road's suffix and goal road's prefix to obtain a Cell tuple.
4. Add `diversity_penalty` to each visited cell in \(p\) before the next round, even when the route duplicates an earlier candidate.

Candidate 0 is the static shortest route. Later candidates are optimal under their current penalty matrices and may detour to avoid repeated cells. The penalties are private to the matrix solve. The shared `path()` function and other planners keep their existing semantics. For each `update`, cache misses are solved together round by round, with row-specific goal nodes, penalty matrices, and goal prefixes.

There are at most `candidate_count` distinct routes. Duplicates can reduce the count, and this is a set of penalty-weighted candidates rather than the global K shortest routes. `diversity_penalty = 0` skips later rounds and keeps only the static route. An unreachable goal raises with endpoint IDs and stops planning. HTTP marks the world failed and batch jobs record the error.

### Private matrix distance table

The algorithm builds a compressed junction graph and caches an instance-private matrix, independent of the shared framework tables.

- Compute distances with min-plus Floyd–Warshall:
  \[ D_{ij}\leftarrow\min(D_{ij},D_{ik}+D_{kj}) \]
- With a tensor entry and enough junctions, torch batches matrix updates for each k on the device. Small graphs use the pure Python implementation. Large graphs without a tensor entry use private per-junction weighted searches.
- Candidate 0 follows the smallest edge index that satisfies “edge steps + successor distance to goal = current distance to goal.”
- The matrix is \(V\times V\). On the maximum map, 676 junctions use about 3.5 MiB. A map change releases the table.

## Features and score

Every candidate for every vehicle needing a plan contributes one feature row.

```text
[route steps, cells currently occupied by other vehicles along the route]
```

Occupancy is recomputed from the current snapshot on each scoring pass. The score is

\[
\operatorname{score}(r)
= \operatorname{distance_weight}\,|r|
+ \operatorname{occupancy_weight}\,\operatorname{occupied}(r)
\]

where \(|r|\) is the step count and `occupied(r)` counts cells occupied by other vehicles. If a candidate adds \(\delta\) steps and avoids \(\Delta\) occupied cells relative to the static shortest route, it scores better only when `occupancy_weight` × \(\Delta\) exceeds `distance_weight` × \(\delta\). Each vehicle gets the lowest-scoring candidate. Ties keep the earliest generated candidate.

## Fleet-wide move diagnosis

Candidate scoring is row-wise. Simultaneous movement depends on the whole fleet. In the default map's 40-vehicle run, occupied next cells kept the kernel from releasing vehicles and independent replanning repeatedly chose the same route. Seed 0 had finished only 164 tasks at tick 3000. The planner now diagnoses the whole fleet's next move after scoring. See the [diagnosis implementation](../../../algorithms/planning/matrix_routes/_diagnosis.py).

Let \(S\) be the active vehicle slots, \(P\) the position matrix (slots × cells), and \(D\) the requested next-cell matrix. The claim matrix \(C = D P^{\top}\) has \(C_{ij}=1\) when slot \(i\) requests the cell held by slot \(j\). Simultaneous legal moves use empty or vacated destinations, reserve distinct targets, and exclude two-vehicle swaps. Cycles of at least three can rotate. The diagnosis computes the closure of these rules on \(C\).

1. **Closure.** Each row of \(C\) has at most one 1, because a vehicle requests one cell. This functional graph contains disjoint cycles and tails leading to them. Pointer traversal and path marking find cycles in amortized O(1) per slot without a dense transitive closure. Only cycles of length ≥3 seed the move set.
2. **Propagation.** Accept each seeded cycle as a unit. Other slots join when their destination is empty or will be vacated. Retain one claimant per target. MatrixRoutes submits no planner `claim_scores`, so diagnosis uses the kernel's default `junction_wait_weight × consecutive waiting ticks + junction_position_bonus × current cell is a junction`. Vehicle ID breaks ties. Propagation depth equals chain length. A queue visits dependencies in order, accepting the highest-priority claimant of each empty or newly vacated cell. Chains ending at a stopped vehicle or rejected swap remain outside the set.
3. **Masking.** Prepend an explicit wait to each active vehicle outside the move set. Suppressing these requests before arbitration removes competing claims that would freeze cycles. The suppressed vehicles could not advance under the selected move set. Their kernel `blocked_reason` becomes `planned_wait`, replacing `node_conflict` or `occupied_by_stopped_vehicle`, with the same individual accumulation of wait. Actual movement changes fleet `stalled_ticks` and `moving` when a cycle can rotate. The frontend displays a planned wait for the new reason.

Diagnosis predicts only the kernel's next arbitration on the masked requests. Future reservations and candidate scores are outside this step. The kernel validates and decides actual moves. Update diagnosis if arbitration rules change. With the sparse claim structure, cycle detection and queue propagation each take O(V), where V is active vehicles up to 512. This is cheaper than launching a tensor operation, so diagnosis stays on the CPU. The distance and candidate solvers can still use tensor compute.

For the default map, `road_greedy`, 1,000 tasks, and 3,000 ticks, the 40-vehicle seeds 0/1/2 finished 164, 577, and 714 tasks before diagnosis was added. Afterward all three completed at 895–897 ticks. In the same comparison of 81 runs (27 independent configurations repeated three times for timing), MatrixRoutes finished 27/27 with 1.74% congestion, TrafficAware 24/27 with 4.90%, and ShortestPath 15/27 with 9.04%. The fleet limit sweep on the same map and task sets covered 15 sizes from 40 to 400 vehicles. All completed 3/3 within 4,000 ticks per seed. Median completion was 896 ticks at 40 vehicles, 790 at 200, and 890 at 400. Diagnosis resolves simultaneous deadlocks missed by per-vehicle scores, while fleet size and task timing determine completion ticks. On larger maps, all medium seeds (6×6, 64 vehicles, 1,000 tasks) completed within 3,000 ticks. The maximum scenario (12×12, 512 vehicles, 10,000 tasks) finished 771 tasks in 800 ticks.

## Comparison with global and local algorithms

The runs use the default map, `road_greedy`, 1,000 tasks, and CPU. MR is MatrixRoutes. Each size uses three seeds and each trial a separate subprocess. See the [comparison commands](../../benchmarks.md#algorithm-comparisons-and-fleet-limits).

| Fleet and budget | MR | Global algorithm | Local algorithm |
| --- | --- | --- | --- |
| 20/30/40 vehicles, 3000 ticks | 9/9, 1.74% congestion, 3.21 s median simulation | 9/9, 2.23%, 2.02 s | 9/9, 2.22%, 1.89 s |
| 40/50/60 vehicles, 4000 ticks | 9/9, completion ticks 896/777/709 | 9/9, 908/791/727 | 8/9, 60 vehicles seed 1 incomplete (981/1000) |
| 80/100 vehicles, 4000 ticks | 6/6, completion ticks 650/697 | 1/6, only 80 vehicles seed 0 finished at 681 ticks | 2/6, 80 vehicles seeds 0/1 finished at 692/860 ticks |

MR completion ticks at 40–60 vehicles are similar to or slightly lower than the global and local approaches. Per-tick matrix solving and diagnosis make its median CPU simulation about 1.5–1.9 times as long at 20–60 vehicles. At 80 vehicles the other approaches fail some trials, and at 100 they both complete 0/3. MR completes 3/3 at both sizes. Congestion at 80/100 vehicles is 9.7%/15.5% for MR, 37.3%/44.1% for global, and 30.3%/48.1% for local. Incomplete runs increase median simulation times. At 80 vehicles, global/local take 34.7 s/2.7 s and MR 4.7 s. At 100, global/local take 98.5 s/27.9 s and MR 7.2 s.

## Parameters

| Parameter | Type | Default | Range | Effect |
| --- | --- | ---: | --- | --- |
| `candidate_count` | int | 6 | 1–32 | Generation rounds and upper limit on distinct candidates |
| `replan_wait` | int | 3 | 1–10000 | Consecutive waiting ticks before selecting a new route |
| `diversity_penalty` | float | 1.0 | 0–1000 | Cumulative cost added to used cells in later matrix rounds |
| `distance_weight` | float | 1.0 | 0–1000 | Score weight for route steps |
| `occupancy_weight` | float | 0.25 | 0–1000 | Score weight for occupied cells |

See the [shared parameter rules](../common.md#configurable-parameters) for parsing, fallback, and usage. When both score weights are zero, every candidate ties and the first generated route wins.

## CUDA device entry point

`ComputeBackend.tensor_entry()` returns the tensor runtime and device, or `None` where unavailable. See the [compute backend contract](../../../framework/backend/contracts.py).

- The algorithm obtains an entry when tensor compute is warranted. With a CPU backend it uses pure Python. The private distance table has a junction-count threshold, and the candidate solver uses a rows × edges × nodes threshold to avoid startup cost on small batches.
- CUDA returns an entry only when the effective device is `cuda`. See the [torch batch solver](../../../algorithms/planning/matrix_routes/_tensor.py). CPU fallback uses the reference implementation without torch on the CPU.
- Fleet diagnosis stays on the CPU. The sparse claim graph costs O(V) for at most 512 vehicles, below tensor launch overhead.
- When tensor solving raises an exception, the instance uses the CPU reference solver for later candidate generation and records `routing_fallback_reason`. Snapshot `backend` metadata describes the scoring backend.
- The framework delivers access to the runtime. Matrix routing and its fallback are owned by the algorithm.

## Limits and costs

Candidate generation is Bellman value iteration on the compressed graph. Each synchronous sweep costs \(O(E)\), and sweeps are bounded by the junction count. A cache miss can require `candidate_count − 1` additional solves. In the measured maximum scenario, junction-spanning misses usually batch 1–4 rows and sweep count dominates. Over 200 ticks on that map, `update` took about 16.0 s on CPU and 15.7 s on CUDA. CUDA primarily helps the one-time private distance construction. Floyd–Warshall takes \(O(V^3)\) when the first candidate is generated. The default map's 64 junctions are below the tensor threshold of 128 and take about 7 ms in Python. The medium map's 196 and maximum map's 676 junctions use tensors when available, with warmed medians of about 10 ms and 47 ms. Medium CPU fallback takes about 173 ms. Maximum CPU fallback instead uses private per-junction searches. The candidate cache only bounds retained routes. The graph, private distances, temporary matrices, and tensors use additional memory.

Per-vehicle scoring precedes the fleet diagnosis for the next tick. Both operate without multi-tick cell reservations. Current occupancy alone gives no completion guarantee. Diagnosis resolves certain persistent deadlocks from occupied-cell claims but completion depends on the map, fleet size, and budget. Each diagnosis performs \(O(V)\) cycle detection and \(O(V)\) propagation. Measured at roughly 1.7 ms per call for 512 vehicles, the cost is small compared with solving candidates. It also runs when routing falls back to CPU. CUDA acceleration applies to matrix routing and scoring. The distance and occupancy defaults (1 : 0.25) were tuned before diagnosis and carried over to the 81-run comparison, where MatrixRoutes passed 27/27 configurations without further tuning.

## Candidate cache budget

Candidate sets are immutable tuples. The [resource setting](../../../config/resources.py) `MATRIX_ROUTE_CACHE_MIB` defaults to 128 MiB. LRU accounting covers keys, route containers, wrappers, and index growth, excluding shared map Cells and fixed empty-cache overhead. Evict least-recently-used endpoint pairs when over budget. Score an oversized set for the current call without retaining it. Hits refresh recency. Evictions affect only recomputation, since generation and scoring rules are deterministic for a given input.

The budget covers data retained across calls. Unscored candidates in the current batch, the graph, solver temporaries, and output plans have separate memory costs.
