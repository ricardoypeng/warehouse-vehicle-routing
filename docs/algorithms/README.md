# Algorithm documentation

[简体中文](../../docs_zh/algorithms/README.md)

[Shared protocols and development](common.md) covers interfaces, plugin discovery, read-only inputs, proposal validation, parameter configuration, runtime isolation, and development examples. Each built-in algorithm has its own page describing its selection rules, state, parameters, and limitations.

## Shared documentation

- [Shared protocols and development](common.md)
- [Framework architecture and state boundaries](../architecture.md)
- [HTTP API and batch execution](../api.md)
- [Test cases and verification](../testing.md)

## Task assignment

| ID | Documentation | Behavior |
| --- | --- | --- |
| `fifo` | [FIFO](assignment/fifo.md) | Pairs by vehicle ID, task release tick, and task ID |
| `road_greedy` | [RoadGreedy](assignment/road_greedy.md) | Greedily matches by directed pickup distance, using groups and a min-heap to manage candidates |
| `hungarian` | [Hungarian algorithm](assignment/hungarian.md) | Maximizes reachable matches, then minimizes total pickup distance |

## Movement planning

| ID | Documentation | Behavior |
| --- | --- | --- |
| `shortest_path` | [ShortestPath](planning/shortest_path.md) | Generates a shortest directed route for an empty plan |
| `traffic_aware` | [TrafficAware](planning/traffic_aware.md) | Replans after consecutive waits using penalties for currently occupied cells |
| `matrix_routes` | [MatrixRoutes](planning/matrix_routes.md) | Generates candidates by matrix value iteration, scores distance and occupancy, and diagnoses the fleet-wide set of moves. Supports optional CUDA tensor acceleration |
| `passage_time_astar` | [Full-route PT](planning/passage_time.md) | Reserves roads by their order in the remaining route and prices junction entry and exit directions |
| `passage_time_next_road` | [Next-road PT](planning/passage_time.md) | Reserves the next road and applies the same directional junction costs |
| `whca_star` | [WHCA*](planning/mapf.md#whca_star) | Searches a rolling space-time window with priority-ordered reservations |
| `ecbs` | [ECBS](planning/mapf.md#ecbs) | Resolves conflicts over a rolling window with bounded-suboptimal focal search |
| `pibt` | [PIBT](planning/mapf.md#pibt) | Coordinates each tick using priority inheritance and backtracking |

Document new algorithms under their category and add them to this index. Plugins can be Python files or packages. See [Shared protocols and development](common.md) for discovery, declaration, and validation rules.
