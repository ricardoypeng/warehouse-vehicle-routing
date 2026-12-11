# MAPF planning plugins

[简体中文](../../../docs_zh/algorithms/planning/mapf.md) · [Implementation](../../../algorithms/planning/mapf/__init__.py)

The CPU planners use the map's directed neighbors and cached static distances to each current target. They read the same snapshots as the existing planners and submit a single simultaneous action per active vehicle each tick. A vehicle can follow into a cell vacated that tick, or take part in a rotation of three or more vehicles. Same-cell claims and opposing swaps are forbidden. Task assignment, service, parking and movement validation continue through the simulation kernel.

## `whca_star`

WHCA* searches the next `window` ticks in vehicle priority order. A planned trajectory reserves its cells by tick and guards against an opposing traversal of the same edge. Later vehicles can wait or detour. The time-independent heuristic is the exact directed distance to the current goal on the static map. Priority goes to the vehicle that has held its current movement goal longest, with vehicle ID breaking ties. A failed reservation search or exhausted budget uses PIBT for that tick. [Silver, Cooperative Pathfinding](https://ocs.aaai.org/Library/AIIDE/2005/aiide05-020.php)

## `ecbs`

ECBS first plans separate routes. If two routes conflict, it branches on which vehicle must avoid the conflicting cell or move and replans that vehicle. Low-level focal search prefers paths with fewer conflicts against the other tentative routes. High-level focal search favors nodes with fewer remaining conflicts among those within `weight` times the current global lower bound. The cost is arrival time for a vehicle reaching its goal and window length plus static remaining distance otherwise, summed over vehicles. The bound applies to a solved window under this model. An unsolved window uses one PIBT step. [Barer et al., Suboptimal Variants of the Conflict-Based Search Algorithm](https://tzin.bgu.ac.il/~felner/2014/cbseShort.pdf)

Both windowed planners model a vehicle already in service as stationary. On first reaching a current target in a candidate route, the vehicle occupies that cell for the rest of the modeled window. This conservative estimate allows a later vehicle to defer reaching the same target. Only the first action is submitted. The next tick starts from the latest service state, goal, and occupancy, so a cleared target can be reused immediately. The ECBS cost bound is per solved window. End-to-end throughput and completion time depend on the warehouse workload.

## `pibt`

Each active vehicle ranks its legal next cells, including waiting, by directed distance to its current goal. When a vehicle requests an occupied cell, the occupant inherits its priority for that decision and looks for a move of its own. If it cannot clear the cell, the requesting vehicle tries its next choice. PIBT uses the same priority order as WHCA*. Online progress depends on graph structure and on which vehicles can move. [Okumura et al., Priority Inheritance with Backtracking](https://ijcai.org/proceedings/2019/76)

## Parameters

| Parameter | Applies to | Default | Purpose |
| --- | --- | --- | --- |
| `window` | WHCA*, ECBS | 12 | Number of future ticks to search |
| `max_expansions` | WHCA*, ECBS | 20,000 | Shared low-level expansion budget per tick |
| `weight` | ECBS | 1.2 | Cost bound factor for the modeled window |
| `max_conflict_nodes` | ECBS | 48 | High-level conflict nodes expanded per tick |

WHCA* and ECBS instances count fallback ticks by reason in `fallback_ticks`.

Once the startup plugin checks have passed, compare all five planners on matching tasks and seeds from the project root.

```shell
python -B tools/compare_planners.py --planning matrix_routes passage_time_astar whca_star ecbs pibt --assignment road_greedy --vehicles 20 40 80 --seeds 0 1 2 --tasks 1000 --ticks 3000 --output tmp/mapf-comparison/results.json
```
