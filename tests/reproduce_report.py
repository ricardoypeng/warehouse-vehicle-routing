"""Reproduce the report's CPU experiments without downloading historical results."""

from __future__ import annotations

import argparse
from collections import defaultdict
from collections.abc import Mapping
from itertools import product
import json
from pathlib import Path
import statistics
import sys
import time
from typing import Any
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from framework.runtime import bootstrap, run_directory

from config.benchmark import SCALES
from config.resources import MAX_WORKERS
from framework.backend.config import Config
from framework.backend.contracts import WorldView
from framework.backend.domain import Cell
from algorithms.planning.passage_time._planner import PassageTime
from algorithms.planning.standard import ACTIVE
from framework.registry import Registry
from tools._algorithm_bench import check_task_hashes, metrics_summary, run_batch, run_trial, write_report

Record = dict[str, Any]
CURRENT_OBSERVATION = PassageTime._observe
ASSIGNMENTS = ("fifo", "road_greedy", "hungarian")
PLANNERS = (
    "shortest_path", "traffic_aware", "matrix_routes", "passage_time_astar",
    "passage_time_next_road", "whca_star", "ecbs", "pibt",
)
FLEETS = {"default": (20, 60, 150), "medium": (64, 200, 450), "maximum": (128, 256, 512)}
SEEDS = (0, 1, 2)
VARIANTS = (
    ("with_diagnosis", "matrix_routes", {}),
    ("no_diagnosis", "matrix_routes", {}),
    ("full_astar", "passage_time_astar", {}),
    ("no_road_res", "passage_time_astar", {"reservation_factor": 0.0}),
    ("no_junc_res", "passage_time_astar", {"junction_entry_factor": 0.0, "junction_exit_factor": 0.0}),
    ("no_exit_claim", "passage_time_astar", {"junction_exit_weight": 0.0}),
    ("no_jam_wait", "passage_time_astar", {"road_jam_wait_factor": 0.0, "jam_block_penalty": 0.0}),
    ("next_road", "passage_time_next_road", {}),
)
# Seed 1 exercises both high-density failures. Values are (tick, completed tasks).
QUICK_REFERENCE = {
    "with_diagnosis": (640, 1000),
    "no_diagnosis": (3000, 420),
    "full_astar": (620, 1000),
    "no_jam_wait": (3000, 618),
}


def matrix_specs() -> list[Record]:
    """Build all 648 serial CPU trials, including the longer 128-vehicle horizon."""
    specs = []
    for scale, fleets in FLEETS.items():
        for tier, vehicles in zip(("std", "dense", "extreme"), fleets):
            layout = dict(SCALES[scale])
            # The throughput benchmark uses 10,000 tasks on maximum. Section 5.3 uses 1,000.
            layout.update(vehicles=vehicles, tasks=1000, device="cpu")
            for assignment, planning, seed in product(ASSIGNMENTS, PLANNERS, SEEDS):
                config = Config.from_dict(dict(layout, assignment=assignment, planning=planning, seed=seed))
                specs.append({
                    "config": config.to_dict(),
                    "ticks": 5000 if vehicles == 128 else 3000,
                    "rep": 0,
                    "identity": {"scenario": f"{scale}_{tier}", "assignment": assignment,
                                 "planning": planning, "vehicles": vehicles, "seed": seed},
                })
    return specs


def ablation_specs(quick: bool) -> list[Record]:
    """
    Select paired CPU trials for the two mechanism studies in Section 5.4.

    Args:
        quick (bool): Select only the four high-density reference runs at seed 1.

    Returns:
        list[Record]: Four quick trials or all 12 diagnosis and 36 PassageTime trials.
    """
    specs = []
    for variant, planning, options in VARIANTS:
        diagnosis = planning == "matrix_routes"
        fleets = (40, 80) if diagnosis else (60, 150)
        cases = product(fleets, SEEDS)
        if quick:
            if variant not in QUICK_REFERENCE:
                continue
            cases = product(fleets[-1:], (1,))
        for vehicles, seed in cases:
            config = Config(
                rows=3, columns=3, vehicles=vehicles, tasks=1000, seed=seed,
                assignment="road_greedy", planning=planning, planning_options=dict(options), device="cpu",
            )
            specs.append({
                "config": config.to_dict(),
                "ticks": 3000,
                "rep": 0,
                "identity": {
                    "ablation": "A_matrix_diagnosis" if diagnosis else "B_passage_time",
                    "scenario": f"default_{vehicles}v", "variant": variant, "vehicles": vehicles,
                    "seed": seed, "assignment": config.assignment, "planning": planning,
                },
            })
    return specs


def historical_observation(planner: PassageTime, world: WorldView) -> dict[int, int]:
    """
    Sample Section 5.4 jams from active vehicles currently on each directed road.

    Args:
        planner (PassageTime): Trial-local planner whose jam counters advance once.
        world (WorldView): Current occupancy and previous movement outcomes.

    Returns:
        dict[int, int]: Current counts with the usual passage-time samples recorded.
            A missing movement outcome or an empty road breaks the jam streak.
    """
    previous = planner._blocked.copy()
    counts = CURRENT_OBSERVATION(planner, world)
    results = {result.vehicle_id: result for result in world.last_results}
    stopped: dict[int, bool] = {}
    for vehicle in world.vehicles.values():
        if vehicle.execution_state not in ACTIVE or vehicle.cell is None or vehicle.cell.road is None:
            continue
        road_id = vehicle.cell.road.id
        result = results.get(vehicle.id)
        stayed = result is not None and result.source_id == result.actual_id
        stopped[road_id] = stopped.get(road_id, True) and stayed
    for road_id in world.map.roads:
        planner._blocked[road_id] = previous.get(road_id, 0) + 1 if stopped.get(road_id) else 0
    return counts


def run_child(spec: Record) -> Record:
    """
    Run one trial in a fresh interpreter, keeping kernel arbitration enabled.

    Args:
        spec (Record): Validated configuration, registry entries, tick limit and trial identity.

    Returns:
        Record: Measurements with the trial identity and the applicable tick limit.

    Raises:
        RuntimeError: If the requested diagnosis bypass was never exercised.
    """
    identity = spec["identity"]
    if identity.get("variant") == "no_diagnosis":
        from algorithms.planning.matrix_routes import _planner

        calls = 0

        def accept_fronts(world: WorldView, fronts: Mapping[int, Cell]) -> frozenset[int]:
            """Pass every proposed front to the kernel without planner-side filtering."""
            nonlocal calls
            calls += 1
            return frozenset(fronts)

        with patch.object(_planner, "diagnose_move_set", accept_fronts):
            row = run_trial(spec)
        if calls == 0:
            raise RuntimeError("Diagnosis bypass was not exercised")
    elif identity.get("ablation") == "B_passage_time":
        # Table 8 predates the change to source-road jam detection.
        with patch.object(PassageTime, "_observe", historical_observation):
            row = run_trial(spec)
        row["jam_observation"] = "current_active_vehicles"
    else:
        row = run_trial(spec)
    row.update(identity, tick_limit=spec["ticks"])
    if "ablation" in identity:
        # Historical field name: Section 5.4 divides by active steps, unlike the matrix.
        row.update(
            passed=row["finished"], completed_tasks=row["completed"],
            congestion_rate=round(row["blocked_ticks"] / max(1, row["road_samples"] * row["road_count"]), 4),
            fleet_wait_rate=round(row["wait"] / max(1, row["wait"] + row["distance"]), 4),
            setup_seconds=round(row["setup_seconds"], 4), sim_seconds=round(row["sim_seconds"], 4),
        )
    return row


def summarize(rows: list[Record], matrix: bool) -> list[Record]:
    """Group successful executions by treatment, retaining tick-limited trials in the statistics."""
    fields = ("scenario", "assignment", "planning") if matrix else ("ablation", "scenario", "variant")
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[field] for field in fields)].append(row)
    summary = []
    for key, items in sorted(groups.items()):
        result = dict(zip(fields, key))
        if matrix:
            result.update(metrics_summary(items))
        else:
            passed = sum(item["finished"] for item in items)
            result.update(
                trials=len(items), passed=passed, pass_rate=f"{passed}/{len(items)}",
                median_tick=round(statistics.median(item["tick"] for item in items), 1),
                mean_completed=round(statistics.mean(item["completed"] for item in items), 1),
                mean_congestion=round(statistics.mean(item["congestion_rate"] for item in items), 4),
                mean_wait_rate=round(statistics.mean(item["fleet_wait_rate"] for item in items), 4),
                median_sim_seconds=round(statistics.median(item["sim_seconds"] for item in items), 3),
            )
        summary.append(result)
    return summary


def main() -> int:
    """Run the selected study and return nonzero on execution or reference-check failure."""
    bootstrap()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", nargs="?", default="quick", choices=("quick", "ablations", "matrix"))
    parser.add_argument("--workers", type=int, help="Parallel ablation trials (default 4). Matrix runs serially.")
    parser.add_argument("--trial", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.trial:
        print(json.dumps(run_child(json.loads(args.trial))))
        return 0

    matrix = args.study == "matrix"
    workers = args.workers if args.workers is not None else (1 if matrix else 4)
    if not 1 <= workers <= MAX_WORKERS or (matrix and workers != 1):
        parser.error(f"Use 1 worker for matrix or 1 to {MAX_WORKERS} workers for ablations.")
    specs = matrix_specs() if matrix else ablation_specs(args.study == "quick")
    registry = Registry.discover()
    for spec in specs:
        config = Config.from_dict(spec["config"])
        if registry.parameter_report(config)["planning"]["adjustments"]:
            parser.error(f"Invalid planning options for {spec['identity']}")
        spec["entries"] = registry.entries

    started = time.perf_counter()
    rows = run_batch(specs, workers, Path(__file__).resolve())
    for row in rows:
        if row["status"] != "ok":
            # Child tracebacks can include absolute paths. Never export partial results as a study.
            print(f"Trial failed: {row['scenario']} {row['planning']} seed={row['seed']}", file=sys.stderr)
            return 1
        if row["backend"]["effective"] != "cpu" or (not row["finished"] and row["tick"] != row["tick_limit"]):
            print("Unexpected backend or early termination.", file=sys.stderr)
            return 1
    check_task_hashes(rows)
    report = {
        "study": args.study, "workers": workers, "wall_seconds": round(time.perf_counter() - started, 2),
        "summary": summarize(rows, matrix), "results" if matrix else "rows": rows,
    }
    filename = "combined-results.json" if matrix else "ablation_results.json"
    output = run_directory(f"report-{args.study}") / filename
    write_report(output, report)
    print(f"Completed within budget: {sum(row['finished'] for row in rows)}/{len(rows)}")
    print(f"Results: {output.relative_to(ROOT).as_posix()}")
    if args.study == "quick":
        actual = {}
        for row in rows:
            actual[row["variant"]] = (row["tick"], row["completed"])
            print(f"{row['variant']:18} tick={row['tick']:4} completed={row['completed']}/1000")
        if actual != QUICK_REFERENCE:
            print(f"Reference mismatch. Expected (tick, completed): {QUICK_REFERENCE}", file=sys.stderr)
            return 1
        print("PASS: all four outcomes match the report experiment records.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
