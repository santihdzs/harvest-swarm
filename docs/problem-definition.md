# Problem definition

## Context

In a wheat harvest the combine is the bottleneck asset: an S7 700 costs about US$516k and fills its 10,600 L tank in roughly 9 minutes of cutting at Sonora yields (6.33 t/ha). When the tank is full and no grain cart is alongside, the combine stops. Grain carts (an 8R tractor pulling a Kinze 1121, about 30 t of wheat) shuttle grain from the combines to the silo, which in practice sits 0.5 to 3 km away by farm road. Commercial systems such as John Deere Machine Sync solve the *last metre*: once a cart is beside a combine, the combine steers the tractor so it can unload on the go. They do not decide *which* cart goes to *which* combine, *when*, or *how many* carts the job needs. That allocation is still done by radio and operator judgement. It is the problem we study.

## Who it is for

A farm manager or custom-harvest contractor running a mixed fleet of combines and grain carts on one field per day. It is also for John Deere, as decision support that would sit above Machine Sync in an operations-center style workflow.

## Decision problem

Given a field (boundary, obstacles, silo gate, yield map), a fleet and its machine parameters, decide:

1. **Coverage**: how the field is split among harvesters and the order in which each covers its zone (one pass per cell, avoiding double passes).
2. **Dispatch** (the core, repeated about 50 to 300 times per run): whenever a cart is free, serve harvester *h*, go to the silo, or wait.
3. **Motion**: collision-free paths for every machine, recomputed online.
4. **Fleet sizing**: how many carts (and harvesters) to deploy within a machinery budget.
5. **Strategy under disruption**: zone reallocation after a breakdown, dispatch-policy switches, shift decisions (supervisor layer).

## What we optimise

The total cost of the harvest in Mexican pesos:

J = λ_T·T + λ_D·D + λ_C·N_coll + λ_W·W_idle + λ_E·E_fuel + λ_S·N_double + C_labour + C_crop

This is the brief's five-term J plus the three terms from our proposal (double passes for soil compaction, operator pay under LFT shifts, crop loss). Every weight is a sourced price (see [model.md](model.md) and [parameters.md](parameters.md)), so terms are comparable and J reads as money.

## Hard constraints (never traded against cost)

| id | constraint | enforcement |
|---|---|---|
| R1 to R6 | in-bounds, no obstacles, unit steps, no shared cells, no edge swaps, no rotation cycles | shield in `sim/rules.py` resolves every joint move; post-hoc audit counts any breach as a collision |
| R7 | transfer only between 4-adjacent agents, δ = min(q_h, Q_r − q_r, μΔt) | `transfer_amount`, applied only to adjacent serving pairs |
| R8 | no agent exceeds its capacity | a harvester stops instead of cutting a cell it cannot store |
| R9 | an empty tank cannot move | shield rejects the move; refuel stop below a 10 % reserve |
| R10 | operators never exceed the legal jornada plus 3 h overtime (LFT art. 61, 66) | forced crew change, logged as an AccountabilityRecord |
| budget | fleet purchase value within the configured budget | fleet sizing only searches feasible fleets |

## What success looks like, numerically

| criterion | target | how measured |
|---|---|---|
| safety | 0 collisions and 0 rule breaches in every run of every experiment | audit counter in telemetry |
| completeness | 100 % of crop harvested and delivered when the fleet is feasible | coverage metric |
| cost | the best coordination method lowers mean J against the proposal baseline (nearest cart) with p < 0.05 (paired, Holm-corrected) on tight-fleet families | 20+ fixed seeds per configuration, 95 % CI |
| harvester uptime | lower combine idle time W_idle, the KPI growers care about | telemetry |
| generalisation | learned and evolved policies keep their gains on held-out field families never seen in training | held-out seed sets |
| fleet | find the cheapest fleet within budget for each scenario; show where better coordination saves a cart and an operator | fleet-sizing sweep |
| cost of method | report decision latency and training compute for every method | wall-clock logs |

## Out of scope, and why

- **3D physics, slopes, soil mechanics**: the brief and our proposal work on a 2D grid. Compaction is a pass-count proxy priced with extension data, not a soil model.
- **Auger side and headland turning geometry**: a transfer needs 4-adjacency (the brief's rule), not left-side alignment. This is noted as a simplification.
- **Truck logistics beyond the silo, grain quality, moisture and drying**: the silo is a sink with a single unloading station.
- **Multi-field and multi-day scheduling**: one field, one day, with crew changes inside the day.
- **Low-level vehicle control**: Machine Sync already does it. We model its effect (a cart can follow a moving combine) and nothing below it.
