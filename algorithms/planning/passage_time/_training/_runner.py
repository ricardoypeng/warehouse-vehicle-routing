"""Run one reservation trial through the real CPU engine."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from typing import Any

from framework.backend.cpu.engine import Engine

from ._config import ALLOCATORS, Trial


@dataclass(frozen=True)
class TrialResult:
    """Flat metrics returned by one engine rollout."""

    mode: str
    factor: float
    vehicles: int
    tasks: int
    seed: int
    assignment: str
    finished: bool
    tick: int
    completed: int
    stalled_ticks: int
    wait: int
    distance: int
    search_count: int
    empty_search_count: int
    wall_seconds: float
    effective_options: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        """Serialize the metrics for JSON output."""
        return asdict(self)


def run_trial(trial: Trial) -> TrialResult:
    """Execute a trial and return the engine metrics plus search counters."""
    allocator = ALLOCATORS[trial.assignment]()
    planner = trial.planner()
    effective_options = dict(planner.options)
    engine = Engine(trial.config(), allocator, planner)
    started = time.perf_counter()
    state = engine.run(trial.ticks)
    wall = time.perf_counter() - started
    metrics = state["metrics"]
    return TrialResult(
        mode=trial.mode,
        factor=float(effective_options["reservation_factor"]),
        vehicles=trial.vehicles,
        tasks=trial.tasks,
        seed=trial.seed,
        assignment=trial.assignment,
        finished=bool(state["finished"]),
        tick=int(state["tick"]),
        completed=int(metrics["completed_tasks"]),
        stalled_ticks=int(metrics["stalled_ticks"]),
        wait=int(metrics["wait"]),
        distance=int(metrics["distance"]),
        search_count=int(getattr(planner, "search_count", 0)),
        empty_search_count=int(getattr(planner, "empty_search_count", 0)),
        wall_seconds=wall,
        effective_options=effective_options,
    )
