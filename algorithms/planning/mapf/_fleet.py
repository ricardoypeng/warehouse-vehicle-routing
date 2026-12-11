"""Prepare directed warehouse snapshots and coordinate one-tick PIBT moves."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Any, Callable

from algorithms.spec import ParameterSpec, normalize_options, parameter_schema
from framework.backend.contracts import Algorithm, ComputeBackend, PlanUpdates, WorldView
from framework.backend.domain import Cell, ExecutionState, Map, MovementPlan
from framework.utils.graph import DistanceCache

_ACTIVE = (ExecutionState.TO_PICKUP, ExecutionState.TO_DROPOFF, ExecutionState.RETURNING)
Distance = Callable[[Cell], float]


@dataclass(frozen=True)
class Agent:
    """
    Represent an active on-map vehicle in a planning snapshot.

    Attributes:
        start (Cell): Current canonical position.
        goal (Cell): Current canonical pickup, delivery or parking target.
        distance (Distance): Lookup for static directed steps to the goal.
    """

    start: Cell
    goal: Cell
    distance: Distance


def pibt_moves(agents: dict[int, Agent], stationary: set[Cell]) -> dict[int, Cell]:
    """
    Assign next cells in priority order, temporarily passing priority to blockers.

    Args:
        agents (dict[int, Agent]): Moving vehicles in descending priority order.
        stationary (set[Cell]): Occupied cells whose vehicles cannot move this tick.

    Returns:
        dict[int, Cell]: One unique destination or explicit wait per moving vehicle.
    """
    occupants = {agent.start: identity for identity, agent in agents.items()}
    undecided = set(agents)
    reserved = stationary.copy()
    destinations: dict[int, Cell] = {}

    def choose(identity: int, parent_start: Cell | None = None) -> bool:
        """Find a move or reserve the current cell and report inheritance failure."""
        undecided.remove(identity)
        agent = agents[identity]
        candidates = sorted(
            (*agent.start.neighbors, agent.start),
            key=lambda cell: (agent.distance(cell), cell in occupants, cell.id),
        )
        for target in candidates:
            if target in reserved or target is parent_start or not isfinite(agent.distance(target)):
                continue
            reserved.add(target)
            occupant = occupants.get(target)
            if occupant is not None and occupant in undecided:
                if not choose(occupant, agent.start):
                    # The failed vehicle stays here. Keep this target reserved.
                    continue
            destinations[identity] = target
            return True
        reserved.add(agent.start)
        destinations[identity] = agent.start
        return False

    for identity in agents:
        if identity in undecided:
            choose(identity)
    return destinations


class FleetPlanner(Algorithm):
    """Build deterministic, instance-local inputs for online MAPF planners."""

    parameters: tuple[ParameterSpec, ...] = ()

    def __init__(
        self,
        *,
        backend: ComputeBackend | None = None,
        options: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(backend=backend, options=options)
        self.options = normalize_options(parameter_schema(self.parameters), options)
        self._map: Map | None = None
        self._distances: DistanceCache | None = None
        self._goals: dict[int, tuple[Cell, ExecutionState, int]] = {}

    def update(self, world: WorldView) -> PlanUpdates:
        """
        Propose one tick of actions from the current immutable world snapshot.

        Args:
            world (WorldView): Current positions, goals and service states.

        Returns:
            PlanUpdates: Replacement moves or explicit waits for active vehicles.
        """
        distances = self._distances
        if self._map is not world.map or distances is None:
            self._map = world.map
            distances = DistanceCache(world.map)
            self._distances = distances
            self._goals.clear()

        distance_cache = distances

        def distance_to(goal: Cell) -> Distance:
            table = distance_cache.table(goal.id, reverse=True)
            return lambda cell: distance_cache.distance(table, cell.id)

        stationary: set[Cell] = set()
        moves: dict[int, Cell] = {}
        ranked: list[tuple[int, int, Agent]] = []
        goals: dict[int, tuple[Cell, ExecutionState, int]] = {}
        for identity, vehicle in world.vehicles.items():
            start = vehicle.cell
            if start is None:
                continue
            goal = vehicle.goal
            state = vehicle.execution_state
            if goal is None or state not in _ACTIVE:
                stationary.add(start)
                if state in _ACTIVE:
                    moves[identity] = start
                continue
            if start is goal:
                stationary.add(start)
                moves[identity] = start
                continue
            priority_since = world.tick
            previous = self._goals.get(identity)
            if previous is not None and previous[:2] == (goal, state):
                priority_since = previous[2]
            goals[identity] = (goal, state, priority_since)
            distance = distance_to(goal)
            if not isfinite(distance(start)):
                stationary.add(start)
                moves[identity] = start
                continue
            ranked.append((priority_since, identity, Agent(start, goal, distance)))
        self._goals = goals
        ranked.sort(key=lambda item: item[:2])
        agents = {identity: agent for _, identity, agent in ranked}
        if agents:
            moves.update(self._moves(agents, stationary))
        return PlanUpdates({
            identity: MovementPlan((cell,)) for identity, cell in moves.items()
        })

    def _moves(self, agents: dict[int, Agent], stationary: set[Cell]) -> dict[int, Cell]:
        """Return coordinated actions given a ranked set of moving vehicles."""
        return pibt_moves(agents, stationary)


class PIBT(FleetPlanner):
    """Plan one tick using priority inheritance with backtracking."""
