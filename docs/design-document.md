# Design document (Week 2 deliverable)

Equipo 1, TC2008B.304: Santiago Hernández Senosiain (A01787550), Luis Hubert Madrian Valero (A00832252), Enzo Quiroz Monter (A01276322), Gabriel Cubas Cabrera (A01833464), Axel Omar Lugo Aguilera (A00841827).

**Scenario.** Wheat harvest in Sonora. S7 700 combines and 8R + Kinze 1121 grain carts work one field. The silo sits 0.5 to 4 km away by farm road. We decide which cart serves which combine and when, so combines never stop, and we size the fleet within a budget. Full statement: [problem-definition.md](problem-definition.md). Formal model: [model.md](model.md).

**Map.** R × C grid of `SemanticMapCell`s with 4-connectivity. One cell is 12.2 m, one 40 ft header pass. Cell kinds: CROP, HARVESTED, OBSTACLE, GATE (field exit to the silo road), BARE (yard). Each cell stores its standing yield (kg, from a yield map), a pass counter (compaction) and a trampled flag. The proposal's 15 × 15 starter map with 5 % obstacles is [maps/starter_15x15.yaml](../maps/starter_15x15.yaml). Experiments use generated families from 30 × 50 (22 ha) to 50 × 90 (67 ha). Real boundaries load from GeoJSON.

**Agents.**

| agent (model) | robot (ontology) | role | capacity | speed |
|---|---|---|---|---|
| `CombineHarvester` | CORA Robot | cuts its coverage route, stores grain, unloads to an adjacent cart | 8.27 t (10,600 L) | 7.3 km/h cutting, 14.6 km/h on stubble |
| `GrainCartTractor` | CORA Robot | collects grain, possibly while both move (unload on the go), hauls it to the silo | 30.2 t (1,100 bu) | 14.6 km/h field, 25 km/h road |

**State vector.** x_k(t) = (p_k, θ_k, q_k, f_k, σ_k, c_k, π_k, o_k): cell, heading, grain load, fuel, mode, dwell counter, task or route, operator shift. Global: map M(t), silo queue Q(t), clock t (Δt = 3 s).

**Action set.**

- Harvester: wait, or move to the next cell of its coverage route.
- Cart, dispatch level (the decisions we optimise): SERVE(h), SILO, WAIT.
- Cart, motion level: wait, N, S, E, W (planner output).
- Supervisor (slow layer): reassign_zone, set_policy, add_cart, noop.

**Collision and physical constraints** (each with an automated test in [tests/test_rules.py](../tests/test_rules.py)):

1. Every move stays inside the map.
2. No move enters an obstacle.
3. Moves are unit steps (or waits).
4. No shared cells.
5. No edge swaps.
6. No rotation cycles.
7. Transfer only between 4-adjacent agents, δ(t) = min(q_h, Q_max_r − q_r, μΔt).
8. No load above capacity.
9. An empty tank cannot move.
10. LFT shift limits (crew change).

**Metric list** (logged for every run, see [interface-contract.md](interface-contract.md)):

- completion time T
- distance D (field and road)
- collisions N_coll and shield interventions by rule
- harvester idle W_idle
- cart idle time
- downtime: refuel, crew change, breakdown
- fuel E (L)
- double passes N_double and compacted area
- loads delivered and kg delivered
- operator pay
- trampled and unharvested crop
- every J term in MXN, and J itself
- decisions per run and lost commands

**Objective.** J = λ_T T + λ_D D + λ_C N_coll + λ_W W_idle + λ_E E + λ_S N_double + C_labour + C_crop, in MXN with sourced weights.

**Architecture.** Python is the simulation and decision brain: world, sim, decision, learn, hh, supervisor, telemetry and bridge modules. Unity is only the renderer and control GUI, fed over a versioned WebSocket contract or by JSON replay.
