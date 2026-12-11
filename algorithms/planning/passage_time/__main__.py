"""Run the smallest reservation experiment from the package itself.

Examples:
    python -B -m algorithms.planning.passage_time single --vehicles 20
    python -B -m algorithms.planning.passage_time sweep --vehicles 20 --factors 0 2 4 6
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

from config.scenario import DEFAULTS

from ._training import Trial, random_search, run_trial, scope_search
from ._training._config import ALLOCATORS, PARAMETER_DEFAULTS, PLANNER_IDS


def _trial(args: argparse.Namespace) -> Trial:
    """Build a trial from shared CLI arguments."""
    return Trial(
        mode=args.mode or "full_path",
        vehicles=args.vehicles,
        tasks=args.tasks,
        seed=args.seed,
        ticks=args.ticks,
        assignment=args.assignment,
        factor=args.factor,
        occupancy_threshold=args.occupancy_threshold,
        occupancy_penalty=args.occupancy_penalty,
        road_jam_wait_factor=args.road_jam_wait_factor,
        jam_block_ticks=args.jam_block_ticks,
        jam_block_penalty=args.jam_block_penalty,
        junction_entry_factor=args.junction_entry_factor,
        junction_exit_factor=args.junction_exit_factor,
        junction_horizon=args.junction_horizon,
        junction_alpha=args.junction_alpha,
        junction_exit_weight=args.junction_exit_weight,
        junction_wait_weight=args.junction_wait_weight,
        junction_position_bonus=args.junction_position_bonus,
        reservation_roads=getattr(args, "reservation_roads", 0),
        reservation_alpha=getattr(args, "reservation_alpha", 1.0),
        reservation_entry_bias=getattr(args, "reservation_entry_bias", 0.0),
        reservation_rank_decay=getattr(args, "reservation_rank_decay", 1.0),
        reservation_include_current=getattr(args, "reservation_include_current", True),
        reservation_current_weight=getattr(args, "reservation_current_weight", 1.0),
        reservation_cap=getattr(args, "reservation_cap", 0.0),
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Dispatch a single rollout or a mode x factor grid."""
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("single", "sweep", "scope"):
        command = sub.add_parser(name)
        modes = command.add_mutually_exclusive_group()
        modes.add_argument("--mode", choices=PLANNER_IDS)
        factors = command.add_mutually_exclusive_group()
        factors.add_argument("--factor", type=float, help="Reservation multiplier for a single value.")
        if name != "single":
            modes.add_argument("--modes", choices=PLANNER_IDS, nargs="+")
            factors.add_argument("--factors", type=float, nargs="+")
            command.add_argument("--output", type=Path)
        command.add_argument("--vehicles", type=int, default=20)
        command.add_argument("--tasks", type=int, default=1000)
        command.add_argument("--seed", type=int, default=0)
        command.add_argument("--ticks", type=int, default=3000)
        command.add_argument("--assignment", choices=ALLOCATORS, default="road_greedy")
        command.add_argument("--occupancy-threshold", type=float, default=PARAMETER_DEFAULTS["occupancy_threshold"])
        command.add_argument("--occupancy-penalty", type=float, default=PARAMETER_DEFAULTS["occupancy_penalty"])
        command.add_argument("--road-jam-wait-factor", type=float, default=PARAMETER_DEFAULTS["road_jam_wait_factor"])
        command.add_argument("--jam-block-ticks", type=int, default=PARAMETER_DEFAULTS["jam_block_ticks"])
        command.add_argument("--jam-block-penalty", type=float, default=PARAMETER_DEFAULTS["jam_block_penalty"])
        command.add_argument("--junction-entry-factor", type=float, default=PARAMETER_DEFAULTS["junction_entry_factor"])
        command.add_argument("--junction-exit-factor", type=float, default=PARAMETER_DEFAULTS["junction_exit_factor"])
        command.add_argument("--junction-horizon", type=int, default=PARAMETER_DEFAULTS["junction_horizon"])
        command.add_argument("--junction-alpha", type=float, default=PARAMETER_DEFAULTS["junction_alpha"])
        command.add_argument("--junction-exit-weight", type=float, default=PARAMETER_DEFAULTS["junction_exit_weight"])
        command.add_argument("--junction-wait-weight", type=float, default=DEFAULTS["junction_wait_weight"])
        command.add_argument("--junction-position-bonus", type=float, default=DEFAULTS["junction_position_bonus"])
        roads = command.add_mutually_exclusive_group()
        roads.add_argument("--reservation-roads", type=int, default=argparse.SUPPRESS)
        alphas = command.add_mutually_exclusive_group()
        alphas.add_argument("--reservation-alpha", type=float, default=argparse.SUPPRESS)
        include = command.add_mutually_exclusive_group()
        include.add_argument(
            "--reservation-include-current", action=argparse.BooleanOptionalAction, default=argparse.SUPPRESS,
        )
        command.add_argument("--reservation-entry-bias", type=float, default=PARAMETER_DEFAULTS["reservation_entry_bias"])
        command.add_argument("--reservation-rank-decay", type=float, default=PARAMETER_DEFAULTS["reservation_rank_decay"])
        command.add_argument("--reservation-current-weight", type=float, default=PARAMETER_DEFAULTS["reservation_current_weight"])
        command.add_argument("--reservation-cap", type=float, default=PARAMETER_DEFAULTS["reservation_cap"])
        if name == "scope":
            roads.add_argument("--roads", type=int, nargs="+")
            include.add_argument("--include-current", choices=("yes", "no"), nargs="+")
            alphas.add_argument("--alphas", type=float, nargs="+")
    args = parser.parse_args(argv)
    if args.command == "single":
        result = run_trial(_trial(args))
        print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        return 0
    base = _trial(args)
    output = args.output
    modes = args.modes or ([args.mode] if args.mode is not None else None)
    factors = args.factors or ([args.factor] if args.factor is not None else None)
    if args.command == "scope":
        output = output or Path("tmp/passage_time_search") / f"scope-v{args.vehicles}-s{args.seed}.json"
        road_counts = args.roads or ([args.reservation_roads] if hasattr(args, "reservation_roads") else [0, 1, 2])
        alpha_values = args.alphas or ([args.reservation_alpha] if hasattr(args, "reservation_alpha") else [1.0])
        if hasattr(args, "reservation_include_current"):
            include_values = (args.reservation_include_current,)
        else:
            include_values = tuple(value == "yes" for value in (args.include_current or ["yes", "no"]))
        ordered = scope_search(
            base,
            factors=tuple(factors) if factors is not None else None,
            modes=tuple(modes or ["full_path"]),
            roads=tuple(road_counts),
            include_current=include_values,
            alphas=tuple(alpha_values),
            output=output,
        )
        print(json.dumps([result.to_dict() for result in ordered[:3]], indent=2, ensure_ascii=False))
        return 0
    if output is None:
        output = Path("tmp/passage_time_search") / f"sweep-v{args.vehicles}-s{args.seed}.json"
    ordered = random_search(
        base,
        factors=tuple(factors or [0.0, 1.0, 2.0, 4.0, 6.0, 8.0]),
        modes=tuple(modes or PLANNER_IDS),
        output=output,
    )
    print(json.dumps([result.to_dict() for result in ordered[:3]], indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
