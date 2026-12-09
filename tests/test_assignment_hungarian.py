"""Check Hungarian assignment against greedy counterexamples and exhaustive matching."""

from __future__ import annotations

from array import array
from itertools import product
import unittest
from unittest.mock import patch

from algorithms.assignment.hungarian import Hungarian, _minimum_cost_columns, _solve_assignment
from algorithms.assignment.standard import RoadGreedy
from algorithms.planning.standard import ShortestPath
from framework.backend.config import Config
from framework.backend.contracts import AssignmentUpdates
from framework.backend.cpu.engine import Engine
from framework.backend.domain import CellKind, ExecutionState, Map, TaskState
from framework.utils.graph import DistanceCache, distances_to


class RecordingCache(DistanceCache):
    """Record each distance-table lookup made by the allocator."""

    def __init__(self, world_map: Map) -> None:
        super().__init__(world_map)
        self.lookups: list[tuple[int, bool]] = []

    def table(self, cell_id: int, *, reverse: bool = False) -> array:
        """Store one lookup key, then delegate to the bounded cache."""
        self.lookups.append((cell_id, reverse))
        return super().table(cell_id, reverse=reverse)


class HungarianTests(unittest.TestCase):
    def test_global_pickup_minimum_beats_greedy(self) -> None:
        engine = Engine(Config(vehicles=2, tasks=2, device="cpu"), Hungarian(), ShortestPath())
        first, second, pickup_a, pickup_b = engine.world.map.access_points[:4]
        for vehicle, cell in zip(engine.world.vehicles.values(), (first, second)):
            vehicle.cell = cell
            vehicle.execution_state = ExecutionState.IDLE
        for task, pickup in zip(engine.world.tasks.values(), (pickup_a, pickup_b)):
            task.pickup = pickup
        costs = {
            first.id: {pickup_a.id: 1.0, pickup_b.id: 2.0},
            second.id: {pickup_a.id: 2.0, pickup_b.id: 100.0},
        }
        view = engine.view()
        with (
            patch.object(DistanceCache, "table", side_effect=lambda cell, **_: costs[cell]),
            patch.object(DistanceCache, "distance", side_effect=lambda table, cell: table[cell]),
        ):
            self.assertEqual(dict(RoadGreedy().assign(view).assignments), {0: 0, 1: 1})
            self.assertEqual(dict(Hungarian().assign(view).assignments), {0: 1, 1: 0})
            costs[second.id][pickup_b.id] = float("inf")
            self.assertEqual(dict(Hungarian().assign(view).assignments), {0: 1, 1: 0})
            costs[first.id][pickup_b.id] = float("inf")
            self.assertEqual(dict(Hungarian().assign(view).assignments), {0: 0})

    def test_directed_rectangular_matching_agrees_with_exhaustive_search(self) -> None:
        allocator = Hungarian()
        for vehicle_count, task_count in ((3, 6), (6, 3)):
            with self.subTest(vehicle_count=vehicle_count, task_count=task_count):
                engine = Engine(
                    Config(vehicles=vehicle_count, tasks=task_count, device="cpu"), allocator, ShortestPath(),
                )
                engine.assign(AssignmentUpdates({0: 0}))
                points = engine.world.map.access_points
                for vehicle in list(engine.world.vehicles.values())[1:-1]:
                    vehicle.cell = points[vehicle.id * 3]
                    vehicle.execution_state = ExecutionState.RETURNING
                if task_count > 3:
                    engine.world.tasks[1].state = TaskState.SCHEDULED
                    engine.world.tasks[2].pickup = engine.world.map.shelves[0].cells[0]
                    engine.world.tasks[3].pickup = engine.world.tasks[4].pickup
                view = engine.view()
                vehicles = [vehicle for vehicle in view.vehicles.values() if vehicle.available]
                pending = [task for task in view.tasks.values() if task.state == TaskState.PENDING]
                distances = {task.id: distances_to(view.map, task.pickup) for task in pending}
                costs: dict[tuple[int, int], int] = {}
                for vehicle in vehicles:
                    start = vehicle.cell or vehicle.parking_exit
                    assert start is not None
                    for task in pending:
                        if start.id in distances[task.id]:
                            costs[vehicle.id, task.id] = distances[task.id][start.id]

                def score(pairs: list[tuple[int, int]]) -> tuple[int, int]:
                    return -len(pairs), sum(costs[pair] for pair in pairs)

                expected = (0, 0)
                task_choices = [None, *(task.id for task in pending)]
                for choices in product(task_choices, repeat=len(vehicles)):
                    pairs = [(vehicle.id, task) for vehicle, task in zip(vehicles, choices) if task is not None]
                    if len({task for _, task in pairs}) == len(pairs) and all(pair in costs for pair in pairs):
                        expected = min(expected, score(pairs))

                actual = allocator.assign(view).assignments
                self.assertEqual(len(set(actual.values())), len(actual))
                self.assertEqual(score(list(actual.items())), expected)
                self.assertEqual(allocator.assign(view).assignments, actual)

    def test_shared_exit_ties_use_release_order_and_busy_fleet_skips_bfs(self) -> None:
        allocator = Hungarian()
        engine = Engine(Config(vehicles=2, tasks=3, device="cpu"), allocator, ShortestPath())
        for task in engine.world.tasks.values():
            task.pickup = engine.world.map.access_points[0]
            task.release_tick = (task.id + 1) % 3
        updates = allocator.assign(engine.view())
        self.assertEqual(dict(updates.assignments), {0: 2, 1: 0})
        engine.assign(updates)
        with patch.object(DistanceCache, "table", side_effect=AssertionError("Unneeded BFS")):
            self.assertEqual(dict(allocator.assign(engine.view()).assignments), {})

    def test_task_major_candidate_pruning_preserves_optimum(self) -> None:
        allocator = Hungarian()
        engine = Engine(Config(vehicles=40, tasks=6, device="cpu"), allocator, ShortestPath())
        access_points = engine.world.map.access_points
        for index, task in enumerate(sorted(engine.world.tasks.values(), key=lambda task: task.id)):
            task.pickup = access_points[10 + index]
        for vehicle, cell in zip(engine.world.vehicles.values(), access_points[20:60]):
            vehicle.cell = cell
            vehicle.execution_state = ExecutionState.IDLE
        view = engine.view()
        pending = sorted(
            (task for task in view.tasks.values() if task.state == TaskState.PENDING),
            key=lambda task: (task.release_tick, task.id),
        )
        starts = {
            vehicle.id: vehicle.cell.id
            for vehicle in view.vehicles.values()
            if vehicle.cell is not None
        }
        distances = {task.pickup.id: distances_to(view.map, task.pickup) for task in pending}
        unreachable = float(len(pending) * len(view.map.cells) + 1)
        full_costs = [
            [min(distances[task.pickup.id][cell_id], unreachable) for cell_id in starts.values()]
            for task in pending
        ]
        full_match = _minimum_cost_columns(full_costs)
        optimum = sum(
            full_costs[row][column]
            for row, column in enumerate(full_match)
            if full_costs[row][column] < unreachable
        )
        optimum_count = sum(
            1 for row, column in enumerate(full_match) if full_costs[row][column] < unreachable
        )

        with patch(
            "algorithms.assignment.hungarian._minimum_cost_columns", wraps=_minimum_cost_columns,
        ) as solve:
            actual = allocator.assign(view).assignments

        solve.assert_called_once()
        candidate_costs = solve.call_args.args[0]
        self.assertLessEqual(len(candidate_costs[0]), len(pending) * len(pending))
        self.assertEqual(len(actual), optimum_count)
        tasks_by_id = {task.id: task for task in pending}
        actual_cost = sum(
            distances[tasks_by_id[task_id].pickup.id][starts[vehicle_id]]
            for vehicle_id, task_id in actual.items()
        )
        self.assertEqual(actual_cost, optimum)

    def test_column_side_cost_rows_preserve_optimum(self) -> None:
        allocator = Hungarian()
        engine = Engine(Config(vehicles=3, tasks=4, device="cpu"), allocator, ShortestPath())
        first_pickup = engine.world.map.access_points[0]
        second_pickup = engine.world.map.access_points[-1]
        tasks = sorted(engine.world.tasks.values(), key=lambda task: (task.release_tick, task.id))
        for index, task in enumerate(tasks):
            task.pickup = first_pickup if index % 2 == 0 else second_pickup
        for vehicle, cell in zip(engine.world.vehicles.values(), engine.world.map.access_points[1:4]):
            vehicle.cell = cell
            vehicle.execution_state = ExecutionState.IDLE
        view = engine.view()
        starts: dict[int, int] = {}
        for vehicle in view.vehicles.values():
            if vehicle.cell is not None:
                starts[vehicle.id] = vehicle.cell.id
        pickups: dict[int, int] = {}
        for task in sorted(view.tasks.values(), key=lambda task: (task.release_tick, task.id)):
            if task.state == TaskState.PENDING:
                pickups[task.id] = task.pickup.id
        self.assertEqual(len(set(starts.values())), 3)
        self.assertEqual(set(pickups.values()), {first_pickup.id, second_pickup.id})

        # More distinct row cells than column cells selects the column-side path.
        cache = RecordingCache(view.map)
        costs = Hungarian._cost_rows(cache, starts, pickups, True, 10_000.0)
        self.assertEqual(cache.lookups, [(first_pickup.id, True), (second_pickup.id, True)])
        first_distances = distances_to(view.map, first_pickup)
        second_distances = distances_to(view.map, second_pickup)
        expected_costs = []
        for cell_id in starts.values():
            expected_costs.append([
                first_distances[cell_id] if pickups[task_id] == first_pickup.id else second_distances[cell_id]
                for task_id in pickups
            ])
        self.assertEqual([costs[cell_id] for cell_id in starts.values()], expected_costs)

        # End-to-end: maximize reachable pairs, then minimize the total distance.
        tasks_by_id = {task.id: task for task in view.tasks.values()}
        distances = {
            task_id: distances_to(view.map, tasks_by_id[task_id].pickup)
            for task_id in pickups
        }
        best: tuple[tuple[int, float], list[tuple[int, int]]] | None = None
        for choices in product([None, *pickups], repeat=len(starts)):
            chosen_tasks = [choice for choice in choices if choice is not None]
            if len(set(chosen_tasks)) != len(chosen_tasks):
                continue
            pairs = [
                (starts[vehicle_id], task_id)
                for vehicle_id, task_id in zip(starts, choices)
                if task_id is not None
            ]
            if any(distances[task_id][cell_id] == float("inf") for cell_id, task_id in pairs):
                continue
            score = (-len(pairs), sum(distances[task_id][cell_id] for cell_id, task_id in pairs))
            if best is None or score < best[0]:
                best = (score, pairs)
        self.assertIsNotNone(best)
        assert best is not None
        actual = allocator.assign(view).assignments
        self.assertEqual(len(actual), -best[0][0])
        self.assertEqual(
            sum(distances[task_id][starts[vehicle_id]] for vehicle_id, task_id in actual.items()),
            best[0][1],
        )

    def test_grouped_assignment_scales_to_distributed_fleet(self) -> None:
        for seed, expects_capacity_solver in ((0, False), (1, True), (3, True)):
            with self.subTest(seed=seed):
                allocator = Hungarian()
                engine = Engine(
                    Config(rows=6, columns=6, vehicles=512, tasks=10000, seed=seed, device="cpu"),
                    allocator, ShortestPath(),
                )
                traversable = [
                    cell for cell in engine.world.map.cells.values() if cell.kind is not CellKind.SHELF
                ]
                for vehicle, cell in zip(engine.world.vehicles.values(), traversable):
                    vehicle.cell = cell
                    vehicle.execution_state = ExecutionState.IDLE
                    engine.world.occupancy[cell.id] = vehicle
                view = engine.view()
                with (
                    patch(
                        "algorithms.assignment.hungarian._minimum_cost_columns",
                        side_effect=AssertionError("The grouped path must not expand the task matrix"),
                    ),
                    patch.object(
                        Hungarian, "_assign_task_level",
                        side_effect=AssertionError("Capacity conflicts must stay on the group model"),
                    ),
                    patch.object(
                        Hungarian, "_capacitated_groups", wraps=Hungarian._capacitated_groups,
                    ) as capacity_solver,
                ):
                    actual = allocator.assign(view).assignments
                if expects_capacity_solver:
                    capacity_solver.assert_called_once()
                else:
                    capacity_solver.assert_not_called()
                self.assertEqual(len(actual), len(view.vehicles))
                self.assertEqual(len(set(actual.values())), len(actual))
                pending = [task for task in view.tasks.values() if task.state == TaskState.PENDING]
                pickup_cells = {task.pickup.id for task in pending}
                capacities: dict[int, int] = {}
                for task in pending:
                    capacities[task.pickup.id] = capacities.get(task.pickup.id, 0) + 1
                tasks_by_id = {task.id: task for task in view.tasks.values()}
                counts: dict[int, int] = {}
                cache = DistanceCache(view.map)
                tables = {}
                lower = 0.0
                for vehicle in view.vehicles.values():
                    assert vehicle.cell is not None
                    if vehicle.cell.id not in tables:
                        tables[vehicle.cell.id] = cache.table(vehicle.cell.id)
                    lower += min(cache.distance(tables[vehicle.cell.id], cell_id) for cell_id in pickup_cells)
                total = 0.0
                for vehicle_id, task_id in actual.items():
                    vehicle = view.vehicles[vehicle_id]
                    assert vehicle.cell is not None
                    pickup = tasks_by_id[task_id].pickup.id
                    counts[pickup] = counts.get(pickup, 0) + 1
                    total += cache.distance(tables[vehicle.cell.id], pickup)
                self.assertGreaterEqual(total, lower)
                self.assertTrue(all(counts[pickup] <= capacities[pickup] for pickup in counts))
                if not expects_capacity_solver:
                    self.assertEqual(total, lower)

    def test_shared_parking_exit_uses_single_cost_row(self) -> None:
        allocator = Hungarian()
        engine = Engine(Config(vehicles=512, tasks=10000, device="cpu"), allocator, ShortestPath())
        view = engine.view()
        starts: dict[int, int] = {}
        for vehicle in view.vehicles.values():
            if not vehicle.available:
                continue
            start = vehicle.cell or vehicle.parking_exit
            if start is not None:
                starts[vehicle.id] = start.id
        self.assertEqual(len(starts), len(view.vehicles))
        self.assertEqual(len(set(starts.values())), 1)
        pending = [task for task in view.tasks.values() if task.state == TaskState.PENDING]
        start_cell = next(iter(starts.values()))
        cache = DistanceCache(view.map)
        table = cache.table(start_cell)
        nearest = sorted(cache.distance(table, task.pickup.id) for task in pending)
        expected = sum(nearest[: len(view.vehicles)])
        with (
            patch(
                "algorithms.assignment.hungarian._minimum_cost_columns",
                side_effect=AssertionError("Single cost row must not use the matrix solver"),
            ),
            patch.object(
                Hungarian, "_capacitated_groups",
                side_effect=AssertionError("Single cost row must not run capacity solving"),
            ),
        ):
            actual = allocator.assign(view).assignments
        self.assertEqual(len(actual), len(view.vehicles))
        self.assertEqual(len(set(actual.values())), len(actual))
        tasks_by_id = {task.id: task for task in pending}
        total = sum(
            cache.distance(table, tasks_by_id[task_id].pickup.id)
            for task_id in actual.values()
        )
        self.assertEqual(total, expected)

    def test_capacity_conflicts_match_task_level_optimum(self) -> None:
        for vehicles, tasks in ((8, 8), (6, 9)):
            with self.subTest(vehicles=vehicles, tasks=tasks):
                engine = Engine(
                    Config(vehicles=vehicles, tasks=tasks, device="cpu"), Hungarian(), ShortestPath(),
                )
                pickup_cells = list(engine.world.map.access_points[:tasks])
                for index, task in enumerate(sorted(engine.world.tasks.values(), key=lambda task: task.id)):
                    task.pickup = pickup_cells[index]
                for index, vehicle in enumerate(engine.world.vehicles.values()):
                    vehicle.cell = pickup_cells[index % 2]
                    vehicle.execution_state = ExecutionState.IDLE
                view = engine.view()
                starts = {}
                for vehicle in sorted(view.vehicles.values(), key=lambda vehicle: vehicle.id):
                    start = vehicle.cell or vehicle.parking_exit
                    if vehicle.available and start is not None:
                        starts[vehicle.id] = start.id
                pending = (task for task in view.tasks.values() if task.state == TaskState.PENDING)
                pickups = {
                    task.id: task.pickup.id
                    for task in sorted(pending, key=lambda task: (task.release_tick, task.id))
                }
                reference = dict(
                    Hungarian()._assign_task_level(
                        DistanceCache(view.map), starts, pickups, True,
                        map_cell_count=len(view.map.cells),
                    ).assignments
                )
                with (
                    patch.object(
                        Hungarian, "_assign_task_level",
                        side_effect=AssertionError("Capacity conflicts must stay on the group model"),
                    ),
                    patch.object(
                        Hungarian, "_capacitated_groups",
                        wraps=Hungarian._capacitated_groups,
                    ) as group_solver,
                ):
                    actual = dict(Hungarian().assign(view).assignments)
                self.assertTrue(group_solver.called)
                tasks_by_id = {task.id: task for task in view.tasks.values()}
                distances = {
                    task_id: distances_to(view.map, tasks_by_id[task_id].pickup)
                    for task_id in tasks_by_id
                }

                def score(assignment: dict[int, int]) -> tuple[int, float]:
                    return (
                        len(assignment),
                        sum(distances[task_id][starts[vehicle_id]] for vehicle_id, task_id in assignment.items()),
                    )

                self.assertEqual(score(actual), score(reference))

    def test_group_distances_search_from_smaller_side(self) -> None:
        engine = Engine(Config(vehicles=4, tasks=6, device="cpu"), Hungarian(), ShortestPath())
        shared_pickup = engine.world.map.access_points[0]
        for task in engine.world.tasks.values():
            task.pickup = shared_pickup
        for vehicle, cell in zip(engine.world.vehicles.values(), engine.world.map.access_points[1:5]):
            vehicle.cell = cell
            vehicle.execution_state = ExecutionState.IDLE
        view = engine.view()
        starts = {
            vehicle.id: vehicle.cell.id
            for vehicle in view.vehicles.values()
            if vehicle.cell is not None
        }
        pickups = {
            task.id: task.pickup.id
            for task in view.tasks.values()
            if task.state == TaskState.PENDING
        }
        cache = RecordingCache(view.map)
        by_cell = Hungarian._group_distances(cache, starts, [shared_pickup.id])
        self.assertEqual(cache.lookups, [(shared_pickup.id, True)])
        distances = distances_to(view.map, shared_pickup)
        for cell_id in starts.values():
            self.assertEqual(by_cell[cell_id], [distances[cell_id]])
        self.assertEqual(len(pickups), 6)

    def test_mixed_start_supplies_avoid_row_expansion(self) -> None:
        for tasks in (512, 10000):
            with self.subTest(tasks=tasks):
                allocator = Hungarian()
                engine = Engine(
                    Config(vehicles=512, tasks=tasks, device="cpu"), allocator, ShortestPath(),
                )
                field_cell = engine.world.map.access_points[-1]
                returning = engine.world.vehicles[0]
                returning.cell = field_cell
                returning.execution_state = ExecutionState.RETURNING
                view = engine.view()
                starts = {}
                for vehicle in view.vehicles.values():
                    if not vehicle.available:
                        continue
                    start = vehicle.cell or vehicle.parking_exit
                    if start is not None:
                        starts[vehicle.id] = start.id
                self.assertEqual(len(starts), len(view.vehicles))
                self.assertEqual(len(set(starts.values())), 2)
                with (
                    patch(
                        "algorithms.assignment.hungarian._minimum_cost_columns",
                        side_effect=AssertionError("Mixed starts must not expand the task matrix"),
                    ),
                    patch.object(
                        Hungarian, "_capacitated_groups",
                        side_effect=AssertionError("Few start rows must aggregate supplies"),
                    ),
                    patch.object(
                        Hungarian, "_transport_groups",
                        wraps=Hungarian._transport_groups,
                    ) as transport_solver,
                ):
                    actual = allocator.assign(view).assignments
                transport_solver.assert_called_once()
                self.assertEqual(len(actual), len(view.vehicles))
                self.assertEqual(len(set(actual.values())), len(actual))
                if tasks > 512:
                    continue
                tasks_by_id = {task.id: task for task in view.tasks.values()}
                pending = sorted(
                    (task for task in view.tasks.values() if task.state == TaskState.PENDING),
                    key=lambda task: (task.release_tick, task.id),
                )
                pickups = {task.id: task.pickup.id for task in pending}
                reference = Hungarian()._assign_task_level(
                    DistanceCache(view.map), starts, pickups, True,
                    map_cell_count=len(view.map.cells),
                ).assignments
                cache = DistanceCache(view.map)
                tables = {cell_id: cache.table(cell_id) for cell_id in set(starts.values())}

                def score(assignment: dict[int, int]) -> tuple[int, float]:
                    return (
                        len(assignment),
                        sum(
                            cache.distance(tables[starts[vehicle_id]], tasks_by_id[task_id].pickup.id)
                            for vehicle_id, task_id in assignment.items()
                        ),
                    )

                self.assertEqual(score(dict(actual)), score(dict(reference)))

    def test_transport_rows_match_capacity_solver(self) -> None:
        cases = (
            (
                [
                    [0.0, 4.0, 2.0],
                    [0.0, 4.0, 2.0],
                    [0.0, 4.0, 2.0],
                    [3.0, 0.0, 2.0],
                    [3.0, 0.0, 2.0],
                    [2.0, 2.0, 5.0],
                ],
                [2, 2, 1],
            ),
            (
                [
                    [1.0, 5.0, float("inf"), 2.0],
                    [1.0, 5.0, float("inf"), 2.0],
                    [4.0, 1.0, 3.0, 2.0],
                    [4.0, 1.0, 3.0, 2.0],
                    [2.0, 2.0, 2.0, 2.0],
                ],
                [1, 2, 1, 1],
            ),
        )
        for index, (costs, capacities) in enumerate(cases):
            with self.subTest(case=index):
                transport = Hungarian._transport_groups(costs, capacities)
                reference = Hungarian._capacitated_groups(costs, capacities)

                def score(chosen: list[int | None]) -> tuple[int, float]:
                    pairs = [(row, group) for row, group in enumerate(chosen) if group is not None]
                    return (len(pairs), sum(costs[row][group] for row, group in pairs))

                self.assertEqual(score(transport), score(reference))

    def test_capacity_solver_adds_slots_and_matches_optimum(self) -> None:
        costs = [
            [12.0, 15.0, float("inf"), 3.0, 1.0, 20.0],
            [1.0, 9.0, 9.0, 4.0, 12.0, float("inf")],
            [10.0, 16.0, 14.0, 17.0, 7.0, 20.0],
            [2.0, float("inf"), 15.0, 12.0, float("inf"), 12.0],
            [9.0, 12.0, 1.0, 2.0, float("inf"), 5.0],
            [5.0, 14.0, 7.0, 6.0, 16.0, float("inf")],
            [16.0, 5.0, 8.0, 2.0, 2.0, 3.0],
            [19.0, 14.0, 2.0, 10.0, float("inf"), 19.0],
        ]
        capacities = [3, 2, 1, 1, 3, 1]
        with patch(
            "algorithms.assignment.hungarian._solve_assignment", wraps=_solve_assignment,
        ) as solve:
            chosen = Hungarian._capacitated_groups(costs, capacities)
        self.assertGreaterEqual(solve.call_count, 2)
        pairs = [(row, group) for row, group in enumerate(chosen) if group is not None]
        self.assertEqual(len(pairs), 8)
        self.assertEqual(sum(costs[row][group] for row, group in pairs), 22.0)
