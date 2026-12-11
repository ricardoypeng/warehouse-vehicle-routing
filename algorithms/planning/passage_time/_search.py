"""Weighted A* shared by the passage-time planners."""

from collections.abc import Callable
import heapq
from itertools import count

from framework.backend.domain import Cell


def weighted_route(
    start: Cell, goal: Cell, step_cost: Callable[[Cell, Cell], float],
    estimate: Callable[[Cell], float],
) -> list[Cell]:
    """
    Search canonical directed cells, reopening nodes when their cost improves.

    Args:
        start (Cell): Current cell, excluded from the returned route.
        goal (Cell): End cell.
        step_cost (Callable): Cost of a directed step from its source to its destination.
        estimate (Callable): Remaining cost estimate for a candidate cell.

    Returns:
        list[Cell]: Canonical steps, or an empty list at the goal or on failure.
    """
    tie = count()
    frontier = [(estimate(start), next(tie), 0.0, start)]
    best = {start.id: 0.0}
    parents: dict[int, Cell] = {}
    while frontier:
        _, _, cost, current = heapq.heappop(frontier)
        if cost != best.get(current.id):
            continue
        if current is goal:
            route = []
            while current is not start:
                route.append(current)
                current = parents[current.id]
            return list(reversed(route))
        for destination in current.neighbors:
            step = step_cost(current, destination)
            new_cost = cost + step
            if new_cost < best.get(destination.id, float("inf")):
                best[destination.id] = new_cost
                parents[destination.id] = current
                priority = new_cost + estimate(destination)
                heapq.heappush(frontier, (priority, next(tie), new_cost, destination))
    return []
