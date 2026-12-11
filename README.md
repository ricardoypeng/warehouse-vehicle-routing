# Warehouse Vehicle Routing

[简体中文](README_zh.md)

A standalone grid-based warehouse simulator for browser interaction, command-line simulations, and batch experiments. **Algorithms propose movement plans, vehicles follow those plans, and the kernel arbitrates moves and updates the world synchronously.**

## Project layout

| Path | Purpose |
| --- | --- |
| [main.py](main.py) | Web server, headless runs, parallel batches, self-tests, and the algorithm catalog |
| [English documentation](docs/) · [Chinese documentation](docs_zh/) | Architecture, algorithm development, HTTP API, tests, and benchmarks |
| [framework/frontend](framework/frontend/) | HTML, CSS, and Canvas frontend with no build dependencies |
| [framework/backend](framework/backend/) | Domain entities, read-only contracts, and configuration |
| [CPU backend](framework/backend/cpu/) | Map generation, simulation kernel, and CPU implementations of all compute operations |
| [CUDA backend](framework/backend/cuda/) | Optional PyTorch CUDA implementation of the same compute interface |
| [algorithms](algorithms/) | Discoverable assignment and planning plugins |
| [tests](tests/) | Entity, movement, plugin self-check, HTTP isolation, and parallel determinism tests |
| [tools](tools/) | Standalone development and experiment tools, including benchmarks |
| `tmp/` | Run results, test output, temporary files, and managed caches |

Each HTTP or CLI world runs in its own process. By default, the controller terminates a process after 30 seconds without a completed tick. Set `--runtime-timeout` in seconds with `serve`, `run`, or `batch`. Long runs report progress periodically and can continue as long as ticks are completing. For a failed HTTP world, you can retrieve the last complete state and apply a configuration to reset it.

The source supports Python 3.10 and later. CPU mode uses only the standard library. CUDA mode uses a CUDA-enabled PyTorch installation in the active environment. Missing dependencies, unavailable drivers, and compute failures trigger CPU fallback with a reason in the backend status. The default selects the backend automatically, and you can explicitly select CPU. CUDA accelerates matrix candidate generation and route scoring. Algorithms request a tensor entry as needed, and simulation ticks run on the CPU.

Change budgets and runtime limits in the [configuration directory](config/README.md). Changes take effect on the next server start or CLI invocation.

## Setup and startup

Create a dedicated Python 3.10 or newer environment with venv or Conda. Run the commands below from the project root using that environment's `python`.

The base install uses [requirements.txt](requirements.txt). CPU runs, backend tests, and benchmarks depend only on the standard library, so the file has no third-party packages. The environment determines the Python version.

```shell
python -m pip install -r requirements.txt
python -B main.py algorithms
python -B main.py
python -B main.py serve --port 8770
```

For NVIDIA CUDA matrix candidate generation and route scoring, install the [CUDA requirements](requirements-cuda.txt) in the same environment.

```shell
python -m pip install -r requirements-cuda.txt
```

The CUDA requirements include the base requirements and pin a verified PyTorch CUDA wheel. See the [verified CUDA environment](docs/benchmarks.md#verified-cuda-environment) for versions and verification. Backend tests use Python's built-in unittest. Browser tests also require Node.js 22+ and Chromium. See the [testing guide](docs/testing.md).

Open the service URL printed at startup. The page connects to the server's first world and creates one if none exists. Refreshing preserves its configuration and progress. Applying a configuration resets only the first world. The batch API can create and delete additional worlds, and CLI batch experiments use independent worlds. Use `--host` to select the listening interface, `--port` to set the port, or `--port 0` to choose a free port automatically. The service has no authentication and binds to 127.0.0.1 by default. Use a trusted network for a non-loopback binding.

At startup, the registry imports algorithm modules in separate spawn subprocesses and runs a small scenario through completion. Only algorithms that pass interface, movement legality, and progress checks appear in the selection list. The catalog response retains failure and timeout reasons. This self-check verifies basic compatibility. Performance and completion on larger scenarios require separate evaluation.

To try the Passage-Time planner, select **Passage-Time + Full-Path Reservation A\*** under **Planning**, click **Restore Default Parameters**, then click **Apply / Reset**.

![Selecting the Passage-Time planner and applying its default parameters](docs/images/pt-config-en.gif)

## Headless and parallel runs

```shell
python -B main.py run --assignment road_greedy --planning shortest_path --vehicles 8 --tasks 24 --ticks 3000
python -B main.py run --assignment hungarian --planning shortest_path --vehicles 8 --tasks 24 --ticks 3000
python -B main.py run --planning matrix_routes --device cuda --vehicles 20 --tasks 400
python -B main.py batch --planning traffic_aware --seeds 0 1 2 3 --workers 4 --vehicles 12 --tasks 200
python -B main.py self-test
```

Headless mode skips browser requests, rendering, and per-tick full JSON export. It writes results at the end. Each invocation uses its own run directory, and each job has its own subdirectory. Parallel spawn workers own independent worlds, algorithm instances, and random number generators. Use the task hash to verify that runs with the same seed use the same task definitions.

Both `run` and `batch` accept repeatable `--planning-param NAME=VALUE` and `--assignment-param NAME=VALUE` overrides, such as `--planning-param distance_weight=2 --planning-param occupancy_weight=12`.

Use `--config` to load JSON configuration. Explicit CLI options override the corresponding values, and algorithm parameters merge by key. Unspecified keys keep the file value or algorithm default. Unknown parameter names are ignored. Wrong types and out-of-range values fall back to the corresponding defaults. The CLI and saved results record the full effective parameters and adjustment reasons. Unreadable config files and malformed JSON cause a CLI argument error. Select algorithm names from the catalog validated at startup. The CLI prints result paths under the project's `tmp/` directory.

Parallel GPU jobs each create a CUDA context. Measure single-GPU throughput directly, since worker count alone does not predict speedup.

`run` uses the configured seed unless you pass `--seed`. Without `--seeds`, `batch` uses the same single-seed rule. Pass `--seeds 0 1 2` to run three trials. A single-seed batch still writes to the batch directory.

Run `python -B tests/reproduce_report.py` for a four-trial CPU check of the report. The [reproduction guide](docs/testing.md#report-experiments) also covers all 48 ablations and the 648-trial serial matrix.

## Map and interaction

Click **Start** to watch vehicles leave the parking area, pick up cargo, and deliver it. The dashed line shows the selected vehicle's remaining route.

![Eight vehicles moving through the warehouse with the selected vehicle's route highlighted](docs/images/pt-run-en.gif)

- Shelves are drawn in labeled groups with selectable access points along their upper and lower edges.
- Select a vehicle on the map or in the table to see its selection ring, current goal, actual remaining movement plan, and pickup and drop-off locations. Parked vehicles are selectable from the table.
- Select a task to see its green pickup and orange drop-off markers. The vehicle's current route is linked only while that task is active.
- Access points, shelves, ordinary cells, roads, and depots have their own details. Vehicle and task tables support keyboard selection.
- A gold box indicates cargo, and a white outline indicates an empty vehicle. Loading, unloading, and waiting have separate statuses. The backend derives cargo from the execution stage. The vehicle carries cargo after loading completes and becomes empty after unloading.
- Toggle lane directions, access points, the selected route, and all routes independently. Single-step advances exactly one tick. Playback can advance in batches.
- The interface supports task filters, parked and queued depot counts, road statistics, and configuration for layout, service times, and task release.
- Large maps scale to fit. Vehicle and task lists initially show 50 rows each. At the bottom of each list, you can collapse to 50, show 50 more, or show all. Collapse is disabled before expansion. Show more and Show all are disabled after all rows are shown. Changing the task filter resets the task list, and resetting the scenario resets both lists.
- Algorithm controls show editable fields, defaults, and effective values for the selected algorithm. You can edit values, restore defaults, or import a full JSON configuration. Applying the configuration creates a new scenario with those values.

Browser interaction checks include [browser_frontend.cjs](tests/browser_frontend.cjs), [browser_batch_events.cjs](tests/browser_batch_events.cjs), [browser_parameters.cjs](tests/browser_parameters.cjs), [browser_expandable_lists.cjs](tests/browser_expandable_lists.cjs), [browser_render_stability.cjs](tests/browser_render_stability.cjs), [browser_world_lifecycle.cjs](tests/browser_world_lifecycle.cjs), [browser_playback_race.cjs](tests/browser_playback_race.cjs), [browser_settings.cjs](tests/browser_settings.cjs), [browser_algorithm_fallback.cjs](tests/browser_algorithm_fallback.cjs), and [browser_explicit_wait.cjs](tests/browser_explicit_wait.cjs). These scripts use Node.js 22+ and connect to a headless browser over CDP. They are counted separately from Python self-tests.

## Architecture and extensions

- [Object relationships, execution order, and state boundaries](docs/architecture.md)
- [Algorithm catalog, shared contracts, and implementation notes](docs/algorithms/README.md)
- [HTTP API and parallel calls](docs/api.md)
- [Test cases, commands, and coverage limits](docs/testing.md)

The [algorithm catalog](docs/algorithms/README.md) lists the bundled assignment and planning algorithms. It also links to the plugin interface and development steps for adding algorithms.

### Benchmark and comparison tools

Use the [planner comparison tool](tools/compare_planners.py) to compare fleet sizes on the same map, tasks, and seeds. This example selects `road_greedy`. Omitting `--assignment` compares both `fifo` and `road_greedy`.

```shell
python -B tools/compare_planners.py --planning shortest_path traffic_aware matrix_routes --assignment road_greedy --vehicles 8 20 30 40 --tasks 1000 --seeds 0 1 2 --ticks 3000 --output tmp/comparison/results.json
```

Use the [algorithm comparison tool](tools/compare_algorithms.py) to compare completion rates, total times, simulation times, congestion, and utilization across the standard planners.

```shell
python -B tools/compare_algorithms.py --planning shortest_path traffic_aware matrix_routes --vehicles 20 30 40 --seeds 0 1 2 --reps 3 --workers 8 --output tmp/analysis/standard-algorithms.json
```

Use the [fleet limit tool](tools/fleet_limits.py) to measure how completion changes with fleet size.

```shell
python -B tools/fleet_limits.py --planning shortest_path traffic_aware matrix_routes --vehicles 40 50 60 70 80 --seeds 0 1 2 --ticks 4000 --output tmp/analysis/fleet-limits.json
```

The simulator retains process-private directories under `tmp/runtime/<pid>/` for troubleshooting and leaves other processes' directories alone. You can remove these directories after their services, jobs, and subprocesses have exited. `tmp/cache/` holds reusable compute caches, and `tmp/runs/` holds run results. Clean them up as needed. The terminal receives startup messages and uncaught exceptions. HTTP access logs are kept off disk.

See [performance benchmarks and reproduction](docs/benchmarks.md) for benchmarks, metric definitions, and the verified CUDA environment.
