# harvest-swarm

A multi-agent system for John Deere style wheat harvest logistics. Combine harvesters cut a field while tractor-pulled grain carts unload them on the go and haul the grain to the silo. The system decides which cart serves which combine and when, keeps every machine inside the physical rules, and sizes the fleet within a budget. It minimises the total cost of the harvest in pesos.

TC2008B.304, Modelación de sistemas multiagentes con gráficas computacionales, Equipo 1:
Santiago Hernández Senosiain (A01787550), Luis Hubert Madrian Valero (A00832252), Enzo Quiroz Monter (A01276322), Gabriel Cubas Cabrera (A01833464), Axel Omar Lugo Aguilera (A00841827).

## Run it on a clean machine

Requirements: macOS or Linux, [uv](https://docs.astral.sh/uv/) (it installs Python 3.12 and every dependency), and optionally Unity 6000.6 for the 3D viewer and a LaTeX distribution for the paper.

```sh
git clone <repo> harvest-swarm && cd harvest-swarm
uv sync                                   # python 3.12 + locked dependencies
uv run pytest -q                          # one test per physical rule, J, planners, schema
uv run harvest-swarm run --config scenarios/train_tight.yaml --seed 10000 --policy auction
uv run harvest-swarm reproduce            # every experiment, table and figure (cached)
```

`reproduce` runs the tests, the seven experiments on fixed seeds and the analysis. It writes `paper/figures/*` and `paper/tables/*`. Trained models ship in `models/`. `RETRAIN=1` retrains them first (about 2 h on 10 cores), and `QUICK=1` uses 5 seeds for a smoke run.

### Single runs, logs and replays

```sh
uv run harvest-swarm run --config scenarios/train_medium.yaml --seed 10000 \
    --policy learned --record --out results/demo/learned
```

This writes `manifest.json` (config, hash, ontology), `telemetry.jsonl`, `accountability.jsonl` and `replay.json` (the Unity replay). Policies: `nearest`, `fullest`, `earliest_fill`, `auction`, `rollout`, `learned` (`--model dagger_ppo`, the bake-off winner; also `dagger_attn`, `dagger_mlp`, `ppo_attn`), `gphh`, `selection_hh`, `random`. Supervisors: `--supervisor rule|llm|llm_local|none`.

### 3D viewer (Unity)

```sh
uv run harvest-swarm serve                # live bridge on ws://127.0.0.1:8765
open unity/HarvestSwarm/Build/HarvestSwarm.app
```

Without the bridge, the viewer plays the bundled replays. You can also pass `-replay path/to/replay.json` (and `-replayB` for split screen). To rebuild the player: `scripts/unity_shots.sh <replay> <out_dir>`. Keys: `1` to `4` switch camera (orbit, top-down, isometric, follow), `Tab` cycles machines, `G` toggles the grid, `H` the compaction heatmap, `M` the minimap, `Space` pauses, `F1` shows help.

### Bonus: NemoClaw supervisor

`scripts/setup_nemoclaw.sh` installs the OpenShell sandbox and the OpenClaw agent (you run it, because it accepts NVIDIA's notice). After that, `--supervisor llm` uses it. Without the sandbox, the supervisor falls back to the rule supervisor and logs it. See [docs/nemoclaw-tradeoffs.md](docs/nemoclaw-tradeoffs.md).

## Results at a glance

20 fixed test seeds per configuration, paired Wilcoxon tests with Holm correction. Tables are in `paper/tables/`, figures in `paper/figures/`, and the media in `media/`.

| finding | number |
|---|---|
| safety across all 3,613 runs | 0 collisions |
| rollout planner vs nearest-cart rule (proposal baseline) | −10.9 % J, −33.8 % combine idle (72 paired runs) |
| strategic supervisor under breakdowns + rain | −52 % J vs none (p = 4e-5) |
| right-sizing the cart fleet | −18 % (tight field) to −32 % (silo 4 km) |
| learned fleet recommender on never-seen fields | ≤ 0.7 % regret |
| DAgger / MAPPO / GPHH / selection HH vs nearest | parity (no significant gain); analysis in the paper |
| local 7B LLM supervisor vs rule supervisor | +21 % J (p = 0.027); NemoClaw degrades to the rule supervisor safely |

Remove `results/runs/` to recompute every run from scratch instead of reading the committed cache.

## Layout

| path | what |
|---|---|
| `harvest_swarm/world` | field, `SemanticMapCell`, map loaders (YAML, GeoJSON) and scenario generator |
| `harvest_swarm/sim` | engine (transition function), rules and shield, agents, LFT labour model |
| `harvest_swarm/decision` | coverage (boustrophedon decomposition), A* and space-time A*, dispatch rules and auction, rollout expert |
| `harvest_swarm/learn` | semi-MDP environment, attention actor and centralised critic, DAgger and MAPPO |
| `harvest_swarm/hh` | GP hyper-heuristic (DEAP) and selection hyper-heuristic |
| `harvest_swarm/supervisor` | strategic layer, NemoClaw adapter |
| `harvest_swarm/telemetry` | message schema, AccountabilityRecord, J and metrics, frames |
| `harvest_swarm/bridge` | WebSocket server for Unity |
| `configs/` | every parameter (`base.yaml`), scenario families and experiments |
| `maps/` | hand-made and real-field maps (format in `maps/README.md`) |
| `unity/HarvestSwarm` | Unity 6 project (renderer and control GUI) |
| `docs/` | problem definition, model, design document, ontology, contract, decision log, risks, notes |
| `paper/`, `slides/` | final report and presentation (Spanish) |

## Documentation

Start with [docs/approach-changes.md](docs/approach-changes.md) (what changed from the proposal), [docs/problem-definition.md](docs/problem-definition.md), [docs/model.md](docs/model.md) and [docs/design-document.md](docs/design-document.md).
