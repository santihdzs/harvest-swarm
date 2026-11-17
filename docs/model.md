# Formal model

Every symbol below maps to a name in the code. The transition order matches `Simulation.step` in [harvest_swarm/sim/engine.py](../harvest_swarm/sim/engine.py). Default values come from [configs/base.yaml](../configs/base.yaml) and are derived in [harvest_swarm/config.py](../harvest_swarm/config.py).

## 1. Time, space and units

- Discrete time t ∈ {0, 1, …}, one tick Δt = 3 s (`sim.dt_s`).
- The field is a grid G of R × C cells, addressed as i = r·C + c. The cell side s = 12.2 m equals the header width of a 40 ft draper, so **one pass covers one cell** and a cell holds y_i = Y·s²/10⁴ t (94.2 kg at Y = 6.33 t/ha).
- Neighbourhood N(i) is 4-connected (`Field.nbrs`). Adjacency means ‖p − p'‖₁ = 1.
- Kinematics: a machine at speed v needs k = round(s / (v·Δt)) ticks per cell. With the defaults, a harvester cutting takes k_work = 2 ticks (7.3 km/h effective), a harvester on stubble k_move = 1 (14.6 km/h), and a cart k = 1 (14.6 km/h). After entering a cell the agent dwells k − 1 ticks (`cooldown`).

## 2. State x(t)

x(t) = ( M(t), {x_k(t)}_{k∈H∪R}, Q(t), t )

**Map M(t)**, a set of `SemanticMapCell`s. For every cell i:
- κ_i ∈ {CROP, HARVESTED, OBSTACLE, GATE, BARE} (`Field.kind`)
- y_i ≥ 0, standing grain in kg (`Field.yield_kg`)
- n_i ∈ ℕ, machine passes, the compaction counter (`Field.passes`)
- τ_i ∈ {0, 1}, trampled by a cart (`Field.trampled`)

**Agent k** (`AutonomousAgriculturalRobot`), harvesters H = {`CombineHarvester`}, carts R = {`GrainCartTractor`}:

x_k(t) = ( p_k, θ_k, q_k, f_k, σ_k, c_k, π_k, o_k )

| symbol | meaning | field |
|---|---|---|
| p_k ∈ G ∪ {∅} | cell, ∅ when off grid (road, silo, exited) | `pos` (−1 = off grid) |
| θ_k ∈ {E, S, W, N} | heading | `heading` |
| q_k ∈ [0, Q_k] | grain on board, kg | `load_kg`, `capacity_kg` |
| f_k ∈ [0, F_k] | diesel, L | `fuel_l`, `fuel_tank_l` |
| σ_k | mode: HARVESTING, TRANSIT, FULL, UNLOADING, FINISHED, IDLE, EN_ROUTE, SERVING, TO_GATE, ROAD, SILO, BLOCKED, REFUELING, CREW_CHANGE, BROKEN, SAFE_HOLD, DONE | `state` |
| c_k | dwell ticks left | `cooldown` |
| π_k | harvester: coverage route ρ_h and index; cart: task ∈ {idle, wait, serve(h), silo} and planned space-time path | `route`, `route_i`, `task`, `serve`, `path` |
| o_k | current operator: shift start, worked ticks, night ticks | `operators[-1]` |

**Silo** Q(t): a FIFO queue with a single unloading station (`silo_queue`, `silo_busy`).

## 3. Actions

Three layers act on the state; only the shield writes positions.

1. **Coverage (harvesters).** ρ_h is fixed at t = 0 by the planner (band partition, then boustrophedon cellular decomposition). It changes later only through a supervisor reallocation. The motion action is a_h(t) ∈ {wait, move to ρ_h[idx]}.
2. **Dispatch (carts, the decision agents).** At every decision epoch of cart r (free, or a wait timer has expired, or woken by an event) the policy picks

   u_r ∈ U_r(t) = { SERVE(h) : h active, unassigned } ∪ { SILO if q_r > 0 } ∪ { WAIT }

   `Simulation.candidates` builds U_r. The same set is used by every policy: rules, auction, rollout, learned, GP and the supervisor.
3. **Motion (carts).** a_r(t) ∈ {wait, N, S, E, W}. It comes from windowed cooperative space-time A* towards the task goal, from one-step following when beside the served harvester, or from evasion when parked on a harvester's next cells or on the gate.

## 4. Transition x(t+1) = f(x(t), u(t))

Per tick, in this order:

1. **Timed modes.** Refuel, crew change, breakdown and safe hold count down. Off-grid carts advance road (⌈d_road / (v_road·Δt)⌉ ticks), queue, unload (⌈q / (μ_r·Δt)⌉ ticks, refuel at the yard), then return.
2. **Labour.** If operator o has worked its legal cap, a crew change starts (R10).
3. **Harvesters propose** p_h' = ρ_h[idx] unless one of these holds: dwelling; next cell is crop and q_h + y_i > Q_h (mode FULL); being unloaded and the cart cannot stay adjacent (mode UNLOADING); or route finished (FINISHED while q_h > 0, else exit).
4. **Shield, phase A**: `resolve(harvester proposals, occupied = all non-moving agents)`.
5. **Carts propose** given the harvesters' committed cells. Shield, phase B gives priority serve > silo > others.
6. **Effects of entering cell i.** n_i += 1 (gate excluded). A harvester entering crop gets q_h += y_i, y_i ← 0, κ_i ← HARVESTED. A cart entering crop tramples once: y_i ← (1 − φ)·y_i with φ = 0.15. Distance, heading and dwell are updated.
7. **Transfers.** For each cart r serving h with ‖p_r − p_h‖₁ = 1:
   δ(t) = min( q_h(t), Q_r − q_r(t), μ_h·Δt ),  q_h −= δ, q_r += δ.
   This is the brief's δ = min(q_h, Q_max_r − q_r) with the auger flow cap μ_h·Δt = 351 kg per tick (150 L/s). Service ends when q_h ≈ 0 or q_r ≈ Q_r.
8. **Gate.** A cart on the gate with task silo leaves the grid. A returning cart re-enters only when the gate is free.
9. **Accounting.** Fuel f_k −= min(f_k, φ_k(σ_k)·Δt) with φ from `fuel_l_h` {work, move, idle, road}. Operator time and night time are counted. Harvester idle time accrues while σ_h ∈ {FULL, BLOCKED, UNLOADING, FINISHED}.
10. **Termination.** The run ends when all harvesters are DONE, no grain is on board and the silo is empty (T = that tick), or at the cap of 20 h.

Randomness (breakdowns, command loss) comes from a generator seeded by the run seed, so for a fixed policy f is deterministic given (config, seed).

## 5. Constraints (SafetyConstraints, `sim/rules.py`)

For all t and all agents k ≠ l:

- R1 p_k(t) ∈ G ∪ {∅}
- R2 κ_{p_k(t)} ≠ OBSTACLE
- R3 p_k(t+1) ∈ {p_k(t)} ∪ N(p_k(t))
- R4 p_k(t) ≠ p_l(t)
- R5 ¬( p_k(t+1) = p_l(t) ∧ p_l(t+1) = p_k(t) )
- R6 no cycle of three or more agents rotating into each other's cells
- R7 δ > 0 only if ‖p_h − p_r‖₁ = 1 and r serves h
- R8 0 ≤ q_k ≤ Q_k
- R9 f_k = 0 ⇒ p_k(t+1) = p_k(t)
- R10 worked hours of every operator ≤ J_type + 3 (LFT art. 61, 66)

The shield turns any proposal that would break R1 to R6 or R9 into a wait. R7 and R8 hold by construction of the transfer and harvest rules. R10 is enforced by crew changes. An independent audit (`joint_move_valid`) re-checks every committed tick and counts breaches in N_coll. Across all experiments N_coll = 0.

## 6. Objective

J = λ_T·T + λ_D·D + λ_C·N_coll + λ_W·W_idle + λ_E·E_fuel + λ_S·N_double + C_labour + C_crop   (MXN)

| term | definition | weight (default) | why this weight |
|---|---|---|---|
| T | completion time, h | λ_T = Σ_m P_m·FX·α / H_m = 13,271 MXN/h for 2 + 2 | fleet ownership cost per hour on the job (depreciation, interest, insurance, ISU A3-29 method). Makes fleet size cost something |
| D | km driven, field + road | λ_D = P_cart·FX·0.25 / 3000 h / v_cart = 65 MXN/km | repair cost accrues with use (ISU A3-29: 25 % of list over life) |
| N_coll | audited rule breaches | λ_C = 10⁶ | safety dominates every other term; must stay 0 |
| W_idle | harvester-hours stopped while work remains (FULL, BLOCKED, UNLOADING, FINISHED) | λ_W = 247.5 USD/h·FX = 4,592 MXN/h | market value of an hour of combine time (Kansas 2026 rental rate). This is the KPI that grain-cart logistics exists to protect |
| E_fuel | diesel, L | λ_E = 26.99 MXN/L | Profeco national average, Oct 2026 |
| N_double | Σ_i max(0, n_i − 1), gate excluded | λ_S = ȳ_cell·p_wheat·0.10·0.30·0.20 = 3.06 MXN | expected next-season yield loss: 10 % on compacted soil, 30 % of compaction from passes after the first, tyre tracks covering 20 % of a cell |
| C_labour | Σ over shifts of daily wage + 2·hourly·overtime (+ night premium, 0 by law) | wage 358 MXN/day | LFT art. 61 (8/7/7.5 h jornadas), art. 66-67 (double overtime). Night costs more per hour through the shorter jornada |
| C_crop | p_wheat·(trampled + unharvested + undelivered), kg | 5.41 MXN/kg | SIAP bread wheat price |

Fuel, labour and crop are direct cash. Time and distance are imputed machine costs. Idle is an opportunity cost, so it overlaps partly with time and labour, deliberately. The brief asks for W_idle as a separate term, and growers manage to it explicitly. The ablation in the paper reports what each term changes.

## 7. Complexity of the classical stack

| component | algorithm | cost |
|---|---|---|
| zone partition | prefix sums of row yield | O(RC) |
| boustrophedon decomposition | row segment overlap sweep (Choset 2000) | O(RC) |
| cell ordering | greedy nearest entry corner | O(K²), K decomposition cells |
| lane joining | A*, Manhattan heuristic | O(N log N) per link, N = RC |
| cart motion | windowed cooperative space-time A* (Silver 2005), window W = 24 | O(N·W·log(N·W)) per (re)plan |
| shield | fixpoint vertex and swap resolution plus cycle check | O(A²) per tick for A agents, A ≤ 10 |
| dispatch features | per candidate time-to-full scan | O(H·C + H·L) per decision, L route length |
| auction | one sequential single-item round per free cart | O(H·C) |
| rollout oracle | A candidates × horizon ticks of base policy | O(A·Hz·(A_tick + plans)) per decision |

Optimal MAPF is NP-hard (Yu and LaValle 2013), so cooperative A* trades optimality for polynomial time. The shield, not the planner, provides the safety guarantee.
