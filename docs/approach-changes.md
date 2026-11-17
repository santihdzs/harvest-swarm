# What changed from our proposal (read this first)

Short version: **we kept the proposal**: wheat in Sonora, S7 700 combines plus 8R + Kinze 1121 carts, a grid with obstacles and an edge silo, the 7-term J, a nearest-cart baseline and then an auction, Python plus Unity. We made it rigorous and extended it where the brief and the domain demanded. Nothing from the proposal was dropped. Every "por confirmar" now has a sourced number.

## Kept as proposed

| proposal | where it lives now |
|---|---|
| wheat, Sonora, 6 t/ha | 6.33 t/ha (SIAP 2024), with spatially varying yield maps |
| S7 700: 10,600 L tank, 150 L/s unload, 12 m header | the same, from the JD brochure. Header = 40 ft = 12.2 m = **one grid cell** |
| Kinze 1121 about 38,800 L | 1,100 bu = 38,763 L = 30.2 t of wheat |
| 15 × 15 starter grid, 5 % obstacles, silo on an edge | `maps/starter_15x15.yaml`, used for the Week-3 table and tests |
| load the real terrain later | map loader for YAML grids **and GeoJSON field boundaries** (`maps/README.md`) |
| state: position, heading, load, fuel, activity; cells: unharvested / harvested / obstacle / silo + pass count | exactly that, plus dwell time, operator shift and trampled flag |
| rules: in-bounds, no obstacles, no shared cells, no swaps, adjacent transfer min(q_h, room), capacity | R1 to R8, one automated test each, plus R9 fuel and R10 labour law |
| J with 7 terms, weights in a config file | 8 terms (crop loss added), **every weight is a sourced price in MXN** |
| baseline: boustrophedon + A* + fullest/nearest cart | yes, plus space-time A* with reservations and a central safety shield |
| zones per combine + auction where carts bid arrival time | implemented faithfully (`AuctionPolicy`) |
| silo distance and fleet size as experiment variables | fleet sweep 1 to 5 carts within a machinery budget, silo 0.5 to 4.5 km |
| RL only if the baseline is stable, always compared to it | yes, after 28 passing tests and a benchmarked baseline |
| Python sim (Mesa) + Unity renderer, JSON with version + checksum | Python sim (not Mesa, see below), Unity live over WebSocket **and** JSON replay, CRC-32 checksums |
| research list (8R specs, prices, coverage, MAPF, auctions, Mesa, IEEE, LFT) | all answered with sources in `docs/research/` and `docs/parameters.md` |

## Changed, and why

1. **Not Mesa.** It is too slow for thousands of training episodes and adds nothing our shielded two-phase step needs. Our core runs a 2,700-tick episode in about 0.4 s.
2. **The silo is off grid behind a gate**, with real road time. A 3 km road would otherwise be 250 empty cells.
3. **Unload on the go.** A cart that reaches a combine follows it one cell at a time while grain moves (that is Machine Sync practice). A combine stops only when no cart can stay beside it.
4. **Labour follows the LFT exactly.** Jornadas are 8 h day, 7 h night and 7.5 h mixed, with at most 3 h of overtime at double pay, and a forced crew change at the legal limit. The LFT has no explicit night premium: night costs more per hour because the jornada is shorter. The proposal had assumed a premium.
5. **Machine prices became ownership cost per hour** (ISU method), so a bigger fleet costs money in J and the fleet-size question becomes real.

## Added beyond the proposal (where the brief or the domain asked for it)

- **Central safety shield and audit.** No policy, learned or not, can break a rule. Zero collisions across every run.
- **Rollout expert** (Bertsekas) to measure how much better than the rules one can do. Analysing its choices showed **shadowing**: a cart stays with the same combine, unloading on the go.
- **Learning:** DAgger / AggreVaTe imitation of the expert with an attention policy, compared with MAPPO, plus a reward ablation and convergence curves (rubric criterion 7).
- **Hyper-heuristics:** a GP-evolved dispatch rule and a decision-tree rule selector, both interpretable.
- **Strategic supervisor:** NemoClaw / OpenShell bonus, plus a rule supervisor as its classical baseline. It handles breakdowns and a closing weather window.
- **Scenario generator** with families, three of them never seen in training.
- **Ontology classes in code and logs**, mapped to IEEE 1872 / 1872.2 / 1873 / 7007.

## Headline results (20 fixed test seeds per configuration; full tables in `paper/tables/`)

- **Safety:** 3,613 runs across every experiment, **0 collisions**. Only one run failed to finish: a learned policy blocked the gate at the very end. It is documented as a known weakness.
- **Dispatch:** our proposal's "nearest cart" rule is hard to beat. The best rule wins in 5 of 7 field families, and our auction wins only on the ditch field (−3.2 %, p = 0.028). The **rollout planner** beats it everywhere it was run: about −11 % J and −34 % combine idle, at about 1 s per decision.
- **Learning:** DAgger, MAPPO, DAgger + MAPPO, a residual learner and two hyper-heuristics all reach **parity, not gains**. An offline analysis shows why: the expert's edge depends on future cart states that the features do not encode. We report this honestly instead of tuning until a 1 % win appears.
- **Strategy is where the money is:** the rule supervisor cuts J by **52 %** under breakdowns plus rain. Right-sizing the fleet cuts J by **18 % to 32 %**. A learned surrogate picks the fleet for never-seen fields within **0.7 %** of the exhaustive optimum.
- **LLM supervisor:** a local 7B model behind the same validated tool API is 21 % worse than the rule supervisor. NemoClaw degrades safely to the rule supervisor when its sandbox is absent.
