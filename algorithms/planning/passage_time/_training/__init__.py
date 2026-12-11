"""Training and search helpers for reservation experiments.

This package is private to the planner implementation and is deliberately not
imported by the plugin package's ``__init__``.
"""

from ._config import Trial
from ._fitness import score, summary
from ._runner import TrialResult, run_trial
from ._search import random_search, scope_search

__all__ = ["Trial", "TrialResult", "run_trial", "random_search", "scope_search", "score", "summary"]
