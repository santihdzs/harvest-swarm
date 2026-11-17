# Rubric self-assessment

The full version, with references to tables and figures, is in the paper's appendix ("Autoevaluación contra la rúbrica"). This file tracks where the evidence lives in the repository.

| criterion (weight) | target level | evidence in the repo |
|---|---|---|
| Mathematical model (15) | Excellent | [model.md](model.md): state, actions, transition, constraints and J. Symbols map to `harvest_swarm/sim/engine.py`, and weights to `configs/base.yaml` and [parameters.md](parameters.md) |
| Algorithmic implementation (20) | Excellent | `decision/coverage.py`, `decision/paths.py`, `sim/rules.py`, `decision/dispatch.py`, `decision/rollout.py`. Complexity table in model.md §7. Baseline on fixed seeds (`results/runs/e1_baseline.jsonl`). Paired tests against the baseline (`paper/tables/e2_tests.tex`) |
| Software architecture (20) | Excellent | separated modules (see README). Versioned schema ([interface-contract.md](interface-contract.md)). JSONL logs, seeds by role, `uv.lock`, one `reproduce` command |
| Simulation quality (15) | Excellent | one test per rule (`tests/test_rules.py`, `tests/test_engine.py`) plus the bridge test. Every parameter in YAML. Unity started only after the 2D tests passed. Collisions handled by the shield and counted by an audit (0 everywhere) |
| Ontology alignment (10) | Excellent | `harvest_swarm/ontology.py`, class names in every TelemetryRecord and run manifest, [ontology.md](ontology.md) with justified IEEE mappings and their verification status |
| Ethics and sustainability (10) | Excellent | shield (safety), R10 (LFT labour), validated supervisor directives (oversight), AccountabilityRecords. Fuel, soil and crop measured in J and logged |
| Reward design (5) | Excellent | 8-term decomposed reward (`learn/env.py`), ablation (`e3_ablation`), convergence curves (`results/training/*.json`, `paper/figures/convergence.pdf`) |
| Reflection (5) | Excellent | paper section "Reflexión basada en evidencia": specific failures, fixes and trade-offs with logged numbers |
| Bonus (OpenShell + NemoClaw) | partial until the user runs the setup | `harvest_swarm/supervisor/runner.py`, `scripts/setup_nemoclaw.sh`, [nemoclaw-tradeoffs.md](nemoclaw-tradeoffs.md), [openclaw-investigation.md](openclaw-investigation.md). Local-LLM harness results in `e5_supervisor` |

## Pre-submission checklist (brief, section 7)

- [x] Mathematical model stated and consistent with the code
- [x] Classical baseline runs on the fixed maps and seeds, with results reported
- [x] Telemetry log includes completion time, distance, collisions, waiting time, fuel and load
- [x] Each physical rule has a passing test
- [x] Modules separated; run instructions work on a clean environment (`uv sync && uv run harvest-swarm reproduce`)
- [x] Means and 95 % CIs over 20 repetitions (the 3-seed Week-3 table is the documented exception)
- [x] Ontology classes mapped to IEEE concepts and used in the design and logs
- [x] Safety, oversight and sustainability constraints enforced and logged
- [x] Reward decomposed and ablated
- [x] Reflection cites specific decisions and data
- [x] Bonus evidence and both notes included; the sandbox install step is the user's (license acceptance)
