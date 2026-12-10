# Smart Warehouse Vehicle Routing: Decomposing an Intractable Multi-Robot Problem

**Computational Thinking for AI — Group Project (Track A: Computational Thinking for AI Applications, domain: smart warehouse routing)**

Group members: _[Name 1, ID]_, _[Name 2, ID]_, _[Name 3, ID]_, _[Name 4, ID]_

Code: <https://github.com/ricardoypeng/warehouse-vehicle-routing> · Submission date: 11 December 2026

---

## Abstract

Automated warehouses move goods with fleets of small robots that share narrow, one-way aisles. Every tick the system must decide **which robot serves which order** and **how every robot moves** without collisions. Planning all robots jointly and optimally is NP-hard, and the joint state space grows as |cells|^V, so exact search is ruled out at realistic fleet sizes. We break the problem into three parts: a polynomial-time **task assignment** step, a per-vehicle **route planning** step, and a simple, deterministic **conflict-arbitration kernel** that guarantees safety. We implement three assignment rules (FIFO, an exact greedy rule with top-K pruning, and the Hungarian algorithm) and three planners (A\* shortest path, congestion-aware A\*, and *MatrixRoutes*, a min-plus matrix planner with a fleet-wide deadlock diagnosis). All of them run in a reproducible, standard-library-only Python simulator.

In more than 200 controlled simulation runs on a 29×14 warehouse with 1000 orders, the two A\*-based planners stop finishing all orders once the fleet passes 60 vehicles: at 100 vehicles they complete only 26–28% of orders in 4000 ticks. MatrixRoutes completes **100% of orders at every fleet size up to 100 vehicles**, with 2.2–2.7× lower congestion at 80–100 vehicles. An ablation shows that the fleet-wide diagnosis is the part that removes deadlock, and alternative routes shorten the makespan by up to a further 13%. For assignment, distance-aware matching raises throughput by about 1.5× over FIFO. The exact Hungarian optimum beats our greedy rule by only 5–10% in pickup distance when tasks are scarce, and by ≤1.2% when tasks are plentiful. In the closed-loop simulation the two give the same makespan, because cheap greedy is already near-optimal in this regime.

---

## 1. Introduction

Goods-to-person warehouses use hundreds of mobile robots that drive to a storage location, pick up a load, carry it to a drop-off point and then take the next job [Wurman et al., 2008]. Two features make this an interesting computational-thinking problem:

1. **The decision is combinatorial and online.** Orders arrive continuously, so a solution is a *policy* that is re-evaluated every tick, not a single plan.
2. **Agents interact through shared space.** A route that is optimal for one robot can block others. Robots on one-way lanes can **deadlock**: every robot waits for a cell held by another, and nothing moves again.

Our goal was not to build the best warehouse controller. We wanted to show how decomposition, abstraction, algorithm selection and complexity analysis lead to a design that is **provably safe, scalable and measurably better** than naïve baselines, and to explain *why* each design decision was made.

**Contributions.**

- A formal model of the problem (§2) and a three-layer computational model that separates the intractable joint problem into tractable parts (§3).
- Six interchangeable algorithms with correctness arguments: an exactness proof for the greedy rule's top-K pruning, and a reduction of fleet-wide deadlock detection to cycle-finding in a functional graph (§4).
- Time and space complexity for every component, linked to the NP-hardness of the joint problem (§5).
- A controlled experimental evaluation with fixed seeds and task hashes: planner comparison, assignment comparison, matching quality and runtime scaling, and an ablation with parameter sweep (§6).
- A Python proof-of-concept with a web visualiser, a headless batch runner, 161 unit tests and the scripts that reproduce every figure in this report (§9).

---

## 2. Problem Formulation

### 2.1 Warehouse graph

The warehouse is a grid of cells. Shelf cells cannot be entered. The other cells form a **directed graph** *G = (N, A)*:

- **Road cells** belong to one-way lanes. Each lane has exactly one outgoing arc in its travel direction.
- **Junction cells** connect a horizontal and a vertical lane and have up to two outgoing arcs.
- **Access points** are road cells next to a shelf, where goods are picked up or dropped off.
- **Parking areas** sit at the four corners. Each has one entry cell and one exit cell, and holds any number of off-grid vehicles.

![Default 3×3-shelf warehouse layout](figures/layout.svg)

*Figure 1 – Default layout (29×14 cells): 9 shelf blocks, 48 one-way lanes (arrows), 64 junction cells, 126 access points and 4 parking areas. Traversable cells N = 280, arcs |A| = 328, road capacity 216 vehicles. Every lane is one-way, so two vehicles can never meet head-on in a lane. The trade-off is that loops of waiting vehicles can still form around shelf blocks.*

| Layout | Grid | Traversable cells N | Arcs \|A\| | Junctions J | Access points |
| --- | ---: | ---: | ---: | ---: | ---: |
| default (3×3 shelves) | 29×14 | 280 | 328 | 64 | 126 |
| medium (6×6) | 56×26 | 952 | 1,120 | 196 | 504 |
| maximum (12×12, long shelves) | 386×170 | 13,780 | 14,404 | 676 | 8,640 |

Out-degree is at most 2, so |A| ≤ 2N. The graph is sparse, and every graph-search bound below is effectively O(N).

### 2.2 Vehicles, tasks and dynamics

- A fleet of *V* vehicles starts in the NW parking area. One vehicle per parking exit may leave per `dispatch_interval` tick.
- A set of *T* tasks. Task *k = (p_k, d_k, r_k)* has a pickup access point *p_k*, a drop-off access point *d_k ≠ p_k* and a release tick *r_k*. Tasks are drawn by a seeded RNG, so a seed fully determines the workload.
- Time is discrete. In each tick every on-grid vehicle either stays or moves along one arc. Pickup and drop-off each take *s* service ticks (default 2).
- **Constraints** (enforced every tick):
    1. *Vertex exclusivity*: at most one vehicle per cell.
    2. *No swaps*: two vehicles may not exchange cells in one tick.
    3. *Following and rotation are allowed*: a vehicle may enter a cell that another vehicle leaves in the same tick, and a closed cycle of three or more vehicles may rotate together.
    4. A vehicle is assigned at most one task at a time, and an assigned task is never taken away (no pre-emption).

### 2.3 Objective

The instance is *finished* when every task has been delivered and every vehicle is back in a parking area. Our primary metric is the **makespan** (ticks until finished), with a hard budget of 4000 ticks. We also report:

- **Pass rate**: fraction of runs that finish within the budget. This is our robustness measure: a run that deadlocks never finishes.
- **Tasks completed** within the budget, which matters when runs do not finish.
- **Congestion rate**: blocked road-direction ticks / all road-direction ticks.
- **Fleet wait rate** and **compute time** per tick.

Formally, this is an online **Multi-Agent Pickup and Delivery (MAPD)** problem [Ma et al., 2017]. It combines a task-assignment problem with **Multi-Agent Path Finding (MAPF)**. Computing a makespan-optimal MAPF solution on graphs is **NP-hard** [Yu & LaValle, 2013], so an optimal joint policy cannot be computed efficiently at our scale unless P = NP. That fact drives the design.

---

## 3. Computational Model

### 3.1 Why not solve the joint problem directly?

Joint planning in the full configuration space has a state for every placement of *V* vehicles on *N* cells: up to N^V states. For the default map with 40 vehicles that is 280^40 ≈ 10^98. Even optimal decoupled MAPF solvers such as Conflict-Based Search [Sharon et al., 2015] have worst-case exponential running time in the number of conflicts. Our simulator must also run hundreds of ticks per second. So we **trade global optimality for polynomial per-tick cost and guaranteed safety**, and then measure how much that trade-off costs.

### 3.2 Decomposition into three layers

```text
           ┌──────────────── one tick ────────────────┐
 snapshot ─►  1. ASSIGNMENT   vehicle ↔ task matching   │  (plug-in, polynomial)
 (read-only)  2. PLANNING     route per vehicle         │  (plug-in, polynomial)
              3. KERNEL       validate, arbitrate,      │  (fixed, O(V log V))
                              commit moves atomically   │
           └─────────────────────────────────────────────┘
```

| Layer | Decides | Computational idea | Guarantee |
| --- | --- | --- | --- |
| Assignment | which free vehicle takes which pending task | bipartite matching on road distances | polynomial; optimal for the current snapshot (Hungarian) |
| Planning | the next steps of each vehicle | shortest paths, penalties, min-plus matrices | polynomial; may be sub-optimal |
| Kernel | which requested moves actually happen | two-phase synchronous arbitration | **safety**: constraints 1–4 always hold |

The layers are joined by **abstraction**. Algorithms see only an immutable `WorldView` snapshot and return *proposals* (`AssignmentUpdates`, `PlanUpdates`). The kernel validates each proposal and is the only component that changes the world. Two consequences follow:

1. **Correctness is separated from optimisation.** A bad planner can make the fleet slow, but it cannot cause a collision. Safety is proved once, in the kernel.
2. **Algorithms are interchangeable plug-ins.** They are discovered automatically and self-tested in an isolated process before use. Every comparison in §6 therefore changes exactly one variable while keeping the same map, tasks (checked by task hash) and seed.

### 3.3 Kernel arbitration

Each tick the kernel collects every vehicle's requested next cell and resolves them in two phases:

1. **Free moves.** A move is accepted if exactly one vehicle requests the target and the target is empty or is being vacated by an already-accepted vehicle. Chains of followers are accepted outward from the empty cell.
2. **Contested cells.** When several vehicles request one cell, the one with the highest *claim score* wins. The planner may supply the score. Otherwise the default is `wait_weight × consecutive_wait + junction_bonus × [on junction]`, which prevents starvation. Ties are broken by vehicle ID, so the simulation is deterministic.

Swaps are then rejected and blocking is propagated backward along chains of stopped vehicles. Finally all accepted vehicles leave their cells before any of them occupy new ones. This two-phase commit makes the result independent of update order and allows cycles of length ≥ 3 to rotate. The kernel checks invariants every tick: occupancy matches positions, and task↔vehicle references are consistent in both directions.

---

## 4. Algorithm Design and Justification

### 4.1 Task assignment

At each tick let *V_a* be the free vehicles and *P* the pending tasks. The cost of pairing vehicle *i* with task *k* is the **directed road distance** *c_ik* from the vehicle (or its parking exit) to *p_k*. It comes from a BFS on the reversed graph, cached per destination under a fixed memory budget.

**(a) FIFO, the baseline.** Sort vehicles by ID and tasks by release time, then pair them in order. It ignores geometry entirely. *Why include it:* it is the simplest fair rule, and it shows how much distance-awareness is worth.

**(b) RoadGreedy: exact greedy with bounded candidates.** Repeatedly commit the globally cheapest remaining pair (lexicographic key: distance, vehicle ID, release time, task ID). Done naïvely this needs all |V_a|·P pairs. Our implementation keeps only the best *K = min(V_a, P)* tasks per distinct start cell and merges them with one global heap.

> **Claim (pruning is exact).** Fix vehicle *i*. Before *i* is matched, the other vehicles consume at most *V_a − 1* tasks. If *i* can reach at least *V_a* tasks, at least one of its best *V_a* is still free, so no task ranked below position *V_a* can ever be chosen ahead of it. Hence truncating each candidate list to *K* never changes the greedy result.

Tasks are grouped by pickup cell, so a whole group shares one distance lookup. Vehicles at the same start cell share one candidate list. This reduces the candidate space from *V_a·P* to at most *S·K*, where *S* is the number of distinct starts. *Why greedy:* it is simple, fast and deterministic. Greedy matching can be far from optimal in the worst case. §6.3 measures how far it is in practice.

**(c) Hungarian: optimal matching per snapshot.** Solve the rectangular assignment problem [Kuhn, 1955; Munkres, 1957]:

> first **maximise |M|** (the number of matched reachable pairs), then **minimise Σ c_ik over (i,k) ∈ M** (total pickup distance).

Unreachable pairs get a cost larger than any feasible total, so the solver first maximises the number of reachable pairs. The implementation reduces the matrix before calling the O(n³) solver:

- Rows that share a start cell are identical. When *all* vehicles share one start (for example, at the start of a run), simply taking the cheapest tasks is already optimal.
- Each row only needs its *R* cheapest columns (*R* = number of rows). By an exchange argument similar to the greedy claim, the optimal matching uses only those columns.
- When vehicles ≤ tasks, tasks are grouped by pickup point into capacitated sinks. The problem is then solved by min-cost flow or column generation, never by an R×P matrix with up to 10,000 columns.

*Why include it:* it is the *optimal* answer to the one-shot assignment problem, so it gives an upper bound on how much any smarter matching rule could improve over greedy.

### 4.2 Route planning

All planners return a sequence of cells. The kernel executes it step by step, and blocked steps are retried.

**(a) ShortestPath: A\* with an exact heuristic.** When a vehicle has no plan, compute a shortest directed path with A\* [Hart et al., 1968]. The heuristic is the *exact* static distance-to-goal, read from a precomputed junction-to-junction table (built once per map with J BFS runs). With a perfect heuristic A\* expands only nodes on an optimal path, so each query costs O(L log L) for a path of length *L*. *Limitation by design:* it never reacts to traffic, so vehicles queue behind each other and can deadlock.

**(b) TrafficAware: congestion-penalised A\*.** If a vehicle has waited at least `replan_wait` ticks, it replans. Cells currently occupied by other vehicles get a penalty (default 24) added to the A\* *heuristic*. This biases the search to detour around queues, while the cost *g* still counts real steps. *Why:* this is the classic "react to congestion" idea, and it is cheap. *Expected weakness:* it reacts to *current* occupancy, not to what other vehicles will do next. Several vehicles can pick the same detour, and when the system is gridlocked every waiting vehicle replans every tick.

**(c) MatrixRoutes (our main design): candidate routes + scoring + fleet-wide diagnosis.**

1. **Compressed junction graph and min-plus distances.** Lanes have no branches, so the map compresses to a graph on the *J* junctions with lanes as weighted edges. An all-pairs distance matrix *D* is computed with the min-plus (tropical) Floyd–Warshall recurrence *D_ij ← min(D_ij, D_ik + D_kj)*. This takes O(J³) once per map (J = 64 on the default map), and the same code runs on GPU tensors if available.
2. **Diverse candidate routes.** For each (start, goal) pair the planner produces up to *k* = 6 candidates. Candidate 0 is the static shortest path, rebuilt from *D*. Each later round adds a diversity penalty to the cells already used and runs a batched **Bellman value iteration** [Bellman, 1958] *V(j) ← min_{j→m}(V(m) + steps + penalty)* on the junction graph. That yields the cheapest route under the new penalties. Candidates are cached in an LRU cache keyed by (start, goal).
3. **Scoring.** Each candidate *r* gets a score of *distance_weight·|r| + occupancy_weight·(cells of r currently occupied by others)*. The vehicle takes the lowest-scoring candidate. So a detour of *δ* extra steps that avoids *Δ* occupied cells is taken only if *occupancy_weight·Δ > distance_weight·δ*. This is an explicit, tunable trade-off.
4. **Fleet-wide movement diagnosis (deadlock removal).** Per-vehicle scoring cannot fix a *collective* deadlock. In a deadlock every vehicle's next cell is held by another vehicle, and the kernel cannot accept anyone. MatrixRoutes therefore predicts the kernel's decision for the whole fleet before submitting plans. Let *C* be the claim matrix, with *C_ij = 1* when vehicle *i* requests the cell held by vehicle *j*. Each row has at most one 1, so *C* describes a **functional graph** (out-degree ≤ 1). Such a graph splits into disjoint cycles with trees feeding into them, and all cycles can be found in **O(V)** with one pointer walk and visit marks. Cycles of length ≥ 3 can rotate, so they are seeded as movable. Movement then spreads backward in a queue: a vehicle can move if its target is free or is being vacated by a vehicle that moves. Each contested cell goes to its highest-priority requester. Every vehicle that cannot move this tick gets an explicit *wait* step instead of a request it would lose. Removing those doomed requests is what lets rotating cycles and following chains through.

*Why this design:* the experiments show that congestion-aware routing (b) helps until the network saturates, and then fails. What is missing is not a better single route but **coordination**. The diagnosis supplies coordination at linear cost, because the special structure of the problem (one request per vehicle) turns "which subset of vehicles can move together" from a general constraint problem into cycle detection on a functional graph. This is the key computational-thinking step in the project: **recognise the structure, then choose the algorithm that exploits it.**

---

## 5. Complexity Analysis

Notation: *N* traversable cells, *|A| ≤ 2N* arcs, *J* junctions, *V* vehicles (*V_a* free in this tick), *P* pending tasks, *S* distinct vehicle start cells, *G* distinct pickup cells, *L* path length, *k* MatrixRoutes candidates.

### 5.1 Per-component bounds

| Component | Time per call | Extra space | Notes |
| --- | --- | --- | --- |
| Distance table (reverse BFS) | O(N + \|A\|) = O(N) | O(N) per table | cached, LRU under a 128 MiB budget |
| Junction distance cache | O(J·N) once per map | O(J²) | 12·J² bytes; ≈5.2 MiB at J = 676 |
| **FIFO** | O(V_a log V_a + P log P) | O(V_a + P) | sorting only |
| **RoadGreedy** | O(min(S,G)·N + P log P + S·P log K + V_a·K log V_a) | O(S·K + V_a) | K = min(V_a,P); exact (Claim in §4.1) |
| **Hungarian** (task-level matrix) | O(R² · min(C, S·R)) | O(S·C) | R = min(V_a,P) rows after reduction |
| **ShortestPath** (per replan) | O(L log L) with exact heuristic | O(L) | worst case O(N log N) |
| **TrafficAware** (per replan) | O(N log N) | O(N) | replans every blocked tick, so up to V·N log N per tick in gridlock |
| **MatrixRoutes** setup | O(J³) once per map | O(J²) | min-plus Floyd–Warshall |
| MatrixRoutes candidates (cache miss) | O(k · J · E_J) per batch | O(k·L) per pair | Bellman sweeps ≤ J; E_J = junction-graph edges |
| MatrixRoutes scoring | O(Σ candidate lengths) | O(k·L) | occupancy re-evaluated each tick |
| **Fleet-wide diagnosis** | **O(V)** | O(V) | functional-graph cycles + queue propagation |
| Kernel arbitration | O(V log V) | O(V + N) | dictionary-based; ID sort for determinism |

### 5.2 Discussion

- **Why the diagnosis is cheap.** "Which subset of requested moves can be executed together" sounds like a set problem with up to 2^V candidate subsets. Each vehicle requests exactly one cell, so the dependency structure is a function *f : vehicles → vehicles ∪ {free}*. Cycles of a function can be found in linear time. Each vehicle is visited a constant number of times, so the total is O(V). This is the difference between an exponential formulation and a linear one, and it is the reason we could add global coordination at no measurable cost (≈1.7 ms per call at V = 512, as measured in the repository's MatrixRoutes documentation).
- **Greedy versus Hungarian.** Both are polynomial, but the exponents differ: roughly O(n² log n) for greedy versus O(n³) for Hungarian on balanced instances. Figure 6 confirms this. From V = 128 to 256 (balanced) greedy time grows 2.4× and Hungarian time 4.5×.
- **Amortisation.** Distance tables and MatrixRoutes candidates are cached, so the expensive O(N) or O(J·E_J) work is paid once per (destination) or (start, goal) and reused on later ticks.
- **Overall per-tick cost** for MatrixRoutes with greedy assignment is dominated by scoring the replanned vehicles: roughly O(V · k · L) per tick. Measured cost grows close to linearly, from 0.19 ms at 10 vehicles to 2.0 ms at 100 vehicles (Figure 7).
- **Intractability boundary.** We are polynomial because we never search the joint space. The price is the loss of optimality guarantees for the *global* makespan, and MAPF NP-hardness says we cannot avoid that price in general. Our experiments measure how large the price is in practice.

---

## 6. Experimental Evaluation

### 6.1 Setup

- Default layout (Figure 1), 1000 tasks all released at tick 0, service time 2 ticks, 4000-tick budget, seeds 0, 1 and 2, CPU backend.
- Each trial runs in its own subprocess. For a given seed the task set is identical across algorithms, which is verified by task hash.
- Same-seed repetitions give bit-identical outcomes, so the reported variability comes from different seeds.
- Machine: Apple Silicon (arm64), macOS, Python 3.15. Absolute timings are machine-specific, so compare ratios rather than absolute values.

### 6.2 E1: Planner comparison as the fleet grows

Assignment is fixed to RoadGreedy. 5 fleet sizes × 3 seeds × 3 planners = 45 runs.

| Vehicles | ShortestPath: pass / makespan / congestion | TrafficAware: pass / makespan / congestion | **MatrixRoutes**: pass / makespan / congestion |
| ---: | --- | --- | --- |
| 20 | 3/3 · 1567 · 0.95% | 3/3 · 1643 · 0.81% | **3/3 · 1558 · 1.00%** |
| 40 | 3/3 · 895 · 3.45% | 3/3 · 924 · 3.28% | **3/3 · 890 · 3.53%** |
| 60 | 2/3 · (720) · 20.9% | 3/3 · 722 · 6.24% | **3/3 · 711 · 6.71%** |
| 80 | 0/3 · 614 tasks done · 28.8% | 0/3 · 575 tasks done · 31.8% | **3/3 · 654 · 10.8%** |
| 100 | 0/3 · 264 tasks done · 37.1% | 0/3 · 283 tasks done · 35.1% | **3/3 · 655 · 15.9%** |

*Makespan is the median over finished runs. When no run finished, the table shows the mean number of tasks completed out of 1000.*

![Completed tasks](figures/planners_completed.svg)
![Makespan](figures/planners_makespan.svg)
![Congestion](figures/planners_congestion.svg)

*Figures 2–4 – Tasks completed, makespan of finished runs and congestion versus fleet size.*

**Observations.**

1. **Up to 40 vehicles all planners behave about the same.** The network is lightly loaded, so shortest paths rarely conflict. MatrixRoutes is about 1% faster, and TrafficAware is 2–5% slower because it detours too eagerly.
2. **Between 60 and 80 vehicles both A\* planners collapse.** Congestion jumps to about 30% and the fleet wait rate goes above 85%: vehicles spend almost all their time waiting. This happens in individual seeds even at 60 vehicles (ShortestPath seed 1 stalls at 228/1000 tasks). It is the deadlock failure from §1, and TrafficAware's local detours do not fix it.
3. **MatrixRoutes finishes every run.** Its makespan keeps falling up to 80 vehicles and then levels off (654 → 655 ticks). Adding vehicles beyond about 80 brings no more throughput, because the bottleneck becomes the single NW parking exit (one dispatch per tick) and the 216-vehicle road capacity. That is a property of the warehouse, not of the algorithm.
4. **Cost of coordination.** MatrixRoutes is 2.5–4× slower per run than ShortestPath when both finish (1.35–1.5 s vs. 0.4–0.55 s for 1000 tasks). Once the A\* planners deadlock it becomes *faster* end-to-end: TrafficAware spends 22–25 s replanning gridlocked vehicles.

### 6.3 E2: Assignment rules in the closed loop

3 rules × 2 planners × 3 fleet sizes × 3 seeds = 54 runs.

| Vehicles | Planner | FIFO makespan | RoadGreedy makespan | Hungarian makespan |
| ---: | --- | ---: | ---: | ---: |
| 10 | MatrixRoutes | 818 tasks @ 4000 (0/3) | 2943 | 2950 |
| 20 | MatrixRoutes | 2526 | 1558 | 1560 |
| 40 | MatrixRoutes | 1339 | 890 | 887 |
| 10 | ShortestPath | 814 tasks @ 4000 (0/3) | 2945 | 2941 |
| 20 | ShortestPath | 2518 | 1567 | 1555 |
| 40 | ShortestPath | 1354 | 895 | 895 |

![Throughput](figures/assignment_throughput.svg)

*Figure 5 – Throughput (tasks completed per 100 ticks) by assignment rule.*

Distance-aware assignment gives about **1.5–1.7× more throughput than FIFO**. With FIFO, vehicles drive empty across the whole warehouse to reach their pickup. Greedy and Hungarian differ by less than 1% in makespan, with no consistent winner.

### 6.4 E3: Matching quality and cost in isolation

To see *why* Hungarian brings so little in the loop, we isolated one `assign()` call. Vehicles were placed on V distinct random cells of the medium map, with either *P = V* (scarce tasks) or *P = 6.25·V* (plentiful tasks). We measured the total pickup distance and the call time (`tools/scaling_profile.py`, 3 seeds).

![FIFO gap](figures/assignment_gap_fifo.svg)
![Greedy gap](figures/assignment_gap_greedy.svg)
![Assignment time](figures/assignment_time.svg)

*Figures 6a–c – Pickup distance relative to the Hungarian optimum, and median time per call (log scale).*

| V (= P) | FIFO / optimum | Greedy above optimum | Greedy ms | Hungarian ms |
| ---: | ---: | ---: | ---: | ---: |
| 8 | 1.6× | +6.7% | 1.0 | 1.1 |
| 32 | 2.6× | +8.9% | 3.5 | 3.9 |
| 128 | 3.5× | +5.6% | 17 | 42 |
| 256 | 5.4× | +4.9% | 41 | 188 |

- **Scarce tasks (P = V):** greedy is 5–10% above optimal. Hungarian's cubic cost becomes visible: 4.6× slower than greedy at V = 256.
- **Plentiful tasks (P ≫ V):** greedy is within 1.2% of optimal, and identical to it in 4 of 6 sizes. With many tasks to choose from, the nearest task of each vehicle is rarely wanted by another vehicle, so greedy conflicts are rare.
- **Shared start (all vehicles parked):** greedy and Hungarian give *identical* costs at every size up to 512 vehicles and 10,000 tasks (data in `data/scaling.json`), as the identical-rows argument in §4.1 predicts.

**Explanation of E2.** In the closed loop, vehicles become free one or a few at a time, and there are hundreds of pending tasks. That is exactly the "plentiful" regime, where greedy is already near-optimal. Hungarian's extra optimality has almost nothing to improve. **The right algorithm depends on the operating regime.** Hungarian is worth its cost only when free vehicles and open tasks are roughly balanced, for example with batched order release.

### 6.5 E4: Ablation and parameter sensitivity of MatrixRoutes

| Variant (60 / 80 / 100 vehicles) | Pass | Median makespan | Congestion |
| --- | --- | --- | --- |
| ShortestPath (no diagnosis) | 2/3 · 0/3 · 0/3 | 720 · – · – | 20.9 · 28.8 · 37.1% |
| MR, 1 candidate (diagnosis only) | 3/3 · 3/3 · 3/3 | 726 · 703 · 686 | 7.1 · 12.2 · 16.9% |
| MR default (occupancy_weight 0.25) | 3/3 · 3/3 · 3/3 | 711 · 654 · 655 | 6.7 · 10.8 · 15.9% |
| MR occupancy_weight 1 | 3/3 · 3/3 · 3/3 | 705 · 630 · 608 | 6.4 · 9.5 · 13.7% |
| MR occupancy_weight 4 | 3/3 · 3/3 · 3/3 | 714 · 641 · 594 | 5.7 · 9.2 · 12.2% |
| MR occupancy_weight 8 | 3/3 · 3/3 · 3/3 | 715 · 629 · 603 | 5.5 · 8.5 · 11.8% |

![Occupancy-weight sweep](figures/ablation_weight.svg)

*Figure 8 – Makespan versus MatrixRoutes occupancy weight.*

- **The diagnosis alone restores a 100% pass rate.** With only the static shortest path (1 candidate), MatrixRoutes still finishes every run at 80 and 100 vehicles, where ShortestPath finishes none. Coordination, not route choice, is what prevents deadlock.
- **Alternative routes add efficiency on top.** Adding candidates and occupancy scoring cuts the 100-vehicle makespan from 686 to 655 ticks with the default weight, and to **594** ticks with weight 4 (−13%).
- **The trade-off depends on load.** At 60 vehicles a high occupancy weight is slightly worse (714–715 vs. 705), because vehicles detour around queues that would have cleared anyway. At 100 vehicles it is clearly better. The default 0.25 was tuned before the diagnosis existed and is now too conservative for dense fleets. A weight of about 1 is a good compromise across loads.

### 6.6 E5: Computational cost per tick

![Planner time](figures/planner_time.svg)

*Figure 7 – Time spent in `update()` per tick during the first 400 ticks (RoadGreedy assignment).*

| Vehicles | ShortestPath ms/tick | TrafficAware ms/tick | MatrixRoutes ms/tick | Kernel ms/tick |
| ---: | ---: | ---: | ---: | ---: |
| 10 | 0.01 | 0.02 | 0.19 | 0.18 |
| 40 | 0.03 | 0.15 | 0.72 | 0.28 |
| 80 | 0.05 | 1.68 | 1.50 | 0.39 |
| 100 | 0.03 | 1.78 | 1.99 | 0.46 |

MatrixRoutes grows about linearly with fleet size and stays around 2 ms per tick at 100 vehicles, so the whole simulation still runs at about 400 ticks/s. TrafficAware's cost jumps almost 6× between 60 and 80 vehicles. That jump is the replanning storm of a gridlocked fleet, which matches the O(V·N log N) worst case in §5.1. Assignment costs under 0.1 ms per tick at these sizes.

---

## 7. Discussion: Trade-offs and Lessons

| Decision | What we gave up | What we gained | Evidence |
| --- | --- | --- | --- |
| Decompose into assignment / planning / kernel | global optimality | polynomial per-tick cost; safety proved once | §3, §5 |
| Kernel as the single writer of state | algorithms cannot "cheat" or coordinate implicitly | collision-freedom whatever the planner does | 161 tests, invariant checks every tick |
| Greedy instead of Hungarian by default | ≤ 10% pickup distance in the worst regime | O(n² log n) vs. O(n³); same closed-loop makespan | §6.3–6.4 |
| MatrixRoutes instead of A\* | 2.5–4× compute in light traffic | no deadlocks up to 100 vehicles; 2.2–2.7× less congestion at 80–100 vehicles | §6.2, §6.5 |
| Functional-graph diagnosis | it must mirror the kernel's rules exactly | global coordination at O(V) | §4.2, §6.5 |

The general lesson: **the bottleneck moves.** At low load the dominant cost is empty travel, which assignment fixes. At high load it is collective blocking, which coordination fixes. Better individual routes (TrafficAware) do not address either bottleneck well. Finding the bottleneck with measurements before optimising was the most valuable habit in the project.

---

## 8. Limitations and Possible Improvements

**Limitations.**

1. **No formal deadlock-freedom proof.** The diagnosis removes the "everyone blocked at once" deadlock and passed every run we tried, but we have no proof that MatrixRoutes always finishes on every layout and fleet size. Livelock is still possible in principle.
2. **One-tick horizon.** Neither the diagnosis nor the scoring reserves future cells. A space-time reservation planner (Cooperative A\* [Silver, 2005]) or a windowed MAPF solver could avoid conflicts before they form.
3. **Myopic assignment.** Both matchers optimise only the pickup leg of the current snapshot. They ignore drop-off distance, the vehicle's next task and expected congestion near the pickup.
4. **Simplified physics and workload.** Unit-time moves, no acceleration or turning cost, uniform random tasks released all at once, perfect execution (no breakdowns). Real order streams are bursty and skewed towards popular SKUs.
5. **Limited scale and seeds in our evaluation.** Three seeds per configuration on one layout family. Results on the medium and maximum layouts were spot-checked but not fully swept, so differences of a few percent between close variants are within seed-to-seed variance.
6. **Parameters tuned on one map.** The occupancy weight that works best depends on load (§6.5), and we have not tested how well it transfers to other layouts.

**Possible improvements.**

- **Adaptive occupancy weight** that rises with measured congestion, combining the best of both ends of Figure 8.
- **Multi-exit dispatch.** Start vehicles from all four parking areas to remove the saturation seen at about 80 vehicles.
- **Look-ahead assignment** with a cost of *pickup + drop-off + congestion estimate*, solved by Hungarian only when the number of free vehicles exceeds a threshold. That uses each algorithm in the regime where §6.4 shows it is worth its cost.
- **Windowed reservation planning** (e.g. Rolling-Horizon Collision Resolution, or CBS on a short horizon) for the subset of vehicles inside a congested region, keeping MatrixRoutes elsewhere.
- **Learning-augmented scoring.** Learn the score weights, or a congestion predictor, from simulator rollouts. The simulator is already deterministic and parallel, which makes it a suitable training environment.

---

## 9. Proof-of-Concept Implementation

The code is in pure Python 3.10+ and needs only the standard library. PyTorch is optional, used only for GPU matrix acceleration.

| Path | Content |
| --- | --- |
| `framework/backend/` | entities, read-only algorithm contracts, CPU kernel (`cpu/engine.py`), map builder |
| `framework/utils/` | BFS distance cache, junction distance cache, A\* (`graph.py`) |
| `algorithms/assignment/` | `fifo`, `road_greedy` (`standard.py`), `hungarian` (`hungarian.py`) |
| `algorithms/planning/` | `shortest_path`, `traffic_aware` (`standard.py`), `matrix_routes/` package |
| `framework/frontend/` | dependency-free web visualiser (Canvas) with live parameter editing |
| `tools/` | benchmark, algorithm comparison, fleet limits, **scaling profile and report figures** |
| `tests/` | 161 unit tests, including the kernel invariants, exactness of greedy/Hungarian, and deadlock regression |

**Reproducing this report** (from the repository root, about 10 minutes on a laptop):

```shell
python -B -m unittest discover -s tests -t .            # 161 tests
python -B tools/compare_algorithms.py --planning shortest_path traffic_aware matrix_routes \
  --assignment road_greedy --vehicles 20 40 60 80 100 --seeds 0 1 2 --tasks 1000 --ticks 4000 \
  --reps 1 --workers 6 --device cpu --output tmp/report/planners.json
python -B tools/compare_algorithms.py --planning matrix_routes shortest_path \
  --assignment fifo road_greedy hungarian --vehicles 10 20 40 --seeds 0 1 2 --tasks 1000 \
  --ticks 4000 --reps 1 --workers 4 --device cpu --output tmp/report/assignment.json
python -B tools/scaling_profile.py --reps 3 --fleets 10 20 40 60 80 100 \
  --dispersed-sizes 8x50 16x100 32x200 64x400 128x800 256x1600 8x8 16x16 32x32 64x64 128x128 256x256 \
  --output tmp/report/scaling.json
python -B tools/compare_algorithms.py --planning matrix_routes --assignment road_greedy \
  --vehicles 60 80 100 --seeds 0 1 2 --tasks 1000 --ticks 4000 --device cpu \
  --planning-options '{"matrix_routes":{"candidate_count":1}}' --output tmp/report/ablation_k1.json
# occupancy-weight sweep: repeat with {"occupancy_weight": W}, W in 0.5 1 4 8, output tmp/report/sweep_wW.json
python -B tools/make_report_figures.py                   # writes docs/report/figures and data
```

To watch the fleet interactively, run `python -B main.py` and open the printed address.

---

## 10. Conclusion

Smart warehouse routing looks like one huge search problem, but the joint problem is NP-hard and far too large to search. By **decomposing** it into matching, routing and arbitration, **abstracting** each layer behind a read-only interface, and **recognising structure** (one request per vehicle forms a functional graph), we built a controller with polynomial per-tick cost and guaranteed safety. In our experiments it never deadlocked up to 100 vehicles, while standard A\*-based planners failed beyond 60 vehicles. The experiments also showed where the extra cost of optimal matching pays off: only when free vehicles and open tasks are roughly balanced. Measuring first, then choosing the algorithm that fits the regime, is the main computational-thinking lesson of the project.

---

## References

- Bellman, R. (1958). On a routing problem. *Quarterly of Applied Mathematics*, 16(1), 87–90.
- Floyd, R. W. (1962). Algorithm 97: Shortest path. *Communications of the ACM*, 5(6), 345.
- Hart, P. E., Nilsson, N. J., & Raphael, B. (1968). A formal basis for the heuristic determination of minimum cost paths. *IEEE Transactions on Systems Science and Cybernetics*, 4(2), 100–107.
- Kuhn, H. W. (1955). The Hungarian method for the assignment problem. *Naval Research Logistics Quarterly*, 2(1–2), 83–97.
- Ma, H., Li, J., Kumar, T. K. S., & Koenig, S. (2017). Lifelong multi-agent path finding for online pickup and delivery tasks. *Proc. AAMAS 2017*, 837–845.
- Munkres, J. (1957). Algorithms for the assignment and transportation problems. *Journal of the SIAM*, 5(1), 32–38.
- Sharon, G., Stern, R., Felner, A., & Sturtevant, N. R. (2015). Conflict-based search for optimal multi-agent pathfinding. *Artificial Intelligence*, 219, 40–66.
- Silver, D. (2005). Cooperative pathfinding. *Proc. AIIDE 2005*, 117–122.
- Wurman, P. R., D'Andrea, R., & Mountz, M. (2008). Coordinating hundreds of cooperative, autonomous vehicles in warehouses. *AI Magazine*, 29(1), 9–20.
- Yu, J., & LaValle, S. M. (2013). Structure and intractability of optimal multi-robot motion planning on graphs. *Proc. AAAI 2013*, 1443–1449.
