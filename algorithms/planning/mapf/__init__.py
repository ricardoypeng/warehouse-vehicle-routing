"""Expose the warehouse's CPU-only MAPF planning plugins."""

from algorithms.spec import AlgorithmSpec

from ._fleet import PIBT
from ._windowed import ECBS, ECBS_PARAMETERS, WHCAStar, WINDOW_PARAMETERS

ALGORITHMS = [
    AlgorithmSpec(
        "planning", "whca_star", "WHCA*", "WHCAStar",
        "按车辆优先级在滚动时空窗内规划，预约格点与移动。", parameters=WINDOW_PARAMETERS,
    ),
    AlgorithmSpec(
        "planning", "ecbs", "ECBS", "ECBS",
        "在滚动时空窗内用双层焦点搜索消解车辆冲突。", parameters=ECBS_PARAMETERS,
    ),
    AlgorithmSpec(
        "planning", "pibt", "PIBT", "PIBT",
        "逐拍协调车辆，用优先级继承与回溯为车辆腾位。",
    ),
]
