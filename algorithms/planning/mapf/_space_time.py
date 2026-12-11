"""Shared bounded space-time search for directed warehouse grids."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import count
from math import isfinite

from framework.backend.domain import Cell

from ._fleet import Agent

Vertex = tuple[int, Cell]
Edge = tuple[int, Cell, Cell]


@dataclass(frozen=True)
class Constraints:
    """Store forbidden vertices and directed moves, indexed by arrival tick."""

    vertices: frozenset[Vertex] = frozenset()
    edges: frozenset[Edge] = frozenset()


@dataclass(frozen=True)
class Route:
    """Keep the time-zero cell, window trajectory, terminal cost and search bound."""

    cells: tuple[Cell, ...]
    cost: float
    lower_bound: float


class Reservations:
    """Count future occupancies and non-wait moves of already planned vehicles."""

    def __init__(self) -> None:
        self.vertices: Counter[Vertex] = Counter()
        self.edges: Counter[Edge] = Counter()

    def add(self, route: Route) -> None:
        """Record all transitions, including reserved goal and wait cells."""
        for tick, (source, target) in enumerate(zip(route.cells, route.cells[1:]), start=1):
            self.vertices[tick, target] += 1
            if source is not target:
                self.edges[tick, source, target] += 1

    def conflicts(self, tick: int, source: Cell, target: Cell) -> int:
        """Count occupied destinations and reversed edge claims."""
        return self.vertices[tick, target] + self.edges[tick, target, source]


@dataclass
class SearchBudget:
    """Limit total low-level expansions across one fleet update."""

    remaining: int


@dataclass(frozen=True)
class SearchNode:
    """Represent an immutable search label and its path predecessor."""

    cell: Cell
    tick: int
    estimate: float
    conflicts: int
    parent: SearchNode | None


def search(
    agent: Agent,
    stationary: set[Cell],
    horizon: int,
    budget: SearchBudget,
    *,
    constraints: Constraints,
    reservations: Reservations | None = None,
    hard_reservations: bool = False,
    weight: float = 1.0,
) -> Route | None:
    """
    Find a path to the goal or window boundary with bounded focal search.

    State contains the cell and arrival tick. Before the goal, the primary key
    is elapsed time plus the exact static directed distance. Reaching the goal
    ends travel and reserves the goal through the window. Therefore the primary
    key is consistent and the bound for adding nodes to FOCAL only increases.
    The three queues track all open labels by cost, labels awaiting admission
    to FOCAL, and admitted labels by conflict count.

    Args:
        agent (Agent): Start, goal and directed distance heuristic.
        stationary (set[Cell]): Cells that stay occupied throughout the window.
        horizon (int): Positive number of planned ticks.
        budget (SearchBudget): Shared fleet budget, consumed on valid expansions.
        constraints (Constraints): Vehicle-specific hard vertex and edge restrictions.
        reservations (Reservations | None): Trajectories of other vehicles.
        hard_reservations (bool): Reject reservations instead of counting conflicts.
        weight (float): Maximum factor over the minimum open cost used for FOCAL.

    Returns:
        Route | None: A padded path and its lower bound, or None on failure or budget exhaustion.
    """
    open_by_cost: list[tuple[float, int]] = []
    pending: list[tuple[float, int]] = []
    focal: list[tuple[int, float, float, int]] = []
    live: dict[int, SearchNode] = {}
    best: dict[Vertex, tuple[int, int]] = {}
    sequence = count()

    def enqueue(node: SearchNode) -> None:
        """Keep the lowest conflict label for a cell at a given tick."""
        key = (node.tick, node.cell)
        previous = best.get(key)
        if previous is not None:
            conflicts, serial = previous
            if conflicts <= node.conflicts:
                return
            live.pop(serial, None)
        serial = next(sequence)
        best[key] = (node.conflicts, serial)
        live[serial] = node
        heappush(open_by_cost, (node.estimate, serial))
        heappush(pending, (node.estimate, serial))

    enqueue(SearchNode(agent.start, 0, agent.distance(agent.start), 0, None))
    while live and budget.remaining > 0:
        while open_by_cost[0][1] not in live:
            heappop(open_by_cost)
        lower_bound = open_by_cost[0][0]
        while pending and pending[0][0] <= weight * lower_bound:
            _, serial = heappop(pending)
            node = live.get(serial)
            if node is not None:
                heappush(focal, (
                    node.conflicts, node.estimate, node.estimate - node.tick, serial,
                ))
        while focal[0][3] not in live:
            heappop(focal)
        _, _, _, serial = heappop(focal)
        node = live.pop(serial)
        budget.remaining -= 1
        if node.cell is agent.goal or node.tick == horizon:
            reverse_path = [node.cell]
            previous = node.parent
            while previous is not None:
                reverse_path.append(previous.cell)
                previous = previous.parent
            cells = tuple(reversed(reverse_path)) + (node.cell,) * (horizon - node.tick)
            return Route(cells, node.estimate, lower_bound)

        tick = node.tick + 1
        for target in (*node.cell.neighbors, node.cell):
            if target in stationary or (tick, target) in constraints.vertices:
                continue
            if (tick, node.cell, target) in constraints.edges:
                continue
            distance = agent.distance(target)
            if not isfinite(distance):
                continue
            conflicts = 0
            if reservations is not None:
                conflicts = reservations.conflicts(tick, node.cell, target)
            if target is agent.goal:
                future_ticks = range(tick + 1, horizon + 1)
                if any((future, target) in constraints.vertices for future in future_ticks):
                    continue
                if reservations is not None:
                    conflicts += sum(reservations.vertices[future, target] for future in future_ticks)
            if hard_reservations and conflicts:
                continue
            enqueue(SearchNode(target, tick, tick + distance, node.conflicts + conflicts, node))
    return None
