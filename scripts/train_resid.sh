#!/bin/sh
# residual regret learner on the aggregated dagger dataset, then two dagger rounds of its own
cd "$(dirname "$0")/.."
while [ ! -f results/training/dagger_attn_data.pkl ]; do sleep 20; done
uv run python -u -m harvest_swarm.learn.train resid --name dagger_resid --iters 2 --episodes 18 --epochs 40 --workers 5 --margin 0.3 > results/logs/dagger_resid.log 2>&1
