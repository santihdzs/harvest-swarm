# NemoClaw / OpenShell integration: trade-offs (bonus, brief section 5)

**What it does.** An OpenClaw agent runs inside an OpenShell sandbox installed by NemoClaw. It acts as the *strategic supervisor*: every 15 simulated minutes, and on every breakdown, it receives a compact JSON telemetry summary (coverage, grain left, per-combine state and remaining tonnes, cart states, idle hours, J so far, deadline and projected finish, standby carts, budget left). It answers with one directive from a typed four-tool API: `reassign_zone`, `set_policy`, `add_cart`, `noop`. Code: [harvest_swarm/supervisor/runner.py](../harvest_swarm/supervisor/runner.py). Setup: [scripts/setup_nemoclaw.sh](../scripts/setup_nemoclaw.sh).

**Why at this layer.** Dispatch decisions arrive every few seconds and must take milliseconds. An LLM turn takes seconds, so it cannot sit in the fast loop. Strategic choices (who takes over a broken combine's zone, whether to call a standby cart before the rain) are rare and benefit from reasoning over a summary. The fast loop (shield, cooperative A*, dispatch policy) never waits on the supervisor.

## Security boundaries

| boundary | how it is enforced |
|---|---|
| the agent cannot touch the simulator | there is no network path from the sandbox to the host simulator. The host sends the observation as the message of one scripted turn (`nemoclaw harvest-supervisor agent --agent main --json --message-file -`) and reads the reply. The sandbox keeps OpenShell's deny-by-default egress (Balanced tier), and only managed inference leaves it |
| the agent cannot act outside its tool API | the reply is parsed into `{tool, args, why}` and validated on the host before anything happens: known tool, existing distinct harvesters, fraction in [0.1, 1], policy in the allowed set, standby cart available, purchase within the machinery budget |
| the agent cannot break physics or law | directives change plans, never positions. The shield still enforces R1 to R9 and crew changes still enforce LFT shift limits (R10) |
| failure is safe | an unreachable sandbox, a timeout, a non-zero exit, unparseable or invalid output all make the rule supervisor decide, logged as `supervisor:fallback:<reason>` |
| accountability | every turn writes an AccountabilityRecord (actor, decision, rationale, validity, CRC-32 of the raw reply). OpenShell OCSF events (`openshell logs <sandbox> --source sandbox`, JSONL export) and `nemoclaw <sandbox> sessions export` give the sandbox-side trail |
| privacy | the telemetry summary holds no personal data. NemoClaw usage telemetry is disabled in the setup script (`NEMOCLAW_DISABLE_TELEMETRY=1`). With the Ollama provider, inference stays on the laptop |

## Latency

The documented default turn timeout is 600 s. We cap turns at 90 s. With a local 7B model the harness measured a mean latency, reported in the paper (table "supervisor"). Turns cost sandbox exec start-up plus prompt processing plus generation. At one call per 15 simulated minutes, even a 30 s turn is 3 % of the interval at 1x speed. The simulator pauses its clock during the turn, so latency changes wall-clock time, never sim results.

## Dependencies and cost

Docker Desktop with at least 8 GB for its VM (16 GB recommended), Node.js 22.19+, NemoClaw (alpha, v0.0.14x), OpenShell 0.1.x, OpenClaw, a 2.4 GB sandbox image, and one inference provider. We use local Ollama with qwen2.5:7b-instruct (4.7 GB, no API key). None of this is needed to run or reproduce the core project. Without it, `--supervisor llm` degrades to the rule supervisor and says so in every log line.

## What it changes compared with the classical baseline

The disruption family (breakdowns plus a closing weather window) is run with no supervisor, the rule supervisor, and the LLM supervisor: same seeds, same dispatch policy, paired tests. Results are in the paper. The rule supervisor is the classical baseline the LLM must beat to earn its latency and dependencies.

## Debugging effort

Mostly at the boundary: the reply format (we accept a bare JSON object or OpenClaw's `--json` payload envelope), timeouts, and policy denials. Keeping the integration to one subprocess call with typed validation meant no sandbox networking had to be debugged.
