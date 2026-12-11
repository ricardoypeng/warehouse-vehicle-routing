# HTTP API and parallel execution

[简体中文](../docs_zh/api.md)

See the [server](../framework/server.py), the [CLI](../main.py), and the [parallel runner](../framework/runner.py). The port defaults to 8770 and can be selected explicitly or assigned automatically. The service binds to loopback by default. Use a trusted network for non-loopback bindings since the service has no authentication.

| Method | Endpoint | Behavior |
| --- | --- | --- |
| GET | `/api/health` | Service status |
| GET | `/api/settings` | Shared scenario defaults, input bounds, and frontend settings, without creating a world |
| GET | `/api/algorithms` | Algorithms that passed self-checks, parameter metadata, and rejection reasons by category |
| GET | `/api/worlds/first` | Fetches the first world or atomically creates the default one, returning its ID, configuration, map, and state |
| POST | `/api/worlds` | Resets the first world with the supplied configuration or creates it if absent. Other worlds are preserved |
| POST | `/api/batch/worlds` | Creates an independent world for batch callers |
| GET | `/api/worlds/{id}` | Returns `world_id`, `config`, `state`, `parameters`, and `failed`, matching the creation response |
| POST | `/api/worlds/{id}/step` | Advances the world by the requested `ticks`, from 1 to 10000 |
| DELETE | `/api/batch/worlds/{id}` | Releases a specific world for batch callers and retains its results |

On load, the webpage fetches settings and the algorithm catalog, then connects to `/api/worlds/first`. Concurrent page loads initialize just one world and reuse existing instances. The first world is the oldest surviving world by creation order. Only the batch endpoint supports deletion. If a reset fails, the old world remains available. Reaching the world limit still allows resetting the first world.

POST requests use `application/json`. Same-origin clients need no CORS setup. This request resets the first world.

```json
{
  "config": {
    "assignment": "road_greedy",
    "planning": "matrix_routes",
    "device": "auto",
    "planning_options": {"distance_weight": 1.0, "occupancy_weight": 0.25},
    "vehicles": 8,
    "tasks": 24,
    "seed": 0
  }
}
```

This request advances it by 100 ticks.

```json
{"ticks": 100}
```

Each HTTP world has a lock that serializes its step requests and a dedicated spawn worker. Different worlds can advance in parallel across CPU cores. Within a world, ticks execute in order. The batch process pool controls the number of simultaneous experiments.

An algorithm can fail after passing startup checks. An execution error pauses the world, records the error in its own `tmp/` run directory, and returns 422. Later step requests return 409. Create a new world to continue from a complete state. Invalid requests return 400, missing worlds return 404, and unexpected server failures return JSON with status 500.

The simulation advances only through step requests. Pausing one frontend leaves other clients and worlds free to advance. Headless run and batch skip HTTP and rendering and emit their complete results at the end.

Run directories have unique UUIDs. Each batch job uses a separate subdirectory even when seeds repeat. World creation uses independent random generators and algorithm instances. Output includes a task hash for comparing scenario identity across serial and parallel executions.

Creation responses include `assignment_options` and `planning_options` with defaults filled in under `config`. The catalog describes their schema in `parameters`. Unknown keys are ignored, and wrong types or out-of-range values use defaults. The creation response's `parameters` lists effective values and adjustments, which are also saved in the run directory.

## Events from batched steps

A step response's `state.events` lists event text in occurrence order across every tick advanced by the request. `state.event_records` contains corresponding `tick` and `text` fields. Clients can use the actual occurrence tick to update the run display.

After completion, a further step returns empty event lists. Ordinary GET snapshots expose only the last tick's events.

The worker is terminated after 30 seconds without a completed tick by default. Set `--runtime-timeout` when starting the server to change this limit. A timed-out step returns 422, then subsequent steps return 409. GET retains the last complete response and the failure reason. Applying configuration resets the world. When another tab resets the world and invalidates an old ID, the frontend reconnects to the first world after receiving 404.

The [configuration directory](../config/README.md) defines shared resource and execution limits. The table reflects repository defaults. After restarting with new settings, `/api/settings` supplies the frontend input bounds.

Unexpected GET and DELETE exceptions return JSON with status 500. A missing or replaced world returns 404. A `KeyError` raised within snapshot creation returns 500.
