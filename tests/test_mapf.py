"""Cover simultaneous rotations, swaps, shared goals and budget fallback."""

import unittest

from algorithms.planning.mapf import ECBS, WHCAStar
from algorithms.planning.mapf._fleet import Agent, pibt_moves
from framework.backend.domain import Cell, CellKind


def cells_with_edges(*neighbors: tuple[int, ...]) -> tuple[Cell, ...]:
    """Build canonical junction cells connected by the supplied directed edges."""
    cells = tuple(Cell(index, index, 0, CellKind.JUNCTION) for index in range(len(neighbors)))
    for cell, destinations in zip(cells, neighbors):
        object.__setattr__(cell, "neighbors", tuple(cells[index] for index in destinations))
    return cells


class MAPFTests(unittest.TestCase):
    def test_pibt_rotates_a_full_directed_cycle(self) -> None:
        first, second, third = cells_with_edges((1,), (2,), (0,))
        agents = {
            0: Agent(first, second, {first: 1.0, second: 0.0}.__getitem__),
            1: Agent(second, third, {second: 1.0, third: 0.0}.__getitem__),
            2: Agent(third, first, {third: 1.0, first: 0.0}.__getitem__),
        }
        self.assertEqual(pibt_moves(agents, set()), {0: second, 1: third, 2: first})

    def test_no_planner_accepts_a_two_vehicle_swap(self) -> None:
        first, second = cells_with_edges((1,), (0,))
        agents = {
            0: Agent(first, second, {first: 1.0, second: 0.0}.__getitem__),
            1: Agent(second, first, {second: 1.0, first: 0.0}.__getitem__),
        }
        expected = {0: first, 1: second}
        self.assertEqual(pibt_moves(agents, set()), expected)
        for factory in (WHCAStar, ECBS):
            with self.subTest(planner=factory.__name__):
                self.assertEqual(factory(options={"window": 2})._moves(agents, set()), expected)

    def test_window_planners_defer_one_vehicle_at_a_shared_goal(self) -> None:
        first, second, goal = cells_with_edges((2,), (2,), ())
        distance = {first: 1.0, second: 1.0, goal: 0.0}.__getitem__
        agents = {0: Agent(first, goal, distance), 1: Agent(second, goal, distance)}
        for factory in (WHCAStar, ECBS):
            with self.subTest(planner=factory.__name__):
                planner = factory(options={"window": 2})
                moves = planner._moves(agents, set())
                self.assertEqual(sum(target is goal for target in moves.values()), 1)
                self.assertEqual(len(set(moves.values())), 2)
                self.assertFalse(planner.fallback_ticks)

    def test_search_budget_can_fall_back_to_one_pibt_step(self) -> None:
        start, goal = cells_with_edges((1,), ())
        agents = {0: Agent(start, goal, {start: 1.0, goal: 0.0}.__getitem__)}
        for factory in (WHCAStar, ECBS):
            with self.subTest(planner=factory.__name__):
                planner = factory(options={"max_expansions": 1})
                self.assertEqual(planner._moves(agents, set()), {0: goal})
                self.assertEqual(planner.fallback_ticks, {"expansion_limit": 1})
