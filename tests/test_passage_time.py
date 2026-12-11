"""Check passage observations, reservation arithmetic and real-engine rollout."""

from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from algorithms.assignment.standard import FIFO, RoadGreedy
from algorithms.planning.passage_time import NextRoadPassageTime, PassageTime
from algorithms.planning.passage_time.__main__ import main
from algorithms.planning.passage_time._priority import JunctionExitReservations, JunctionReservationProfile
from algorithms.planning.passage_time._variants import NEXT_ROAD_PARAMETER_NAMES
from algorithms.planning.passage_time._training import Trial, random_search, run_trial, scope_search
from algorithms.planning.passage_time._training._config import PARAMETER_DEFAULTS
from framework.backend.config import Config
from framework.backend.contracts import MoveResult, VehicleView
from framework.backend.cpu.engine import Engine
from framework.backend.domain import Cell, CellKind, ExecutionState as S, MovementState, Road
from framework.runtime import TMP
from framework.utils.graph import distances_to


class PassageTimeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = Engine(Config(vehicles=2, tasks=0, device="cpu"), FIFO(), PassageTime())
        self.world = self.engine.view()
        self.road = next(road for road in self.world.map.roads.values() if road.capacity > 2)
        self.planner = PassageTime(options={"jam_block_ticks": 4, "reservation_factor": 3.0})

    def vehicle(self, identity, cell, goal, plan=(), state=S.TO_PICKUP):
        return VehicleView(identity, cell, None, goal, state, tuple(plan), 0, None)

    def test_factor_defaults_match_planner_for_each_training_mode(self) -> None:
        for mode, factory, expected in (
            ("full_path", PassageTime, 4.0),
            ("next_road", NextRoadPassageTime, 3.0),
        ):
            with self.subTest(mode=mode):
                self.assertEqual(factory().options["reservation_factor"], expected)
                self.assertEqual(Trial(mode=mode).planner().options["reservation_factor"], expected)
                self.assertEqual(Trial(mode=mode).to_dict()["factor"], expected)
                self.assertEqual(Trial(mode=mode, factor=0.0).options()["reservation_factor"], 0.0)
        self.assertIn("reservation_cap", Trial(mode="full_path").options())
        self.assertNotIn("reservation_cap", Trial(mode="next_road").options())
        for mode in ("full_path", "next_road"):
            options = Trial(mode=mode).options()
            self.assertIn("junction_entry_factor", options)
            self.assertIn("junction_exit_factor", options)
            self.assertIn("junction_horizon", options)
            self.assertIn("junction_alpha", options)

    def test_first_future_road_weight_ignores_cell_distance_and_excludes_self(self) -> None:
        start = next(cell for cell in self.world.map.cells.values()
                     if cell.kind == CellKind.JUNCTION and self.road.cells[0] in cell.neighbors)
        goal = self.road.cells[-1]
        plan = self.road.cells
        vehicles = {i: self.vehicle(i, start, goal, plan) for i in (0, 1)}
        self.planner._refresh_reservations(replace(self.world, vehicles=vehicles))
        self.assertEqual(self.planner._reservations[self.road.id], 2.0)
        cell = self.road.cells[0]
        distance = abs(cell.x - goal.x) + abs(cell.y - goal.y)
        self.assertEqual(self.planner.heuristic(cell, goal, 0), distance + 3.0)
        middle = self.road.cells[1]
        middle_distance = abs(middle.x - goal.x) + abs(middle.y - goal.y)
        self.assertEqual(self.planner.heuristic(middle, goal, 0), middle_distance)
        # A wait before entering changes cell distance but not road rank.
        vehicles = {i: replace(v, plan=(start,) + plan) for i, v in vehicles.items()}
        self.planner._refresh_reservations(replace(self.world, vehicles=vehicles))
        self.assertEqual(self.planner._reservations[self.road.id], 2.0)
        self.assertEqual(self.planner.heuristic(cell, goal, 0), distance + 3.0)

    def test_current_road_contribution_stops_after_exit(self) -> None:
        last = self.road.cells[-1]
        goal = next(cell for cell in last.neighbors if cell.road is not self.road)
        v = self.vehicle(0, last, goal, (goal,))
        self.planner._refresh_reservations(replace(self.world, vehicles={0: v}))
        self.assertEqual(self.planner._reservations, {})
        self.assertEqual(self.planner._own[0], {})

    def test_entire_path_current_road_and_repeated_visits(self) -> None:
        other = next(road for road in self.world.map.roads.values() if road is not self.road)
        junction = next(cell for cell in self.world.map.cells.values() if cell.kind == CellKind.JUNCTION)
        a = self.road.cells[0]
        b = other.cells[0]
        # Test the aggregation independently of the search: contiguous cells
        # count once, junction cells consume no rank, revisits add up.
        plan = (a, a, junction, b, b, junction, a)
        vehicles = {i: self.vehicle(i, a, a, plan) for i in (0, 1)}
        self.planner._refresh_reservations(replace(self.world, vehicles=vehicles))
        self.assertAlmostEqual(self.planner._reservations[self.road.id], 2 * (1 + 1 / 2))
        self.assertAlmostEqual(self.planner._reservations[other.id], 2.0)
        self.assertAlmostEqual(self.planner.heuristic(a, a, 0), 3 * (1 + 1 / 2))
        self.assertAlmostEqual(self.planner.heuristic(b, b, 0), 3.0)
        self.planner._refresh_reservations(replace(self.world, vehicles={}))
        self.assertEqual(self.planner._reservations, {})
        self.assertEqual(self.planner._own, {})

    def test_next_road_heuristic_only_at_entry(self) -> None:
        start = next(cell for cell in self.world.map.cells.values()
                     if cell.kind == CellKind.JUNCTION and self.road.cells[0] in cell.neighbors)
        goal = self.road.cells[-1]
        plan = self.road.cells
        vehicles = {i: self.vehicle(i, start, goal, plan) for i in (0, 1)}
        planner = NextRoadPassageTime()
        planner._refresh_reservations(replace(self.world, vehicles=vehicles))
        self.assertEqual(planner._reservations[self.road.id], 2.0)
        entry = self.road.cells[0]
        middle = self.road.cells[1]
        entry_distance = abs(entry.x - goal.x) + abs(entry.y - goal.y)
        middle_distance = abs(middle.x - goal.x) + abs(middle.y - goal.y)
        self.assertAlmostEqual(planner.heuristic(entry, goal, 0), entry_distance + 3.0)
        self.assertEqual(planner.heuristic(middle, goal, 0), middle_distance)

    def test_reservation_cap_preserves_other_load_during_replanning(self) -> None:
        cells = self.world.map.cells
        start, other_start, goal = cells[30], cells[29], cells[156]
        uncapped = PassageTime()
        route = uncapped._search(start, goal, {}, 0)
        road = self.road
        self.assertIs(route[0], road.entry())
        vehicles = {
            0: replace(self.vehicle(0, start, goal, route), movement_state=MovementState.NODE_CONFLICT),
            1: self.vehicle(1, other_start, road.exit(), (start, *road.cells)),
        }
        world = replace(self.world, vehicles=vehicles, occupancy={start.id: vehicles[0], other_start.id: vehicles[1]})
        capped = PassageTime(options={"reservation_cap": 1.0})
        expected = uncapped.update(world).plans[0].steps
        self.assertIsNot(expected[0], route[0])
        self.assertEqual(capped.update(world).plans[0].steps, expected)
        self.assertEqual(capped.heuristic(road.entry(), goal, 0), uncapped.heuristic(road.entry(), goal, 0))

    def test_service_and_stale_goal_plans_make_no_reservation(self) -> None:
        cell, goal = self.road.cells[:2]
        vehicles = {0: self.vehicle(0, cell, goal, [self.road.cells[-1]]),
                    1: self.vehicle(1, cell, goal, [goal], S.PICKUP)}
        self.planner._refresh_reservations(replace(self.world, vehicles=vehicles))
        self.assertEqual(self.planner._reservations, {})

    def test_passage_sample_excludes_service_ticks(self) -> None:
        cell = self.road.cells[0]
        exit_cell = next(cell for cell in self.road.cells[-1].neighbors if cell.road is not self.road)
        v = self.vehicle(0, cell, exit_cell)
        for state in (S.TO_PICKUP, S.PICKUP, S.PICKUP, S.TO_DROPOFF):
            self.planner._observe(replace(self.world, vehicles={0: replace(v, execution_state=state)}))
        self.planner._observe(replace(self.world, vehicles={0: replace(v, cell=exit_cell)}))
        self.assertEqual(self.planner._passages[self.road.id], (2 / self.road.capacity, 1))

    def test_jam_threshold_goal_exception_and_recovery(self) -> None:
        cell, goal = self.road.cells[:2]
        penalty = self.planner.options["jam_block_penalty"]
        v = self.vehicle(0, cell, goal)
        result = MoveResult(0, cell.id, goal.id, cell.id, False, "node_conflict")
        world = replace(self.world, vehicles={0: v}, last_results=(result,))
        for _ in range(4):
            self.planner._observe(world)
        self.assertEqual(self.planner.step_cost(cell, goal, {}), 5.0)
        self.planner._observe(world)
        self.assertEqual(self.planner.step_cost(cell, goal, {}), 6.0 + penalty)
        self.assertEqual(self.planner.step_cost(goal, goal, {}), 1.0)
        moved = MoveResult(0, cell.id, goal.id, goal.id, True, "moved")
        self.planner._observe(replace(world, last_results=(moved,)))
        self.assertEqual(self.planner._blocked[self.road.id], 0)
        self.assertEqual(self.planner.step_cost(cell, goal, {}), 1.0)

    def test_jam_penalty_follows_the_jam_counter(self) -> None:
        cell, goal = self.road.cells[:2]
        planner = PassageTime(options={"jam_block_ticks": 4, "jam_block_penalty": 500.0})
        road_id = self.road.id
        planner._blocked[road_id] = 5
        self.assertTrue(planner._road_penalized(road_id))
        self.assertEqual(planner.step_cost(cell, goal, {}), 506.0)
        planner._blocked[road_id] = 0
        self.assertFalse(planner._road_penalized(road_id))
        self.assertEqual(planner.step_cost(cell, goal, {}), 1.0)

    def test_departure_clears_road_jam_when_another_vehicle_stays(self) -> None:
        entry, next_cell = self.road.cells[:2]
        last = self.road.exit()
        junction = last.neighbors[0]
        vehicles = {0: self.vehicle(0, entry, next_cell), 1: self.vehicle(1, last, junction)}
        rear_block = MoveResult(0, entry.id, next_cell.id, entry.id, False, "node_conflict")
        front_block = MoveResult(1, last.id, junction.id, last.id, False, "node_conflict")
        stopped = replace(self.world, vehicles=vehicles, last_results=(rear_block, front_block))
        front_moved = MoveResult(1, last.id, junction.id, junction.id, True, "moved")
        cleared = replace(stopped, vehicles={0: vehicles[0], 1: replace(vehicles[1], cell=junction)},
                          last_results=(rear_block, front_moved))
        for planner_type in (PassageTime, NextRoadPassageTime):
            with self.subTest(planner=planner_type.__name__):
                planner = planner_type()
                threshold = planner.options["jam_block_ticks"]
                for _ in range(threshold):
                    planner._observe(stopped)
                counts = planner._observe(cleared)
                self.assertEqual(counts[self.road.id], 1)
                self.assertEqual(planner._blocked[self.road.id], 0)
                passage_cost = max(1.0, threshold / self.road.capacity)
                self.assertAlmostEqual(planner.step_cost(entry, junction, counts), passage_cost)

    def test_cost_occupancy_and_opposite_direction_are_separate(self) -> None:
        cell, goal = self.road.cells[:2]
        self.assertEqual(self.planner.step_cost(cell, goal, {}), 1.0)
        self.assertEqual(self.planner.step_cost(cell, goal, {self.road.id: 1}), 1.0)
        penalty = self.planner.options["occupancy_penalty"]
        self.assertEqual(self.planner.step_cost(cell, goal, {self.road.id: self.road.capacity}), penalty)
        other = next(road for road in self.world.map.roads.values() if road.direction != self.road.direction)
        self.planner._blocked[other.id] = 3
        weighted = PassageTime(options={"road_jam_wait_factor": 2.0})
        weighted._blocked[other.id] = 3
        self.assertEqual(weighted.step_cost(other.entry(), goal, {}), 7.0)
        self.assertEqual(weighted.step_cost(cell, goal, {}), 1.0)
        self.assertEqual(self.planner.step_cost(cell, goal, {other.id: other.capacity}), 1.0)

    def test_zero_reservation_cost_matches_independent_bfs_distance(self) -> None:
        goal = self.world.map.access_points[-1]
        distances = distances_to(self.world.map, goal)
        for start in self.world.map.access_points[::17]:
            route = self.planner._search(start, goal, {}, 0)
            self.assertEqual(len(route), distances[start.id])
            for source, destination in zip([start] + route, route):
                self.assertIn(destination, source.neighbors)

    def test_blocked_forward_cell_replans_but_clean_approach_keeps_route(self) -> None:
        start = self.road.cells[-1]
        junction = next(cell for cell in start.neighbors if cell.kind == CellKind.JUNCTION)
        v = self.vehicle(0, start, junction, [junction])
        blocked = MoveResult(0, start.id, junction.id, start.id, False, "node_conflict")
        blocked_vehicle = replace(v, movement_state=MovementState.NODE_CONFLICT)
        world = replace(self.world, vehicles={0: blocked_vehicle}, last_results=(blocked,))
        self.assertNotIn(0, self.planner.update(world).plans)
        self.assertEqual(self.planner.search_count, 1)
        clean = replace(world, vehicles={0: replace(blocked_vehicle, movement_state=MovementState.MOVED)},
                        last_results=())
        self.assertNotIn(0, self.planner.update(clean).plans)
        self.assertEqual(self.planner.search_count, 1)
        goal = next(cell for cell in junction.neighbors if cell is not start)
        changed = replace(clean, vehicles={0: replace(v, goal=goal)})
        self.assertIn(0, self.planner.update(changed).plans)
        self.assertEqual(self.planner.search_count, 2)

    def test_trial_validates_options_and_records_effective_values(self) -> None:
        for invalid in (
            {"factor": -1.0},
            {"occupancy_threshold": 2.0},
            {"junction_exit_weight": -1.0},
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    Trial(**invalid)
        with self.assertRaisesRegex(ValueError, "Unknown training assignment"):
            Trial(assignment="hungarian")
        trial = Trial(
            road_jam_wait_factor=4.0,
            junction_exit_weight=2.0,
            junction_wait_weight=0.5,
            junction_position_bonus=40.0,
        )
        options = trial.options()
        self.assertEqual(options["road_jam_wait_factor"], 4.0)
        self.assertEqual(options["junction_exit_weight"], 2.0)
        self.assertEqual(trial.occupancy_threshold, PARAMETER_DEFAULTS["occupancy_threshold"])
        scenario = trial.config()
        self.assertEqual(scenario.junction_wait_weight, 0.5)
        self.assertEqual(scenario.junction_position_bonus, 40.0)
        self.assertEqual(trial.planner().options["junction_exit_weight"], 2.0)
        result = run_trial(Trial(vehicles=2, tasks=4, ticks=100))
        self.assertEqual(result.factor, result.effective_options["reservation_factor"])

    def test_scope_cli_runs_only_effective_next_road_configs(self) -> None:
        with TemporaryDirectory(dir=TMP) as directory, redirect_stdout(StringIO()):
            output = Path(directory) / "scope.json"
            status = main([
                "scope", "--mode", "next_road", "--factor", "7",
                "--vehicles", "2", "--tasks", "0", "--ticks", "1", "--output", str(output),
            ])
            rows = json.loads(output.read_text(encoding="utf-8"))["results"]
        self.assertEqual(status, 0)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["mode"], "next_road")
        self.assertEqual(rows[0]["effective_options"]["reservation_factor"], 7.0)

    def test_search_rejects_output_outside_project_tmp_before_running(self) -> None:
        with patch("algorithms.planning.passage_time._training._search.run_trial") as run:
            for search in (random_search, scope_search):
                with self.subTest(search=search.__name__):
                    with self.assertRaisesRegex(ValueError, "Output must be inside project tmp"):
                        search(Trial(), output=TMP / ".." / "results.json")
            run.assert_not_called()

    def test_next_road_schema_lists_only_effective_parameters(self) -> None:
        expected = {
            "occupancy_threshold",
            "occupancy_penalty",
            "road_jam_wait_factor",
            "jam_block_ticks",
            "jam_block_penalty",
            "reservation_factor",
            "junction_entry_factor",
            "junction_exit_factor",
            "junction_horizon",
            "junction_alpha",
            "junction_exit_weight",
        }
        names = {spec.name for spec in NextRoadPassageTime.parameters}
        self.assertEqual(names, expected)
        self.assertEqual(names, set(NEXT_ROAD_PARAMETER_NAMES))
        planner = NextRoadPassageTime(options={"reservation_cap": 5.0})
        self.assertNotIn("reservation_cap", planner.options)

    def test_junction_exit_feature_uses_rank_decay_and_horizon(self) -> None:
        target = next(
            cell for cell in self.world.map.cells.values()
            if cell.kind is CellKind.JUNCTION and len(cell.neighbors) >= 2
        )
        first, second = target.neighbors[:2]
        routes = (
            (0, target, (target, first, target, first)),
            (1, target, (target, second)),
        )
        reservations = JunctionExitReservations(None, routes)
        self.assertEqual(reservations.exit_loads(target)[first.id], 1.5)
        self.assertEqual(reservations.exit_loads(target)[second.id], 1.0)
        squared = JunctionExitReservations(None, routes, profile=JunctionReservationProfile(alpha=2.0))
        self.assertAlmostEqual(squared.exit_loads(target)[first.id], 1.25)
        self.assertEqual(squared.exit_loads(target)[second.id], 1.0)
        limited = JunctionExitReservations(None, routes, profile=JunctionReservationProfile(horizon=3))
        self.assertEqual(limited.exit_loads(target)[first.id], 1.0)
        self.assertTrue(all(load >= 0 for load in limited.exit_loads(target).values()))

    def test_claim_score_uses_exit_load_and_planner_weight(self) -> None:
        cells = list(self.world.map.cells.values())
        target, sources = next(
            (cell, [source for source in cells if cell in source.neighbors][:2])
            for cell in cells
            if cell.kind is CellKind.JUNCTION
            and len(cell.neighbors) >= 2
            and len([source for source in cells if cell in source.neighbors]) >= 2
        )
        first, second = target.neighbors[:2]
        zero = self.vehicle(0, sources[0], first, (target, first))
        one = self.vehicle(1, sources[1], second, (target, second))
        world = replace(
            self.world,
            vehicles={0: zero, 1: one},
            occupancy={sources[0].id: zero, sources[1].id: one},
        )
        expected = {}
        for identity, source in enumerate(sources):
            base = 30.0 if source.kind is CellKind.JUNCTION else 0.0
            load = 1.0 / (1 + int(source.kind is CellKind.JUNCTION))
            expected[identity] = base + 2.0 * load
        weighted = PassageTime(options={"junction_exit_weight": 2.0})
        self.assertEqual(weighted.update(world).claim_scores, expected)
        self.assertEqual(PassageTime().options["junction_exit_weight"],
                         PARAMETER_DEFAULTS["junction_exit_weight"])

        # The A* exit-cost factor affects routing, not claim scores.
        exit_factor_disabled = PassageTime(
            options={"junction_exit_factor": 0.0, "junction_exit_weight": 2.0},
        )
        self.assertEqual(exit_factor_disabled.update(world).claim_scores, expected)

        # Only the planner's exit weight scales the submitted exit feature.
        no_weight = PassageTime(options={"junction_exit_weight": 0.0})
        self.assertEqual(
            no_weight.update(world).claim_scores,
            {identity: (30.0 if source.kind is CellKind.JUNCTION else 0.0)
             for identity, source in enumerate(sources)},
        )

    def junction_route(self):
        entry = Cell(900, 0, 0, CellKind.ROAD)
        first = Cell(901, 1, 0, CellKind.JUNCTION)
        second = Cell(902, 2, 0, CellKind.JUNCTION)
        exit_cell = Cell(903, 3, 0, CellKind.ROAD)
        return entry, first, second, exit_cell

    def test_junction_entrance_and_exit_statistics_are_directional(self) -> None:
        entry, first, second, exit_cell = self.junction_route()
        planner = PassageTime(options={"junction_entry_factor": 2.0, "junction_exit_factor": 3.0})
        plan = (first, second, exit_cell)
        world = replace(self.world, vehicles={
            0: self.vehicle(0, entry, exit_cell, plan),
            1: self.vehicle(1, entry, exit_cell, plan),
        })
        planner._refresh_junction_stats(world)
        self.assertEqual(planner._junction_entrances[(first.id, entry.id)], 2.0)
        self.assertAlmostEqual(planner._junction_entrances[(second.id, first.id)], 1.0)
        self.assertEqual(planner._junction_exits[(first.id, second.id)], 2.0)
        self.assertAlmostEqual(planner._junction_exits[(second.id, exit_cell.id)], 1.0)
        self.assertEqual(planner._own_junction_entrances[0][(first.id, entry.id)], 1.0)
        self.assertAlmostEqual(planner._edge_cost(entry, first, exit_cell, {}, 0), 3.0)
        self.assertAlmostEqual(planner._edge_cost(first, second, exit_cell, {}, 0), 5.0)
        self.assertAlmostEqual(planner._edge_cost(second, exit_cell, exit_cell, {}, 0), 2.5)

    def test_junction_exit_wait_adds_one_per_tick_and_excludes_self(self) -> None:
        entry, junction, blocked_exit, clear_exit = self.junction_route()
        waiting = self.vehicle(1, blocked_exit, clear_exit)
        for ticks in (0, 1, 16, 60):
            with self.subTest(ticks=ticks):
                occupant = replace(waiting, wait_ticks=ticks)
                world = replace(self.world, vehicles={1: occupant}, occupancy={blocked_exit.id: occupant})
                self.planner.update(world)

                self.assertEqual(self.planner._edge_cost(junction, blocked_exit, clear_exit, {}, 0), 1.0 + ticks)
                self.assertEqual(self.planner._edge_cost(junction, clear_exit, clear_exit, {}, 0), 1.0)
                self.assertEqual(self.planner._edge_cost(entry, blocked_exit, clear_exit, {}, 0), 1.0)
                self.assertEqual(self.planner._edge_cost(junction, blocked_exit, clear_exit, {}, 1), 1.0)

    def test_junction_replans_after_own_traffic_block(self) -> None:
        goal = Cell(906, 3, 0, CellKind.ROAD)
        clear_exit = Cell(905, 2, 1, CellKind.ROAD, neighbors=(goal,))
        blocked_exit = Cell(904, 2, 0, CellKind.ROAD, neighbors=(goal,))
        inner_corner = Cell(903, 0, 1, CellKind.JUNCTION, neighbors=(clear_exit,))
        corner = Cell(902, 1, 1, CellKind.JUNCTION, neighbors=(inner_corner,))
        junction = Cell(901, 1, 0, CellKind.JUNCTION, neighbors=(blocked_exit, corner))
        approach = Cell(900, 0, 0, CellKind.ROAD, neighbors=(junction,))
        vehicle = self.vehicle(0, junction, goal, (blocked_exit, goal))
        blocker = replace(self.vehicle(1, blocked_exit, goal, (goal,)), wait_ticks=8)
        for planner_type in (PassageTime, NextRoadPassageTime):
            with self.subTest(planner=planner_type.__name__):
                planner = planner_type()
                world = replace(self.world, vehicles={0: vehicle, 1: blocker},
                                occupancy={junction.id: vehicle, blocked_exit.id: blocker})
                outcomes_without_traffic_block = (
                    (MoveResult(0, approach.id, junction.id, junction.id, True, "moved"),
                     MovementState.MOVED),
                    (MoveResult(0, junction.id, junction.id, junction.id, True, "planned_wait"),
                     MovementState.PLANNED_WAIT),
                )
                for result, state in outcomes_without_traffic_block:
                    moved = replace(vehicle, movement_state=state)
                    world_with_result = replace(
                        world,
                        vehicles={0: moved, 1: blocker},
                        occupancy={junction.id: moved, blocked_exit.id: blocker},
                        last_results=(result,),
                    )
                    self.assertNotIn(0, planner.update(world_with_result).plans)
                self.assertEqual(planner.search_count, 0)

                for reason in ("node_conflict", "edge_swap", "occupied_by_stopped_vehicle"):
                    rejected = MoveResult(0, junction.id, blocked_exit.id, junction.id, False, reason)
                    rejected_vehicle = replace(
                        vehicle, movement_state=MovementState(reason),
                    )
                    updates = planner.update(replace(
                        world,
                        vehicles={0: rejected_vehicle, 1: blocker},
                        occupancy={junction.id: rejected_vehicle, blocked_exit.id: blocker},
                        last_results=(rejected,),
                    ))
                    self.assertEqual(list(updates.plans[0].steps),
                                     [corner, inner_corner, clear_exit, goal])
                self.assertEqual(planner.search_count, 3)

    def test_junction_lookahead_checks_only_the_planned_road_entry(self) -> None:
        goal = Cell(915, 5, 0, CellKind.ROAD)
        downstream = Cell(914, 4, 0, CellKind.JUNCTION, neighbors=(goal,))
        middle = Cell(913, 3, 0, CellKind.ROAD, neighbors=(downstream,))
        entry = Cell(912, 2, 0, CellKind.ROAD, neighbors=(middle,))
        road = Road(99, "E", (entry, middle))
        object.__setattr__(entry, "road", road)
        object.__setattr__(middle, "road", road)
        corner = Cell(911, 1, 0, CellKind.JUNCTION, neighbors=(entry,))
        start = Cell(910, 0, 0, CellKind.JUNCTION, neighbors=(corner,))
        vehicle = self.vehicle(0, start, goal, (corner, entry, middle, downstream, goal))
        at_entry = self.vehicle(1, entry, goal, (middle, downstream, goal))
        at_middle = self.vehicle(2, middle, goal, (downstream, goal))
        world = replace(self.world, vehicles={0: vehicle, 1: at_entry, 2: at_middle},
                        occupancy={start.id: vehicle, entry.id: at_entry, middle.id: at_middle})
        entry_wait = MoveResult(1, entry.id, entry.id, entry.id, True, "planned_wait")
        entry_block = MoveResult(1, entry.id, middle.id, entry.id, False,
                                 "occupied_by_stopped_vehicle")
        middle_block = MoveResult(2, middle.id, downstream.id, middle.id, False, "node_conflict")

        for outcome, state, should_search in (
            (entry_wait, MovementState.PLANNED_WAIT, False),
            (entry_block, MovementState.OCCUPIED_BY_STOPPED, True),
        ):
            with self.subTest(reason=outcome.reason):
                entry_state = replace(at_entry, movement_state=state)
                middle_state = replace(at_middle, movement_state=MovementState.NODE_CONFLICT)
                world_with_result = replace(
                    world,
                    vehicles={0: vehicle, 1: entry_state, 2: middle_state},
                    occupancy={start.id: vehicle, entry.id: entry_state, middle.id: middle_state},
                    last_results=(outcome, middle_block),
                )
                with patch.object(self.planner, "_search", wraps=self.planner._search) as search:
                    self.planner.update(world_with_result)
                    searched_vehicles = {call.args[3] for call in search.call_args_list}
                self.assertEqual(0 in searched_vehicles, should_search)

    def test_junction_statistics_rank_horizon_and_filters(self) -> None:
        entry, first, second, exit_cell = self.junction_route()
        plan = (entry, first, second, exit_cell)
        planner = PassageTime(options={"junction_alpha": 2.0})
        world = replace(self.world, vehicles={0: self.vehicle(0, entry, exit_cell, plan)})
        planner._refresh_junction_stats(world)
        # The leading wait step is skipped and the k-th event uses 1/k^2.
        self.assertEqual(planner._junction_entrances[(first.id, entry.id)], 1.0)
        self.assertAlmostEqual(planner._junction_entrances[(second.id, first.id)], 0.25)
        self.assertEqual(planner._junction_exits[(first.id, second.id)], 1.0)
        self.assertAlmostEqual(planner._junction_exits[(second.id, exit_cell.id)], 0.25)
        limited = PassageTime(options={"junction_horizon": 2})
        limited._refresh_junction_stats(world)
        # Offsets 0 and 1 only: the wait step then the first entrance.
        self.assertEqual(limited._junction_entrances, {(first.id, entry.id): 1.0})
        self.assertEqual(limited._junction_exits, {})
        stale = replace(self.world, vehicles={
            0: self.vehicle(0, entry, exit_cell, (entry, first)),
            1: self.vehicle(1, entry, exit_cell, plan, S.PICKUP),
        })
        empty = PassageTime()
        empty._refresh_junction_stats(stale)
        self.assertEqual(empty._junction_entrances, {})
        self.assertEqual(empty._junction_exits, {})

    def test_smoke_deterministic_complete_and_isolated(self) -> None:
        states = []
        for _ in range(2):
            planner = PassageTime()
            engine = Engine(Config(vehicles=3, tasks=9, device="cpu"), FIFO(), planner)
            state = engine.run(1000)
            self.assertTrue(state["finished"])
            engine.assert_invariants()
            states.append((state["tick"], state["metrics"], planner.search_count))
        self.assertEqual(states[0], states[1])
        self.assertEqual(PassageTime()._passages, {})

    def test_jam_penalty_is_configurable_and_goal_exempt(self) -> None:
        cell, goal = self.road.cells[:2]
        planner = PassageTime(options={"jam_block_ticks": 4, "jam_block_penalty": 500.0})
        planner._blocked[self.road.id] = 5
        self.assertTrue(planner._road_penalized(self.road.id))
        self.assertEqual(planner.step_cost(cell, goal, {}), 506.0)
        self.assertEqual(planner.step_cost(goal, goal, {}), 1.0)
        self.assertEqual(planner.step_cost(self.road.cells[1], goal, {}), 1.0)
        free = PassageTime(options={"jam_block_ticks": 4, "jam_block_penalty": 0.0})
        free._blocked[self.road.id] = 5
        self.assertEqual(free.step_cost(cell, goal, {}), 6.0)
        disabled = PassageTime(options={"road_jam_wait_factor": 0.0, "jam_block_penalty": 0.0})
        disabled._blocked[self.road.id] = 5
        self.assertEqual(disabled.step_cost(cell, goal, {}), 1.0)

    def test_large_fleet_finishes_with_blocked_replanning(self) -> None:
        for planner_type in (PassageTime, NextRoadPassageTime):
            with self.subTest(planner=planner_type.__name__):
                planner = planner_type()
                engine = Engine(
                    Config(vehicles=150, tasks=1000, seed=0, device="cpu", assignment="road_greedy"),
                    RoadGreedy(), planner,
                )
                state = engine.run(3000)
                self.assertTrue(state["finished"])
                self.assertEqual(state["metrics"]["completed_tasks"], 1000)
