"""Alternative reservation scopes for the passage-time planner."""

from __future__ import annotations

from dataclasses import replace

from framework.backend.contracts import WorldView

from ._planner import PARAMETERS, PassageTime
from algorithms.planning.standard import ACTIVE

DEFAULT_NEXT_ROAD_FACTOR = 3.0
NEXT_ROAD_PARAMETER_NAMES = (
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
)
NEXT_ROAD_PARAMETERS = tuple(
    replace(spec, default=DEFAULT_NEXT_ROAD_FACTOR) if spec.name == "reservation_factor" else spec
    for spec in PARAMETERS
    if spec.name in NEXT_ROAD_PARAMETER_NAMES
)


class NextRoadPassageTime(PassageTime):
    """Reserve only the next road a vehicle will enter.

    This variant reserves only the first road different from the current one.
    Junction fees, exit wait, claim scores and replanning triggers are shared
    with the full-path implementation. The parameter schema only exposes
    options this variant actually reads; any other option is an unknown field
    and is ignored by option normalization, the same as any other unknown input.
    """

    parameters = NEXT_ROAD_PARAMETERS

    def _refresh_reservations(self, world: WorldView) -> None:
        """Freeze next-road loads from valid active plans before batch planning."""
        self._reservations = {}
        self._own = {}
        for vehicle in world.vehicles.values():
            if vehicle.cell is None or vehicle.goal is None or vehicle.execution_state not in ACTIVE:
                continue
            if not vehicle.plan or vehicle.plan[-1] is not vehicle.goal:
                continue
            current = vehicle.cell.road
            for distance, cell in enumerate(vehicle.plan, 1):
                if cell.road is not None and cell.road is not current:
                    road_id = cell.road.id
                    weight = 1.0 / distance
                    self._own[vehicle.id] = {road_id: weight}
                    self._reservations[road_id] = self._reservations.get(road_id, 0.0) + weight
                    break
