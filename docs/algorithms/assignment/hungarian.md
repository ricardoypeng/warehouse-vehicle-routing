# Hungarian assignment

[简体中文](../../../docs_zh/algorithms/assignment/hungarian.md)

Category `assignment`, selection ID `hungarian`. There are no extra parameters.

[Algorithm index](../README.md) · [Shared protocols](../common.md) · [Implementation](../../../algorithms/assignment/hungarian.py) · [Regression tests](../../../tests/test_assignment_hungarian.py)

## Matching objective

Each tick, the algorithm matches eligible vehicles to pending tasks one to one. An on-map vehicle starts at its current cell and a parked vehicle starts at its depot exit. The cost is the minimum number of directed steps to pickup.

1. Assign as many reachable tasks as possible.
2. Among matchings of that size, minimize the total pickup steps.

The smaller side of the cost matrix forms the rows. Hungarian assignment selects a distinct column for each row. Unreachable pairs receive a cost greater than the total of any feasible assignment and are discarded after solving. Vehicles are sorted by ID and tasks by release tick and ID to produce stable results for identical inputs. The objective covers pickup distance in the current snapshot. Drop-off distance, future congestion, and subsequent tasks are outside the objective.

For pickup costs `[[1, 2], [2, 100]]`, greedy matching takes the distance of 1 first and totals 101. Hungarian assignment cross-matches for a total of 4.

## Computational cost

Directed BFS reuses the framework's bounded distance cache and searches forward or backward from whichever side has fewer distinct cells. Let the original matrix have R rows and C columns, with R ≤ C. Rows at the same cell share costs. Let S be the number of distinct row cells. If every row shares one cell, the algorithm takes the R cheapest columns directly.

For other rectangular matrices, retain each distinct cost row's R cheapest columns and pass their union to the Hungarian solver. At most R−1 columns are occupied by other rows. Any selection outside the first R therefore has an unused alternative of no greater cost. This preserves maximum reachable cardinality and minimum total pickup distance. Tied candidates keep the original column order.

When vehicles number at most as many as tasks, pending tasks are grouped by pickup cell and each group's size becomes its capacity. Distances are computed from the side with fewer distinct cells, using only reverse tables when there are fewer pickup cells. If vehicles share the same depot exit or start cell, the rows are identical. Taking tasks in ascending order of pickup-cell distance until every vehicle is covered gives the optimum directly and skips both solvers. Otherwise, tasks at the same pickup cell have interchangeable costs. If assigning each vehicle to its nearest reachable pickup fits every capacity, that assignment is optimal and is returned directly. With capacity conflicts and relatively few distinct starts, vehicles at each start are aggregated as supply and matched by minimum-cost flow over pickup capacities. With many distinct starts, the solver uses column generation with one row per vehicle and an initial set of slots per pickup cell. Hungarian dual prices identify additional available slots that can improve the solution. The final solution is capacity-optimal when no such slots remain, without expanding a task-level matrix. Unreachable pickup cells are skipped, and the grouped path returns a partial matching of maximum reachable size. The task-level matrix is used only when there are fewer tasks than vehicles, with tasks as rows.

The task-level solver uses at most min(C, S×R) columns. Its Hungarian stage takes O(R² × min(C, S×R)) time in the worst case, and precomputed cost rows use up to O(S×C) space. With 40 vehicles and six tasks at distinct pickups, it retains at most 36 candidate columns. In a grouped case with 512 vehicles at two exits and 10,000 pending tasks, the solver instead aggregates supply at the two starts and solves over pickup capacities without a task-level matrix.

Snapshot size still affects latency. A dispersed fleet with at least as many tasks as vehicles and conflicting pickup capacities grows the slot set through per-vehicle column generation. A tick can slow down noticeably with 512 vehicles at distinct cells and nearly 10,000 pending tasks. Cases with fewer tasks use the task-level matrix. Benchmark with the fleet and task limits intended for deployment. Current regressions cover 512 vehicles and 10,000 tasks with shared exits and dispersed vehicles, including capacity-conflict seeds, plus the 40-vehicle, six-task matrix path and small capacity-conflict cases.

```shell
python -B main.py run --assignment hungarian --planning shortest_path --vehicles 8 --tasks 24 --ticks 3000
```
