# Test cases and verification

[简体中文](../docs_zh/testing.md)

This guide covers test scenarios, expected results, commands, and coverage limits. The test source defines the assertions. Update the corresponding entries when adding or changing tests.

## Report experiments

From the repository root, use Python 3.10+ with the standard library. Each command runs independently of `main.py self-test` and requires no archived data, browser or GPU.

| Command | CPU trials | Purpose |
| --- | ---: | --- |
| `python -B tests/reproduce_report.py` | 4 | Check two paired comparisons at seed 1 against the original trial records |
| `python -B tests/reproduce_report.py ablations` | 48 | Reproduce Section 5.4, Tables 7 and 8, across seeds 0, 1 and 2 |
| `python -B tests/reproduce_report.py matrix` | 648 | Run the nine scenarios serially with three allocators, eight planners and three seeds |

The quick check expects 1,000 tasks in 640 ticks with Matrix Routes diagnosis (80 vehicles) and 420 tasks at the 3,000-tick limit without it. With 150 vehicles, full PassageTime finishes in 620 ticks and the variant without jam penalties completes 618 tasks at the limit. Two runs reaching the limit are expected. A reference mismatch or execution error returns a nonzero exit code. Timing varies by machine.

The [runner](../tests/reproduce_report.py) isolates each trial in a fresh process. Ablation A bypasses only planner-side diagnosis. The kernel still arbitrates all moves. Ablation B uses the historical jam rule based on active vehicles currently on each road. The matrix uses the current planner, including road compression and jam detection based on movement origins. The historical and current versions are [compared here](algorithm-comparison-2026-12-10.md#completed-serial-pt-runs).

Quick and ablation runs default to four workers. Append `--workers 1` to reduce memory use or `--workers 10` to match the original ablation concurrency. The full matrix can take many hours. Every scenario has 1,000 tasks and a 3,000-tick budget except the 128-vehicle case, which allows 5,000 ticks.

The command prints a unique path under `tmp/runs/`. JSON includes per-trial measurements, task hashes and grouped summaries. The ablation field `fleet_wait_rate` measures active wait share, `wait / (wait + distance)`. The matrix uses `wait / (vehicles × ticks)`. Neither file needs a hostname, local path or browser profile.

## Test layers

| Layer | Entry point | Purpose |
| --- | --- | --- |
| Automated backend tests | `self-test` in [main.py](../main.py) | Runs 193 Python unittest cases covering entities, movement, tasks, algorithms, parameters, HTTP, and parallel execution |
| Browser regressions | `browser_*.cjs` in the [test directory](../tests/) | Checks real-browser interaction, parameter editing, events, list expansion, and render stability. Counted separately from Python cases |
| Algorithm startup checks | [Registry](../framework/registry.py) | Imports candidates and runs a small scenario. Only passing algorithms enter the selection list |
| Static type checking | [Python framework code](../framework/) plus algorithms, entry points, and tests | Checks type contracts independently of runtime behavior and algorithm performance |

Python counts refer to unittest methods. A method can contain multiple assertions or subtests. Browser named checks use a separate count.

## Test retention and execution scope

Retain tests according to the faults they catch. The same algorithm can appear in schema, CLI, worker, scoring, and browser tests. These check type validation and fallback, parsing and precedence, parameter transfer through spawn, actual use in scoring, and controls and display respectively.

| Previous test | Current coverage |
| --- | --- |
| Standalone discovery list for built-in algorithms | Covered by [discovery and API tests](../tests/test_framework.py). Discovery is checked without binding MatrixRoutes to an exact module string |
| Maximum map, 10,000 tasks, two vehicles sharing an exit | Merged into the [512-vehicle scale test](../tests/test_assignment_busy.py), including one forward BFS, compact table length, cache budget, merge heap size, and independent BFS results |

Retain independent coverage for these behaviors.

- Explicit waiting versus traffic blockage, swaps versus simultaneous cycles, and initial versus later dispatch queueing cover distinct branches.
- Hanging on import, hanging during execution, and slow but steady runs cover startup timeout, no-progress timeout, and heartbeat renewal.
- All-failed and mixed batches cover error aggregation and successful siblings continuing.
- Distance arrays and route candidates have distinct representations, accounting, and call sites.
- Backend JSON and browser behavior require separate verification. Playback races and render stability need dedicated checks beyond basic clicks.

The [test directory](../tests/) contains `probe_*.py` fixtures for errors, hangs, slow progress, and explicit waiting. The 193 Python method count excludes these fixture modules. Keep them for reproducible failure conditions.

| Change scope | Verification |
| --- | --- |
| One backend module in development | Run its unittest module first, then `python -B main.py self-test` |
| Simulation, graph tools, memory budgets, or process behavior | Run the full backend suite and affected scale tests or benchmarks |
| Frontend, styling, or HTTP | Run the full backend suite and affected browser regressions. Cross-page state changes warrant the full browser suite |
| Performance experiment | Run the [backend and frontend benchmarks](benchmarks.md) independently of correctness checks |
| Dependencies | Install the [base requirements](../requirements.txt) in a clean CPU environment and run backend tests. For CUDA, install the [optional dependencies](../requirements-cuda.txt) and verify the effective backend |

There are 10 functional browser scripts and one frontend benchmark, run separately from Python self-test.

## Backend cases

The following cases are grouped by module. Algorithm pages document additional details.
### Entities, map, and read-only boundaries (6)

[test_framework.py / EntityTests](../tests/test_framework.py)

| Test | Scenario or action | Expected behavior |
| --- | --- | --- |
| `test_map_references_and_directions` | Build the default map, inspect roads and neighbors, and attempt layout changes | The map has 29×14 cells, 48 roads, 126 access points, and capacity 216. Cell references are canonical, links directed, and mappings and cells immutable. |
| `test_shelf_and_access_metadata` | Inspect shelves and access metadata on the default map | Nine shelves and 126 unique access points. Shelf cell counts and types match, and access points reference canonical cells and their shelves. |
| `test_shared_map_independent_worlds` | Two engines share a map and only one advances | Map identity matches and the other world's tick and occupancy stay fixed. |
| `test_distances_to_accepts_neighborless_goal` | Request a distance table for a shelf cell without road neighbors | It contains distance 0 from the goal to itself, even without reverse adjacency. |
| `test_views_do_not_expose_mutable_entities` | Attempt to write the vehicle mapping, vehicle position, and task state in a snapshot | Mapping writes raise `TypeError` and frozen field writes raise `FrozenInstanceError`. |
| `test_zero_tasks_finished_and_config_validation` | Zero tasks, boolean fleet size, negative task count, invalid device, and unknown fields | Zero tasks finish without advancing. Invalid scenario configuration is rejected. |

The read-only tests intentionally use casts or dynamic assignment to attempt prohibited writes.

### Movement arbitration and task lifecycle (18)

[test_framework.py / TransitionTests](../tests/test_framework.py)

See [architecture and state boundaries](architecture.md) for the underlying rules.

| Test | Scenario or action | Expected behavior |
| --- | --- | --- |
| `test_stopped_queue` | A stopped vehicle occupies the cell requested by the vehicle behind it | The blockage propagates along the queue. |
| `test_legal_four_vehicle_cycle` | Four vehicles request the next vehicle's origin | The cycle commits simultaneously, occupancy matches positions, and successful steps are consumed. |
| `test_edge_swap_is_rejected` | Two adjacent vehicles request a swap | Both moves fail with `edge_swap`. |
| `test_spawned_vehicle_is_waiting_not_moving` | A vehicle receives a task and is just dispatched | The snapshot records waiting until the vehicle actually moves on the map. |
| `test_traffic_aware_smoke` | Small scenario with custom TrafficAware parameters | Completes within budget and preserves world invariants. |
| `test_failed_step_retains_plan_and_explicit_wait_consumes` | Explicit wait followed by a move blocked by a stopped vehicle | The wait consumes one step. The blocked move retains its step and records the reason. |
| `test_conflicting_claim_keeps_loser_plan` | Two vehicles request one cell and one has waited longer | The higher-priority vehicle moves and consumes its step. The other retains its step. |
| `test_equal_priority_keeps_first_request` | Two equally ranked vehicles on regular roads claim one cell | The first request, in ascending vehicle ID order, wins. The other step remains. |
| `test_movement_state_tracks_latest_request` | Inspect two claimants after contention, then execute an explicit wait | Their states are `MOVED` and `NODE_CONFLICT`. The explicit wait yields `PLANNED_WAIT`. |
| `test_claim_score_decides_contested_junction` | Two vehicles claim a junction cell, with a complete `claim_scores` entry submitted for one | The kernel uses the complete score directly, changing the winner. The loser retains its step. |
| `test_invalid_claim_scores_are_rejected` | NaN, infinity, boolean, string, or unknown vehicle in claim scores | The kernel raises `ValueError` before arbitration. |
| `test_free_chain_settles_before_contested_cell` | A three-vehicle following chain ends at an empty cell and two other vehicles contest an empty cell | The chain settles first. The longer waiter wins the contested cell and the loser retains its step. |
| `test_contested_winner_blocked_by_stopped_claimant_is_rejected` | Two vehicles claim a cell occupied by a stopped vehicle, with another vehicle stopped elsewhere | The winner gets `occupied_by_stopped_vehicle` and the loser gets `node_conflict`. |
| `test_assignment_atomic_and_canonical_plan_cells` | Submit a duplicate task assignment, then a plan using a cell from another map | The invalid batch commits nothing. The noncanonical cell is rejected. |
| `test_task_references_and_completion` | Six vehicles run 24 tasks | All finish and park. Tasks retain historical vehicle references, vehicles clear current tasks, and occupancy is empty. |
| `test_real_cargo_lifecycle_and_snapshot` | One vehicle, one task, nonzero loading and unloading time | Checks cargo status and snapshots during loading, transport, unloading, and completion. |
| `test_same_cell_reassignment_preserves_task_timeline` | Consecutive tasks meet at one cell, with service times of 0, 1, and 2 ticks | `pickup_tick` equals `assigned_tick`. Same-tick service is preserved and timestamps are monotonic. |
| `test_delayed_release_and_service_zero` | Delayed release with zero service time | Tasks release on schedule and the scenario can finish. |

### Hungarian task assignment (12)

[test_assignment_hungarian.py](../tests/test_assignment_hungarian.py)

| Test | Scenario or action | Expected behavior |
| --- | --- | --- |
| `test_global_pickup_minimum_beats_greedy` | Pickup costs `[[1, 2], [2, 100]]`, with greedy taking cost 1 first | Cross-matching gives total 4. Making a preferred pair unreachable still prioritizes reachable cardinality. |
| `test_directed_rectangular_matching_agrees_with_exhaustive_search` | Rectangular cases with 3 vehicles and 6 tasks and with 6 vehicles and 3 tasks, including unreachable and repeated pickups | Matches exhaustive cardinality and minimum distance, with stable repeat calls. |
| `test_shared_exit_ties_use_release_order_and_busy_fleet_skips_bfs` | Two vehicles share an exit, three tasks share a pickup with different release ticks, then all vehicles become busy | Ties use release tick and ID. The busy fleet returns an empty proposal without BFS. |
| `test_task_major_candidate_pruning_preserves_optimum` | 40 vehicles and six tasks, with tasks as rows | Pruning retains the full matrix optimum with at most the square of the row count in columns. |
| `test_column_side_cost_rows_preserve_optimum` | Three distinct starts and four tasks at two pickups | Uses reverse lookup once per column cell and matches exhaustive cardinality and total distance. |
| `test_grouped_assignment_scales_to_distributed_fleet` | 6×6 shelves, 512 distributed vehicles, 10,000 pending tasks, seeds 0/1/3 | Seed 0 uses the direct capacity-relaxed match. Seeds 1/3 add pickup slots. All respect capacities, the lower bound, and avoid a task-level matrix. |
| `test_capacity_conflicts_match_task_level_optimum` | Vehicles at two starts and distinct pickups that conflict under independent matching | Grouped capacity solver matches exact task-level cardinality and total distance. |
| `test_shared_parking_exit_uses_single_cost_row` | 512 vehicles at one exit and 10,000 pending tasks | The single cost row directly picks the cheapest 512 tasks without matrix or column generation. |
| `test_mixed_start_supplies_avoid_row_expansion` | 511 parked at one exit and one returning, with 512 and 10,000 pending tasks | Aggregates supply by start without matrix expansion or per-vehicle column generation. The 512-task cost matches the exact task-level solution. |
| `test_transport_rows_match_capacity_solver` | Small matrix with repeated cost rows, unreachable edges, and capacity bounds | Aggregated transport and per-vehicle capacity solvers agree on cardinality and cost. |
| `test_capacity_solver_adds_slots_and_matches_optimum` | Deterministic 8-row, 6-pickup matrix with insufficient initial slots | Adds at least one round of slots and returns eight pairs at cost 22. |
| `test_group_distances_search_from_smaller_side` | Four vehicle starts and tasks sharing one pickup | One reverse lookup from the pickup agrees with independent distances. |

### Greedy assignment (6)

[test_assignment_busy.py](../tests/test_assignment_busy.py)

| Test | Scenario or action | Expected behavior |
| --- | --- | --- |
| `test_busy_fleet_does_not_compute_pending_distances` | All vehicles busy with pending tasks and BFS forbidden | Empty proposal and no distance search. |
| `test_available_vehicle_filter_preserves_greedy_matching` | One assigned vehicle and three eligible vehicles sharing one exit | Directed distance and established tie-breaking govern new matches. The current association is preserved. |
| `test_grouped_heap_matches_full_pair_reference` | Several seeds, repeat pickups, and a mix of on-map and parked vehicles | Bounded candidate merging agrees with full greedy pairing. |
| `test_reverse_search_branch_matches_full_pair_reference` | Four distinct vehicle starts and two pickups | Exactly two reverse BFS calls, with matching reference assignments. |
| `test_shared_candidates_skip_used_tasks_without_losing_greedy_order` | Twenty scenes mixing starts, repeated pickups, release times, and unreleased tasks | Skips used tasks while preserving the full pairing order. |
| `test_maximum_map_and_fleet_bound_merge_heap_and_preserve_result` | Maximum map with 512 vehicles and 10,000 tasks covering every pickup | Global heap holds 512 entries and results match independent BFS and sorting. |

### Compute backends (6)

[test_framework.py / ComputeTests](../tests/test_framework.py)

| Test | Scenario or action | Expected behavior |
| --- | --- | --- |
| `test_independent_compute_backend_satisfies_protocol` | Inject a scorer implementing the ComputeBackend protocol without subclassing CPUBackend | MatrixRoutes calls it, the scenario completes, and the snapshot reports the effective backend. |
| `test_cpu_score_and_cuda_fallback` | Score the same small matrix on CPU and requested CUDA | Scores agree, and any CPU fallback reports its reason. |
| `test_cuda_runtime_error_has_cpu_replacement` | Mock a CUDA compute failure | CPU completes scoring and becomes effective, with the exception reason recorded. |
| `test_matrix_routes_cpu_optional_cuda_rollout_parity` | Run the same 4-vehicle, 12-task scenario with CPU and requested CUDA | Both finish with identical vehicle positions and remaining plans at every tick. |
| `test_cpu_backend_exposes_no_tensor_entry` | Ask CPU for a tensor entry | Returns None without importing torch. |
| `test_cuda_backend_hands_torch_only_when_effective` | Ask the CUDA backend for a tensor entry when effective CUDA and when fallen back to CPU | Returns torch and CUDA device only on effective CUDA, otherwise None. |

Inspect the backend's `effective` field to establish CUDA coverage. CPU fallback is supported and these cases do not measure speedup.

### Discovery, HTTP, and parallel isolation (10)

[test_framework.py / DiscoveryAndAPITests](../tests/test_framework.py)

| Test | Scenario or action | Expected behavior |
| --- | --- | --- |
| `test_discovery_rejects_broken_and_nonprogressing` | Discover built-ins and load invalid-return and no-progress planners | Built-ins are selectable and faulty algorithms are rejected and cannot be resolved. |
| `test_import_timeout` | Import a module that waits indefinitely | The subprocess times out, reports the reason, and leaves the parent responsive. |
| `test_http_sessions_and_algorithm_choices` | Create, reuse, step, delete, and reset first and batch worlds concurrently | Catalog and creation work, worlds are isolated, progress is reused, same-world steps serialize, and batch deletion and first-world reselection/reset work. |
| `test_primary_initialization_is_atomic` | Sixteen concurrent first-world requests | Exactly one world is initialized and every request returns it. |
| `test_primary_reset_preserves_batch_worlds_at_capacity` | Reset the first world at capacity, then inject an initialization failure | Reset preserves count and batch worlds. A failed reset preserves the former instance. |
| `test_session_limit_checked_before_engine_creation` | Request a world when the session table is full | Rejection precedes engine construction and leaves no pending count. |
| `test_http_create_unexpected_failure_returns_500` | Inject an unexpected exception during creation | Returns JSON with HTTP 500. |
| `test_http_runtime_failure_returns_422_then_409` | Run a plugin that passes startup and fails in a larger scenario | First failing step returns 422 and later steps return 409. |
| `test_parallel_runtime_error_isolated` | Both parallel jobs hit a runtime exception | Two error records and a batch summary survive the child failures. |
| `test_parallel_determinism_and_unique_outputs` | Same seed list run serially and in parallel | Seed, completion, tick, count, and task hash agree, with unique output directories under project tmp. |

These parallel exception tests cover two failures. The resource and API regressions below cover a mixed batch.

### Algorithm parameters (6)

[test_algorithm_parameters.py](../tests/test_algorithm_parameters.py)

| Test | Scenario or action | Expected behavior |
| --- | --- | --- |
| `test_parameter_report_preserves_resolution_context` | Construct through registry, directly, and with an explicit parameter report | Registry retains original adjustments, direct construction reports None, and explicit reports are stored. |
| `test_types_defaults_bounds_and_unknown_fields` | Mix integer, float, boolean, and string parameters with bad bounds, non-finite values, and unknown keys | Defaults, ranges, and choices are enforced. Invalid fields reset, unknown fields are ignored, adjustments serialize to strict JSON, and invalid declared defaults fail. |
| `test_mixed_valid_and_invalid_parameters_preserve_valid_values` | Mix valid weights, invalid candidate count, and a misspelled key | Valid values persist and other inputs are defaulted or ignored. The report matches effective configuration. |
| `test_options_reach_model_and_actual_scoring` | Run MatrixRoutes with a backend that captures weights | The weights reach scoring, candidate count affects cached routes, defaults fill missing keys, and configuration round-trips. |
| `test_independent_instances_and_parallel_option_transfer` | Edit one instance and run parallel jobs with identical seeds | The other instance is isolated, workers receive options, and final states agree. |
| `test_http_effective_values_and_invalid_parameters` | Send valid, out-of-range, and unknown options over HTTP | Creation succeeds and returns effective values and adjustment reasons. |

### CLI configuration (8)

[test_headless_parameters.py](../tests/test_headless_parameters.py)

These cases read stdout and the saved results from real CLI subprocesses.

| Test | Scenario or action | Expected behavior |
| --- | --- | --- |
| `test_batch_single_seed_obeys_config_and_explicit_override` | Configured seed versus explicit `--seed` and `--seeds` | Uses the intended seed list and saves single-seed batch output in the batch directory. |
| `test_config_overrides_use_parsed_argument_presence` | Omit options or pass abbreviations, equals syntax, or full names | Only explicit options override configuration and accepted argparse spellings behave alike. |
| `test_run_merges_config_with_explicit_parameter_overrides` | Mix configuration options and repeated CLI parameters | Keys merge, untouched values persist, the last repeat wins, and the run completes. |
| `test_batch_transfers_overrides_to_every_spawn_worker` | Two workers receive valid weights and an invalid candidate count | Each receives the weight and default count and saves adjustments. |
| `test_invalid_parameters_use_defaults_and_report_effective_values` | Mix unknown, invalid-type, and valid parameters in a run | Run completes. Stdout and saved results agree on effective values and adjustments. |
| `test_invalid_config_json_reports_argument_error` | Read malformed JSON | Exits with code 2 and a JSON error on stderr. |
| `test_missing_config_file_reports_argument_error` | Read a missing config file | Exits with code 2 and a read error on stderr. |
| `test_serve_output_format_distinguishes_implicit_and_explicit_invocation` | Invoke the default command with no arguments, then invoke `serve --port 0` with a stub server and registry | Both exit successfully. The implicit invocation prints the serving URL as text, and explicit serve writes JSON with the URL and algorithm catalog. |

### Template exclusion and package discovery (2)

[test_algorithm_layout.py](../tests/test_algorithm_layout.py)

| Test | Scenario or action | Expected behavior |
| --- | --- | --- |
| `test_template_skipped_before_any_probe_process` | Pass template module names explicitly and simulate discovering them | Both templates are excluded before any probe and appear in neither catalog list. |
| `test_package_plugin_is_discovered_once_and_internal_files_skip` | Discover a package with `__init__.py`, `_core.py`, `__main__.py`, and a nested `_training` directory | Finds one package plugin and the normal standalone modules, skipping internal files. |

### Batch step events (2)

[test_batch_events.py](../tests/test_batch_events.py)

| Test | Scenario or action | Expected behavior |
| --- | --- | --- |
| `test_complete_batch_matches_single_step_event_history` | Advance the same two-vehicle, four-task world tick by tick or in one 1000-tick step | The same eight assignment and completion events retain their original ticks and compatible event text. |
| `test_multiple_batches_do_not_drop_or_replay_events` | Advance in seven-tick batches, then request steps after completion | Combined events match the reference, and post-completion events are empty. |

### Review follow-up regressions (8)

[test_review_followup.py](../tests/test_review_followup.py) · [probe_runtime_hang.py](../tests/probe_runtime_hang.py)

| Test | Scenario or action | Expected behavior |
| --- | --- | --- |
| `test_runtime_hang_is_terminated_and_world_can_reset` | A plugin passes startup and hangs during a full scenario | HTTP returns 422 on timeout, 409 on later steps, and the first world can still be read and reset. |
| `test_headless_hang_returns_error_for_each_worker` | A plugin hangs in serial and two-worker batches | Each job records a timeout and the batch summary succeeds. |
| `test_progress_renews_deadline_for_long_run` | Overall run exceeds the no-progress timeout while ticks keep completing | Heartbeats renew the deadline and the progressing run completes normally. |
| `test_primary_snapshot_serializes_before_reset` | Block a snapshot with a latch while requesting reset | Reset waits until snapshot construction finishes. |
| `test_failed_publication_cleans_worker_and_directory` | Session publication fails after world creation | Terminates the worker, removes the unpublished directory, and releases the reserved slot. |
| `test_dispatch_does_not_hide_stalled_on_grid_vehicle` | An on-map vehicle is stalled while another dispatches | Dispatch does not reset the on-map no-movement counter. |
| `test_defaults_report_contains_effective_mapping` | Wrong parameter container type triggers full fallback | The `defaults` report lists all effective defaults. |
| `test_task_view_cache_preserves_old_snapshots` | Read twice, assign a task, then read again | Unchanged task views are reused, changed views are replaced, and older snapshots remain intact. |

### Graph utilities and scale (6)

[test_review_scale.py](../tests/test_review_scale.py)

| Test | Scenario or action | Expected behavior |
| --- | --- | --- |
| `test_compact_cache_evicts_by_bytes_and_skips_oversized_table` | Use a two-table cache budget and one smaller than a table | LRU accounts for actual item size and bypasses oversized tables. |
| `test_both_search_directions_match_reference_and_reuse_topology` | Query several endpoint pairs in both search directions | Distances match the reference and reuse topology per map. |
| `test_unreachable_goal_is_reported_by_every_builtin_planner` | Give all three built-in planners an unreachable goal | Raises an explicit error while an identical endpoint still yields a legal empty route. |
| `test_default_world_uses_available_plugins_when_preferred_ids_absent` | Omit preferred algorithms from the catalog | The default world initializes with available plugins. |
| `test_planning_refreshes_changed_tasks_without_rescanning_all_tasks` | Inspect assignment/planning snapshots before and after changes and during a later tick with no new match | Only changed task views refresh, preserving old snapshots. |
| `test_fingerprint_ignores_execution_state` | Advance the simulation and then edit a task definition | The hash stays stable through execution and changes with the definition. |

### Static junction caching and route expansion (12)

[test_junction_cache.py](../tests/test_junction_cache.py)

| Test | Scenario or action | Expected behavior |
| --- | --- | --- |
| `test_compressed_graph_shape_matches_default_map` | Inspect default junctions, roads, capacity, and compressed edges | Counts agree, each road connects distinct junctions, and edge endpoints match `Road.entry()/exit()`. |
| `test_all_access_point_pairs_match_reference` | Every ordered pair of the 126 access points | Cached distance matches reverse BFS and the route has the right length, legal edges, unique cells, and the correct goal. |
| `test_all_junction_pairs_match_cached_tables` | Every ordered pair of the 64 junction cells | Distance equals route length. Identity pairs have distance 0 and next hop -1. Reachable nonidentity pairs have a nonnegative next hop. |
| `test_all_parking_entry_and_exit_pairs_match_reference` | Every ordered pair of eight depot entrance and exit cells | Distances, routes, and unreachable semantics match the reference. |
| `test_same_road_forward_and_backward_special_cases` | Travel forward, backward, and from the last cell to the exit junction on one road | Forward takes a direct slice and backward detours via the exit. Distance matches the reference. |
| `test_unsupported_shelf_cells_follow_reference_semantics` | Query a shelf against an access point or itself | Unreachable pairs have infinite distance and route errors. Identity yields an empty route. |
| `test_unreachable_junction_cells_match_reference` | Two disconnected junction cells | Infinite distance and an Unreachable exception in both directions. |
| `test_invalid_maps_are_rejected_during_construction` | Construct five synthetic invalid maps | Raises `ValueError` for missing entries, mid-road entry, multiple successors, non-junction endpoints, and discontinuity. |
| `test_cache_is_shared_per_map_and_releases_its_map` | Reuse a map cache, then release the map | Reuses the same cache. The weakly referenced map can be collected and cached queries still work. |
| `test_nondefault_small_map_matches_reference` | Every traversable cell pair on a smaller layout | Distances and routes agree with the reference. |
| `test_every_traversable_cell_samples_diverse_goals` | Every traversable cell against sampled goals in both directions | Covers both directions for road cells outside access points. |
| `test_engine_smoke_task_endpoints_match_reference` | Actual task and vehicle endpoints after advancing a real engine | Cache semantics match the reference and the engine keeps progressing. |

### Path heuristics and penalty semantics (11)

[test_path_cache_heuristic.py](../tests/test_path_cache_heuristic.py)

The reference uses the shared path function without penalties, sometimes with a static distance heuristic. Comparisons check route length and endpoints and allow different equal-length routes. Targeted cases use overestimated distances and cell penalties to check expansion order.

| Test | Scenario or action | Expected behavior |
| --- | --- | --- |
| `test_access_pairs_keep_shortest_length` | Sample access pairs using the static distance heuristic | Route length and goal agree with the unweighted reference. |
| `test_penalties_are_heuristic_and_zero_penalty_scale_keeps_reference` | Apply occupancy penalty 8 with `penalties_scale` 0 or 1 | Scale 0 matches reference length. Scale 1 is at least as long and reaches the goal. |
| `test_heuristic_components_change_expansion_order` | Overestimate the heuristic at one default-map junction and record callback calls | Callback is used and route choice changes while still reaching the goal. |
| `test_nonzero_penalties_change_route_choice` | Add 1000 in both penalty tables at an interior cell with scales 0 or 1 | Scale 0 matches the reference. Scale 1 gives a longer route to the same goal by changing search order. |
| `test_heuristic_penalties_use_separate_scale` | Pass an independent heuristic penalty table with `heuristic_scale` | Scale 0 behaves as if omitted. Scale 1 delays expansion. |
| `test_penalty_maps_reject_invalid_values` | Negative, NaN, infinite, boolean, and string penalties | Both tables reject them before search. |
| `test_scales_reject_invalid_values` | Boolean, negative, NaN, and infinite scales | Both scale fields reject them. |
| `test_distance_validation_rejects_invalid_results` | Distance callback returns -1, NaN, -inf, boolean, string, or None, or is not callable | Invalid input is rejected. `+inf` and integers are allowed. |
| `test_engine_smoke_with_cache_heuristic` | Run a complete ShortestPath scenario with the cached heuristic | Completes and preserves world invariants. |
| `test_shortest_path_passes_static_distance_to_path` | Capture ShortestPath calls to shared search | Every call passes a callable `distance`. |
| `test_traffic_aware_passes_static_distance_to_path` | Capture TrafficAware calls to shared search | Every call passes a callable `distance`. |

### MatrixRoutes solving, candidates, and fleet diagnosis (21)

[test_matrix_candidates.py](../tests/test_matrix_candidates.py)

CPU and tensor solvers use identical compressed edges and costs to check values, route reconstruction, and tensor entry dispatch. Candidate tests use a default-map pair with a detour. Diagnosis uses minimal read-only snapshots for claims, cycles, and chains, compares one real world against kernel arbitration, and exercises a 40-vehicle deadlock regression.

| Test | Scenario or action | Expected behavior |
| --- | --- | --- |
| `test_cpu_values_match_static_junction_distances` | Zero-penalty value iteration toward one junction | Every junction value equals directed shortest distance, with infinity for unreachable nodes. |
| `test_private_matrix_distances_match_shared_cache` | Compare the private distance matrix and shared JunctionCache | Every junction pair agrees, including infinity. |
| `test_tensor_matrix_distances_match_shared_cache` | Compare the torch distance path and shared table | All pairs agree. Skips without torch. |
| `test_reconstruction_returns_optimal_route` | Trace a node path using converged values | Connects start to goal with edge steps summing to the start value. |
| `test_tensor_solver_matches_cpu_solver` | Use the same edge and cost batch in Python CPU and tensor CPU solvers | Finite values match and infinities stay infinite. Skips without torch. |
| `test_candidates_start_with_shortest_and_can_detour` | Generate routes with `candidate_count=6` and `diversity_penalty=1` | First route is the static shortest, routes are distinct, at least one is longer, and all are legal and reach the goal. |
| `test_candidate_count_bounds_the_route_set` | Set `candidate_count=2` | Returns at least one and at most two candidates. |
| `test_same_road_ahead_is_a_single_forced_route` | Start and goal lie on one directed road with the goal ahead | Returns the forced suffix directly without solving a matrix. |
| `test_start_equal_goal_returns_empty_route` | Start equals goal | Returns an empty candidate route. |
| `test_tensor_runtime_is_claimed_once` | Count tensor entry requests | One request, with None when unavailable. |
| `test_tensor_candidate_generation_matches_cpu` | Force tensor solving with threshold zero and compare CPU candidates | Both generate identical routes. Skips without torch. |
| `test_tensor_entry_failure_falls_back_to_cpu` | Backend raises when supplying the tensor entry | Falls back to CPU and records `routing_fallback_reason`. |
| `test_no_fronts_yields_no_movers` | Empty active request set | Diagnosis yields no movers. |
| `test_three_vehicle_cycle_is_rotated` | Three vehicles request each other's current cells in a cycle | All three enter the simultaneous move set. |
| `test_two_vehicle_swap_is_rejected` | Two vehicles request a swap | Neither is admitted. |
| `test_chain_into_free_cell_moves_together` | Lead vehicle requests an empty cell and follower requests its origin | Both move together. |
| `test_chain_behind_waiting_vehicle_is_masked` | Lead vehicle explicitly waits and follower requests its cell | Neither joins the move set. |
| `test_single_claim_on_free_cell_uses_wait_priority` | Two vehicles request an empty cell after waiting zero and three ticks | Only the longer-waiting vehicle is admitted. |
| `test_cycle_masks_outside_claimant_to_rotate` | A three-vehicle cycle has an outside claimant | The three rotate and the outside request is masked. |
| `test_diagnosis_matches_kernel_resolution_when_masking_rescues_cycle` | Real four-cell directed cycle plus a road claimant waiting one tick more than the default junction position bonus of 30. Diagnose and call `resolve_moves()` with masked requests | Diagnosis and masked arbitration both admit the four cycle vehicles. Unmasked arbitration moves fewer because the outside claim cascades. |
| `test_forty_vehicle_deadlock_regression_finishes` | Default map, 40 vehicles, 1,000 tasks, seed 0, budget 3,000 ticks | All 1,000 finish. The pre-diagnosis count of 164 is comparison context outside the assertion. |

### Shared benchmarking logic and comparison CLI (8)

[test_algorithm_bench.py](../tests/test_algorithm_bench.py)

| Test | Scenario or action | Expected behavior |
| --- | --- | --- |
| `test_compact_and_long_pretty_json_are_parsed` | Compact inline JSON and two-space indented inline JSON over 260 characters | Both parse as objects. |
| `test_option_file_path_is_read` | Supply a JSON filename rather than inline JSON | Reads it and parses algorithm options. |
| `test_invalid_mapping_text_is_rejected` | Invalid JSON text, a JSON array, and an option value that is not an object | Each raises `ValueError`. |
| `test_output_must_stay_below_project_tmp` | Output path `docs/results.json` | argparse rejects it with code 2. |
| `test_unknown_algorithm_is_rejected` | Mock `Registry.resolve` to raise `ValueError` | argparse rejects it with code 2. |
| `test_options_for_unselected_algorithm_are_rejected` | Options JSON names an unselected algorithm | argparse rejects it with code 2. |
| `test_child_error_row_keeps_backend_on_failure` | Raise from `Engine.run` after successful construction | Child exits 0 with an error row retaining identity and effective backend. |
| `test_trial_row_and_summary_record_actual_backend` | Run a real five-tick CPU trial and add an error row with backend metadata | Results record requested, effective, and fallback reason. Backend summary covers all rows with the field, timing only successful rows. |

### Shared configuration (2)

[test_settings.py](../tests/test_settings.py)

| Test | Scenario or action | Expected behavior |
| --- | --- | --- |
| `test_http_settings_share_backend_bounds_and_frontend_defaults` | Request the settings API | Bounds match the backend and no world is created. |
| `test_edited_files_change_limits_defaults_and_cli_without_code_edits` | Read a modified configuration copy from a subprocess | Changes memory, scenarios, tick limits, timeouts, and CLI defaults. Explicit CLI overrides still work. |

Scale tests check bounds and semantics without asserting machine-dependent timings. Configuration tests edit independent copies.

### Resource limits and interface regressions (17)

[Resource and API regressions](../tests/test_review_resources.py) · [Edge-case fixtures](../tests/probe_review_edges.py)

| Test | Scenario or action | Expected behavior |
| --- | --- | --- |
| `test_byte_lru_eviction_hit_refresh_accounting_and_oversized_bypass` | Read, write, clear, and add an oversized cache entry | Accounts for containers and indexes, refreshes hits, evicts by LRU, and skips oversized entries. |
| `test_matrix_cache_maximum_map_many_pairs_eviction_and_map_reset` | Plan 48 endpoint pairs on the maximum map with a small cache budget | Routes are valid, capacity is respected, older entries are evicted, and changing maps clears the cache. |
| `test_oversized_matrix_candidates_are_still_scored_and_not_retained` | Candidate set exceeds the cache budget | Scoring and planning succeed without retaining the set. |
| `test_path_rejects_invalid_penalties_before_search_or_early_return` | Negative, NaN, infinite, wrong-type, and oversized integer penalties | Rejects them at entry even on early returns. Zero remains valid. |
| `test_plan_limit_is_configurable_and_batch_rejection_is_atomic` | Small plan limit and a batch containing legal and oversized plans | Rejects the full batch. Legal partial plans and waits are allowed. |
| `test_legal_cycle_plan_is_bounded_by_run_ticks_without_completion_claim` | A planner continuously follows a legal cycle | Returns incomplete at the tick budget despite legal movement. |
| `test_trial_limit_rejects_before_creating_output_directories` | Too many seeds for the trial limit | Rejects before creating output directories. |
| `test_world_get_returns_complete_config_and_identity` | Create a world and fetch it by ID | ID, configuration, state, and parameters match the creation response. |
| `test_world_snapshot_runtime_and_key_errors_return_500_json` | Snapshot raises RuntimeError or an internal KeyError | Both give JSON 500. A missing world returns 404. |
| `test_delete_unexpected_error_returns_500_json` | Unexpected delete error followed by a normal delete | Error gives JSON 500 and normal deletion still works. |
| `test_http_origin_media_type_and_content_length_are_rejected` | Cross-origin request, wrong media type, or invalid content length | Returns JSON 400 without creating a world. |
| `test_dispatch_interval_and_initial_versus_repeat_queue_waits` | Three-tick dispatch interval with initial and later queueing | Dispatch follows the interval. `initial_dispatch_wait` and `depot_wait` count separately. |
| `test_parallel_batch_collects_one_success_and_one_failure` | Two parallel seeds, one of which raises from the plugin | Retains both the error record and successful result. |
| `test_explicit_wait_snapshot_keeps_reason_and_waiting_status` | A fixture that passed startup submits an explicit wait | Action is accepted, with `planned_wait` and waiting status in the snapshot. |
| `test_process_snapshot_only_keeps_final_tick_without_mutating_batch` | Get a snapshot after a worker's multi-tick step response | GET contains only the final tick's events and leaves the prior response intact. |
| `test_invalid_batch_seed_rejected_before_output_directory` | Pass an invalid seed to serial and parallel runs | Rejects the batch before creating directories. |
| `test_session_initialization_cleanup_preserves_original_failure` | Initialization fails and the close hook is missing or raises | Preserves the original initialization exception. |

## Browser cases

The scripts connect to a Chromium browser over Chrome DevTools Protocol (CDP) using Node.js native WebSocket. Start the server and browser page first and close them after testing. Use a dedicated service and browser profile, because the tests rebuild and advance the scenario and edit page settings.

### Basic interaction (12 named checks)

[browser_frontend.cjs](../tests/browser_frontend.cjs)

1. The default map has nine shelves and 126 access points with parent shelf IDs.
2. Single-step advances one tick when the playback batch size is seven.
3. Vehicle 0 can be selected and highlighted from the table.
4. Clicking a loaded vehicle on the canvas selects it and shows its actual remaining route.
5. Task 0 links to its vehicle, pickup, and drop-off points.
6. The access-point button selects the access point without triggering its parent task row.
7. Clicking a shelf selects the whole shelf and its ID.
8. Enter restores vehicle selection from the vehicle table.
9. Empty, loading, loaded, and unloading states are observable.
10. Delivery clears vehicle cargo and preserves the task's historical delivered state.
11. Play advances server state and pause stops subsequent iterations.
12. The multi-vehicle view can display empty and loaded vehicles, route toggles, and the selected vehicle together.

### Parameter editing (10 named checks)

[browser_parameters.cjs](../tests/browser_parameters.cjs)

1. MatrixRoutes shows five parameters with their default weights.
2. Parameter edits update the complete JSON configuration.
3. Applying returns the custom values from the server and displays them as effective.
4. Algorithms without parameters show an empty state.
5. Switching algorithms preserves separate drafts without changing the running world.
6. Restoring defaults changes only the draft.
7. TrafficAware shows its two parameters.
8. An existing world can advance while the draft differs from running settings.
9. Invalid JSON option values fall back and valid ones stay effective.
10. The UI displays ignored unknown keys and effective defaults.

### Batch event display (4 named checks)

[browser_batch_events.cjs](../tests/browser_batch_events.cjs)

1. Batch playback preserves every assignment and completion event.
2. The activity log uses each event's occurrence tick.
3. The page shows original times and completion information.
4. Stepping a completed world does not append earlier events again.

### Long lists (16 named checks)

[browser_expandable_lists.cjs](../tests/browser_expandable_lists.cjs) primarily uses 201 vehicles and 201 tasks, plus 51-row and 50-row cases.

1. Vehicle and task lists each default to 50 rows.
2. Collapse starts disabled and Show more and Show all are available.
3. Controls follow the table and initially sit outside the inner scroll viewport.
4. All three controls are visible at the bottom of the current list.
5. Show more adds 50 vehicle rows and leaves tasks unaffected.
6. Tasks can expand independently by 50 rows.
7. Show all makes both V200 and T200 available.
8. After showing all rows, Show more and Show all are disabled and Collapse is enabled.
9. Expanded rows let the user select a vehicle still in the depot.
10. Expanded rows let the user select a task.
11. Simulation refresh preserves expansion.
12. Changing the task filter resets only the task list.
13. Collapse restores 50 rows, scrolls to the top, and disables itself.
14. A new scenario resets both list ranges.
15. At 51 rows the last partial page can be shown and further expansion is disabled.
16. At 50 rows the extra controls are hidden.

### Render stability

[browser_render_stability.cjs](../tests/browser_render_stability.cjs) records metrics in `measure` mode. Use `fixed` for regression assertions.

The script injects 120 ms of delay into step responses and observes at least 12 ticks.

- Ordinary refreshes preserve the canvas dimensions and displayed height.
- Refreshes reuse table row objects and preserve keyboard focus.
- Sampled shelf pixels stay opaque with no blank frames.
- The play/pause control remains fully enabled and opaque during requests.
- Repeated drawing after pause produces identical pixels without accumulating transforms.
- Pausing during a request prevents subsequent step requests.

The 120 ms delay is injected. Pixel samples and screenshot review cover selected behavior rather than full-page automated image comparison.

### First-world lifecycle

[browser_world_lifecycle.cjs](../tests/browser_world_lifecycle.cjs) checks in an independent service and browser that three refreshes reuse world ID, settings, and tick. Applying settings replaces only the first world, with additional batch worlds preserved. Deletion works through the batch endpoint. When no world exists, a page reload creates one. If another tab resets the first world, a step from the stale page gets 404 and reconnects.

```shell
node tests/browser_world_lifecycle.cjs 9222 8770
```

The arguments are browser debugging port and service port, defaulting to 9222 and 8770.

### Asynchronous playback races

[browser_playback_race.cjs](../tests/browser_playback_race.cjs) holds the first step response while pausing and resuming five times, then releases the response and checks for one playback timer chain. It verifies that pause stops further steps and that resetting during a request stops the old loop from advancing the new world.

```shell
node tests/browser_playback_race.cjs 9222 8770
```

The arguments are browser debugging port and service port. The response latch makes the race reproducible independently of network timing.

## Fault fixtures

| File | Deliberate behavior | Coverage |
| --- | --- | --- |
| [probe_bad.py](../tests/probe_bad.py) | Returns None or always returns an empty plan | Rejects an invalid interface and a plugin unable to complete startup |
| [probe_hang.py](../tests/probe_hang.py) | Hangs on import | Import timeout and subprocess termination |
| [probe_runtime_hang.py](../tests/probe_runtime_hang.py) | Passes startup, then hangs or advances slowly | No-progress timeout, heartbeat renewal, worker cleanup, and batch errors |
| [probe_review_edges.py](../tests/probe_review_edges.py) | Explicitly waits once or raises for one seed based on its task signature | Wait reasons and mixed-batch isolation |
| [probe_runtime.py](../tests/probe_runtime.py) | Passes the small startup case and raises with more than four tasks at tick 3 or later | Runtime exceptions, HTTP failed state, and batch error collection |

These are test-only imports. Load hanging fixtures from the dedicated test subprocesses.

## Running checks

### Python tests

Run from the project root using Python 3.10 or higher.

```shell
# Full backend suite.
python -B main.py self-test

# One module.
python -B -m unittest tests.test_framework -v

# One test class or method.
python -B -m unittest tests.test_framework.TransitionTests -v
python -B -m unittest tests.test_framework.EntityTests.test_views_do_not_expose_mutable_entities -v

# Algorithm startup checks and catalog with rejections.
python -B main.py algorithms
```

Tests and subprocesses keep controlled output, results, and caches under project `tmp/`. Parallel tests spawn subprocesses, and HTTP tests temporarily bind unused local ports. Run the full backend suite separately from algorithm startup checks.

### Browser tests

Use Node.js 22+ and a Chromium browser with CDP. Start a dedicated service and open it using a dedicated profile and remote debugging port. The examples use service port 8770 and debugging port 9222. Choose the browser executable for your platform and pass flags like these.

```text
--headless --remote-debugging-port=9222 --user-data-dir=tmp/browser-tests/profile http://127.0.0.1:8770/
```

Create the profile directory first and ensure the path resolves inside this project's `tmp/`. Stop the browser and service you started after the checks.

```shell
python -B main.py serve --port 8770
```

Once both are ready, run the scripts from another terminal.

```shell
node tests/browser_frontend.cjs 9222 tmp/browser-tests/frontend
node tests/browser_parameters.cjs 9222 tmp/browser-tests/parameters 8770
node tests/browser_batch_events.cjs 9222 tmp/browser-tests/batch-events 8770
node tests/browser_expandable_lists.cjs 9222 tmp/browser-tests/expandable-lists 8770
node tests/browser_render_stability.cjs 9222 tmp/browser-tests/stability fixed
node tests/browser_world_lifecycle.cjs 9222 8770
node tests/browser_playback_race.cjs 9222 8770
```

Basic interaction and stability look for port 8770 by default and accept a final port override. Parameter, batch-event, and long-list scripts take debugging port, output directory, and service port, with service port defaulting to 8771. Lifecycle and race scripts take debugging and service ports, defaulting to 9222 and 8770. They write JSON checks to stdout without screenshot or directory arguments. The other scripts write screenshots and check details to the selected directory. Failed assertions exit nonzero.

### Static type checking

The [Pyright configuration](../pyrightconfig.json) selects Python 3.10 and `standard` mode. It covers entry points, framework, algorithms, tests, and `tools/`, excluding temporary copies under `tmp/`. Install Pyright in the selected development environment and run it from the repository root.

```shell
pyright --project pyrightconfig.json
```

Use `--pythonpath` to select another interpreter for the invocation. The configuration contains portable paths. Record the tool version using `pyright --version`.

Check Pylance editor diagnostics and standalone Pyright separately because tool versions, interpreters, import paths, and checking settings can differ. Runtime assertions and static diagnostics measure different properties.

## Coverage limits and extensions

Current coverage emphasizes rules and interfaces in specific scenarios. Systematic coverage gaps include:

- Algorithm benchmarks across maps, loads, and seeds for completion, runtime, waits, travel, and throughput.
- End-to-end CPU/CUDA comparisons, acceleration crossover, and long-term memory trends. Separate engine tick rate, peak memory, and rendering metrics are in the [performance benchmarks](benchmarks.md).
- Invariants across many randomized maps, plans, and conflicts.
- Long-running workloads, request pressure, repeated session creation and deletion, and concurrent resource use.
- Reference trajectories for every state at every tick and automated whole-page visual comparisons.

Startup discovery checks a CPU scenario with two vehicles, four tasks, and a 300-tick budget. It verifies declarations, invocation, legal plans, and basic progress. Large-map completion and optimality need independent evidence.

New cases should document trigger conditions, observed fields, and expected behavior in the corresponding test module. Update the [architecture](architecture.md), related assertions, and this guide when simulation semantics change.

## Shared frontend settings regression

The [browser settings regression](../tests/browser_settings.cjs) checks scenario limits, pagination, canvas settings, request frequency, and maximum batch advancement against the real `/api/settings` response. It checks frequency input clamping and can run against a separately started service with modified settings.

```shell
node tests/browser_settings.cjs 9222 8770
```

## RoadGreedy candidate memory and branch regressions

The [assignment regressions](../tests/test_assignment_busy.py) cover three cases. With S > G, only the corresponding reverse BFS queries run, with matches equal to full pairing. Across 20 mixed scenarios with depot starts, on-map vehicles, repeated pickups, and varied release times, full pairing order is preserved. On the maximum map with 512 vehicles and 10,000 tasks across all pickups, the global merge heap holds 512 entries and matches independent BFS sorting.

Run the [browser algorithm fallback regression](../tests/browser_algorithm_fallback.cjs) against a dedicated service missing its preferred algorithm. It checks selection of the catalog's first entry, first-world creation, applying settings, and world reuse on refresh. The requests carry valid algorithm IDs.

```shell
node tests/browser_algorithm_fallback.cjs 9222 8770
```

## Explicit waiting and display regressions

Run the [browser explicit-wait regression](../tests/browser_explicit_wait.cjs) against a dedicated service loading the [edge fixtures](../tests/probe_review_edges.py). It checks `planned_wait`, waiting state, and the planned-wait details shown in the UI.

```shell
node tests/browser_explicit_wait.cjs 9222 8770
```

The [browser settings regression](../tests/browser_settings.cjs) also checks activity-log retention and display limits, and the relationship of total parked vehicles to the subset awaiting dispatch. Run the same script with modified configuration to confirm different limits.

The basic interaction script accepts a service port after its output directory, and render stability accepts one after its mode. Both default to 8770.

```shell
node tests/browser_frontend.cjs 9222 tmp/browser-tests/frontend 8770
node tests/browser_render_stability.cjs 9222 tmp/browser-tests/stability fixed 8770
```

The [resource and API regressions](../tests/test_review_resources.py) also check that worker GET snapshots keep only the final tick's events and leave the earlier batch response intact, invalid seeds fail before directory creation in serial and parallel, and cleanup preserves the original initialization exception.

The [explicit-wait regression](../tests/browser_explicit_wait.cjs) also checks planned wait and blockage messages, timeouts while response headers or bodies are pending, release of single-step and reset state, and recovery after timeout.

See [performance benchmarks and reproduction](benchmarks.md) for full engine and browser drawing measurements. Benchmarks run independently of correctness self-tests, and timing samples are specific to the machine used.
