# Performance benchmarks and reproduction

[简体中文](../docs_zh/benchmarks.md)

The [backend benchmark](../tools/benchmark.py) runs the real engine in a fresh subprocess, including task release, algorithm calls, movement arbitration, invariant checks, and the final snapshot. Engine ticks per second measure tick execution. HTTP transport, worker IPC, and browser rendering are measured separately.

## Backend runs

Run from the repository root.

```shell
python -B tools/benchmark.py --scales default medium --seeds 0 1 2 --ticks 3000 --assignment fifo road_greedy --planning shortest_path --output tmp/benchmarks/comparison.json
python -B tools/benchmark.py --scales maximum --seeds 0 --ticks 1000 --assignment road_greedy --planning shortest_path --output tmp/benchmarks/maximum.json
python -B tools/benchmark.py --seeds 0 --ticks 300 --assignment road_greedy --planning shortest_path traffic_aware matrix_routes --output tmp/benchmarks/planners.json
```

The [benchmark configuration](../config/benchmark.py) defines three scales, default tick and seed settings, and separate trial timeouts for benchmarks and comparison tools. The CLI overrides scenarios, algorithms, budgets, and output. Keep output under `tmp/` in the repository. The CPU path needs no third-party packages. Add `--device cuda` to request CUDA. Every result records the effective backend and fallback reason.

Each result includes the full configuration, task hash, actual ticks, completion status and count, waits, distance, initialization time, engine time, ticks per second, total time, and end-to-end subprocess time. Peak process memory is PeakWorkingSetSize on Windows and peak RSS on Linux and macOS. Compare those metrics within the same platform. Initialization includes plugin discovery, self-checks, static junction table construction, and task fingerprinting. Peak memory includes initialization. Engine time covers tick advancement including the final snapshot.

`finished=false` means the run was incomplete when its budget ran out. The recorded ticks measure only the observed run. A larger `--ticks` shows longer behavior, though local planners can stay blocked. After each trial, the tool adds a result or error to the summary's `results` and atomically replaces the output using a pending file. Later trials continue after an error, and recorded results are retained.

## Algorithm comparisons and fleet limits

The [multi-vehicle assignment and routing experiment](algorithm-comparison-2026-12-10.md) covers all algorithm combinations in nine scenarios, reasons for incomplete runs, and large-map reruns.

[tools/compare_algorithms.py](../tools/compare_algorithms.py) compares assignment and planning combinations on the same task sets. It reports completion rate, total and simulation time, congestion, utilization, fleet waiting, and fleet movement. Each trial has a separate subprocess. Keep the output in project `tmp/`.

```shell
python -B tools/compare_algorithms.py \
  --planning shortest_path traffic_aware matrix_routes \
  --assignment road_greedy --vehicles 20 30 40 --seeds 0 1 2 --reps 3 --workers 8 \
  --output tmp/analysis/standard-algorithms.json
```

The default planners are `shortest_path`, `traffic_aware`, and `matrix_routes`, and the default allocator is `road_greedy`. Explicitly select custom or plugin algorithms. Options can be supplied as inline JSON or files.

```shell
python -B tools/compare_algorithms.py --planning traffic_aware \
  --planning-options '{"traffic_aware": {"occupancy_penalty": 24.0, "replan_wait": 1}}' \
  --output tmp/analysis/traffic-params.json
```

[tools/fleet_limits.py](../tools/fleet_limits.py) uses the same metrics and groups completion rates and ticks by fleet size to locate where completion starts to decline.

```shell
python -B tools/fleet_limits.py \
  --planning shortest_path traffic_aware matrix_routes --assignment road_greedy \
  --vehicles 40 50 60 65 70 75 80 --seeds 0 1 2 --ticks 4000 --reps 1 --workers 8 \
  --output tmp/analysis/fleet-limits.json
```

Both tools support `--tasks`, `--ticks`, `--reps`, `--workers`, `--device`, `--planning-options`, and `--assignment-options`. `--trial` is reserved for the child process entry point.

Each trial saves its actual `backend`, including `requested`, `effective`, and `fallback_reason`. The summary's `backends` and `fallback_runs` count devices and CPU fallbacks. `timing_by_backend` reports medians by effective device, and `mixed_backends` flags groups using more than one device. A child failure retains the backend snapshot if the engine was already constructed.

`--reps` repeats the same seed and configuration. On the same effective backend, results are bitwise identical and repeats add timing samples only. The completion rate uses all attempts as its denominator.

Benchmark and comparison tools build the shared static junction tables during setup. The planner timing fields `simulation_seconds` and `sim_seconds` cover tick execution and exclude the one-time table construction.

[tools/compare_planners.py](../tools/compare_planners.py) runs backend benchmark trials sequentially. It retains initialization, simulation, subprocess wall time, and peak memory records. The other two tools support grouped metrics and parallel trials.

Metric definitions:

- Completion rate = completed runs / all trials, with subprocess errors and timeouts counted as incomplete.
- Congestion rate = blocked directed-road ticks / all directed-road ticks.
- Utilization = road vehicle-ticks / road capacity-ticks.
- Fleet wait rate = total wait / sum of vehicles × ticks.
- Fleet movement rate = total distance / sum of vehicles × ticks.

Failed trials remain in `results` and count toward each group's `errors`. Any such failure makes the tool exit nonzero. Comparison trials use `COMPARISON_TRIAL_TIMEOUT_SECONDS`, independently of the default `TRIAL_TIMEOUT_SECONDS`.

`total_seconds` includes engine construction and `Engine.run`. `sim_seconds` covers only `Engine.run`. Both exclude discovery and interpreter startup and can be compared within the same batch.

## Browser rendering

Start the service and a CDP-enabled Chromium browser. Open the service page before running the benchmark.

```shell
node tests/browser_benchmark.cjs 9222 8770
```

The [frontend benchmark](../tests/browser_benchmark.cjs) creates default, medium, and maximum scenarios in order. For each it measures 10 calls each to `draw()` and full `render()`, then writes JSON to stdout with scenario, cell and access-point counts, creation time, and samples. `render()` already includes `draw()`. The samples measure JavaScript call time. Display frame rate, network throughput, and GPU completion time require separate measurements. Use a dedicated test service because the benchmark resets its first world.

## Verified CUDA environment

One verified environment used Python 3.10.22, PyTorch 2.11.0+cu128, PyTorch CUDA runtime 12.8, cuDNN 91900, and an NVIDIA GeForce RTX 4080 SUPER. PyTorch is optional on the CPU path. Install the CUDA wheel in a dedicated Python 3.10 environment.

```shell
python -m pip install -r requirements-cuda.txt
python -c "import torch; print(torch.__version__, torch.version.cuda, torch.backends.cudnn.version(), torch.cuda.is_available())"
```

The [CUDA requirements](../requirements-cuda.txt) pin the PyTorch wheel. Check its version, CUDA availability, and `backend.effective` after installation. Matching CPU and CUDA route generation and scores establishes consistency. Compare actual wall time under matching configuration, seed, and task hash to assess speed.

## Recorded CPU measurements

These runs used Python 3.10.22 with an effective CPU backend. Each seed had its own process and used ShortestPath for comparisons across scales. Tick rate covers engine execution, and peak working set includes initialization. Results are specific to the measurement environment.

| Scale | Assignment | Seed | Actual ticks | Completed tasks | Ticks/s | Peak working set (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| default | fifo | 0 | 198 | 24 / 24 | 7695.87 | 24.83 |
| default | road_greedy | 0 | 161 | 24 / 24 | 7493.18 | 25.01 |
| default | fifo | 1 | 207 | 24 / 24 | 7543.54 | 24.72 |
| default | road_greedy | 1 | 156 | 24 / 24 | 7376.62 | 24.71 |
| default | fifo | 2 | 201 | 24 / 24 | 7479.82 | 24.91 |
| default | road_greedy | 2 | 192 | 24 / 24 | 7771.23 | 24.91 |
| medium | fifo | 0 | 1345 | 1000 / 1000 | 638.09 | 27.97 |
| medium | road_greedy | 0 | 868 | 1000 / 1000 | 574.28 | 29.59 |
| medium | fifo | 1 | 3000 | 839 / 1000 | 538.45 | 27.68 |
| medium | road_greedy | 1 | 3000 | 379 / 1000 | 662.33 | 29.20 |
| medium | fifo | 2 | 1300 | 1000 / 1000 | 640.44 | 27.96 |
| medium | road_greedy | 2 | 855 | 1000 / 1000 | 581.23 | 29.55 |
| maximum | road_greedy | 0 | 1000 | 1249 / 10000 | 20.55 | 153.34 |

The maximum scenario and medium seed 1 did not finish within the tick budget. Their rows measure continued advancement within the budget. When default-scale runs finish early, the recorded tick is when all tasks are complete and all vehicles are parked. Raw task hashes matched between assignment algorithms at the same scale and seed.

Browser measurements used HeadlessChrome 157 with GPU disabled, default display options, and default pagination. Each table entry is a median of 10 samples. Initial static state was measured, leaving simultaneous movement, all routes, and fully expanded lists for separate measurements.

| Scale | Median draw (ms) | Median render (ms) |
| --- | ---: | ---: |
| default | 0.70 | 2.35 |
| medium | 2.45 | 9.10 |
| maximum | 56.00 | 73.45 |

The largest map still redraws static geometry every frame. These measurements exclude HTTP latency and downstream browser drawing, so they cannot establish 10 complete interactive updates per second. Evaluate static-map caching with end-to-end measurements on the target scenario.
