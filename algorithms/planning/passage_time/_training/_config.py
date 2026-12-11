"""Immutable trial configuration for reservation experiments."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from algorithms.assignment.standard import FIFO, RoadGreedy
from algorithms.spec import normalize_options, parameter_schema
from config.scenario import DEFAULTS
from framework.backend.config import Config

from .._planner import DEFAULT_RESERVATION_FACTOR, PARAMETERS, PassageTime
from .._variants import DEFAULT_NEXT_ROAD_FACTOR, NEXT_ROAD_PARAMETERS, NextRoadPassageTime

PARAMETER_DEFAULTS = {spec.name: spec.default for spec in PARAMETERS}

PLANNER_IDS = {
    "full_path": "passage_time_astar",
    "next_road": "passage_time_next_road",
}
ALLOCATORS = {
    "road_greedy": RoadGreedy,
    "fifo": FIFO,
}


@dataclass(frozen=True)
class Trial:
    """One seeded scenario and one reservation variant."""

    mode: str = "full_path"
    vehicles: int = 20
    tasks: int = 1000
    seed: int = 0
    ticks: int = 3000
    assignment: str = "road_greedy"
    factor: float | None = None
    occupancy_threshold: float = PARAMETER_DEFAULTS["occupancy_threshold"]
    occupancy_penalty: float = PARAMETER_DEFAULTS["occupancy_penalty"]
    road_jam_wait_factor: float = PARAMETER_DEFAULTS["road_jam_wait_factor"]
    jam_block_ticks: int = PARAMETER_DEFAULTS["jam_block_ticks"]
    jam_block_penalty: float = PARAMETER_DEFAULTS["jam_block_penalty"]
    junction_entry_factor: float = PARAMETER_DEFAULTS["junction_entry_factor"]
    junction_exit_factor: float = PARAMETER_DEFAULTS["junction_exit_factor"]
    junction_horizon: int = PARAMETER_DEFAULTS["junction_horizon"]
    junction_alpha: float = PARAMETER_DEFAULTS["junction_alpha"]
    reservation_roads: int = PARAMETER_DEFAULTS["reservation_roads"]
    reservation_alpha: float = PARAMETER_DEFAULTS["reservation_alpha"]
    reservation_entry_bias: float = PARAMETER_DEFAULTS["reservation_entry_bias"]
    reservation_rank_decay: float = PARAMETER_DEFAULTS["reservation_rank_decay"]
    reservation_include_current: bool = PARAMETER_DEFAULTS["reservation_include_current"]
    reservation_current_weight: float = PARAMETER_DEFAULTS["reservation_current_weight"]
    reservation_cap: float = PARAMETER_DEFAULTS["reservation_cap"]
    junction_exit_weight: float = PARAMETER_DEFAULTS["junction_exit_weight"]
    junction_wait_weight: float = DEFAULTS["junction_wait_weight"]
    junction_position_bonus: float = DEFAULTS["junction_position_bonus"]

    def __post_init__(self) -> None:
        """Validate the variant and basic integer bounds early."""
        if self.mode not in PLANNER_IDS:
            raise ValueError(f"Unknown mode: {self.mode}")
        if self.assignment not in ALLOCATORS:
            raise ValueError(f"Unknown training assignment: {self.assignment}")
        if self.vehicles < 1 or self.tasks < 0 or self.ticks < 1:
            raise ValueError("vehicles/ticks must be positive and tasks non-negative")
        self.config()
        schema = parameter_schema(PARAMETERS if self.mode == "full_path" else NEXT_ROAD_PARAMETERS)
        normalize_options(schema, self.options(), strict=True)

    def config(self) -> Config:
        """Build the engine scenario without algorithm options."""
        return Config(
            vehicles=self.vehicles,
            tasks=self.tasks,
            seed=self.seed,
            assignment=self.assignment,
            planning=PLANNER_IDS[self.mode],
            device="cpu",
            junction_wait_weight=self.junction_wait_weight,
            junction_position_bonus=self.junction_position_bonus,
        )

    @property
    def reservation_factor(self) -> float:
        """Use the selected planner's default unless a trial overrides it."""
        if self.factor is not None:
            return self.factor
        return DEFAULT_RESERVATION_FACTOR if self.mode == "full_path" else DEFAULT_NEXT_ROAD_FACTOR

    def options(self) -> dict[str, Any]:
        """Return only options that are part of this experiment."""
        options = {
            "reservation_factor": self.reservation_factor,
            "occupancy_threshold": self.occupancy_threshold,
            "occupancy_penalty": self.occupancy_penalty,
            "road_jam_wait_factor": self.road_jam_wait_factor,
            "jam_block_ticks": self.jam_block_ticks,
            "jam_block_penalty": self.jam_block_penalty,
            "junction_entry_factor": self.junction_entry_factor,
            "junction_exit_factor": self.junction_exit_factor,
            "junction_horizon": self.junction_horizon,
            "junction_alpha": self.junction_alpha,
            "junction_exit_weight": self.junction_exit_weight,
        }
        if self.mode == "full_path":
            options.update({
                "reservation_roads": self.reservation_roads,
                "reservation_alpha": self.reservation_alpha,
                "reservation_entry_bias": self.reservation_entry_bias,
                "reservation_rank_decay": self.reservation_rank_decay,
                "reservation_include_current": self.reservation_include_current,
                "reservation_current_weight": self.reservation_current_weight,
                "reservation_cap": self.reservation_cap,
            })
        return options

    def planner(self) -> PassageTime:
        """Instantiate the selected reservation scope."""
        factory = PassageTime if self.mode == "full_path" else NextRoadPassageTime
        return factory(options=self.options())

    def to_dict(self) -> dict[str, Any]:
        """Serialize the trial inputs."""
        return {**asdict(self), "factor": self.reservation_factor}
