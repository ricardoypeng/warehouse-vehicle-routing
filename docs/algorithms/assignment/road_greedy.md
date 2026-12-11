# RoadGreedy pickup grouping and bounded candidate merging

[简体中文](../../../docs_zh/algorithms/assignment/road_greedy.md)

Category `assignment`, selection ID `road_greedy`.

[Algorithm index](../README.md) · [Shared protocols and parameters](../common.md)

See the [RoadGreedy implementation](../../../algorithms/assignment/standard.py) and [greedy regression tests](../../../tests/test_assignment_busy.py) for reference comparisons and maximum-scale cases. The allocator filters candidates and manages the heaps. The kernel independently validates and commits proposals.

## Assignment rules

Consider only eligible vehicles and pending tasks. Select pairs in this order.

```text
Directed pickup distance → vehicle ID → task release tick → task ID
```

On-map vehicles use their current cells and parked vehicles use their depot exits. Unreachable pairs are omitted. Distance counts steps to pickup. Greedy matching provides no guarantee of minimum global distance.

## Group dictionaries and shared candidates

`groups` is a Python dictionary keyed by pickup cell ID. Each value is the list of tasks at that pickup, sorted by `(release_tick, task_id)`.

```text
groups[A] = [T1, T2]
groups[B] = [T3]
```

Pickup points correspond to dictionary keys and task groups. Hash-table slots or buckets describe internal storage. Grouping lets each start-to-pickup distance be queried once.

`starts` groups eligible vehicles by start cell ID. Vehicles sharing a depot exit have the same task ranking and share a candidate list.

Let V be eligible vehicles, P pending tasks, and S distinct vehicle starts. Set K = min(V, P). Each start retains only its K best reachable tasks by `(distance, release_tick, task_id)`.

## Why keeping V tasks is sufficient

For a fixed vehicle, rank its complete list by `(distance, release_tick, task_id)`. Before its assignment, other vehicles can consume at most V−1 different tasks.

- When it can reach at least V tasks, at least one of its top V remains unassigned. Tasks ranked lower wait behind that candidate.
- When it can reach fewer than V tasks, retain all reachable tasks.
- Vehicles with the same start can share a ranking. The global comparison still uses each vehicle's own ID.

The bound preserves the full greedy ordering. Reducing it below the derived limit can change the result.

## Filtering with a temporary max-heap per start

`pools[start_id]` holds the best K tasks during filtering. Python's `heapq` is a min-heap, so the code negates the keys.

```python
(-distance, -release_tick, -task_id)
```

The root is the worst original candidate currently retained.

1. If the heap holds fewer than K entries, add the task.
2. If full and the task ranks higher, replace the root.
3. If full and the task ranks no higher, stop scanning that pickup group.

Tasks within a pickup group have the same distance and are already sorted by release tick and ID, so later tasks cannot improve the heap.

Sort each pool by descending negated key to get best-to-worst original order. The list retains negated values to avoid copying tuples. Keys are restored when inserting into the global heap.

## Assignment with a global min-heap

`queues[vehicle_id]` references the shared candidate list for that vehicle's start. The global `candidates` heap keeps at most one candidate per vehicle.

```python
(distance, vehicle_id, release_tick, task_id, index)
```

The first four fields order assignments. `index` is the vehicle's position in the shared list and advances independently for each vehicle.

On each pop:

- For an unused task, record `result[vehicle_id] = task_id`, add the task to `used`, and retire that vehicle from the heap.
- For a used task, advance past all tasks in `used` and reinsert the next free candidate, if one exists.

Reinsertion compares the new candidate with other vehicles' candidates before assignment. Keeping one entry per vehicle avoids retaining and later clearing stale entries for an assigned vehicle.

For two vehicles that rank group A `[T1, T2]` ahead of group B `[T3]`, K=2.

```text
V0 candidates: [T1, T2], both at distance 1
V1 candidates: [T1, T2], both at distance 3

Initial heap: V0–T1, V1–T1
Pop V0–T1: assign it, used={T1}, retire V0
Pop V1–T1: T1 is used, advance and reinsert V1–T2
Pop V1–T2: assign it and finish
T3 stays pending
```

Omitting T3 preserves the result because the two vehicles can consume at most two tasks.

## Heap count and lifetime

The kernel calls `assign()` once per tick. With no eligible vehicles, it returns before scanning tasks or computing distances. Otherwise:

1. Build the task groups and start groups for this call.
2. Filter candidates in S temporary max-heaps, each with at most K entries.
3. Sort the heaps into shared lists and build a global min-heap of at most V entries.
4. Release the groups, lists, and heaps after assignment and rebuild them from the next snapshot.

| State | Meaning | Lifetime |
| --- | --- | --- |
| `groups` | Sorted task lists by pickup point | One call |
| `starts` | Eligible vehicle lists by start | One call |
| `pools` | Per-start filtering heaps, sorted in place into shared lists | One call |
| `queues` | Vehicle ID to shared list references | One call |
| `candidates` | Global heap with at most one current candidate per vehicle | One call |
| `used`, `result` | Assigned tasks and final proposals | One call |
| `self.cache` | Directed BFS distances with a resource-configured budget | Across ticks, cleared on map change |

Each world has an independent algorithm instance and mutable state.

## Candidate count and complexity

Let G be distinct pickup points and K = min(V, P).

- A full pairing can hold VP entries. The older vehicle-by-pickup heap could hold VG.
- The current algorithm retains at most SK task candidates and V global heap entries. Since S ≤ V, the bound is V×min(V,P)+V, independent of G.
- With 512 vehicles sharing one depot exit, it holds at most 512 task candidates and 512 merge entries. Covering all 8,640 pickups on the largest map still avoids approximately 4.42 million pair tuples.
- With 512 distinct starts, it holds at most 262,144 task candidates and 512 merge entries. The byte cost also depends on Python object overhead.

Excluding graph search, grouping and sorting take O(P log P) in the worst case. Filtering examines up to SP task candidates with O(log(K+1)) heap updates. Sorting the resulting lists takes O(SK log(K+1)). Each vehicle can advance through up to K entries, giving O(VK log(V+1)) worst-case merge time. The pickup-group stopping rule can reduce actual scans.

The algorithm trades filtering work for a candidate-space bound. Small scenarios can still be faster under the older implementation. Measure task groups, candidate lists, and distance caches independently.

## Distance search and cache limits

For S ≤ G, run forward BFS from each distinct vehicle start. Otherwise run backward BFS from each pickup. A shared depot exit needs one start table. Both directions produce the same directed shortest distances and assignment order.

The framework shares forward and backward adjacency per map, covering traversable cells. Distance tables use compact integer arrays, retained per instance by LRU. The [resource setting](../../../config/resources.py) `DISTANCE_CACHE_MIB` defaults to 128 MiB for array data. An oversized table is used once and then discarded. Topology, task groups, and candidate lists are outside this budget.

With N traversable cells and E directed edges, a cache miss costs O(N+E), and each array holds N integers. A cold assignment searches at most min(S,G) endpoints. Limited cache space can force later recomputation.

## Parameters and scope

There are no additional algorithm parameters. The candidate limit is derived from V. See the [configuration directory](../../../config/README.md) for memory budgets and vehicle limits. Drop-off locations, future occupancy, and dispatch queue time are outside the sort key. The kernel validates the resulting assignment proposal.
