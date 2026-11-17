# Interface contract (schema 1.2.0)

Python simulates. Unity renders and sends control. This contract is the only coupling between them. It is defined once in [harvest_swarm/telemetry/schema.py](../harvest_swarm/telemetry/schema.py), [frames.py](../harvest_swarm/telemetry/frames.py) and [bridge/server.py](../harvest_swarm/bridge/server.py), and mirrored in [Protocol.cs](../unity/HarvestSwarm/Assets/Scripts/Protocol.cs). Any breaking change bumps `SCHEMA_VERSION` on both sides, and a receiver rejects messages from another version.

## Transport

WebSocket, `ws://127.0.0.1:8765` by default (`uv run harvest-swarm serve`). Every message, in both directions, is an envelope:

```json
{"v": "1.2.0", "type": "frame", "seq": 412, "crc": 2754191842, "body": "<json string>"}
```

- `crc` is the CRC-32 (IEEE 802.3 polynomial) of the exact UTF-8 bytes of `body`. Carrying the body as a string means neither side has to reproduce the other's JSON serialisation to verify it.
- `seq` increases by one per sender.

## Lost or corrupt messages

| condition | receiver | fallback |
|---|---|---|
| CRC or version mismatch | either | message dropped, counted as lost. The server answers `error` |
| sequence gap | either | gap counted as lost. The server answers `error` and keeps going |
| no frame for 2 s while running | Unity | "stale" banner; every machine holds its last pose (no extrapolation) |
| bridge unreachable at start | Unity | falls back to JSON replay from `StreamingAssets/replays` |
| dispatch command lost inside the sim (`comm.drop_prob`) | agent | `SAFE_HOLD` (stop in place) for `comm.hold_ticks`, then asks again. Logged as an AccountabilityRecord |

## Messages, server to Unity

| type | body |
|---|---|
| `hello` | `schema`, `policies[]`, `speeds[]` |
| `field` | `lane`, `name`, `rows`, `cols`, `cell_m`, `gate`, `road_m`, `dt_s`, `start_hour`, `kinds[]` (row-major, CROP 0, HARVESTED 1, OBSTACLE 2, GATE 3, BARE 4), `yield_kg[]`, `zones[{r0, r1}]`, `agents[{id, cls, cap}]`, `policy` |
| `frame` | `lane`, `tick`, `seq`, `sim_s`, `hour`, `night`, `tps`, `agents[]`, `cells[]`, `metrics`, `checksum` |
| `summary` | final metrics of a lane: `J`, `T_h`, `W_idle_h`, `N_collision`, … |
| `ack`, `pong`, `error` | control replies. `error.reason` names the problem |

`agents[]` entry (one TelemetryRecord view per agent and tick):
`id`, `cls` (ontology class), `cell` (−1 off grid), `row`, `col`, `heading` (0 E, 1 S, 2 W, 3 N), `state`, `load`, `cap`, `fuel`, `fuel_cap`, `intent` (serve, silo or wait), `target`, `idle_h`. Harvesters add `server` and `progress`. Carts add `task`, `serve`, `trips` and `phase`.

`cells[]` entry: `{i, k, p, t}` = cell index, new kind, pass count, trampled. Only cells that changed since the previous frame are sent.

`metrics`: `J`, `J_time`, `J_distance`, `J_collision`, `J_idle`, `J_fuel`, `J_soil`, `J_labour`, `J_crop`, `coverage`, `delivered_t`, `collisions`, `double_passes`, `idle_h`, `fuel_l`. While a run is in progress, standing crop is pending work, not lost crop.

## Messages, Unity to server

| type | body | effect |
|---|---|---|
| `start` | `family`, `rows`, `cols`, `harvesters`, `carts`, `obstacle_pct`, `silo_side`, `silo_road_m`, `fuel_tank_l`, `harvester_tank_l`, `cart_capacity_l`, `seed`, `policy`, `policy_b`, `split`, `start_hour` | (re)starts one lane, or two in split screen with the same seed. Only whitelisted keys reach the config, and each is clamped |
| `control` | `speed` (1, 4 or 16, about 5, 20 or 80 ticks/s), `paused` | sim speed |
| `ping` | none | liveness |

## Logs on disk (`harvest-swarm run --record --out DIR`)

- `manifest.json`: schema version, config path and hash, seed, policy, ontology mapping, summary, resolved config.
- `telemetry.jsonl`: one TelemetryRecord per agent and tick: `v`, `seq`, `tick`, `sim_s`, `agent`, `class`, `pose{cell, heading}`, `state`, `intent{action, target}`, `load_kg`, `fuel_l`, `checksum` (CRC-32 of the canonical sorted-key JSON without the checksum field).
- `accountability.jsonl`: AccountabilityRecords: `tick`, `actor` (policy, shield, engine, supervisor:source, environment, audit), `subject`, `kind` (dispatch, safety_block, fallback, crew_change, service, directive, disruption, collision, lifecycle), `decision`, `rationale`, `constraint` (SafetyConstraint id), `checksum`.
- `replay.json`: field header plus every frame, the same bodies as the live stream.
