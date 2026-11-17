# NemoClaw / OpenShell / OpenClaw research (as of 2026-11-17)

Method: pages fetched from official sources only (docs.nvidia.com/nemoclaw, docs.nvidia.com/openshell, github.com/NVIDIA/NemoClaw, github.com/NVIDIA/OpenShell, github.com/openclaw/openclaw, docs.openclaw.ai). The fetch tool summarises pages with a small model, so wording is sometimes paraphrased; commands in code blocks were reported verbatim by the tool. Items marked UNVERIFIED or INFERENCE are not stated by any doc. Nothing was installed or run.

Docs observed: NemoClaw release v0.0.144 (2026-11-13) [R1]; OpenShell docs v0.1.8 [S2].

## 1. What each is, how they relate, licenses

- OpenClaw: "open-source AI assistant that runs on your own computer and works in the chat channels you already use"; MIT license. https://github.com/openclaw/openclaw
- OpenShell: "the safe, private runtime for autonomous AI agents"; rules for filesystem, network, process; kernel-level enforcement; Apache License 2.0. Default image is minimal Ubuntu with no agent installed. https://github.com/NVIDIA/OpenShell
- NemoClaw: "open source reference stack for running supported AI agents more safely inside NVIDIA OpenShell sandboxes" (onboarding, managed inference, network policy, integrations, lifecycle). Apache 2.0 per LICENSE. Supported agents: OpenClaw (default), Hermes, LangChain Deep Agents Code. https://github.com/NVIDIA/NemoClaw
- Relation: NemoClaw = host CLI + versioned blueprint + agent-specific integration layer; it installs OpenShell and by default OpenClaw into an OpenShell sandbox; the OpenShell gateway handles sandbox lifecycle, managed inference, credentials, policy enforcement. https://docs.nvidia.com/nemoclaw/latest/ and https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/about/overview.md
- Status: NemoClaw describes itself as "an alpha project" (GitHub README) and the docs call it "an early-preview reference stack for a trusted operator on one host", not multi-tenant. Release notes: "available in early preview starting March 16, 2026". https://github.com/NVIDIA/NemoClaw ; https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/release-notes.md
- OpenShell: 0.1.x line; project moving to the CNCF. https://github.com/NVIDIA/OpenShell
- Note: the docs landing page itself names no license; license comes from the repo READMEs. https://docs.nvidia.com/nemoclaw/latest/

## 2. System requirements

- macOS Apple Silicon: "Tested with limitations"; runtime Colima or Docker Desktop; "Start the runtime before installing. Homebrew Colima users must also install the Docker CLI. Xcode Command Line Tools are recommended." Linux/DGX Spark are the primary tested platforms. https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/get-started/prerequisites ; https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/about/overview.md
- Colima needs both packages (Colima alone gives no `docker` command): https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/get-started/prerequisites
```bash
brew install colima docker
```
- Hardware: 4 vCPU min; RAM 8 GB min, 16 GB recommended (under 8 GB image push can hit OOM killer); disk 20 GB free min, 40 GB recommended; sandbox image ~2.4 GB compressed. Same prerequisites page.
- Software: Node.js 22.19+, npm 10+; Python: "Not specified"; GPU: not a general requirement (only local inference has its own requirements). Same prerequisites page.
- OpenShell support matrix v0.1.8: macOS (Docker Desktop) on Apple Silicon "Supported"; Docker Desktop/Engine min 28.0; Colima is not mentioned there. https://docs.nvidia.com/openshell/latest/about/support-matrix
- CONTRADICTION/GAP: NemoClaw prerequisites list Colima as supported on macOS; OpenShell's own matrix lists only Docker Desktop for macOS. NemoClaw release notes v0.0.141 mention macOS passing the "selected Colima Docker socket to OpenShell", so Colima does work via NemoClaw. https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/release-notes.md
- Not specifically documented: M4 chip. Docs say only "Apple Silicon". The OpenShell Landlock/seccomp kernel features "run inside the Docker Desktop Linux VM" on macOS. https://docs.nvidia.com/openshell/latest/about/support-matrix
- Outbound HTTPS needed during install to raw.githubusercontent.com, ollama.com, github.com, release-assets.githubusercontent.com. Prerequisites page.
- OpenClaw standalone (not needed via NemoClaw): Node 24.16.0+ on 24.x or 26.1.0+. https://github.com/openclaw/openclaw

## 3. Install and onboarding

Install (official, interactive):
```bash
curl -fsSL https://www.nvidia.com/nemoclaw.sh | bash
```
Source: https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/get-started/quickstart

Interactive flow (same page): accept third-party software notice; choose agent OpenClaw; choose inference provider and model and supply its credential; sandbox name default `my-assistant`; optional web search (Brave/Tavily) and messaging channels, skippable; network policy tier Balanced (default), Restricted, or Open; then "NemoClaw is ready". Check:
```bash
nemoclaw my-assistant status
nemoclaw my-assistant dashboard-url --quiet
nemoclaw launch my-assistant
nemoclaw my-assistant connect   # then: openclaw tui
```
Inference menu and key env vars (same quickstart page): 1 NVIDIA Endpoints `NVIDIA_INFERENCE_API_KEY`; 2 OpenRouter `OPENROUTER_API_KEY`; 3 OpenAI `OPENAI_API_KEY`; 4 other OpenAI-compatible `COMPATIBLE_API_KEY`; 5 Anthropic `ANTHROPIC_API_KEY`; 6 other Anthropic-compatible `COMPATIBLE_ANTHROPIC_API_KEY`; 7 Gemini `GEMINI_API_KEY`; 8 local Ollama (no key; only shown when a usable local path is detected). The NVIDIA key is the one used with NVIDIA Endpoints (the docs do not say here that it comes from build.nvidia.com; the provider value is `build`). No account is required for local Ollama.

Non-interactive (verbatim from quickstart):
```bash
curl -fsSL https://www.nvidia.com/nemoclaw.sh | \
  NEMOCLAW_NON_INTERACTIVE=1 \
  NEMOCLAW_ACCEPT_THIRD_PARTY_SOFTWARE=1 \
  NEMOCLAW_AGENT=openclaw \
  NEMOCLAW_PROVIDER=build \
  NVIDIA_INFERENCE_API_KEY=<your-key> \
  NEMOCLAW_SANDBOX_NAME=my-gpt-claw \
  bash
```
`NEMOCLAW_PROVIDER` values: `build`, `openrouter`, `openai`, `anthropic`, `gemini`, `custom`, `anthropicCompatible`, `ollama`, `vllm`, `install-vllm`. Other forms: https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/reference/commands
```bash
nemoclaw onboard --non-interactive --yes-i-accept-third-party-software
NEMOCLAW_POLICY_TIER=restricted nemoclaw onboard --non-interactive --yes-i-accept-third-party-software
nemoclaw onboard --resume      # resume interrupted
nemoclaw onboard --fresh       # discard state
curl -fsSL https://www.nvidia.com/nemoclaw.sh | bash -s -- --defer-onboarding
```
Other installer facts: pin a release with `NEMOCLAW_INSTALL_TAG=vX.Y.Z`; telemetry opt-out `export NEMOCLAW_DISABLE_TELEMETRY=1` (telemetry is on by default). Sources: quickstart page; https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/security/best-practices

Use `nemoclaw onboard` to create/recreate sandboxes; avoid direct OpenShell commands unless managing OpenShell separately. Prerequisites page.

Keys needed minimum: one inference credential (or none with local Ollama). Web search and messaging keys are optional. Standalone OpenShell install (not recommended with NemoClaw): `curl -LsSf https://raw.githubusercontent.com/NVIDIA/OpenShell/main/install.sh | sh` https://github.com/NVIDIA/OpenShell

## 4. OpenClaw agents, tools, skills, memory, custom tools

- Workspace (default `~/.openclaw/workspace`; in NemoClaw sandbox `/sandbox/.openclaw/workspace`): `AGENTS.md` (operating instructions, loaded each session), `SOUL.md` (persona), `USER.md`, `IDENTITY.md`, `BOOT.md`, `BOOTSTRAP.md`, `MEMORY.md` (curated long-term memory, main private session only), `memory/YYYY-MM-DD.md` (daily logs), `skills/`. Sessions live in `~/.openclaw/agents/<agentId>/agent/openclaw-agent.sqlite`. Bootstrap files truncated at 20000 chars each / 60000 total. https://docs.openclaw.ai/concepts/agent-workspace (NemoClaw monitor page shows sessions as jsonl under `/sandbox/.openclaw/agents/main/sessions/`; the two docs differ on storage format, likely version difference. UNCERTAIN.)
- Built-in tools: `exec`, `process`, `read`, `write`, `edit`, `apply_patch`, `web_search`, `web_fetch`, `browser`, `message`, `sessions_*`, `subagents`, `automations` (cron), `gateway`, `nodes`, `plugins` and more. Tool policy via `tools.allow`/`tools.deny`, "enforced before the model call". https://docs.openclaw.ai/tools
- Skills: folder with `SKILL.md`, YAML frontmatter with required `name`, `description`; optional `metadata.openclaw.requires.bins/env`, `command-dispatch: tool`. Precedence: `<workspace>/skills` highest. A skill is instructions to the model; the docs do not describe skills running curl directly (the model would use the `exec` tool). https://docs.openclaw.ai/tools/skills
- Plugins register typed tools: `api.registerTool({name, description, parameters (TypeBox), execute})`, manifest `openclaw.plugin.json` with `contracts.tools`; install with `openclaw plugins install <spec>`; optional tools need `tools.allow`. https://docs.openclaw.ai/plugins/building-plugins
- MCP in OpenClaw (outbound client): `openclaw mcp add`, `mcp.servers` config, stdio or streamable-http. https://docs.openclaw.ai/tools/mcp
```bash
openclaw mcp add docs --url https://mcp.example.com/mcp --transport streamable-http --include 'search,read_*'
openclaw mcp doctor docs --probe
```
- NemoClaw-managed MCP: only HTTPS Streamable HTTP, no stdio; loopback, `host.openshell.internal`, `host.docker.internal`, `host.containers.internal` are rejected; private hosts need `--trusted-private-host` and an HTTPS reverse proxy on a private IP; requires OpenShell 0.0.116 pinned. https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/manage-sandboxes/mcp-servers/add-an-mcp-server.md ; https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/manage-sandboxes/mcp-servers/about-managed-mcp-servers.md
```bash
nemoclaw my-sandbox mcp add local-tools --url https://mcp-host.corp.example/mcp --env LOCAL_MCP_TOKEN --trusted-private-host mcp-host.corp.example
nemoclaw my-sandbox mcp status local-tools --json
```
  This is heavy for a local simulation (needs TLS cert matching hostname and private IP).
- Key warning: "the sandbox shell's `curl` is denied by policy" in NemoClaw (same add-an-mcp-server page). So a SKILL.md that tells the agent to run `curl` will be blocked unless a policy grants `/usr/bin/curl` (or the real binary) to the endpoint.

## 5. OpenShell security model

- Three rule categories filesystem, network, process; kernel-level enforcement; every connection policy-checked before leaving the sandbox; credentials injected only to approved endpoints. https://github.com/NVIDIA/OpenShell
- Policy file YAML, `version: 1`, sections `filesystem_policy`, `landlock`, `process` (static, fixed at sandbox start) and `network_policies`, `network_middlewares` (dynamic, change at runtime). https://docs.nvidia.com/openshell/latest/how-it-works/policies/overview
- Network schema example (condensed from docs): https://docs.nvidia.com/openshell/latest/how-it-works/policies/schema
```yaml
network_policies:
  example_api:
    name: example_api
    endpoints:
      - host: api.example.com
        port: 443
        protocol: rest
        enforcement: enforce   # enforce or audit (default audit)
        access: read-only
    binaries:
      - path: /usr/bin/curl
```
- Policy is per binary + endpoint: "Each named rule allows its listed binaries to reach its listed endpoints"; use the interpreter for scripts, real path not symlink. Same schema page. NemoClaw adds binary identity: reads `/proc/<pid>/exe`, hashes binaries, mismatch denies. https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/security/best-practices
- NemoClaw baseline: deny-by-default network; RW only `/sandbox`, `/tmp`, `/dev/null`, `/dev/pts`; RO system paths; baseline file `nemoclaw-blueprint/policies/openclaw-sandbox.yaml`. https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/reference/network-policies
- Tiers: Restricted, Balanced (default), Open, Personal (`personal-open-internet`, ports 80/443 to public and private ranges, no inspection). Same page.
- Hard blocks: loopback, link-local, unspecified (incl. 169.254.169.254) never authorized; `allowed_ips` needed for wildcard/hostless private targets. Schema page.
- Host-service access, what docs say:
  - Schema page: "A rule for `host.openshell.internal` can still reach services on the gateway host." (only mention).
  - NemoClaw custom presets: user presets cannot declare `allowed_ips`; "The only exception is the `host.openshell.internal` bridge endpoint for explicit sandbox-to-host access." https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/network-policy/configure-policies/create-custom-policy-presets.md
  - NemoClaw policy page: "Do not rely on `host.docker.internal` as a general host-service path because it bypasses the OpenShell policy path and may not be reachable." Advises exposing the service "on a host IP that the OpenShell gateway can reach." https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/network-policy/customize-network-policy.md
  - UNVERIFIED (INFERENCE): a custom preset with `host: host.openshell.internal`, the listed port, and binary `/usr/bin/curl` (confirm exact path via `openshell term` / `nemoclaw <n> exec -- which curl`). No official end-to-end example exists in the docs I read; needs a test on the Mac. Docker Desktop on macOS may also affect reachability (UNCERTAIN).
- Apply a custom preset (verbatim from create-custom-policy-presets page):
```bash
nemoclaw my-assistant policy add --from-file ./presets/my-service-api.yaml --dry-run
nemoclaw my-assistant policy add --from-file ./presets/my-service-api.yaml --yes
nemoclaw my-assistant policy list
nemoclaw my-assistant policy remove my-service-api --yes
```
  Preset format: top-level `preset:` (name, description) and `network_policies:` with `endpoints` (host, port, protocol, enforcement, rules) and `binaries`. (I could not obtain the full YAML verbatim; read that page before writing one.)
- Live OpenShell edits (network_policies only, no restart): https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/reference/network-policies ; https://docs.nvidia.com/openshell/latest/how-it-works/policies/manage-policies
```bash
openshell policy update <sandbox-name> --add-endpoint api.example.com:443:read-only:rest:enforce
openshell policy update my-sandbox --rule-name github_readonly --binary /usr/bin/curl --add-endpoint api.github.com:443:read-only:rest:enforce --wait
openshell policy set my-sandbox --policy policy.yaml --wait
openshell policy list my-sandbox
```
- Approving egress: blocked request appears in TUI. https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/network-policy/approve-network-requests.md
```bash
openshell term     # r focus Network Rules, Enter inspect, a approve (session), x reject, A approve all
```
  Approvals last for the sandbox instance only; no CLI approve command documented.
- Filesystem/process changes need sandbox recreation (manage-policies page). Process isolation: network namespace, seccomp, Landlock (ABI v3+, Linux 6.2+ inside the Docker VM). Support-matrix and best-practices pages.
- Known weaknesses: agent, supervisor, gateway share a UID in the OpenShell-managed topology; agent can edit its own config; treat OpenShell policy as the boundary. Best-practices page.

## 6. Single non-interactive agent turn

Official NemoClaw wrapper (runs `openclaw agent ...` inside the sandbox): https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/reference/commands
```bash
nemoclaw my-assistant agent --agent main -m "Summarise README.md"
nemoclaw my-assistant agent --session-id review-42 -m "Any new findings?"
nemoclaw my-assistant agent --session-key intake-42 --json -m 'ping'
```
- OpenClaw needs a target selector (`--agent`, `--session-id`, `--session-key`, or `--to`) else exit 2. Non-JSON output is captured and replayed; 64 MiB cap; exit 0 with no output becomes exit 1; Ctrl+C 130, SIGTERM 143. With `--json`, exits 1 on incomplete-turn metadata. `--timeout <s>` is passed through. `--message-file` reads a file or stdin (`-`), stdin capped at 4 MiB. Same page.
- Underlying OpenClaw flags: `-m/--message`, `--message-file`, `--agent`, `--session-key`, `--session-id`, `--model`, `--thinking`, `--timeout` (default 600), `--json` (JSON with reply `payloads` and `meta`), `--local`, `--deliver`. Example `openclaw agent --agent ops --message-file ./task.md`. https://docs.openclaw.ai/cli/agent
- Generic exec: https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/reference/commands
```bash
nemoclaw my-assistant exec -- openclaw agent --agent main -m "What is 2+2?"
nemoclaw <name> exec [--workdir <dir>] [--tty|--no-tty] [--timeout <s>] [--stdin|--no-stdin] -- <cmd> [args...]
```
  Raw OpenShell form: `openshell sandbox exec -n my-sandbox -- ls -la /workspace` (exit code passed back; stdin cap 4 MiB; `--timeout`). https://docs.nvidia.com/openshell/latest/how-it-works/sandboxes/overview
- Gateway HTTP: OpenClaw has an OpenAI-compatible `POST /v1/chat/completions`, "disabled by default", enable `gateway.http.endpoints.chatCompletions.enabled=true`; `model` is `openclaw/<agentId>`; bearer token auth; session via `x-openclaw-session-key`; treat as "full operator access". Default gateway at `127.0.0.1:18789`. https://docs.openclaw.ai/gateway/openai-http-api . Whether NemoClaw forwards this port for scripts is UNVERIFIED (docs show only dashboard port 18789 via SSH tunnel). For a script, `nemoclaw <n> agent --json` is the documented path.

## 7. Latency and limitations

- No official latency figure exists. Only: default per-request inference timeout `NEMOCLAW_AGENT_TIMEOUT` = 600 s (raise before `nemoclaw onboard`, e.g. `export NEMOCLAW_AGENT_TIMEOUT=1800`). https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/inference/manage-inference/configure-inference-timeouts.md . Each turn pays for sandbox exec startup, model latency, and tool calls; budget seconds to tens of seconds (INFERENCE, not from docs; measure).
- Limitations: alpha/early preview; maintainers respond "best-effort"; single trusted operator; macOS "tested with limitations"; releases are frequent (v0.0.144 on 2026-11-13) so pinned versions are advisable; managed MCP requires OpenShell 0.0.116 exactly. Sources: https://github.com/NVIDIA/NemoClaw ; release notes page; MCP pages above.
- Sandbox must be `Ready`/`Running` or `agent` exits 1. Commands page.

## 8. Logging and audit evidence

- OpenShell emits OCSF events (network/HTTP policy decisions, process lifecycle, SSH, config changes). Always-on shorthand logs; JSONL optional; OTLP optional. https://docs.nvidia.com/openshell/latest/observability/overview
  Example denial line: `[1791996125.789] [sandbox] [OCSF ] [ocsf] NET:OPEN [MED] DENIED /usr/bin/curl(2187) -> github.com:443 [reason:transparent_tcp_policy_denied]`
```bash
openshell logs <sandbox> --source sandbox
openshell settings set --global --key ocsf_json_enabled --value true
```
  JSONL at `/var/log/openshell-ocsf.YYYY-MM-DD.jsonl` in the supervisor filesystem, daily rotation, last 3 kept. https://docs.nvidia.com/openshell/latest/observability/accessing-logs
- NemoClaw: `nemoclaw <name> logs [--follow] [--tail N] [--since 5m]` merges gateway output and OpenShell audit events (with `--since`, only OpenShell logs). If NemoClaw cannot enable OpenShell audit logs, "policy-denial events can be missing" (opt-out `NEMOCLAW_NO_AUTO_AUDIT_LOGS=1`). Commands page.
- Agent transcripts: `<session-id>.jsonl` (messages, tool calls and results, token usage, cost) and `.trajectory.jsonl`; export with `nemoclaw <name> sessions list` and `nemoclaw <name> sessions export <key>` (files 0600; may contain sensitive data). https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/monitoring/monitor-sandbox-activity.md
- Policy revision history: `openshell policy list my-sandbox` (manage-policies page). `nemoclaw <n> policy get` exports current policy.
- Caveat: the agent shares a UID with supervisor in the managed topology and can modify its own config, so in-sandbox logs are weaker evidence than OpenShell/gateway-side OCSF (best-practices page). Pair with host-side logging of every directive in the simulator.
- Telemetry sent to NVIDIA is not an audit trail; disable with `NEMOCLAW_DISABLE_TELEMETRY=1`.

## Practical design notes (INFERENCE, not from docs)

- Simplest, documented-only integration: no sandbox-to-host networking. The host simulator builds a telemetry summary, passes it in the message (`-m` or `--message-file -` via stdin), calls `nemoclaw <name> agent --agent main --json`, parses the reply for a JSON directive, and validates it in the simulator. This keeps the agent's tool API as "text in, directive out" and the sandbox policy at restrictive.
- If the agent must pull telemetry itself: custom preset for `host.openshell.internal:<port>` + curl binary (unverified, test first), or `openshell sandbox upload`/`download` for files.

## Uncertainties and doc contradictions

1. Colima vs Docker Desktop: NemoClaw lists both; OpenShell matrix lists Docker Desktop only.
2. `host.docker.internal`: NemoClaw says avoid; OpenShell schema docs name `host.openshell.internal` as the host bridge. No complete worked example.
3. Session storage format differs between OpenClaw docs (sqlite) and NemoClaw docs (jsonl files).
4. M4-specific support, build.nvidia.com key origin, and exact latency are not documented.
5. Some YAML (custom preset full example, OpenShell policy advisor) was summarised by the fetch tool rather than copied verbatim.

## BibTeX

```bibtex
@misc{nvidia_nemoclaw_docs,
  title = {NVIDIA NemoClaw Documentation},
  author = {{NVIDIA}},
  url = {https://docs.nvidia.com/nemoclaw/latest/},
  urldate = {2026-11-17}
}
@misc{nvidia_nemoclaw_repo,
  title = {NemoClaw},
  author = {{NVIDIA}},
  url = {https://github.com/NVIDIA/NemoClaw},
  urldate = {2026-11-17}
}
@misc{nvidia_nemoclaw_commands,
  title = {NemoClaw CLI Commands Reference},
  author = {{NVIDIA}},
  url = {https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/reference/commands},
  urldate = {2026-11-17}
}
@misc{nvidia_nemoclaw_prereq,
  title = {NemoClaw Prerequisites},
  author = {{NVIDIA}},
  url = {https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/get-started/prerequisites},
  urldate = {2026-11-17}
}
@misc{nvidia_nemoclaw_quickstart,
  title = {NemoClaw Quickstart (OpenClaw)},
  author = {{NVIDIA}},
  url = {https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/get-started/quickstart},
  urldate = {2026-11-17}
}
@misc{nvidia_nemoclaw_security,
  title = {NemoClaw Security Best Practices},
  author = {{NVIDIA}},
  url = {https://docs.nvidia.com/nemoclaw/latest/user-guide/openclaw/security/best-practices},
  urldate = {2026-11-17}
}
@misc{nvidia_openshell,
  title = {OpenShell},
  author = {{NVIDIA}},
  url = {https://github.com/NVIDIA/OpenShell},
  urldate = {2026-11-17}
}
@misc{nvidia_openshell_docs,
  title = {NVIDIA OpenShell Documentation},
  author = {{NVIDIA}},
  url = {https://docs.nvidia.com/openshell/latest/},
  urldate = {2026-11-17}
}
@misc{nvidia_openshell_policy_schema,
  title = {OpenShell Policy Schema Reference},
  author = {{NVIDIA}},
  url = {https://docs.nvidia.com/openshell/latest/how-it-works/policies/schema},
  urldate = {2026-11-17}
}
@misc{nvidia_openshell_observability,
  title = {OpenShell Observability Overview},
  author = {{NVIDIA}},
  url = {https://docs.nvidia.com/openshell/latest/observability/overview},
  urldate = {2026-11-17}
}
@misc{openclaw_repo,
  title = {OpenClaw},
  author = {{OpenClaw contributors}},
  url = {https://github.com/openclaw/openclaw},
  urldate = {2026-11-17}
}
@misc{openclaw_docs,
  title = {OpenClaw Documentation},
  author = {{OpenClaw contributors}},
  url = {https://docs.openclaw.ai},
  urldate = {2026-11-17}
}
@misc{openclaw_cli_agent,
  title = {openclaw agent CLI reference},
  author = {{OpenClaw contributors}},
  url = {https://docs.openclaw.ai/cli/agent},
  urldate = {2026-11-17}
}
@misc{openclaw_skills,
  title = {OpenClaw Skills},
  author = {{OpenClaw contributors}},
  url = {https://docs.openclaw.ai/tools/skills},
  urldate = {2026-11-17}
}
@misc{openclaw_openai_http,
  title = {OpenClaw OpenAI-compatible HTTP API},
  author = {{OpenClaw contributors}},
  url = {https://docs.openclaw.ai/gateway/openai-http-api},
  urldate = {2026-11-17}
}
```
