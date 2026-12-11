# TrafficAware replanning with current occupancy

[简体中文](../../../docs_zh/algorithms/planning/traffic_aware.md)

Category `planning`, selection ID `traffic_aware`.

[Algorithm index](../README.md) · [Shared protocols and parameters](../common.md)

See the [TrafficAware implementation and parameters](../../../algorithms/planning/standard.py) and the [shared path search](../../../algorithms/common.py).

## When replanning occurs

The vehicle must be on the map, have a goal, and be in TO_PICKUP, TO_DROPOFF, or RETURNING. It receives a replacement plan when either condition holds.

- The current plan is empty.
- Consecutive waiting reaches the threshold, `wait_ticks >= replan_wait`.

An existing plan is kept while the vehicle remains below the threshold. The planner proposes routes and the kernel arbitrates movement.

## Path cost and heuristic

Occupied cells belonging to other vehicles enter a penalty table. A* counts entered cells in its accumulated cost \(g\) and adds the occupancy penalty only to the heuristic \(h\).

\[
\begin{aligned}
g(n) &= \text{steps from the origin to } n \\
h(n) &= d_{\mathrm{junction}}(n, \text{goal})
      + \operatorname{penalty}(n)
\end{aligned}
\]

Here \(d_{\mathrm{junction}}\) is the static directed shortest-path distance on the current map. Cells occupied by other vehicles receive `occupancy_penalty` and all other cells receive zero. The output contains movement steps excluding the origin.

The penalty delays expansion of occupied cells, which allows detours. Larger values make longer detours acceptable. Occupied cells remain legal candidates. The static distance orders heuristic exploration while preserving the step count in \(g\) and the route's movement rules.

## Parameters

| Parameter | Type | Default | Range | Effect |
| --- | --- | ---: | --- | --- |
| `replan_wait` | int | 1 | 1–10000 | Consecutive waiting ticks before replanning. A value of 1 replans after every waiting tick |
| `occupancy_penalty` | float | 24.0 | 0–1000 | Penalty added to the A* heuristic for cells currently occupied by other vehicles |

See the [shared parameter rules](../common.md#configurable-parameters) for parsing, fallback, and configuration. A zero penalty gives static shortest-path search while retaining the wait-based replanning trigger.

## State and scope

There is no cross-tick route cache. Each replan rebuilds the penalties from the current snapshot.

Current occupancy is the only traffic input. Future positions and reservations are outside the model. Vehicles can select the same route, and prolonged waits can cause repeated replanning. Completion time and freedom from deadlock depend on the workload.

The shared path search reports unreachable goals with both endpoint IDs. In normal planning with both endpoints present, an empty route indicates arrival. HTTP worlds enter a failed state on an unreachable goal, and batch jobs record the error. The defaults came from offline comparisons using the default map, `road_greedy`, 1,000 tasks, and a 3,000-tick budget. Suitable values can vary with layout, fleet size, and budget.
