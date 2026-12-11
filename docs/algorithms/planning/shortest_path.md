# ShortestPath directed routing

[简体中文](../../../docs_zh/algorithms/planning/shortest_path.md)

Category `planning`, selection ID `shortest_path`.

[Algorithm index](../README.md) · [Shared protocols and parameters](../common.md)

See the [ShortestPath implementation](../../../algorithms/planning/standard.py) and the [shared path search](../../../algorithms/common.py).

## When a plan is generated

Each `update()` generates a replacement plan only when all the following apply.

- The vehicle is on the map with a current cell and a goal.
- Its execution stage is TO_PICKUP, TO_DROPOFF, or RETURNING.
- Its movement plan is empty.

Existing nonempty plans are kept. A blocked vehicle keeps waiting without triggering replanning.

## Route rules

The planner calls `path(current_cell, goal, distance=junction_cache(world.map).distance)` along directed cell neighbors. The shared A* function counts unit steps in the accumulated cost \(g\) and uses the static directed shortest-path distance on the current map as its heuristic \(h\). The heuristic counts steps and is consistent, so the result uses the fewest road steps.

The returned route excludes the origin. The first element is the next cell to enter, and the route is wrapped in a `MovementPlan` for submission. The shared function returns an empty route if the vehicle is already at its goal or either endpoint is missing. If both endpoints exist and no route connects them, it raises an exception with their cell IDs. The kernel handles loading and unloading transitions on arrival.

## State and parameters

There are no instance-level route caches or configurable parameters. Search reuses the static junction distance table shared per map. Vehicles hold their own nonempty plans, and the kernel consumes the steps.

## Scope

The planner uses the static directed map. Current occupancy and future reservations are outside its cost model. Shortest routes for several vehicles can block one another. Kernel arbitration keeps moves safe. Individual shortest routes provide no guarantee of scenario completion or minimum total waiting time.

An unreachable goal puts the HTTP world into a failed state and is recorded as an error in batch jobs.
