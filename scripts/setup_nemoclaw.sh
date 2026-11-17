#!/bin/sh
# sets up the nemoclaw / openshell sandbox used by `--supervisor llm`.
# run it yourself: step 3 accepts nvidia's third-party software notice on your behalf.
#   1. docker desktop running with at least 8 gb (16 gb recommended) for its vm
#   2. ollama running locally with a small instruct model (no api key needed)
#   3. nemoclaw installs openshell + openclaw into a sandbox named harvest-supervisor
set -e
MODEL=${SUPERVISOR_MODEL:-qwen2.5:7b-instruct}

docker info >/dev/null 2>&1 || { echo "start docker desktop first (open -a Docker)"; exit 1; }
curl -fsS http://127.0.0.1:11434/api/tags >/dev/null || { echo "start ollama first (ollama serve)"; exit 1; }
ollama pull "$MODEL"

curl -fsSL https://www.nvidia.com/nemoclaw.sh -o /tmp/nemoclaw.sh
echo "review /tmp/nemoclaw.sh, then press enter to install (ctrl-c to stop)"; read _
# the docs list no variable for the model in non-interactive mode: if onboarding
# asks, pick $MODEL; otherwise switch later with `nemoclaw harvest-supervisor` inference settings

NEMOCLAW_NON_INTERACTIVE=1 \
NEMOCLAW_ACCEPT_THIRD_PARTY_SOFTWARE=1 \
NEMOCLAW_AGENT=openclaw \
NEMOCLAW_PROVIDER=ollama \
NEMOCLAW_SANDBOX_NAME=harvest-supervisor \
NEMOCLAW_DISABLE_TELEMETRY=1 \
bash /tmp/nemoclaw.sh

nemoclaw harvest-supervisor status
# smoke test: one scripted turn must return a json directive
echo '{"tool":"noop","args":{},"why":"smoke"} -- reply with exactly this json' | \
  nemoclaw harvest-supervisor agent --agent main --json --timeout 120 --message-file -
# audit trail: openshell ocsf events as json lines
openshell settings set --global --key ocsf_json_enabled --value true || true
echo "ready: uv run harvest-swarm run --config scenarios/disruption.yaml --seed 10000 --supervisor llm --record --out results/demo/nemoclaw"
