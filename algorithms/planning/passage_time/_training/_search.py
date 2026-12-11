"""Small deterministic search loops for reservation experiments."""

from __future__ import annotations

import json
from dataclasses import replace
from itertools import product
from pathlib import Path
from typing import Any

from framework.runtime import TMP

from ._config import Trial
from ._fitness import score, summary
from ._runner import TrialResult, run_trial


def _row(trial: Trial, result: TrialResult) -> dict[str, Any]:
    """Combine one result with the full trial parameters that produced it."""
    row = result.to_dict()
    row.update(trial.to_dict())
    return row


def _payload(base: Trial, runs: list[tuple[Trial, TrialResult]]) -> dict[str, Any]:
    """Build a JSON payload whose rows are self-contained trial records."""
    ordered = sorted(runs, key=lambda item: score(item[1]), reverse=True)
    return {
        "base": base.to_dict(),
        "summary": summary([result for _, result in runs]),
        "best": [_row(trial, result) for trial, result in ordered[:5]],
        "results": [_row(trial, result) for trial, result in runs],
    }


def _validate_output(output: Path) -> Path:
    """Resolve the result path and reject destinations outside project tmp."""
    path = output.resolve()
    tmp = TMP.resolve()
    if path == tmp or not path.is_relative_to(tmp):
        raise ValueError("Output must be inside project tmp")
    return path


def random_search(
    base: Trial,
    *,
    factors: tuple[float, ...] = (0.0, 1.0, 2.0, 4.0, 6.0, 8.0),
    modes: tuple[str, ...] = ("full_path", "next_road"),
    output: Path | None = None,
) -> list[TrialResult]:
    """Run a deterministic mode x factor grid and optionally save JSON.

    This is the smallest useful experiment: it answers whether the full-path
    scope is actually better than next-road. Saved rows include every trial
    parameter so later analysis does not have to recover parameters from labels.
    """
    if output is not None:
        output = _validate_output(output)
    runs: list[tuple[Trial, TrialResult]] = []
    for mode in modes:
        for factor in factors:
            trial = replace(base, mode=mode, factor=factor)
            result = run_trial(trial)
            runs.append((trial, result))
            print(json.dumps(_row(trial, result)), flush=True)
    ordered = sorted(runs, key=lambda item: score(item[1]), reverse=True)
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(_payload(base, runs), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    return [result for _, result in ordered]


def scope_search(
    base: Trial,
    *,
    factors: tuple[float, ...] | None = None,
    modes: tuple[str, ...] = ("full_path",),
    roads: tuple[int, ...] = (0, 1, 2),
    include_current: tuple[bool, ...] = (True, False),
    alphas: tuple[float, ...] = (1.0,),
    entry_biases: tuple[float, ...] | None = None,
    rank_decays: tuple[float, ...] | None = None,
    current_weights: tuple[float, ...] | None = None,
    caps: tuple[float, ...] | None = None,
    output: Path | None = None,
) -> list[TrialResult]:
    """
    Run a structural grid over reservation scope, current-road and decay.

    Optional dimensions that are not supplied use the base trial value. Every
    saved result row carries the complete trial, including design variables that
    do not appear in the engine metrics. Next-road mode runs once per factor
    because its planner has no structural reservation options. Without a factor
    grid, preserve the base override or let each mode resolve its own default.
    """
    if output is not None:
        output = _validate_output(output)
    biases = entry_biases if entry_biases is not None else (base.reservation_entry_bias,)
    decays = rank_decays if rank_decays is not None else (base.reservation_rank_decay,)
    weights = current_weights if current_weights is not None else (base.reservation_current_weight,)
    limits = caps if caps is not None else (base.reservation_cap,)
    factor_values = factors if factors is not None else (base.factor,)
    runs: list[tuple[Trial, TrialResult]] = []
    for mode in modes:
        if mode == "next_road":
            trials = (replace(base, mode=mode, factor=factor) for factor in factor_values)
        else:
            trials = (
                replace(
                    base,
                    mode=mode,
                    factor=factor,
                    reservation_roads=road_count,
                    reservation_include_current=include,
                    reservation_alpha=alpha,
                    reservation_entry_bias=bias,
                    reservation_rank_decay=decay,
                    reservation_current_weight=weight,
                    reservation_cap=cap,
                )
                for factor, road_count, include, alpha, bias, decay, weight, cap in product(
                    factor_values, roads, include_current, alphas, biases, decays, weights, limits,
                )
            )
        for trial in trials:
            result = run_trial(trial)
            runs.append((trial, result))
            print(json.dumps(_row(trial, result)), flush=True)
    ordered = sorted(runs, key=lambda item: score(item[1]), reverse=True)
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(_payload(base, runs), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    return [result for _, result in ordered]
