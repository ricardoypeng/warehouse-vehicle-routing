"""Objective helpers for reservation search."""

from __future__ import annotations

from typing import Any

from ._runner import TrialResult


def score(result: TrialResult) -> tuple[int, int, int, int, int]:
    """
    Return a lexicographic objective, higher is better.

    Completion is the primary signal because a run that finishes all tasks and
    returns every vehicle is categorically better than a partial run. Ties are
    broken by completed tasks, then by earlier completion, less cumulative
    waiting and shorter distance. A partial run has no completion time.
    The engine reports only the final consecutive stall length, so it cannot
    measure stalls across the rollout.
    """
    return (
        int(result.finished),
        result.completed,
        -result.tick if result.finished else 0,
        -result.wait,
        -result.distance,
    )


def summary(results: list[TrialResult]) -> dict[str, Any]:
    """Aggregate a small result set without hiding worst-case behavior."""
    if not results:
        return {}
    return {
        "trials": len(results),
        "finished": sum(int(result.finished) for result in results),
        "mean_completed": sum(result.completed for result in results) / len(results),
        "min_completed": min(result.completed for result in results),
        # Preserve the existing JSON key for the terminal stall streak.
        "mean_stalled": sum(result.stalled_ticks for result in results) / len(results),
        "mean_wait": sum(result.wait for result in results) / len(results),
        "empty_search_ratio": (
            sum(result.empty_search_count for result in results)
            / max(1, sum(result.search_count for result in results))
        ),
    }
