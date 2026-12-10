"""Measure how assignment and planning call time grows with problem size.

This tool backs the complexity analysis in the final report with measurements.
It runs two experiments, each in the current process on the CPU backend:

1. ``assignment``: a cold, single ``assign()`` call on the first tick, where all
   V vehicles are parked and all P tasks are pending. The call is repeated on a
   fresh algorithm instance so every sample includes its own BFS distance work.
   This isolates the matching step from traffic.
2. ``planning``: a full simulation run of a fixed tick budget, timing every
   ``assign()`` and ``update()`` call made by the engine. It reports the mean
   milliseconds per tick spent in each algorithm as the fleet grows.

Results are written as JSON below the project ``tmp`` directory.

Example::

    python -B tools/scaling_profile.py --output tmp/report/scaling.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import statistics
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from framework.runtime import bootstrap

bootstrap()

from random import Random

from framework.backend.config import Config
from framework.backend.domain import CellKind, ExecutionState
from framework.registry import Registry
from framework.utils.junction import junction_cache


def _output_path(value: str) -> Path:
    """Resolve an output path and require it to stay inside the project tmp directory."""
    path = (ROOT / value).resolve() if not Path(value).is_absolute() else Path(value).resolve()
    tmp = (ROOT / "tmp").resolve()
    if tmp not in path.parents:
        raise SystemExit(f"output must be inside {tmp}")
    return path


def _disperse(engine: Any, seed: int) -> None:
    """
    Place every vehicle idle on a distinct random road cell.

    This turns the first-tick snapshot into the general matching case where each
    vehicle has its own start cell, instead of all sharing one parking exit.
    Only the snapshot read by the allocator is affected; the run is not advanced.

    Args:
        engine (Any): Freshly constructed CPU engine.
        seed   (int): Seed for the placement.
    """
    world = engine.world
    roads = sorted(
        (c for c in world.map.cells.values() if c.kind in (CellKind.ROAD, CellKind.JUNCTION) and c.neighbors),
        key=lambda c: c.id,
    )
    cells = Random(seed).sample(roads, len(world.vehicles))
    for vehicle, cell in zip(world.vehicles.values(), cells):
        vehicle.cell = cell
        vehicle.execution_state = ExecutionState.IDLE
        world.occupancy[cell.id] = vehicle


def _pickup_cost(engine: Any, assignments: dict[int, int]) -> int:
    """Sum the directed road distance from each matched vehicle's start to its pickup."""
    world = engine.world
    total = 0
    for vehicle_id, task_id in assignments.items():
        vehicle = world.vehicles[vehicle_id]
        start = vehicle.cell if vehicle.cell is not None else vehicle.parking_area.exit
        total += int(engine._distance(start, world.tasks[task_id].pickup))
    return total


def assignment_scaling(
    registry: Registry,
    algorithms: list[str],
    sizes: list[tuple[int, int]],
    layout: dict[str, int],
    reps: int,
    dispersed: bool,
) -> list[dict[str, Any]]:
    """
    Time one cold ``assign()`` call on the first tick for each (V, P) pair.

    Args:
        registry   (Registry): Validated algorithm registry.
        algorithms (list[str]): Assignment algorithm IDs.
        sizes      (list[tuple[int, int]]): (vehicles, tasks) pairs.
        layout     (dict[str, int]): Shelf layout overrides.
        reps       (int): Fresh-instance repetitions per point; rep r uses seed r.
        dispersed  (bool): Place vehicles on distinct random road cells first.

    Returns:
        list[dict[str, Any]]: One row per algorithm and size with median milliseconds
            and the mean total pickup distance of the proposed matching.
    """
    rows = []
    for vehicles, tasks in sizes:
        for name in algorithms:
            samples = []
            costs = []
            matched = 0
            for rep in range(reps):
                config = Config.from_dict(
                    dict(layout, vehicles=vehicles, tasks=tasks, seed=rep, assignment=name,
                         planning="shortest_path", device="cpu")
                )
                engine = registry.engine(config)
                junction_cache(engine.world.map)
                if dispersed:
                    _disperse(engine, rep)
                view = engine.view()
                started = time.perf_counter()
                updates = engine.allocator.assign(view)
                samples.append((time.perf_counter() - started) * 1000)
                assignments = dict(updates.assignments)
                matched = len(assignments)
                costs.append(_pickup_cost(engine, assignments))
            rows.append(
                {
                    "mode": "dispersed" if dispersed else "parked",
                    "assignment": name,
                    "vehicles": vehicles,
                    "tasks": tasks,
                    "matched": matched,
                    "median_ms": statistics.median(samples),
                    "mean_pickup_cost": statistics.mean(costs),
                    "samples_ms": samples,
                }
            )
            print(json.dumps(rows[-1]), flush=True)
    return rows


def planning_scaling(
    registry: Registry, planners: list[str], fleets: list[int], ticks: int, tasks: int
) -> list[dict[str, Any]]:
    """
    Run the default layout for a fixed tick budget and time every algorithm call.

    Args:
        registry (Registry): Validated algorithm registry.
        planners (list[str]): Planning algorithm IDs.
        fleets   (list[int]): Fleet sizes.
        ticks    (int): Tick budget per run.
        tasks    (int): Task count per run.

    Returns:
        list[dict[str, Any]]: Mean milliseconds per tick for assign and update calls.
    """
    rows = []
    for vehicles in fleets:
        for name in planners:
            config = Config.from_dict(
                {"vehicles": vehicles, "tasks": tasks, "assignment": "road_greedy", "planning": name, "device": "cpu"}
            )
            engine = registry.engine(config)
            junction_cache(engine.world.map)
            timings = {"assign": 0.0, "update": 0.0}
            allocator, planner = engine.allocator, engine.planner
            original_assign, original_update = allocator.assign, planner.update

            def timed_assign(view, _f=original_assign):
                started = time.perf_counter()
                try:
                    return _f(view)
                finally:
                    timings["assign"] += time.perf_counter() - started

            def timed_update(view, _f=original_update):
                started = time.perf_counter()
                try:
                    return _f(view)
                finally:
                    timings["update"] += time.perf_counter() - started

            allocator.assign = timed_assign
            planner.update = timed_update
            started = time.perf_counter()
            state = engine.run(ticks)
            total = time.perf_counter() - started
            tick = max(1, int(state["tick"]))
            rows.append(
                {
                    "planning": name,
                    "vehicles": vehicles,
                    "ticks": tick,
                    "finished": bool(state["finished"]),
                    "assign_ms_per_tick": timings["assign"] * 1000 / tick,
                    "update_ms_per_tick": timings["update"] * 1000 / tick,
                    "engine_ms_per_tick": (total - timings["assign"] - timings["update"]) * 1000 / tick,
                }
            )
            print(json.dumps(rows[-1]), flush=True)
    return rows


def main(argv: list[str] | None = None) -> int:
    """Parse arguments, run both experiments and write one JSON report."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--assignment", nargs="+", default=["fifo", "road_greedy", "hungarian"])
    parser.add_argument("--planning", nargs="+", default=["shortest_path", "traffic_aware", "matrix_routes"])
    parser.add_argument("--sizes", nargs="+", default=["16x100", "32x500", "64x1000", "128x2000", "256x5000", "512x10000"],
                        help="VxP pairs for the parked (shared-exit) assignment experiment")
    parser.add_argument("--dispersed-sizes", nargs="+", default=["8x50", "16x100", "32x200", "64x400", "128x800", "256x1600"],
                        help="VxP pairs for the dispersed-start assignment experiment")
    parser.add_argument("--fleets", nargs="+", type=int, default=[10, 20, 40, 60, 80])
    parser.add_argument("--ticks", type=int, default=400)
    parser.add_argument("--tasks", type=int, default=1000)
    parser.add_argument("--reps", type=int, default=3)
    parser.add_argument("--output", default="tmp/report/scaling.json")
    args = parser.parse_args(argv)
    output = _output_path(args.output)
    sizes = [tuple(int(x) for x in item.lower().split("x")) for item in args.sizes]
    dispersed_sizes = [tuple(int(x) for x in item.lower().split("x")) for item in args.dispersed_sizes]
    registry = Registry.discover()
    # Largest legal layout so up to 10,000 tasks spread over many access points.
    layout = {"rows": 12, "columns": 12, "shelf_length": 30, "shelf_depth": 12}
    # Medium layout for dispersed starts: one BFS per vehicle stays cheap, so the
    # measurement reflects the matching step rather than graph search.
    medium = {"rows": 6, "columns": 6}
    report = {
        "assignment_scaling": assignment_scaling(registry, args.assignment, sizes, layout, args.reps, False),
        "assignment_dispersed": assignment_scaling(
            registry, args.assignment, dispersed_sizes, medium, args.reps, True
        ),
        "planning_scaling": planning_scaling(registry, args.planning, args.fleets, args.ticks, args.tasks),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"wrote {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
