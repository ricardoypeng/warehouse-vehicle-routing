"""Match available vehicles to pending tasks by minimum total pickup distance."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from heapq import heappop, heappush, nsmallest
from typing import Any

from algorithms.spec import AlgorithmSpec
from framework.backend.contracts import Algorithm, AssignmentUpdates, ComputeBackend, WorldView
from framework.backend.domain import Map, TaskState
from framework.utils.graph import DistanceCache


@dataclass(slots=True)
class _Edge:
    """Directed residual edge in the transportation min-cost flow network."""

    target: int
    reverse: int
    capacity: int
    cost: float


def _solve_assignment(
    costs: Sequence[Sequence[float]],
) -> tuple[list[int], list[float], list[float]]:
    """
    Solve a rectangular assignment and return its matching and dual potentials.

    Args:
        costs (Sequence[Sequence[float]]): Nonempty finite cost matrix with
            at least as many columns as rows.

    Returns:
        tuple[list[int], list[float], list[float]]: Selected zero-based column
        for each row, row duals and column duals. Row dual plus column dual is at
        most the edge cost, matched edges are tight, and column duals are not
        positive.
    """
    row_count = len(costs)
    column_count = len(costs[0])
    row_potential = [0.0] * (row_count + 1)
    column_potential = [0.0] * (column_count + 1)
    matched_row = [0] * (column_count + 1)
    predecessor = [0] * (column_count + 1)

    # Index zero is the search root; real rows and columns are one-based.
    for row in range(1, row_count + 1):
        matched_row[0] = row
        slack = [float("inf")] * (column_count + 1)
        visited = [False] * (column_count + 1)
        column = 0
        while True:
            visited[column] = True
            current_row = matched_row[column]
            current_costs = costs[current_row - 1]
            delta = float("inf")
            next_column = 0
            for candidate, cost in enumerate(current_costs, start=1):
                if visited[candidate]:
                    continue
                reduced_cost = cost - row_potential[current_row] - column_potential[candidate]
                if reduced_cost < slack[candidate]:
                    slack[candidate] = reduced_cost
                    predecessor[candidate] = column
                # At equal slack, a free column can terminate this search.
                if slack[candidate] < delta or (
                    slack[candidate] == delta and matched_row[candidate] == 0 and matched_row[next_column] != 0
                ):
                    delta = slack[candidate]
                    next_column = candidate

            for candidate in range(column_count + 1):
                if visited[candidate]:
                    row_potential[matched_row[candidate]] += delta
                    column_potential[candidate] -= delta
                else:
                    slack[candidate] -= delta

            column = next_column
            if matched_row[column] == 0:
                break

        while column:
            previous = predecessor[column]
            matched_row[column] = matched_row[previous]
            column = previous

    assignment = [-1] * row_count
    for column in range(1, column_count + 1):
        if matched_row[column]:
            assignment[matched_row[column] - 1] = column - 1
    return assignment, row_potential[1:], column_potential[1:]


def _minimum_cost_columns(costs: Sequence[Sequence[float]]) -> list[int]:
    """
    Solve a rectangular assignment with the shortest-augmenting-path Hungarian algorithm.

    Args:
        costs (Sequence[Sequence[float]]): Nonempty finite cost matrix with
            at least as many columns as rows.

    Returns:
        list[int]: Selected zero-based column for each row.
    """
    return _solve_assignment(costs)[0]


class Hungarian(Algorithm):
    """Maximize reachable assignments, then minimize their total pickup distance."""

    def __init__(self, *, backend: ComputeBackend | None = None, options: dict[str, Any] | None = None) -> None:
        """
        Initialize this allocator and its per-map directed-distance cache.

        Args:
            backend (ComputeBackend | None): Optional interchangeable route scorer.
            options (dict[str, Any] | None): Algorithm parameter values.
        """
        super().__init__(backend=backend, options=options)
        self._map: Map | None = None
        self._cache: DistanceCache | None = None

    def assign(self, world: WorldView) -> AssignmentUpdates:
        """
        Propose one-to-one assignments for the current snapshot.

        When vehicles do not outnumber tasks, the allocator groups pending tasks
        by pickup cell and models each group's task count as a capacity. A fleet
        sharing one start cell uses the shared cost row directly. Otherwise the
        nearest-cell assignment is used when it respects every capacity, and
        capacity conflicts are solved on the pickup groups, so one
        over-subscribed pickup cell does not expand the task matrix. Vehicles
        that cannot reach any pickup cell stay unmatched. The exact task-level
        solver is used only when tasks are fewer than vehicles (tasks are rows).

        Args:
            world (WorldView): Map, vehicle availability and released tasks.

        Returns:
            AssignmentUpdates: Reachable pairs keyed by vehicle ID.
        """
        if world.map is not self._map:
            self._map = world.map
            self._cache = None

        starts: dict[int, int] = {}
        for vehicle in sorted(world.vehicles.values(), key=lambda vehicle: vehicle.id):
            start = vehicle.cell or vehicle.parking_exit
            if vehicle.available and start is not None:
                starts[vehicle.id] = start.id
        if not starts:
            return AssignmentUpdates({})

        pending = (task for task in world.tasks.values() if task.state == TaskState.PENDING)
        pickups = {
            task.id: task.pickup.id
            for task in sorted(pending, key=lambda task: (task.release_tick, task.id))
        }
        if not pickups:
            return AssignmentUpdates({})

        cache = self._cache
        if cache is None:
            cache = DistanceCache(world.map)
            self._cache = cache
        if len(starts) <= len(pickups):
            group_cells, task_lists, capacities = self._group_columns(pickups)
            group_costs = self._group_distances(cache, starts, group_cells)
            grouped = self._group_assignment(
                starts,
                [group_costs[cell] for cell in starts.values()],
                task_lists,
                capacities,
            )
            return AssignmentUpdates(grouped)
        return self._assign_task_level(
            cache, pickups, starts, False,
            map_cell_count=len(world.map.cells),
        )

    def _assign_task_level(
        self, cache: DistanceCache, rows: dict[int, int], columns: dict[int, int],
        rows_are_vehicles: bool, *, map_cell_count: int,
    ) -> AssignmentUpdates:
        """
        Solve the exact task-level assignment matrix.

        Args:
            cache (DistanceCache): Directed distance tables for the current map.
            rows (dict[int, int]): Row entity ID to cell ID, in solver order.
            columns (dict[int, int]): Column entity ID to cell ID, in solver order.
            rows_are_vehicles (bool): Whether the row entities are vehicles.
            map_cell_count (int): Number of cells in the static map.

        Returns:
            AssignmentUpdates: Reachable pairs keyed by vehicle ID.
        """
        # Every finite shortest path is shorter than the number of map cells.
        # One unreachable slot must cost more than all real pairs combined.
        unreachable = float(len(rows) * map_cell_count + 1)
        costs_by_cell = self._cost_rows(cache, rows, columns, rows_are_vehicles, unreachable)
        column_ids = list(columns)
        row_count = len(rows)
        if len(costs_by_cell) == 1:
            # Identical rows occur when every row shares one cell (for example,
            # all pending tasks share one pickup cell). Selecting the cheapest
            # columns already solves this matrix.
            row_costs = next(iter(costs_by_cell.values()))
            matched = nsmallest(row_count, range(len(columns)), key=row_costs.__getitem__)
        else:
            if row_count < len(columns):
                retained: set[int] = set()
                # Other rows can occupy at most row_count - 1 columns. Any
                # assignment outside a row's cheapest row_count columns can
                # move to an unused retained column without increasing cost.
                for row_costs in costs_by_cell.values():
                    retained.update(nsmallest(row_count, range(len(columns)), key=row_costs.__getitem__))
                if len(retained) < len(columns):
                    indices = sorted(retained)
                    column_ids = [column_ids[index] for index in indices]
                    costs_by_cell = {
                        cell: [row_costs[index] for index in indices]
                        for cell, row_costs in costs_by_cell.items()
                    }
            matched = _minimum_cost_columns([costs_by_cell[cell] for cell in rows.values()])

        result = {}
        for (row_id, cell), column in zip(rows.items(), matched):
            if costs_by_cell[cell][column] < unreachable:
                column_id = column_ids[column]
                vehicle_id, task_id = (row_id, column_id) if rows_are_vehicles else (column_id, row_id)
                result[vehicle_id] = task_id
        return AssignmentUpdates(result)

    @staticmethod
    def _group_columns(
        pickups: dict[int, int],
    ) -> tuple[list[int], list[list[int]], list[int]]:
        """
        Group pending task IDs by pickup cell in first-seen column order.

        Args:
            pickups (dict[int, int]): Task ID to pickup cell ID, in solver order.

        Returns:
            tuple[list[int], list[list[int]], list[int]]: Distinct pickup cells,
            their task ID lists, and their task-count capacities.
        """
        task_groups: dict[int, list[int]] = {}
        for task_id, cell_id in pickups.items():
            task_groups.setdefault(cell_id, []).append(task_id)
        cells = list(task_groups)
        return cells, [task_groups[cell] for cell in cells], [len(task_groups[cell]) for cell in cells]

    @staticmethod
    def _group_distances(
        cache: DistanceCache, starts: dict[int, int], group_cells: list[int],
    ) -> dict[int, list[float]]:
        """
        Build row-cell to pickup-group distances, searching from the smaller side.

        Forward tables start at each distinct vehicle cell. When pickup cells are
        fewer, reverse tables start at each pickup cell instead, so a fleet with
        many distinct starts and few pickup cells needs only one table. Rows are
        keyed by vehicle cell because every vehicle at the same cell shares costs.

        Args:
            cache (DistanceCache): Directed distance tables for the current map.
            starts (dict[int, int]): Vehicle ID to start cell ID, in solver order.
            group_cells (list[int]): Pickup cell IDs in group order.

        Returns:
            dict[int, list[float]]: Cost row per distinct start cell, indexed by
            pickup group position.
        """
        row_cells = list(dict.fromkeys(starts.values()))
        by_cell: dict[int, list[float]] = {}
        if len(row_cells) <= len(group_cells):
            for cell in row_cells:
                table = cache.table(cell)
                by_cell[cell] = [cache.distance(table, group) for group in group_cells]
        else:
            columns: list[list[float]] = []
            for group in group_cells:
                table = cache.table(group, reverse=True)
                columns.append([cache.distance(table, cell) for cell in row_cells])
            by_cell = {
                cell: [columns[group][index] for group in range(len(group_cells))]
                for index, cell in enumerate(row_cells)
            }
        return by_cell

    @staticmethod
    def _group_assignment(
        starts: dict[int, int], costs: list[list[float]],
        task_lists: list[list[int]], capacities: list[int],
    ) -> dict[int, int]:
        """
        Assign vehicles by pickup group while respecting per-group task counts.

        Tasks sharing a pickup cell are interchangeable for cost. The relaxed
        nearest-group assignment is optimal whenever it respects every capacity;
        otherwise the capacitated group assignment is solved on the group model,
        so one over-subscribed pickup cell does not force the task-level matrix.

        Args:
            starts (dict[int, int]): Vehicle ID to start cell ID, in solver order.
            costs (list[list[float]]): Row to pickup-group distances in group order.
            task_lists (list[list[int]]): Task IDs per pickup group.
            capacities (list[int]): Pending task count per pickup group.

        Returns:
            dict[int, int]: Vehicle to task assignment. Unreachable vehicles are
            left out of the proposal and do not occupy a pickup group slot.
        """
        if costs and all(row_costs == costs[0] for row_costs in costs):
            chosen = Hungarian._single_cost_row(costs[0], capacities, len(costs))
        else:
            chosen = []
            used = [0] * len(capacities)
            for row_costs in costs:
                best_group = -1
                best_distance = float("inf")
                for group, distance in enumerate(row_costs):
                    if distance < best_distance:
                        best_distance = distance
                        best_group = group
                chosen.append(best_group if best_group >= 0 else None)
                if best_group >= 0:
                    used[best_group] += 1
            if any(used[group] > capacities[group] for group in range(len(capacities))):
                distinct = {tuple(row_costs) for row_costs in costs}
                if len(distinct) <= 16 and len(costs) >= 8 * len(distinct):
                    chosen = Hungarian._transport_groups(costs, capacities)
                else:
                    chosen = Hungarian._capacitated_groups(costs, capacities)
        result: dict[int, int] = {}
        offsets = [0] * len(task_lists)
        for (vehicle_id, _), group in zip(starts.items(), chosen):
            if group is None:
                continue
            result[vehicle_id] = task_lists[group][offsets[group]]
            offsets[group] += 1
        return result

    @staticmethod
    def _transport_groups(
        costs: list[list[float]], capacities: list[int],
    ) -> list[int | None]:
        """
        Solve the group assignment by min-cost flow over distinct cost rows.

        Vehicles sharing a start cell have identical cost rows, so their count
        becomes the supply of one transportation source instead of one solver
        row per vehicle. Successive shortest augmenting paths then move supply
        to pickup groups within their capacities. All vehicles of one source are
        interchangeable, so the exact minimum cost is preserved while the flow
        network stays small.

        Args:
            costs (list[list[float]]): Row to pickup-group distances in group order.
            capacities (list[int]): Pending task count per pickup group.

        Returns:
            list[int | None]: Pickup group index per row; None for unmatched rows.
        """
        unique_costs: list[list[float]] = []
        supplies: list[int] = []
        rows_by_source: list[list[int]] = []
        position_of: dict[tuple[float, ...], int] = {}
        for row_index, row_costs in enumerate(costs):
            key = tuple(row_costs)
            position = position_of.get(key)
            if position is None:
                position = len(unique_costs)
                position_of[key] = position
                unique_costs.append(row_costs)
                supplies.append(0)
                rows_by_source.append([])
            supplies[position] += 1
            rows_by_source[position].append(row_index)

        source = 0
        row_offset = 1
        group_offset = row_offset + len(unique_costs)
        sink = group_offset + len(capacities)
        node_count = sink + 1
        graph: list[list[_Edge]] = [[] for _ in range(node_count)]

        def add_edge(start: int, end: int, capacity: int, cost: float) -> None:
            """Add one directed edge with its residual reverse edge."""
            graph[start].append(_Edge(end, len(graph[end]), capacity, cost))
            graph[end].append(_Edge(start, len(graph[start]) - 1, 0, -cost))

        for position, supply in enumerate(supplies):
            add_edge(source, row_offset + position, supply, 0.0)
        forward_edges: dict[tuple[int, int], tuple[int, int, int]] = {}
        for position, row_costs in enumerate(unique_costs):
            for group, cost in enumerate(row_costs):
                if cost == float("inf"):
                    continue
                add_edge(row_offset + position, group_offset + group, supplies[position], cost)
                forward_edges[position, group] = (
                    row_offset + position,
                    len(graph[row_offset + position]) - 1,
                    supplies[position],
                )
        for group, capacity in enumerate(capacities):
            add_edge(group_offset + group, sink, capacity, 0.0)

        infinity = float("inf")
        total_supply = sum(supplies)
        potential = [0.0] * node_count
        while True:
            distance = [infinity] * node_count
            previous_node = [-1] * node_count
            previous_edge = [-1] * node_count
            distance[source] = 0.0
            heap: list[tuple[float, int]] = [(0.0, source)]
            while heap:
                current, node = heappop(heap)
                if current > distance[node]:
                    continue
                for edge_index, edge in enumerate(graph[node]):
                    if edge.capacity <= 0:
                        continue
                    target = edge.target
                    reduced = edge.cost + potential[node] - potential[target]
                    candidate = current + reduced
                    if candidate < distance[target] - 1e-12:
                        distance[target] = candidate
                        previous_node[target] = node
                        previous_edge[target] = edge_index
                        heappush(heap, (candidate, target))
            if distance[sink] == infinity:
                break
            for node in range(node_count):
                if distance[node] < infinity:
                    potential[node] += distance[node]
            bottleneck = total_supply
            node = sink
            while node != source:
                parent = previous_node[node]
                edge = graph[parent][previous_edge[node]]
                if edge.capacity < bottleneck:
                    bottleneck = edge.capacity
                node = parent
            node = sink
            while node != source:
                parent = previous_node[node]
                edge = graph[parent][previous_edge[node]]
                edge.capacity -= bottleneck
                graph[node][edge.reverse].capacity += bottleneck
                node = parent

        chosen: list[int | None] = [None] * len(costs)
        for position, row_indices in enumerate(rows_by_source):
            cursor = 0
            for group in range(len(capacities)):
                edge_info = forward_edges.get((position, group))
                if edge_info is None:
                    continue
                row_node, edge_index, original_capacity = edge_info
                flow = original_capacity - graph[row_node][edge_index].capacity
                for _ in range(min(flow, len(row_indices) - cursor)):
                    chosen[row_indices[cursor]] = group
                    cursor += 1
                if cursor == len(row_indices):
                    break
        return chosen

    @staticmethod
    def _single_cost_row(
        row_costs: list[float], capacities: list[int], row_count: int,
    ) -> list[int | None]:
        """
        Assign identical cost rows to the cheapest pickup groups under capacity.

        Every row pays the same distance to a pickup group, so taking whole
        groups in distance order until every row is placed is optimal. Vehicles
        without a reachable group stay unmatched.

        Args:
            row_costs (list[float]): Shared distance to each pickup group.
            capacities (list[int]): Pending task count per pickup group.
            row_count (int): Number of vehicles to assign.

        Returns:
            list[int | None]: Pickup group index per row; None for unmatched rows.
        """
        chosen: list[int | None] = []
        for group in sorted(range(len(row_costs)), key=lambda group: (row_costs[group], group)):
            if row_costs[group] == float("inf"):
                break
            take = min(capacities[group], row_count - len(chosen))
            if take <= 0:
                break
            chosen.extend([group] * take)
        while len(chosen) < row_count:
            chosen.append(None)
        return chosen

    @staticmethod
    def _capacitated_groups(
        costs: list[list[float]], capacities: list[int],
    ) -> list[int | None]:
        """
        Solve the maximum-cardinality minimum-cost assignment with group capacities.

        The slot matrix is generated column by column: every pickup group starts
        with one slot, and column duals from the Hungarian solver add one slot
        whenever a group still has capacity and some row would become cheaper.
        The loop stops when no improving slot exists, so the grouped optimum is
        exact without materialising every task column.

        Args:
            costs (list[list[float]]): Row to pickup-group distances in group order.
            capacities (list[int]): Pending task count per pickup group.

        Returns:
            list[int | None]: Pickup group index per row. Unreachable rows stay
            None and do not consume a pickup group slot.
        """
        row_count = len(costs)
        group_count = len(capacities)
        finite = [cost for row_costs in costs for cost in row_costs if cost != float("inf")]
        max_cost = max(finite) if finite else 1.0
        unreachable = max_cost * row_count + 1.0
        nearest_groups: list[int] = []
        nearest_counts = [0] * group_count
        for row_costs in costs:
            best_group = -1
            best_distance = float("inf")
            for group, distance in enumerate(row_costs):
                if distance < best_distance:
                    best_distance = distance
                    best_group = group
            nearest_groups.append(best_group)
            if best_group >= 0:
                nearest_counts[best_group] += 1
        extra_demand = [0] * group_count
        overflow_groups = {
            group for group in range(group_count) if nearest_counts[group] > capacities[group]
        }
        if overflow_groups:
            alternatives = min(5, group_count)
            for row_costs, group in zip(costs, nearest_groups):
                if group not in overflow_groups:
                    continue
                for candidate in nsmallest(alternatives, range(group_count), key=row_costs.__getitem__):
                    if candidate != group and row_costs[candidate] != float("inf"):
                        extra_demand[candidate] += 1
        effective_capacities = [min(capacity, row_count) for capacity in capacities]
        slots: list[int] = []
        for group in range(group_count):
            if effective_capacities[group] <= 0:
                continue
            wanted = max(1, nearest_counts[group] + extra_demand[group])
            slots.extend([group] * min(effective_capacities[group], wanted))
        while len(slots) < row_count:
            slots.append(-1)
        while True:
            matrix = [
                [row_costs[group] if group >= 0 and row_costs[group] != float("inf") else unreachable
                 for group in slots]
                for row_costs in costs
            ]
            matched_slots, row_duals, _ = _solve_assignment(matrix)
            allocated = [0] * group_count
            for group in slots:
                if group >= 0:
                    allocated[group] += 1
            additions: list[int] = []
            for group in range(group_count):
                if allocated[group] >= effective_capacities[group]:
                    continue
                price = float("inf")
                for row in range(row_count):
                    cost = costs[row][group]
                    if cost == float("inf"):
                        continue
                    candidate = cost - row_duals[row]
                    if candidate < price:
                        price = candidate
                if price < -1e-9:
                    additions.append(group)
            if not additions:
                break
            slots.extend(additions)
        matched: list[int | None] = []
        for row, column in enumerate(matched_slots):
            group = slots[column]
            if group < 0 or costs[row][group] == float("inf"):
                matched.append(None)
            else:
                matched.append(group)
        return matched

    @staticmethod
    def _cost_rows(
        cache: DistanceCache, rows: dict[int, int], columns: dict[int, int],
        rows_are_vehicles: bool, unreachable: float,
    ) -> dict[int, list[float]]:
        """
        Reuse cost rows by cell and search from the smaller set of distinct endpoints.

        Args:
            cache (DistanceCache): Directed distance tables for the current map.
            rows (dict[int, int]): Row entity ID to cell ID, in solver order.
            columns (dict[int, int]): Column entity ID to cell ID, in solver order.
            rows_are_vehicles (bool): Whether the row cells are vehicle starts.
            unreachable (float): Finite substitute for an unreachable pair.

        Returns:
            dict[int, list[float]]: Cost row per distinct row cell.
        """
        row_cells = dict.fromkeys(rows.values())
        column_positions: dict[int, list[int]] = {}
        for index, cell in enumerate(columns.values()):
            column_positions.setdefault(cell, []).append(index)

        costs: dict[int, list[float]] = {}
        if len(row_cells) <= len(column_positions):
            for cell in row_cells:
                table = cache.table(cell, reverse=not rows_are_vehicles)
                by_cell = {other: min(cache.distance(table, other), unreachable) for other in column_positions}
                costs[cell] = [by_cell[other] for other in columns.values()]
        else:
            costs = {cell: [unreachable] * len(columns) for cell in row_cells}
            for other, positions in column_positions.items():
                table = cache.table(other, reverse=rows_are_vehicles)
                for cell, cost_row in costs.items():
                    cost = min(cache.distance(table, cell), unreachable)
                    for position in positions:
                        cost_row[position] = cost
        return costs


ALGORITHMS = [
    AlgorithmSpec("assignment", "hungarian", "匈牙利算法", "Hungarian", "优先派出最多可达任务，再最小化总取货距离"),
]
