#!/bin/sh
# replays bundled with the unity build: a default run and a split-screen pair on the same seed.
# usage: scripts/make_replays.sh [learned_model]
set -e
cd "$(dirname "$0")/.."
M=${1:-dagger_resid}
D=unity/HarvestSwarm/Assets/StreamingAssets/replays
mkdir -p "$D"
run() { uv run harvest-swarm run --config "$1" --seed "$2" --policy "$3" ${4:+--model $4} --record --out "results/demo/$5" > /dev/null; cp "results/demo/$5/replay.json" "$D/$6"; }
run scenarios/train_tight.yaml 10001 learned "$M" tight_learned default.json
run scenarios/train_tight.yaml 10000 nearest "" tight_nearest split_a.json
run scenarios/train_tight.yaml 10000 learned "$M" tight_learned_split split_b.json
ls -la "$D"
