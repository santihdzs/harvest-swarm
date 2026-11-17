#!/bin/sh
# full training queue, sequential, logs in results/logs/. about 2 h on 10 cores.
cd "$(dirname "$0")/.."
L=results/logs
T="uv run python -u -m harvest_swarm.learn.train"
$T dagger --name dagger_attn --iters 4 --episodes 27 --epochs 40 --workers 9 > $L/dagger_attn.log 2>&1
uv run python -u -c "from harvest_swarm.hh.selection import train; from harvest_swarm.config import load_config; m=train(load_config(), 'dagger_attn_data.pkl'); print(m['label_share']); print(m['rules'])" > $L/selection_hh.log 2>&1
$T ppo --name ppo_attn --iters 40 --episodes 18 --workers 9 > $L/ppo_attn.log 2>&1
$T ppo --name dagger_ppo --init dagger_attn --iters 25 --episodes 18 --lr 1e-4 --workers 9 > $L/dagger_ppo.log 2>&1
uv run python -u -m harvest_swarm.hh.gphh --pop 40 --gens 15 --episodes 8 --workers 9 > $L/gphh.log 2>&1
for t in time distance collision idle fuel soil labour crop; do
  $T ppo --name ablate_$t --drop-term $t --iters 40 --episodes 18 --workers 9 > $L/ablate_$t.log 2>&1
done
$T dagger --name dagger_mlp --attention 0 --iters 4 --episodes 27 --epochs 40 --workers 9 > $L/dagger_mlp.log 2>&1
echo done > $L/train_queue.done
