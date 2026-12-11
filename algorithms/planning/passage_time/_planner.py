"""Plan directed routes using passage time and full-path road reservations."""

from __future__ import annotations

from collections.abc import Mapping
import heapq
from itertools import count
from typing import Any

from algorithms.planning.standard import ACTIVE
from algorithms.spec import ParameterSpec, normalize_options, parameter_schema
from framework.backend.contracts import Algorithm, ComputeBackend, PlanUpdates, VehicleView, WorldView
from framework.backend.domain import Cell, CellKind, Map, MovementPlan

from ._priority import JunctionExitReservations, JunctionReservationProfile, junction_events
from ._search import weighted_route

DEFAULT_RESERVATION_FACTOR = 4.0

PARAMETERS = (
    ParameterSpec("occupancy_threshold", "道路占用阈值", "float", 0.5, "严格超过阈值时增加边代价。", 0, 1),
    ParameterSpec("occupancy_penalty", "道路占用乘数", "float", 10.0, "高占用道路的通行代价乘数。", 1, 100),
    ParameterSpec(
        "road_jam_wait_factor", "有向道路堵车等待权重", "float", 1.0,
        "每个连续堵车 tick 在对应有向道路入口增加的代价；0 表示关闭该项。", 0, 1000,
    ),
    ParameterSpec(
        "jam_block_ticks", "连续堵塞阈值", "int", 16,
        "连续堵塞严格超过该 tick 数后，入口格的通行代价增加 jam_block_penalty，目标格除外。", 0, 10000,
    ),
    ParameterSpec(
        "jam_block_penalty", "堵塞惩罚", "float", 100000.0,
        "连续堵塞超过 jam_block_ticks 后入口格的附加通行代价；0 表示关闭超过阈值后的固定附加值，堵塞消失后惩罚自动消失。",
        0, 1_000_000_000,
    ),
    ParameterSpec("reservation_factor", "道路预约系数", "float", DEFAULT_RESERVATION_FACTOR, "道路预约负载在启发函数中的系数，只在道路入口格计入。", 0, 1000),
    ParameterSpec("reservation_roads", "预约道路数", "int", 0, "当前道路之后最多预约几条路。0 表示全部。", 0, 32),
    ParameterSpec("reservation_alpha", "道路序号衰减指数", "float", 1.0, "第 k 条未来道路的基础权重为 1/(k+bias)^alpha。", 0, 4),
    ParameterSpec("reservation_entry_bias", "道路序号偏置", "float", 0.0, "给道路序号 k 加偏置，降低近端预约权重。", 0, 10),
    ParameterSpec("reservation_rank_decay", "排名衰减比例", "float", 1.0, "第 k 条未来路的权重乘 rho^(k-1)。1 表示不衰减。", 0, 1),
    ParameterSpec("reservation_include_current", "包含当前道路", "bool", True, "是否把当前道路的剩余部分计入预约。", None, None),
    ParameterSpec("reservation_current_weight", "当前道路权重", "float", 1.0, "当前道路的权重乘数，仅在包含当前道路时生效。", 0, 4),
    ParameterSpec("reservation_cap", "单路预约上限", "float", 0.0, "扣除本车贡献后，每条路的预约负载上限。0 表示不封顶。", 0, 1000),
    ParameterSpec(
        "junction_entry_factor", "路口入口预约系数", "float", 1.0,
        "进入路口格时，按该入口方向的其他车辆预约负载增加边代价；0 表示只统计不计费。", 0, 1000,
    ),
    ParameterSpec(
        "junction_exit_factor", "路口出口预约系数", "float", 1.0,
        "离开路口格时，按该出口方向的其他车辆预约负载增加边代价；0 表示只统计不计费。", 0, 1000,
    ),
    ParameterSpec(
        "junction_horizon", "路口预约视野", "int", 0,
        "只统计剩余计划前 N 步内的路口进出事件；0 表示统计整条剩余计划。", 0, 512,
    ),
    ParameterSpec(
        "junction_alpha", "路口预约序号衰减", "float", 1.0,
        "第 k 次路口入口或出口事件的权重为 1/k^alpha。", 0, 4,
    ),
    ParameterSpec(
        "junction_exit_weight", "路口出口负载权重", "float", 1.0,
        "完整 claim 分数中，路口出口预约负载的乘数；只影响同格仲裁，0 表示关闭该特征。", 0, 1_000_000,
    ),
)


class PassageTime(Algorithm):
    """
    Plan missing routes and replan blocked vehicles at or before junctions.

    A vehicle replans when its plan is missing or no longer ends at its goal, or
    when it is on a junction cell or one step before one and its previous move
    was rejected by traffic. Inside a junction it also replans when the first
    road entrance on its plan is occupied by a vehicle that was blocked by
    traffic. The planner exports complete claim scores; the kernel only compares
    submitted values and never computes passage-time features itself. The
    junction exit demand weight is this planner's own parameter, not a scenario
    setting.
    """

    parameters = PARAMETERS

    def __init__(self, *, backend: ComputeBackend | None = None, options: dict[str, Any] | None = None) -> None:
        """Initialize independent road statistics and configurable cost parameters."""
        super().__init__(backend=backend, options=options)
        self.options = normalize_options(parameter_schema(self.parameters), self.options)
        self._track: dict[int, tuple[int | None, int]] = {}
        self._passages: dict[int, tuple[float, int]] = {}
        self._blocked: dict[int, int] = {}
        self._reservations: dict[int, float] = {}
        self._own: dict[int, dict[int, float]] = {}
        self._junction_entrances: dict[tuple[int, int], float] = {}
        self._junction_exits: dict[tuple[int, int], float] = {}
        self._own_junction_entrances: dict[int, dict[tuple[int, int], float]] = {}
        self._own_junction_exits: dict[int, dict[tuple[int, int], float]] = {}
        self._junction_stats_world: WorldView | None = None
        self._occupancy: Mapping[int, VehicleView] = {}
        self._table_world: WorldView | None = None
        self._table_counts: dict[int, int] | None = None
        self._tables_ready = False
        self._base_costs: dict[int, float] = {}
        self._entry_waits: dict[int, float] = {}
        self._entry_blocks: dict[int, float] = {}
        self._exit_waits: dict[int, tuple[int, int]] = {}
        self._compressed_map: Map | None = None
        self._road_tail: dict[int, tuple[int, int, int, Cell, tuple[Cell, ...]]] = {}
        self._cell_pos: dict[int, tuple[int, int]] = {}
        self._road_cells: dict[int, tuple[Cell, ...]] = {}
        self._road_exit: dict[int, Cell] = {}
        self.search_count = 0
        self.empty_search_count = 0

    def _observe(self, world: WorldView) -> dict[int, int]:
        """
        Sample transport ticks, excluding service, and finalize road jams.

        Passage samples divide transport ticks by full directed road capacity,
        preserving the original algorithm's convention for partial traversals.
        A jam requires every vehicle that requested movement from that road in
        the previous tick to have stayed still. Use the request's source even
        when the vehicle has since left the road or entered service. Vehicles
        without a movement result do not contribute to the jam sample.

        Args:
            world (WorldView): Read-only fleet snapshot.

        Returns:
            dict[int, int]: Vehicle count per directed road at this tick.
        """
        counts: dict[int, int] = {}
        all_stopped: dict[int, bool] = {}
        for result in world.last_results:
            source = world.map.cells.get(result.source_id)
            source_road = source.road if source is not None else None
            if source_road is not None:
                stopped = result.source_id == result.actual_id
                all_stopped[source_road.id] = all_stopped.get(source_road.id, True) and stopped
        for vehicle in world.vehicles.values():
            road = vehicle.cell.road if vehicle.cell is not None else None
            road_id = road.id if road is not None else None
            active = vehicle.execution_state in ACTIVE
            if road_id is not None:
                counts[road_id] = counts.get(road_id, 0) + 1
            old_road, ticks = self._track.get(vehicle.id, (road_id, 0))
            if old_road != road_id:
                if old_road is not None and ticks:
                    total, samples = self._passages.get(old_road, (0.0, 0))
                    self._passages[old_road] = (total + ticks / world.map.roads[old_road].capacity, samples + 1)
                ticks = 0
            self._track[vehicle.id] = (road_id, ticks + int(road_id is not None and active))
        for road_id in world.map.roads:
            self._blocked[road_id] = (
                self._blocked.get(road_id, 0) + 1 if all_stopped.get(road_id) else 0
            )
        return counts

    def _road_penalized(self, road_id: int) -> bool:
        """
        Return whether a directed road currently carries the jam penalty.

        Args:
            road_id (int): Directed road identifier.

        Returns:
            bool: True while the entry cell costs an extra ``jam_block_penalty``.
        """
        return self._blocked.get(road_id, 0) > self.options["jam_block_ticks"]

    def _refresh_reservations(self, world: WorldView) -> None:
        """
        Freeze configured road loads from valid active plans before batch planning.

        A vehicle that is still on its current road contributes that road's
        weight separately from future roads. Future road visits are numbered
        1, 2, 3 in travel order, regardless of the intervening cell count.
        Optional parameters truncate the number of future visits, set the
        current-road weight, and adjust the decay by road rank. A repeated
        visit consumes another rank and contributes to the same road total.

        Args:
            world (WorldView): Read-only fleet snapshot.
        """
        self._reservations = {}
        self._own = {}
        options = self.options
        alpha = options["reservation_alpha"]
        entry_bias = options["reservation_entry_bias"]
        roads = options["reservation_roads"]
        rank_decay = options["reservation_rank_decay"]
        include_current = options["reservation_include_current"]
        current_weight = options["reservation_current_weight"]
        for vehicle in world.vehicles.values():
            if vehicle.cell is None or vehicle.goal is None or vehicle.execution_state not in ACTIVE:
                continue
            if not vehicle.plan or vehicle.plan[-1] is not vehicle.goal:
                continue
            current_road = vehicle.cell.road
            plan = vehicle.plan
            on_current = current_road is not None and bool(plan) and plan[0].road is current_road
            contributions: dict[int, float] = {}
            start = 0
            if current_road is not None and on_current:
                # A residual visit to the current road does not consume a future rank.
                if include_current and current_weight:
                    weight = current_weight / ((1 + entry_bias) ** alpha)
                    contributions[current_road.id] = contributions.get(current_road.id, 0.0) + weight
                    self._reservations[current_road.id] = (
                        self._reservations.get(current_road.id, 0.0) + weight
                    )
                while start < len(plan) and plan[start].road is current_road:
                    start += 1
            previous_road = current_road if on_current else None
            future_rank = 0
            for index in range(start, len(plan)):
                road = plan[index].road
                if road is None or road is previous_road:
                    previous_road = road
                    continue
                future_rank += 1
                if roads and future_rank > roads:
                    break
                weight = (rank_decay ** (future_rank - 1)) / ((future_rank + entry_bias) ** alpha)
                contributions[road.id] = contributions.get(road.id, 0.0) + weight
                self._reservations[road.id] = self._reservations.get(road.id, 0.0) + weight
                previous_road = road
            self._own[vehicle.id] = contributions

    def _other_road_load(self, road_id: int, own: Mapping[int, float]) -> float:
        """Exclude the searching vehicle before capping the remaining road load."""
        load = max(0.0, self._reservations.get(road_id, 0.0) - own.get(road_id, 0.0))
        cap = self.options.get("reservation_cap", 0.0)
        if cap:
            return min(load, cap)
        return load

    @property
    def junction_reservation_profile(self) -> JunctionReservationProfile:
        """Expose the rank decay and horizon used by PT junction reservations."""
        return JunctionReservationProfile(
            alpha=self.options["junction_alpha"], horizon=self.options["junction_horizon"],
        )

    def _refresh_junction_stats(self, world: WorldView) -> None:
        """
        Freeze directional entrance and exit reservations for junction cells.

        Every traffic cell (JUNCTION) has at most two in-edges and two out-edges.
        An in-edge is one predecessor cell: the previous junction cell of the
        same 2x2 block or the road cell that enters the block. An out-edge is one
        successor cell of the same two kinds. For each active vehicle whose
        remaining plan still ends at its goal, the k-th entrance event and the
        k-th exit event each contribute ``1 / k**alpha`` to the matching directed
        edge. Entrance direction and exit direction keep separate ranks and
        separate tables, so one cell keeps two entrance loads and two exit loads.
        The tables are frozen for the batch; new plans enter them next tick.

        Args:
            world (WorldView): Read-only fleet snapshot.
        """
        self._junction_entrances = {}
        self._junction_exits = {}
        self._own_junction_entrances = {}
        self._own_junction_exits = {}
        self._junction_stats_world = world
        profile = self.junction_reservation_profile
        for vehicle in world.vehicles.values():
            if vehicle.cell is None or vehicle.goal is None or vehicle.execution_state not in ACTIVE:
                continue
            if not vehicle.plan or vehicle.plan[-1] is not vehicle.goal:
                continue
            entrances: dict[tuple[int, int], float] = {}
            exits: dict[tuple[int, int], float] = {}
            for source, target, inbound, outbound in junction_events(vehicle.cell, vehicle.plan, profile):
                if outbound:
                    key = (source.id, target.id)
                    exits[key] = exits.get(key, 0.0) + outbound
                    self._junction_exits[key] = self._junction_exits.get(key, 0.0) + outbound
                if inbound:
                    key = (target.id, source.id)
                    entrances[key] = entrances.get(key, 0.0) + inbound
                    self._junction_entrances[key] = self._junction_entrances.get(key, 0.0) + inbound
            self._own_junction_entrances[vehicle.id] = entrances
            self._own_junction_exits[vehicle.id] = exits

    def _exit_wait_ticks(self, destination: Cell, vehicle_id: int) -> int:
        """Read the current wait of the transport vehicle one step down the exit."""
        occupant = self._occupancy.get(destination.id)
        if occupant is None or occupant.id == vehicle_id or occupant.execution_state not in ACTIVE:
            return 0
        return occupant.wait_ticks

    def _edge_cost(
        self, source: Cell, destination: Cell, goal: Cell, counts: dict[int, int], vehicle_id: int,
    ) -> float:
        """
        Return the step cost including directional reservations and exit waiting.

        The road step cost is extended at a contested cell only: entering a
        junction cell charges the frozen load of its entrance direction, and
        leaving one charges the frozen load and the current waiting time at
        its next cell. The searching vehicle's own contribution is excluded.

        Args:
            source      (Cell): Cell being left.
            destination (Cell): Cell being entered.
            goal        (Cell): Current vehicle goal.
            counts      (dict[int, int]): Vehicle count per directed road.
            vehicle_id  (int): Vehicle whose own reservation weight is excluded.

        Returns:
            float: Non-negative step cost.
        """
        cost = self.step_cost(destination, goal, counts)
        entry_factor = self.options["junction_entry_factor"]
        if entry_factor and destination.kind is CellKind.JUNCTION:
            key = (destination.id, source.id)
            load = self._junction_entrances.get(key, 0.0)
            load -= self._own_junction_entrances.get(vehicle_id, {}).get(key, 0.0)
            cost += entry_factor * max(0.0, load)
        exit_factor = self.options["junction_exit_factor"]
        if source.kind is CellKind.JUNCTION:
            if exit_factor:
                key = (source.id, destination.id)
                load = self._junction_exits.get(key, 0.0)
                load -= self._own_junction_exits.get(vehicle_id, {}).get(key, 0.0)
                cost += exit_factor * max(0.0, load)
            cost += self._exit_wait_ticks(destination, vehicle_id)
        return cost

    def heuristic(self, cell: Cell, goal: Cell, vehicle_id: int) -> float:
        """
        Add road reservations to Manhattan distance at a road's entry cell.

        Reservation load is applied only when the cell is the first road cell of
        its directed segment. The choice to enter a loaded road is made at its
        entrance; charging every cell of the road would multiply the load by the
        road length. Junction cells and non-entry road cells receive no
        reservation term.

        Args:
            cell (Cell): Candidate cell being expanded.
            goal (Cell): Vehicle movement goal.
            vehicle_id (int): Vehicle whose own reservation weight is excluded.

        Returns:
            float: Manhattan distance plus the discounted reservation load.
        """
        estimate = float(abs(cell.x - goal.x) + abs(cell.y - goal.y))
        road = cell.road
        if road is not None and cell is road.entry():
            load = self._other_road_load(road.id, self._own.get(vehicle_id, {}))
            estimate += self.options["reservation_factor"] * load
        return estimate

    def step_cost(self, cell: Cell, goal: Cell, counts: dict[int, int]) -> float:
        """
        Return the directed-road passage cost of entering one cell.

        The cost is the historical passage ratio (at least 1), multiplied by the
        occupancy penalty when the road is over its threshold. Entering the
        directed road adds its weighted consecutive standstill ticks and may
        add the separate threshold surcharge. The goal cell is exempt from
        both jam terms so a vehicle can finish.

        Args:
            cell (Cell): Candidate destination cell being entered.
            goal (Cell): Current movement goal.
            counts (dict[int, int]): Vehicle count per directed road at this tick.

        Returns:
            float: Non-negative step cost.
        """
        road = cell.road
        if road is None:
            return 1.0
        total, samples = self._passages.get(road.id, (1.0, 1))
        cost = max(1.0, total / samples)
        if counts.get(road.id, 0) / road.capacity > self.options["occupancy_threshold"]:
            cost *= self.options["occupancy_penalty"]
        if cell is not goal and cell is road.entry():
            cost += self.options["road_jam_wait_factor"] * self._blocked.get(road.id, 0)
            if self._road_penalized(road.id):
                cost += self.options["jam_block_penalty"]
        return cost

    def _ensure_search_tables(self) -> None:
        """
        Freeze per-tick road cost and exit-wait lookup tables before the first search.

        Tables are built lazily on the first search of a tick so ticks with no
        replanning incur no map-wide precomputation. Every cost term uses the
        exact same arithmetic as ``step_cost`` and ``_exit_wait_ticks``.
        """
        if self._tables_ready or self._table_world is None or self._table_counts is None:
            return
        world = self._table_world
        counts = self._table_counts
        options = self.options
        threshold = options["occupancy_threshold"]
        penalty = options["occupancy_penalty"]
        jam_factor = options["road_jam_wait_factor"]
        block_ticks = options["jam_block_ticks"]
        block_penalty = options["jam_block_penalty"]
        passages = self._passages
        blocked = self._blocked
        base_costs: dict[int, float] = {}
        entry_waits: dict[int, float] = {}
        entry_blocks: dict[int, float] = {}
        for road_id, road in world.map.roads.items():
            sample = passages.get(road_id)
            if sample is None:
                cost = 1.0
            else:
                ratio = sample[0] / sample[1]
                cost = ratio if ratio > 1.0 else 1.0
            road_count = counts.get(road_id, 0)
            if road_count and road_count / len(road.cells) > threshold:
                cost *= penalty
            base_costs[road_id] = cost
            jam = blocked.get(road_id, 0)
            if jam:
                if jam_factor:
                    entry_waits[road_id] = jam_factor * jam
                if jam > block_ticks and block_penalty:
                    entry_blocks[road_id] = block_penalty
        exit_waits: dict[int, tuple[int, int]] = {}
        for cell_id, occupant in world.occupancy.items():
            if occupant.wait_ticks and occupant.execution_state in ACTIVE:
                exit_waits[cell_id] = (occupant.id, occupant.wait_ticks)
        self._base_costs = base_costs
        self._entry_waits = entry_waits
        self._entry_blocks = entry_blocks
        self._exit_waits = exit_waits
        if world.map is not self._compressed_map:
            self._build_road_compression(world.map)
        self._tables_ready = True

    def _build_road_compression(self, world_map: Map) -> None:
        """
        Precompute one-hop tail jumps for linear directed roads on this map.

        Every standard directed road has no mid-road branches and exits to a
        non-road cell (typically a junction): once a vehicle enters
        ``road.cells[0]``, it must traverse ``road.cells[1:]`` to that unique
        downstream cell. Keeping ``road.cells[0]`` as the heap entry preserves
        the road-entry reservation heuristic while folding the remaining road
        cells into one weighted jump. Non-standard roads fall back to
        cell-by-cell expansion.

        Args:
            world_map (Map): Static warehouse map for the current world.
        """
        road_tail: dict[int, tuple[int, int, int, Cell, tuple[Cell, ...]]] = {}
        cell_pos: dict[int, tuple[int, int]] = {}
        road_cells: dict[int, tuple[Cell, ...]] = {}
        road_exit: dict[int, Cell] = {}
        junction = CellKind.JUNCTION
        for road_id, road in world_map.roads.items():
            cells = road.cells
            length = len(cells)
            if length < 2:
                continue
            linear = True
            for index, cell in enumerate(cells):
                if cell.kind is junction or cell.road is not road:
                    linear = False
                    break
                if index < length - 1:
                    neighbors = cell.neighbors
                    if len(neighbors) != 1 or neighbors[0] is not cells[index + 1]:
                        linear = False
                        break
            if not linear:
                continue
            last_neighbors = cells[-1].neighbors
            if len(last_neighbors) != 1:
                continue
            exit_cell = last_neighbors[0]
            if exit_cell.road is not None:
                continue
            road_cells[road_id] = cells
            road_exit[road_id] = exit_cell
            road_tail[cells[0].id] = (road_id, length - 1, cells[-1].id, exit_cell, cells[1:])
            for index, cell in enumerate(cells):
                cell_pos[cell.id] = (road_id, index)
        self._compressed_map = world_map
        self._road_tail = road_tail
        self._cell_pos = cell_pos
        self._road_cells = road_cells
        self._road_exit = road_exit

    def _search_cached(self, start: Cell, goal: Cell, counts: dict[int, int], vehicle_id: int) -> list[Cell]:
        """
        Run weighted A* using frozen per-tick lookup tables and road-tail compression.

        Linear directed roads are folded after their entry cell ``road.cells[0]``
        so the road-entry reservation heuristic is preserved while intermediate
        road cells are skipped in one weighted hop. Synthetic roads absent from
        ``world.map.roads`` fall back to cell-by-cell expansion via ``step_cost``.

        Args:
            start (Cell): Current vehicle cell.
            goal (Cell): Current movement goal.
            counts (dict[int, int]): Vehicle count per directed road at this tick.
            vehicle_id (int): Vehicle whose own reservation weight is excluded.

        Returns:
            list[Cell]: Planned cells after start, or an empty list when unreachable.
        """
        if start is goal:
            return []
        cell_pos = self._cell_pos
        goal_pos = cell_pos.get(goal.id)
        goal_rid = goal_pos[0] if goal_pos is not None else -1
        goal_idx = goal_pos[1] if goal_pos is not None else -1

        prefix: list[Cell] = []
        search_start = start
        start_pos = cell_pos.get(start.id)
        if start_pos is not None:
            s_rid, s_idx = start_pos
            s_cells = self._road_cells[s_rid]
            if s_rid == goal_rid and goal_idx > s_idx:
                return list(s_cells[s_idx + 1:goal_idx + 1])
            exit_cell = self._road_exit[s_rid]
            prefix = list(s_cells[s_idx + 1:])
            prefix.append(exit_cell)
            if exit_cell is goal:
                return prefix
            search_start = exit_cell

        options = self.options
        entry_factor = options["junction_entry_factor"]
        exit_factor = options["junction_exit_factor"]
        reservation_factor = options["reservation_factor"]
        base_costs = self._base_costs
        entry_waits = self._entry_waits
        entry_blocks = self._entry_blocks
        exit_waits = self._exit_waits
        junction_in = self._junction_entrances
        junction_out = self._junction_exits
        own_in = self._own_junction_entrances.get(vehicle_id)
        own_out = self._own_junction_exits.get(vehicle_id)
        own_roads = self._own.get(vehicle_id, {})
        road_tail = self._road_tail
        road_cells = self._road_cells
        junction = CellKind.JUNCTION
        goal_x = goal.x
        goal_y = goal.y

        start_h = self.heuristic(search_start, goal, vehicle_id)
        tie = count()
        frontier = [(start_h, next(tie), 0.0, search_start)]
        best = {search_start.id: 0.0}
        parents: dict[int, Cell] = {}
        pop = heapq.heappop
        push = heapq.heappush
        inf = float("inf")
        best_get = best.get
        base_get = base_costs.get
        wait_get = exit_waits.get
        tail_get = road_tail.get

        while frontier:
            _, _, cost, current = pop(frontier)
            current_id = current.id
            if cost != best_get(current_id):
                continue
            if current is goal:
                segments: list[tuple[Cell, ...]] = []
                node = current
                while node is not search_start:
                    prev = parents[node.id]
                    tail_info = tail_get(prev.id)
                    if tail_info is not None:
                        rid, _, _, exit_cell, tail_cells = tail_info
                        if node is exit_cell:
                            segments.append(tail_cells + (exit_cell,))
                        else:
                            segments.append(road_cells[rid][1:goal_idx + 1])
                    else:
                        segments.append((node,))
                    node = prev
                route: list[Cell] = prefix
                for segment in reversed(segments):
                    route.extend(segment)
                return route

            tail_info = tail_get(current_id)
            if tail_info is not None:
                rid, tail_len, last_id, exit_cell, _ = tail_info
                road_base = base_costs[rid]
                if rid == goal_rid:
                    new_cost = cost + goal_idx * road_base
                    dest_id = goal.id
                    if new_cost < best_get(dest_id, inf):
                        best[dest_id] = new_cost
                        parents[dest_id] = current
                        push(frontier, (new_cost, next(tie), new_cost, goal))
                else:
                    step_val = tail_len * road_base + 1.0
                    dest_id = exit_cell.id
                    if entry_factor and exit_cell.kind is junction:
                        key = (dest_id, last_id)
                        load = junction_in.get(key, 0.0)
                        if own_in is not None:
                            load -= own_in.get(key, 0.0)
                        if load > 0.0:
                            step_val += entry_factor * load
                    new_cost = cost + step_val
                    if new_cost < best_get(dest_id, inf):
                        best[dest_id] = new_cost
                        parents[dest_id] = current
                        dx = exit_cell.x - goal_x
                        dy = exit_cell.y - goal_y
                        est = float((dx if dx >= 0 else -dx) + (dy if dy >= 0 else -dy))
                        push(frontier, (new_cost + est, next(tie), new_cost, exit_cell))
                continue

            from_junction = current.kind is junction
            for destination in current.neighbors:
                dest_id = destination.id
                road = destination.road
                if road is None:
                    step_val = 1.0
                else:
                    road_id = road.id
                    step_val = base_get(road_id)
                    if step_val is None:
                        step_val = self.step_cost(destination, goal, counts)
                    elif destination is not goal and destination is road.cells[0]:
                        extra = entry_waits.get(road_id)
                        if extra:
                            step_val += extra
                        block_extra = entry_blocks.get(road_id)
                        if block_extra:
                            step_val += block_extra
                if entry_factor and destination.kind is junction:
                    key = (dest_id, current_id)
                    load = junction_in.get(key, 0.0)
                    if own_in is not None:
                        load -= own_in.get(key, 0.0)
                    if load > 0.0:
                        step_val += entry_factor * load
                if from_junction:
                    if exit_factor:
                        key = (current_id, dest_id)
                        load = junction_out.get(key, 0.0)
                        if own_out is not None:
                            load -= own_out.get(key, 0.0)
                        if load > 0.0:
                            step_val += exit_factor * load
                    wait_entry = wait_get(dest_id)
                    if wait_entry is not None and wait_entry[0] != vehicle_id:
                        step_val += wait_entry[1]
                new_cost = cost + step_val
                if new_cost < best_get(dest_id, inf):
                    best[dest_id] = new_cost
                    parents[dest_id] = current
                    dx = destination.x - goal_x
                    dy = destination.y - goal_y
                    est = float((dx if dx >= 0 else -dx) + (dy if dy >= 0 else -dy))
                    if reservation_factor and road is not None and destination is road.cells[0]:
                        est += reservation_factor * self._other_road_load(road.id, own_roads)
                    push(frontier, (new_cost + est, next(tie), new_cost, destination))
        return []

    def _search(self, start: Cell, goal: Cell, counts: dict[int, int], vehicle_id: int) -> list[Cell]:
        """
        Search directed canonical cells, reopening improved nodes as needed.

        The returned plan excludes start. Reservation-biased h is not admissible,
        so the first goal popped is a feasible route without an optimality claim.
        An unreachable goal returns an empty plan and is retried next tick.

        Args:
            start (Cell): Current vehicle cell.
            goal (Cell): Current movement goal.
            counts (dict[int, int]): Vehicle count per directed road at this tick.
            vehicle_id (int): Vehicle whose own reservation weight is excluded.

        Returns:
            list[Cell]: Planned cells after start, or an empty list when unreachable.
        """
        self.search_count += 1
        if self._table_counts is counts:
            self._ensure_search_tables()
            route = self._search_cached(start, goal, counts, vehicle_id)
        else:
            route = weighted_route(
                start, goal,
                lambda source, destination: self._edge_cost(
                    source, destination, goal, counts, vehicle_id
                ),
                lambda cell: self.heuristic(cell, goal, vehicle_id),
            )
        if not route and start is not goal:
            self.empty_search_count += 1
        return route

    def _planned_road_entry_blocked(self, vehicle: VehicleView, blocked: set[int]) -> bool:
        """Check the occupant of the first directed road entrance on the plan."""
        entry = next((cell for cell in vehicle.plan if cell.kind is not CellKind.JUNCTION), None)
        if entry is None or entry.road is None or entry is not entry.road.entry():
            return False
        occupant = self._occupancy.get(entry.id)
        return occupant is not None and occupant.id in blocked

    def _claim_scores(
        self, world: WorldView, updates: Mapping[int, MovementPlan],
    ) -> dict[int, float]:
        """
        Compute the complete arbitration score for every active vehicle.

        The planner reads the generic state from the snapshot: consecutive wait
        ticks, whether the vehicle is on a junction cell, and the two scenario
        weights. It adds its own weighted ranked junction exit demand for
        contested junction claimants and submits the whole score. The kernel
        compares the submitted values directly; it does not add waiting or
        position terms.

        Args:
            world (WorldView): Read-only fleet snapshot for this tick.
            updates (Mapping[int, MovementPlan]): Replacement plans chosen by this tick.

        Returns:
            dict[int, float]: Complete claim score per active on-grid vehicle.
        """
        requests: dict[int, Cell] = {}
        routes: list[tuple[int, Cell, tuple[Cell, ...]]] = []
        scores: dict[int, float] = {}
        for vehicle in world.vehicles.values():
            if vehicle.cell is None or vehicle.goal is None or vehicle.execution_state not in ACTIVE:
                continue
            update = updates.get(vehicle.id)
            route = tuple(update.steps) if update is not None else tuple(vehicle.plan)
            routes.append((vehicle.id, vehicle.cell, route))
            score = world.junction_wait_weight * vehicle.wait_ticks
            if vehicle.cell.kind is CellKind.JUNCTION:
                score += world.junction_position_bonus
            scores[vehicle.id] = score
            if route and route[0] is not vehicle.cell:
                requests[vehicle.id] = route[0]
        weight = self.options["junction_exit_weight"]
        if weight:
            cached_exits = self._own_junction_exits if self._junction_stats_world is world else None
            reservations = JunctionExitReservations(
                requests,
                routes,
                profile=self.junction_reservation_profile,
                cached_exits=cached_exits,
                recompute_ids=updates,
            )
            for identity, target in requests.items():
                if target.kind is not CellKind.JUNCTION:
                    continue
                load = reservations.exit_load(target, identity)
                if load:
                    scores[identity] += weight * load
        return scores

    def update(self, world: WorldView) -> PlanUpdates:
        """
        Plan missing routes and replan blocked vehicles at or before junctions.

        Rejected moves leave the engine plan unchanged and set the structured
        vehicle movement state; the kernel compares planner-provided claim scores,
        rotates legal cycles and rejects swaps, so the planner never inserts extra
        waiting steps itself.

        Args:
            world (WorldView): Read-only positions, goals, queued steps and occupancy.

        Returns:
            PlanUpdates: Replacement routes for vehicles that need a new plan and
            complete claim scores for every active on-grid vehicle.
        """
        self._occupancy = world.occupancy
        counts = self._observe(world)
        self._refresh_reservations(world)
        self._refresh_junction_stats(world)
        self._table_world = world
        self._table_counts = counts
        self._tables_ready = False
        try:
            blocked = {
                vehicle.id for vehicle in world.vehicles.values()
                if vehicle.movement_state.is_traffic_blocked
            }
            updates: dict[int, MovementPlan] = {}
            for vehicle in world.vehicles.values():
                if vehicle.cell is None or vehicle.goal is None or vehicle.execution_state not in ACTIVE:
                    continue
                next_cell = vehicle.plan[0] if vehicle.plan else None
                at_junction = vehicle.cell.kind is CellKind.JUNCTION
                approaching = next_cell is not None and next_cell.kind is CellKind.JUNCTION
                blocked_here = vehicle.id in blocked
                lookahead = at_junction and self._planned_road_entry_blocked(vehicle, blocked)
                needs_route = not vehicle.plan or vehicle.plan[-1] is not vehicle.goal
                if needs_route or ((at_junction or approaching) and blocked_here) or lookahead:
                    route = self._search(vehicle.cell, vehicle.goal, counts, vehicle.id)
                    if tuple(route) != vehicle.plan:
                        updates[vehicle.id] = MovementPlan(route)
        finally:
            self._table_world = None
            self._table_counts = None
            self._tables_ready = False
        return PlanUpdates(updates, self._claim_scores(world, updates))
