"""Passage-time planners with selectable reservation scopes.

The package exposes ``ALGORITHMS`` for plugin discovery. Training and search
helpers live in ``_training`` and are intentionally not imported here so that
plugin discovery never needs optional dependencies.
"""

from __future__ import annotations

from algorithms.spec import AlgorithmSpec

from ._planner import PARAMETERS, PassageTime
from ._variants import NEXT_ROAD_PARAMETERS, NextRoadPassageTime

ALGORITHMS = [
    AlgorithmSpec(
        "planning",
        "passage_time_astar",
        "通行时长 + 全路径道路预约 A*",
        "PassageTime",
        "方向级通行统计、整条剩余路径道路按通行序号取倒数预约、路口进出方向计费、完整 claim 分数与阻断触发重规划",
        parameters=PARAMETERS,
    ),
    AlgorithmSpec(
        "planning",
        "passage_time_next_road",
        "通行时长 + 下一道路预约 A*",
        "NextRoadPassageTime",
        "方向级通行统计、下一道路 1/距离预约、路口进出方向计费、完整 claim 分数与阻断触发重规划",
        parameters=NEXT_ROAD_PARAMETERS,
    ),
]


__all__ = ["ALGORITHMS", "PassageTime", "NextRoadPassageTime"]
