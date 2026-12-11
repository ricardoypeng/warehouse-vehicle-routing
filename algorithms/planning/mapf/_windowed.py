"""Coordinate warehouse traffic with WHCA* or rolling-horizon ECBS."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Any

from algorithms.spec import ParameterSpec
from framework.backend.contracts import ComputeBackend
from framework.backend.domain import Cell

from ._fleet import Agent, FleetPlanner, pibt_moves
from ._space_time import Constraints, Reservations, Route, SearchBudget, search

WINDOW_PARAMETERS = (
    ParameterSpec(
        "window", "规划窗口（tick）", "int", 12,
        "每拍从当前位置向前规划的步数，包括等待。", 1, 64,
    ),
    ParameterSpec(
        "max_expansions", "单拍底层搜索扩展上限", "int", 20000,
        "所有车辆共用的时空节点扩展预算，预算用尽且无解时使用 PIBT。", 1, 100000,
    ),
)
ECBS_PARAMETERS = WINDOW_PARAMETERS + (
    ParameterSpec(
        "weight", "ECBS 代价系数", "float", 1.2,
        "滚动窗口模型内的次优界系数。1 对应最优窗口代价。", 1.0, 3.0,
    ),
    ParameterSpec(
        "max_conflict_nodes", "单拍冲突树扩展上限", "int", 48,
        "ECBS 高层冲突节点扩展预算，预算用尽且无解时使用 PIBT。", 1, 256,
    ),
)


class WindowPlanner(FleetPlanner):
    """
    Execute the first step of a window solution and count fallback ticks.

    Attributes:
        fallback_ticks (Counter[str]): Lifetime tally of PIBT fallback ticks per reason.
    """

    parameters = WINDOW_PARAMETERS

    def __init__(
        self,
        *,
        backend: ComputeBackend | None = None,
        options: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(backend=backend, options=options)
        self.fallback_ticks: Counter[str] = Counter()

    def _moves(self, agents: dict[int, Agent], stationary: set[Cell]) -> dict[int, Cell]:
        """Use a coordinated one-step fallback if the window cannot be solved."""
        routes, failure = self._solve(
            agents, stationary, self.options["window"], SearchBudget(self.options["max_expansions"]),
        )
        if routes is None:
            self.fallback_ticks[failure] += 1
            return pibt_moves(agents, stationary)
        return {identity: route.cells[1] for identity, route in routes.items()}

    def _solve(
        self, agents: dict[int, Agent], stationary: set[Cell], horizon: int, budget: SearchBudget,
    ) -> tuple[dict[int, Route] | None, str]:
        """Return window routes or a reason for selecting the one-step fallback."""
        raise NotImplementedError


class WHCAStar(WindowPlanner):
    """Reserve a finite space-time window in descending vehicle priority."""

    def _solve(
        self, agents: dict[int, Agent], stationary: set[Cell], horizon: int, budget: SearchBudget,
    ) -> tuple[dict[int, Route] | None, str]:
        """Plan in order and make each accepted trajectory a hard reservation."""
        routes = {}
        reservations = Reservations()
        for identity, agent in agents.items():
            route = search(
                agent, stationary, horizon, budget, constraints=Constraints(),
                reservations=reservations, hard_reservations=True,
            )
            if route is None:
                return None, "expansion_limit" if budget.remaining == 0 else "reservation_conflict"
            routes[identity] = route
            reservations.add(route)
        return routes, ""


@dataclass(frozen=True)
class Conflict:
    """Store two vehicle IDs and the conflicting vertex or opposing edge."""

    first: int
    second: int
    tick: int
    target: Cell
    source: Cell | None = None

    def forbid(self, identity: int, existing: Constraints) -> Constraints:
        """Add the constraint that prevents this vehicle's side of the conflict."""
        if self.source is None:
            return Constraints(existing.vertices | {(self.tick, self.target)}, existing.edges)
        source, target = self.source, self.target
        if identity == self.second:
            source, target = target, source
        return Constraints(existing.vertices, existing.edges | {(self.tick, source, target)})


@dataclass(frozen=True)
class ConflictNode:
    """Store one set of constrained, potentially conflicting window routes."""

    constraints: dict[int, Constraints]
    routes: dict[int, Route]
    cost: float
    lower_bound: float
    conflict_count: int
    first_conflict: Conflict | None

    @classmethod
    def build(
        cls, constraints: dict[int, Constraints], routes: dict[int, Route], horizon: int,
    ) -> ConflictNode:
        """Count pairwise collisions and record the first conflict chronologically."""
        first_conflict = None
        conflicts = 0
        for tick in range(1, horizon + 1):
            vertices: dict[Cell, list[int]] = {}
            edges: dict[tuple[Cell, Cell], list[int]] = {}
            for identity, route in routes.items():
                source, target = route.cells[tick - 1 : tick + 1]
                claimants = vertices.setdefault(target, [])
                conflicts += len(claimants)
                if claimants and first_conflict is None:
                    first_conflict = Conflict(identity, claimants[0], tick, target)
                claimants.append(identity)
                if source is target:
                    continue
                reverse = edges.get((target, source))
                if reverse:
                    conflicts += len(reverse)
                    if first_conflict is None:
                        first_conflict = Conflict(identity, reverse[0], tick, target, source)
                edges.setdefault((source, target), []).append(identity)
        return cls(
            constraints, routes, sum(route.cost for route in routes.values()),
            sum(route.lower_bound for route in routes.values()), conflicts, first_conflict,
        )


class ECBS(WindowPlanner):
    """Resolve window conflicts with two-level Enhanced Conflict-Based Search."""

    parameters = ECBS_PARAMETERS

    def _solve(
        self, agents: dict[int, Agent], stationary: set[Cell], horizon: int, budget: SearchBudget,
    ) -> tuple[dict[int, Route] | None, str]:
        """Expand conflict-tree nodes within a shared bound on summed route cost."""
        weight = self.options["weight"]
        routes = {}
        for identity, agent in agents.items():
            route = search(agent, stationary, horizon, budget, constraints=Constraints())
            if route is None:
                return None, "expansion_limit" if budget.remaining == 0 else "no_window_route"
            routes[identity] = route

        frontier = [ConflictNode.build({}, routes, horizon)]
        visited: set[frozenset[tuple[int, Constraints]]] = {frozenset()}
        for expanded in range(self.options["max_conflict_nodes"] + 1):
            if not frontier:
                return None, "no_window_route"
            lower_bound = min(node.lower_bound for node in frontier)
            node = min(
                (node for node in frontier if node.cost <= weight * lower_bound + 1e-9),
                key=lambda candidate: (candidate.conflict_count, candidate.cost),
            )
            conflict = node.first_conflict
            if conflict is None:
                return node.routes, ""
            if expanded == self.options["max_conflict_nodes"]:
                return None, "conflict_node_limit"
            frontier.remove(node)

            for identity in (conflict.first, conflict.second):
                constraints = dict(node.constraints)
                restrictions = conflict.forbid(identity, constraints.get(identity, Constraints()))
                constraints[identity] = restrictions
                signature = frozenset(constraints.items())
                if signature in visited:
                    continue
                visited.add(signature)
                reservations = Reservations()
                for other, route in node.routes.items():
                    if other != identity:
                        reservations.add(route)
                result = search(
                    agents[identity], stationary, horizon, budget,
                    constraints=restrictions, reservations=reservations, weight=weight,
                )
                if result is None:
                    if budget.remaining == 0:
                        # An unexplored child cannot be dropped from the lower-bound calculation.
                        return None, "expansion_limit"
                    continue
                child_routes = dict(node.routes)
                child_routes[identity] = result
                frontier.append(ConflictNode.build(constraints, child_routes, horizon))
        raise AssertionError("Conflict search exceeded its explicit loop bound")
