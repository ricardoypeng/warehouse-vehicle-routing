# 通行时长 + 道路预约 A*

[English](../../../docs/algorithms/planning/passage_time.md)

类别：planning。选择 ID：`passage_time_astar`（全路径预约）或 `passage_time_next_road`（只预约下一道路）。

[返回算法目录](../README.md) · [公共协议与参数规则](../common.md)

实现见 [PassageTime](../../../algorithms/planning/passage_time/__init__.py)，规则验证见 [测试](../../../tests/test_passage_time.py)。该插件使用方向级道路预约方案，读取当前框架的只读快照，提交不含起点的 canonical Cell 移动计划和完整 claim 分数，由内核裁决实际移动。

## 道路统计与边代价

两个方向分别使用 Map 中的 Road，容量为该方向的道路格数，不含路口。每辆运输车辆在道路上每个 tick 累计 1，取货、卸货服务不计。换路、进入路口或回到停车区时结算：该次运输 tick / 道路容量。对已结算样本取累计平均，缺少样本时取 1。

这保留了原方案按整条道路长度归一化的定义：从道路中途开始或结束的通行也除以整条道路容量，因此该比值不是严格的实际每移动格耗时。搜索时将其下限设为 1。

进入一个道路格的边代价为：

\[
c(n)=\max(1,\bar r_{\mathrm{road}(n)})
\]

当前在路车辆数 / 道路容量严格超过 `occupancy_threshold` 时，再乘以 `occupancy_penalty`。占用统计包括服务中的车辆。道路入口格另计该方向的堵车代价。默认阈值 0.5、乘数 10 按当前 7 格道路容量选定：占用超过一半即开始加价，让搜索在进入前避开负载上升的环段；阈值取 0.9 时只有接近满路才触发，高载下容易把货架取放环填满。

如果上一 tick 至少有一辆车从这条有向道路发起移动请求，且这些车辆都留在原地，该道路的连续堵车计数加一，否则清零。按移动的起点格归属道路，驶入路口或到达服务格的车辆仍计为已移动。没有移动结果的车辆不纳入这次采样。进入这条有向道路时，A* 将 `road_jam_wait_factor × 连续堵车 tick` 加入边代价，默认权重 1，设为 0 可关闭这一项。代价只加在该方向的道路入口格，反向道路单独统计，终点格自身豁免。

已有的阈值惩罚也在入口格计价。堵车计数严格超过 `jam_block_ticks` 时，额外增加 `jam_block_penalty`。将 `jam_block_penalty` 设为 0 可以关闭阈值后的固定附加值。两个堵车项都使用有限代价，保留该方向的可达性。

## 整条剩余路径预约与启发函数

每辆在地图上的运输车辆，预约内核当前剩余计划经过的所有有向道路。连续位于同一条路的格子合并为一次通行。从车辆之后进入的第一条道路开始编号，依次是 \(k=1,2,3,\dots\)。默认权重为 \(1/k\)，与到入口还剩多少格、经过多少路口格或等待步无关。同一条路若绕行后再次进入，会占用新的序号，两次预约贡献相加。

在默认衰减参数下，每辆车对道路 \(r\) 的权重和总预约为：

\[
w_{v,r}=w^{\mathrm{current}}_{v,r}+
\sum_{k:\,\text{future road visit }k=r}\frac{1}{k},\qquad R_r=\sum_v w_{v,r}
\]

如果剩余计划仍有当前道路的连续路段，当前道路额外贡献 `reservation_current_weight / (1 + reservation_entry_bias) ** reservation_alpha`（默认参数下为 1），并且不占用未来道路的序号。若计划的首步已经离开当前路，则从第一条未来道路开始记权重。每次批量规划前固定一份预约表，服务车辆和末项不再对应当前目标的旧计划不参与预约；本 tick 新提案在下一 tick 才进入预约表。`passage_time_next_road` 只预约下一条道路，权重为到该道路第一格的剩余步数倒数。

\[
h(n)=|x_n-x_g|+|y_n-y_g|+
\text{reservation\_factor}\cdot
\mathbf{1}[n=\mathrm{entry}(\mathrm{road}(n))]\cdot
\max(0,R_{\mathrm{road}(n)}-w_{\mathrm{self}})
\]

预约项只在道路入口格计入：是否进入一条被其他车辆预约的道路是在入口处决定的，若对整条路的每个格点都加同一个负载，会相当于把负载乘以道路长度。普通道路格点、路口格点都不加预约项；`Road.entry()` 和 `Road.exit()` 分别返回道路首格和末格。对入口所在道路仍扣除自身在整条剩余路径上贡献的权重，避免惩罚自己的预约。道路预约进入 h，路口预约进入下节的边代价 g。h 可能高估，因此搜索返回可行路线，不保证最短路线；它也不是按时间格预约、不能保证避免冲突或死锁。目标位于道路中部时，入口格仍计入有限的堵车代价。该代价可以改变选路，有向图上的可达性保持不变。执行路线时，车辆仍可能因格点被占用而在内核裁决中受阻。

## 路口格入口 / 出口统计

每个交通格（JUNCTION）最多有两个入口方向和两个出口方向：一个来自或通向同一 2×2 路口的相邻路口格（环内方向），一个来自或通向单向路入口/出口格（道路方向）。对每辆 ACTIVE、在格上、剩余计划末项仍是当前目标的车辆，按计划顺序统计：

- **入口方向**：第 k 次“进入路口格”事件（有向边 predecessor → junction）权重 \(1/k^{\alpha}\)，累加成 \(I_{c\leftarrow p}\)；
- **出口方向**：第 k 次“离开路口格”事件（有向边 junction → successor）权重 \(1/k^{\alpha}\)，累加成 \(O_{c\to s}\)。

入口与出口使用各自的序号和各自独立的表，因此每个路口格保留两份入口负载、两份出口负载；显式等待步不消耗序号，失效计划（末项不是当前目标）和服务中的车辆不计入。统计在批量规划前冻结，本 tick 新产生的计划下一 tick 才进入统计。

搜索时，进入路口格的边代价增加

\[
\Delta g_{\mathrm{in}} = \text{junction\_entry\_factor}\cdot\max\bigl(0,\ I_{d\leftarrow s}-I^{\mathrm{own}}_{d\leftarrow s}\bigr),
\]

离开路口格的边代价增加

\[
\Delta g_{\mathrm{out}} = \text{junction\_exit\_factor}\cdot\max\bigl(0,\ O_{s\to d}-O^{\mathrm{own}}_{s\to d}\bigr),
\]

其中 s 为起点格、d 为终点格，并扣除搜索车辆自己的预约。道路方向可能在道路入口的 h 和路口出口的 g 各被计价一次；做消融时把两个系数之一置 0 即可。`junction_horizon` 限制统计的剩余计划步数，`junction_alpha` 控制入口/出口序号衰减；复杂度与道路预约相同，为每 tick O(车辆数 × 剩余计划长度)。

## 路口出口的即时等待

两种 PT 共用同一个等待项。候选边 `s → d` 从路口格出发时，读取规划快照中占用 d 的运输车辆的连续等待 tick。空格、服务中的车辆和搜索车辆自身贡献为 0。

\[
\Delta g_{\mathrm{wait}} = W_d.
\]

每等待 1 tick 增加 1 单位边代价。每次计算边代价只读取一个相邻格的占用记录。出口方向的预约项仍单独计入 g。等待惩罚为有限代价，继续由 A* 比较绕行和原方向的完整路线。

## 路口冲突交给内核

规划器不再做任何路口门控或等待步插入。地图上的 2x2 路口块由 4 个 JUNCTION 格组成一个有向 4 环；每 tick 车辆提交计划首步后，由内核 `resolve_moves` 在同一占用快照上统一裁决：

- 多车争同一个路口格时，规划器计算出口预约特征：读取每个请求者从该格离开的方向，对每个出口从当拍安装或本 tick 提交的剩余计划累加与 PT 相同的 \(1/k^\alpha\) 权重，沿用 `junction_alpha` 和 `junction_horizon`；路线到该格结束的请求者按 0 处理。
- PT 从快照读取等待 tick、当前是否在路口格和两个框架场景权重，再加上自己的 `junction_exit_weight` 参数，计算完整分数：`junction_wait_weight × 等待 tick + junction_position_bonus × 在路口格 + junction_exit_weight × 出口负载`，然后作为 `claim_scores` 整体提交。
- 内核只比较提交的完整分数；未提交分数的车辆才回退到通用等待/位置分。内核不计算出口预约，也不读取 `junction_alpha` / `junction_horizon`。
- 普通格点争用同样使用 PT 提交的完整分数（出口项为 0）。平手依请求提交顺序处理。内核按车辆 ID 升序生成请求。
- following 链和长度 ≥3 的环允许同步移动；两车交换被拒绝；
- 若某辆车的目标格被一个本 tick 不移动的车占着，该请求以 `occupied_by_stopped_vehicle` 被拒绝，并沿依赖链级联；
- 被拒绝的计划步保留，下个 tick 自动重新申请；成功移动清零 `wait_ticks`，被拒绝或显式等待则 +1。`wait_ticks` 既是当前优先级的基数，也供算法观测/重规划使用。

`junction_wait_weight=1.0` 和 `junction_position_bonus=30.0` 是框架场景参数，可由 `run` 或 `batch` 的对应 CLI 参数和场景 JSON 的同名字段设置；内核只在规划器未提交分数时回退到 `junction_wait_weight × 等待 tick + junction_position_bonus × 是否在路口格`。`junction_exit_weight=1.0` 是 PT 自己的规划参数，只参与 PT 的完整分数，用 `--planning-param junction_exit_weight=...` 设置；内核不读取它。三个系数同比例乘以正数会得到相同的排序。当前位置加成是单独一项，调整等待权重时不会连带缩放。前面 A* 使用的 `junction_exit_factor` 影响选路。

规划器负责路线、边代价和完整 claim 分数：它不写等待、不做路口门控，但提交的 `claim_scores` 决定竞争路口格的车谁能获准。实际移动仍由内核统一裁决。

## 搜索时机与状态

- 当前计划为空，或计划末项不再是当前目标。
- 已有有效路线的车辆位于 2×2 路口的任一格或路口前一格（下一步进入路口）时，若自己上一 tick 的 `movement_state` 为格点争抢、对向交换或目标格被未移动的车辆占用三种交通拒绝之一，允许重搜。被堵住不能动时即使只有一个候选方向也重搜；持续堵塞会让堵车惩罚随 tick 增长，因此这里的重复搜索是有意行为。
- 车在路口内还可以检查原计划离开路口后驶入的第一条有向道路。前瞻只读取该路的入口格。如果入口的占用车上一 tick 因交通冲突受阻，本车可以提前重搜；路口前一格只按自身是否受阻决定，不做这条前瞻。
- 其他情况沿用内核的剩余计划。搜索所得的路线有变化时才提交替换；无路线可走时下一 tick 重试。

已移动步骤由内核消费，受阻步骤保留。每个规划器实例独立保有通行样本和堵塞计数。

## 参数与使用

| 参数 | 默认值 | 作用 |
| --- | ---: | --- |
| `occupancy_threshold` | 0.5 | 严格超过此占用率时加罚，范围 0–1 |
| `occupancy_penalty` | 10 | 高占用道路边代价乘数，范围 1–100 |
| `road_jam_wait_factor` | 1.0 | 每个连续堵车 tick 对该有向道路入口的附加代价；0 关闭该项 |
| `jam_block_ticks` | 16 | 连续堵塞严格超过此 tick 数后入口格开始加惩罚，范围 0–10000 |
| `jam_block_penalty` | 100000 | 超过阈值后的固定附加代价；0 关闭该附加值，范围 0–1e9 |
| `reservation_factor` | 4.0（全路径）/ 3.0（下一道路） | h 中道路入口格的预约系数，范围 0–1000 |
| `reservation_roads` | 0 | 当前道路之后最多预约几条路；0 表示全部 |
| `reservation_alpha` | 1.0 | 道路序号衰减指数，基础权重为 \(1/(k+\text{bias})^\alpha\) |
| `reservation_entry_bias` | 0.0 | 道路序号偏置，降低近端预约权重 |
| `reservation_rank_decay` | 1.0 | 第 k 条未来路的权重乘 \(\rho^{k-1}\)；1 表示不衰减 |
| `reservation_include_current` | true | 是否把当前道路的剩余部分计入预约 |
| `reservation_current_weight` | 1.0 | 当前道路权重乘数，仅在包含当前道路时生效 |
| `reservation_cap` | 0.0 | 扣除本车贡献后，每条路的预约负载上限。0 表示不封顶 |
| `junction_entry_factor` | 1.0 | 进入路口格时按该入口方向的预约负载加价；0 表示只统计 |
| `junction_exit_factor` | 1.0 | 离开路口格时按该出口方向的预约负载加价；0 表示只统计 |
| `junction_horizon` | 0 | 只统计剩余计划前 N 步内的路口进出；0 表示整条剩余计划 |
| `junction_alpha` | 1.0 | 第 k 次路口入口/出口事件的权重 \(1/k^{\alpha}\) |
| `junction_exit_weight` | 1.0 | 完整 claim 分数中路口出口预约负载的乘数；0 关闭该特征 |

`junction_wait_weight` 和 `junction_position_bonus` 是框架场景参数，不属于规划参数 schema；通过 `run` 或 `batch` 的 `--junction-wait-weight`、`--junction-position-bonus` 或场景 JSON 的同名字段设置。

`reservation_roads`、`reservation_alpha`、`reservation_entry_bias`、`reservation_rank_decay`、`reservation_include_current`、`reservation_current_weight`、`reservation_cap` 只适用于全路径预约；`passage_time_next_road` 的 schema 只保留 `reservation_factor` 和实际生效的堵塞/路口参数，旧参数按未知参数忽略。

```shell
python -B main.py run --device cpu --assignment road_greedy --planning passage_time_astar --vehicles 20 --tasks 1000 --ticks 3000
python -B main.py run --planning passage_time_astar --planning-param reservation_factor=0
python -B main.py run --planning passage_time_astar --planning-param road_jam_wait_factor=4
python -B main.py run --planning passage_time_astar --planning-param jam_block_penalty=0
python -B main.py run --planning passage_time_astar --planning-param junction_entry_factor=0 --planning-param junction_exit_factor=0
python -B tools/compare_planners.py --planning passage_time_astar passage_time_next_road --vehicles 8 20 30 40 --tasks 1000 --seeds 0 1 2 --ticks 3000 --output tmp/comparison/results.json
```

第二条关闭预约项，可用于消融，但通行时长、道路占用惩罚和堵塞惩罚仍然保留；第三条放大线性堵塞等待代价；第四条只关闭超过阈值后的固定附加项，线性堵塞等待仍会生效。要“只记录、不计价”需要同时把 `road_jam_wait_factor` 和 `jam_block_penalty` 设为 0。完整对比入口见 [compare_planners](../../../tools/compare_planners.py)，输出包含完整参数、任务 hash、完成情况、等待、距离和实际计算时间。该规划器使用 CPU 图搜索；传入 CUDA 评分后端不会将此搜索搬到 GPU。

## 离线调参

未指定预约系数时，`scope` 对全路径预约使用 4.0，对下一道路预约使用 3.0。需要对两种模式使用相同系数时，可显式指定 `--factor` 或 `--factors`。

`scope` 和 `sweep` 依次优先选择已完赛、完成任务数更多、完赛更早（仅比较已完赛试次）、累计等待更少、总行驶距离更短的结果。`stalled_ticks` 表示试次结束时连续停滞的拍数，其均值 `mean_stalled` 仅用于诊断，不参与排名。

## 测试

该算法的用例见 [test_passage_time.py](../../../tests/test_passage_time.py)，覆盖通行样本、道路/路口预约、堵车惩罚、完整 claim 分数、阻断触发重规划和 150 车规模回归。
