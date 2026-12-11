# Passage time and road reservation A*

[简体中文](../../../docs_zh/algorithms/planning/passage_time.md)

Category `planning`. Selection IDs are `passage_time_astar` for full-route reservations and `passage_time_next_road` for next-road reservations.

[Algorithm index](../README.md) · [Shared protocols and parameters](../common.md)

See the [PassageTime implementation](../../../algorithms/planning/passage_time/__init__.py) and [tests](../../../tests/test_passage_time.py). The plugin reserves individual directed roads, reads the framework's read-only snapshot, and proposes plans of canonical Cells excluding the origin. It also submits complete claim scores for kernel arbitration.

## Road statistics and edge cost

Each direction has a separate Map Road. Its capacity is the number of road cells in that direction, excluding junctions. A vehicle accumulates one tick per transport tick on the road. Loading and unloading are excluded. Changing roads, entering a junction, or returning to a depot settles the sample as transport ticks divided by road capacity. Use the cumulative mean of settled samples, or 1 if none exist.

The denominator remains the full road capacity even for traversals starting or ending mid-road, so this is a normalized traversal sample. Search clamps the ratio to at least 1.

The cost of entering a road cell is

\[
c(n)=\max(1,\bar r_{\mathrm{road}(n)})
\]

When the current vehicle count divided by road capacity strictly exceeds `occupancy_threshold`, multiply the cost by `occupancy_penalty`. Occupancy counts vehicles in service. The road entry has a separate directional jam cost. The default threshold of 0.5 and multiplier of 10 were chosen for the current seven-cell roads. The penalty starts above half occupancy, allowing the search to avoid a loading loop before entering. With a threshold of 0.9, detection comes near full capacity and shelf access loops can fill under load.

A directed road's consecutive jam count increments when at least one vehicle requested movement from that road in the previous tick and all of those vehicles stayed in place. Otherwise it resets. The movement's source cell determines its road, so a vehicle that reached a junction or service cell still counts as having moved. Vehicles without a movement result do not contribute to the sample. A* adds `road_jam_wait_factor × consecutive jam ticks` to the cost of entering that direction. The default factor is 1, and 0 disables it. Only the direction's entry cell is charged, with the goal cell exempt. The reverse direction is tracked separately.

The threshold penalty is also paid on entry. When the jam count strictly exceeds `jam_block_ticks`, add `jam_block_penalty`. Setting it to 0 disables that fixed addition. Both jam costs are finite and keep the direction reachable.

## Full remaining route reservations and heuristic

Each on-map transport vehicle reserves the directed roads along its installed remaining plan. Consecutive cells on one road count as one traversal. Number future road entries starting at \(k=1,2,3,\dots\). Default weights are \(1/k\), independent of the number of steps, junction cells, or waits before entry. Re-entering the same road later uses another index and adds another contribution.

Under default decay, vehicle \(v\)'s contribution to road \(r\) and the road total are

\[
w_{v,r}=w^{\mathrm{current}}_{v,r}+
\sum_{k:\,\text{future road visit }k=r}\frac{1}{k},\qquad R_r=\sum_v w_{v,r}
\]

When the remaining plan continues along the current road, it contributes `reservation_current_weight / (1 + reservation_entry_bias) ** reservation_alpha` (1 by default) without consuming a future-road index. If the first step already leaves the road, numbering starts at the first future road. Reservations are frozen before batch planning. Vehicles in service and stale plans whose final step differs from the current goal are excluded. Plans proposed this tick enter the table next tick. `passage_time_next_road` reserves only the next road, weighted by the reciprocal of steps remaining to its first cell.

\[
h(n)=|x_n-x_g|+|y_n-y_g|+
\text{reservation\_factor}\cdot
\mathbf{1}[n=\mathrm{entry}(\mathrm{road}(n))]\cdot
\max(0,R_{\mathrm{road}(n)}-w_{\mathrm{self}})
\]

Road reservations affect the heuristic only at an entry cell, where the search chooses whether to enter. Charging each cell would multiply the load by the length of the road. Internal road cells and junctions receive zero road reservation cost. `Road.entry()` and `Road.exit()` return the first and last road cell. The search subtracts its own contribution to the entire road total. Junction reservations enter the edge cost \(g\) described below. The heuristic can overestimate, so search yields feasible routes without shortest-path guarantees. These reservations have no time slots and provide no collision or deadlock guarantee. When the goal is mid-road, the entry cell still incurs the finite jam costs. These costs can affect route choice while preserving reachability in the directed graph. During execution, an occupied cell can still delay the vehicle under kernel arbitration.

## Junction entry and exit statistics

Each JUNCTION cell has up to two incoming and two outgoing directions, one to or from an adjacent cell on the same 2×2 junction ring and one to or from a directed road. For each ACTIVE on-map vehicle whose remaining plan still ends at its current goal, count the following in plan order.

- **Entry direction.** The kth edge from a predecessor into a junction cell contributes \(1/k^{\alpha}\) to \(I_{c\leftarrow p}\).
- **Exit direction.** The kth edge from a junction cell to a successor contributes \(1/k^{\alpha}\) to \(O_{c\to s}\).

Entry and exit use independent indices and tables, with two incoming and two outgoing loads per junction cell. Explicit waits consume no index. Invalid plans and vehicles in service are excluded. Statistics freeze before batch planning and incorporate new plans on the next tick.

The extra edge cost when entering a junction cell is

\[
\Delta g_{\mathrm{in}} = \text{junction\_entry\_factor}\cdot\max\bigl(0,\ I_{d\leftarrow s}-I^{\mathrm{own}}_{d\leftarrow s}\bigr),
\]

and when leaving it,

\[
\Delta g_{\mathrm{out}} = \text{junction\_exit\_factor}\cdot\max\bigl(0,\ O_{s\to d}-O^{\mathrm{own}}_{s\to d}\bigr),
\]

where s is the source cell and d is the destination. Both costs subtract the searching vehicle's reservations. A directed road can be priced once in \(h\) at road entry and again in \(g\) at the junction exit. Set either factor to zero to isolate the other in an ablation. `junction_horizon` limits counted steps and `junction_alpha` controls index decay. As with road reservations, the per-tick complexity is O(vehicles × remaining plan length).

## Immediate wait at a junction exit

Both PT variants also charge wait time on an edge `s → d` leaving a junction cell. Read consecutive wait ticks of the transport vehicle occupying d from the planning snapshot. Empty cells, vehicles in service, and the searching vehicle contribute zero.

\[
\Delta g_{\mathrm{wait}} = W_d.
\]

Each waiting tick costs one unit and each edge calculation reads one adjacent occupancy record. Exit reservations still contribute separately to \(g\). This finite cost lets A* compare full routes with and without a detour.

## Kernel arbitration for junction conflicts

The planner submits no junction gates or inserted waits. A 2×2 junction has four JUNCTION cells forming a directed ring. Each tick vehicles request the heads of their plans, and the kernel's `resolve_moves` arbitrates against one occupancy snapshot.

- When multiple vehicles claim a junction cell, the planner reads each claimant's exit direction. For each exit it sums the same \(1/k^\alpha\) weights as PT from installed remaining plans or this tick's submitted plans, using `junction_alpha` and `junction_horizon`. A claimant ending its route at the junction cell gets zero.
- PT reads wait ticks, current junction position, and two framework scenario weights from the snapshot. It adds its own `junction_exit_weight` term to form the complete score `junction_wait_weight × wait ticks + junction_position_bonus × at junction + junction_exit_weight × exit load` and submits it in `claim_scores`.
- The kernel compares complete submitted scores. For vehicles without a score, it falls back to the standard wait and position formula. Reservation statistics and their horizon and decay belong to the planner.
- Contention on regular cells also uses PT's complete score with a zero exit term. Ties follow request order. The kernel builds requests in ascending vehicle ID order.
- Following chains and cycles of length ≥3 can move simultaneously. Two-vehicle swaps are rejected.
- A target occupied by a vehicle staying in place this tick causes an `occupied_by_stopped_vehicle` rejection, which cascades along the dependency chain.
- A rejected step stays in the plan and is requested again next tick. Successful movement resets `wait_ticks`, while a rejection or explicit wait increments it. Planners can use it both for priority and as a replanning signal.

`junction_wait_weight=1.0` and `junction_position_bonus=30.0` are scenario parameters set via the corresponding `run` or `batch` options or JSON fields. The kernel uses their two-term formula when a planner omits a score. PT's `junction_exit_weight=1.0` is a planning parameter set with `--planning-param junction_exit_weight=...` and used only in its complete score. Scaling all three coefficients by the same positive factor preserves ranking. The junction position bonus is independent of the wait weight. The earlier `junction_exit_factor` affects A* route choice.

The planner owns routes, edge costs, and the complete claim scores that rank competitors for a junction cell. The kernel decides which vehicles actually move.

## Search triggers and state

- Search when the current plan is empty or its last step differs from the current goal.
- A vehicle with a valid plan may search again from any of the 2×2 junction cells or from the preceding cell when its next step enters a junction and its previous `movement_state` recorded contention, a head-on swap, or occupancy by a stopped vehicle. It can search even if it has one candidate direction. Repeated searches are intentional because the jam cost grows with continued blockage.
- A vehicle already inside a junction can look ahead to the entry cell of the first road its current plan enters after the junction. It can search early if traffic blocked the vehicle occupying that cell in the previous tick. A vehicle outside the junction only uses its own rejection state.
- Otherwise keep the remaining installed plan. Submit a replacement only when the route changes. If no route is available, retry next tick.

The kernel consumes successful movement steps and retains blocked steps. Each planner owns its passage samples and jam counters.

## Parameters and usage

| Parameter | Default | Effect |
| --- | ---: | --- |
| `occupancy_threshold` | 0.5 | Applies a penalty above this occupancy ratio, range 0–1 |
| `occupancy_penalty` | 10 | Multiplies high-occupancy road edge costs, range 1–100 |
| `road_jam_wait_factor` | 1.0 | Entry cost per consecutive jam tick. Zero disables this term |
| `jam_block_ticks` | 16 | Adds an entry penalty strictly above this many consecutive jam ticks, range 0–10000 |
| `jam_block_penalty` | 100000 | Fixed cost above the jam threshold, range 0–1e9. Zero disables this addition |
| `reservation_factor` | 4.0 (full route) / 3.0 (next road) | Road entry reservation coefficient in h, range 0–1000 |
| `reservation_roads` | 0 | Maximum future roads after the current road. Zero reserves all |
| `reservation_alpha` | 1.0 | Road index decay exponent, with base weight \(1/(k+\text{bias})^\alpha\) |
| `reservation_entry_bias` | 0.0 | Road index offset that reduces near-term weights |
| `reservation_rank_decay` | 1.0 | Multiplies the kth future road by \(\rho^{k-1}\). One disables this extra decay |
| `reservation_include_current` | true | Includes the remaining part of the current road |
| `reservation_current_weight` | 1.0 | Multiplier for the current road when included |
| `reservation_cap` | 0.0 | Per-road reservation load cap after excluding the searching vehicle's contribution. Zero leaves it uncapped |
| `junction_entry_factor` | 1.0 | Directional reservation cost when entering a junction cell. Zero tracks without charging |
| `junction_exit_factor` | 1.0 | Directional reservation cost when leaving a junction cell. Zero tracks without charging |
| `junction_horizon` | 0 | Counts junction events in the first N remaining steps. Zero uses the full remaining plan |
| `junction_alpha` | 1.0 | Weight \(1/k^{\alpha}\) for the kth junction entry or exit event |
| `junction_exit_weight` | 1.0 | Exit reservation multiplier in the complete claim score. Zero disables the feature |

`junction_wait_weight` and `junction_position_bonus` belong to the scenario schema. Set them using `--junction-wait-weight` and `--junction-position-bonus` for `run` or `batch`, or using the JSON fields.

`reservation_roads`, `reservation_alpha`, `reservation_entry_bias`, `reservation_rank_decay`, `reservation_include_current`, `reservation_current_weight`, and `reservation_cap` apply only to the full-route planner. The next-road planner declares `reservation_factor` and the effective congestion and junction parameters. Old keys are ignored as unknown.

```shell
python -B main.py run --device cpu --assignment road_greedy --planning passage_time_astar --vehicles 20 --tasks 1000 --ticks 3000
python -B main.py run --planning passage_time_astar --planning-param reservation_factor=0
python -B main.py run --planning passage_time_astar --planning-param road_jam_wait_factor=4
python -B main.py run --planning passage_time_astar --planning-param jam_block_penalty=0
python -B main.py run --planning passage_time_astar --planning-param junction_entry_factor=0 --planning-param junction_exit_factor=0
python -B tools/compare_planners.py --planning passage_time_astar passage_time_next_road --vehicles 8 20 30 40 --tasks 1000 --seeds 0 1 2 --ticks 3000 --output tmp/comparison/results.json
```

The second command removes the road reservation term while retaining passage time, occupancy penalties, and jam costs. The third increases the linear jam cost. The fourth removes only the fixed amount above the threshold. To track jams without charging for them, set both `road_jam_wait_factor` and `jam_block_penalty` to zero. The [planner comparison tool](../../../tools/compare_planners.py) reports effective settings, task hash, completion, wait, distance, and actual compute time. This graph search runs on the CPU even with a CUDA scoring backend.

## Offline parameter search

Without an explicit factor, `scope` uses 4.0 for full-path reservations and 3.0 for next-road reservations. Use `--factor` or `--factors` to compare both modes at the same values.

The `scope` and `sweep` rankings prefer finished runs, then more completed tasks, earlier completion for finished runs, less total waiting and shorter distance. `stalled_ticks` records the consecutive stall length at the end of a run. Its average, `mean_stalled`, is diagnostic only and does not affect ranking.

## Tests

The [PassageTime tests](../../../tests/test_passage_time.py) cover passage samples, road and junction reservations, jam costs, complete claim scores, block-triggered replanning, and a 150-vehicle regression.
