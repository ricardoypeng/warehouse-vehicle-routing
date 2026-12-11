# MAPF 规划插件

[English](../../../docs/algorithms/planning/mapf.md) · [实现](../../../algorithms/planning/mapf/__init__.py)

三种规划器在 CPU 上使用地图的有向相邻格点和到当前目标的静态距离缓存。每拍读取规划快照，为每辆可移动车辆提交一步移动或原地等待。车辆可以同步进入前车本拍腾出的格点，也可以沿至少三格的环同步转动。两车同时进入同一格或互换位置均受限制。任务分配、取卸货、停车和移动校验由现有框架处理。

## `whca_star`

WHCA* 按车辆优先级逐辆搜索未来 `window` 拍。一辆车的路径确定后，按 tick 预约经过的格点，同时禁止其他车辆在同拍反向穿过同一条边。后规划的车可以等待或绕行。启发函数使用静态地图上到当前目标的最短有向距离。持有当前移动目标时间越长，优先级越高，同龄时按车辆 ID 决定顺序。预约搜索失败或预算耗尽时，本拍改用 PIBT。 [Silver 原论文](https://ocs.aaai.org/Library/AIIDE/2005/aiide05-020.php)

## `ecbs`

ECBS 先为每辆车独立规划。两条路线发生冲突时，高层分别建立两个分支，约束其中一辆车避开对应时刻的格点或移动，再为该车重算。低层焦点搜索优先考虑与其他暂定路线冲突较少的路径。高层在代价至多为当前全局下界 `weight` 倍的节点中，优先选择剩余冲突较少的节点。抵达目标的车辆按到达时间计费，其余车辆按窗口长度加静态剩余距离计费，再对所有车求和。这个次优界适用于成功求解的窗口模型。窗口求解失败时，本拍改用 PIBT。 [Barer 等原论文](https://tzin.bgu.ac.il/~felner/2014/cbseShort.pdf)

两种窗口算法都将正在装卸的车辆视为静止障碍。候选路线中的车辆一旦到达当前目标，模型就保守地为它保留目标格到窗口结束，其他车可以推迟到达同一个目标。算法只提交首步。下一拍用最新的服务状态、目标和占用重新规划，已经腾出的作业点可以再次使用。整场任务的吞吐和完成时间取决于实际任务流。

## `pibt`

PIBT 每拍按到目标的有向距离排序各车的下一步候选，包括原地等待。车辆请求已被占用的格点时，占用者临时继承请求者的优先级并尝试腾位。如果占用者无法腾位，请求者回溯尝试下一个候选。车辆优先级顺序与 WHCA* 相同。持续前进的条件取决于有向图结构和哪些车当前可以移动。 [Okumura 等原论文](https://ijcai.org/proceedings/2019/76)

## 参数

| 参数 | 适用算法 | 默认值 | 含义 |
| --- | --- | --- | --- |
| `window` | WHCA*、ECBS | 12 | 每拍向前搜索的 tick 数 |
| `max_expansions` | WHCA*、ECBS | 20,000 | 单拍所有车辆共用的底层扩展预算 |
| `weight` | ECBS | 1.2 | 窗口模型的解代价上界倍数 |
| `max_conflict_nodes` | ECBS | 48 | 单拍高层冲突节点扩展上限 |

WHCA* 和 ECBS 实例在 `fallback_ticks` 中按原因累计回退拍数。

插件通过启动检查后，可从项目根目录用同一批任务和种子比较五个规划器。

```shell
python -B tools/compare_planners.py --planning matrix_routes passage_time_astar whca_star ecbs pibt --assignment road_greedy --vehicles 20 40 80 --seeds 0 1 2 --tasks 1000 --ticks 3000 --output tmp/mapf-comparison/results.json
```
