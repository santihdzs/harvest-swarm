#!/bin/sh
# remainder of the training queue (ppo_attn already running when this starts)
cd "$(dirname "$0")/.."
L=results/logs
T="uv run python -u -m harvest_swarm.learn.train"
while pgrep -f "learn.train ppo --name ppo_attn" >/dev/null; do sleep 15; done
$T ppo --name dagger_ppo --init dagger_attn --iters 20 --episodes 18 --lr 1e-4 --workers 9 > $L/dagger_ppo.log 2>&1
uv run python -u -m harvest_swarm.hh.gphh --pop 40 --gens 12 --episodes 8 --workers 9 > $L/gphh.log 2>&1
for t in time distance collision idle fuel soil labour crop; do
  $T ppo --name ablate_$t --drop-term $t --iters 25 --episodes 18 --workers 9 > $L/ablate_$t.log 2>&1
done
$T dagger --name dagger_mlp --attention 0 --iters 3 --episodes 27 --epochs 40 --workers 9 > $L/dagger_mlp.log 2>&1
echo done > $L/train_queue.done
