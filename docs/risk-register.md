# Risk register

| # | risk | likelihood | impact | mitigation | status |
|---|---|---|---|---|---|
| 1 | Integration pain between Python and Unity (the brief's top warning) | high | high | One narrow versioned contract (WebSocket envelope with CRC). JSON replay fallback, so Unity always has something to show. 2D validation and tests before any 3D work | mitigated: Unity runs from replays with no bridge, and live when the bridge is up |
| 2 | A learned policy breaks a physical rule or deadlocks the fleet | medium | high | Learning only picks among dispatch candidates. The shield enforces R1 to R9, the liveness guard prevents starvation, and an audit counts any breach | mitigated: 0 collisions in all runs. Guard activations are logged per run |
| 3 | ML gains are small or do not generalise | high | medium | Strong classical baselines, a full-rollout expert to measure the headroom, held-out families, paired statistics, and honest reporting when ML does not win | open: see results |
| 4 | NemoClaw/OpenShell cannot be installed in-session (Docker daemon down, no inference key) | high | medium (bonus only) | Integration code and a rule supervisor with the same tool API. LLM mode degrades to the rule supervisor and logs the fallback. Exact setup steps are in the final report | open: needs the user |
| 5 | Unvalidated physical parameters skew conclusions | medium | medium | Every number sourced or marked as an assumption in [parameters.md](parameters.md). Sensitivity sweeps on silo distance, fleet size and yield | mitigated |
| 6 | Compute budget overruns (rollout expert is about 1 s per decision) | medium | medium | Exact heuristic and weighted A* (6x speedup). Imitation instead of RL from scratch. Experiments cached on disk by config hash | mitigated |
| 7 | Non-reproducible results | low | high | Fixed seeds per role (train, validation, test), every parameter in versioned YAML, cache keyed by config hash, one `reproduce` command | mitigated |
