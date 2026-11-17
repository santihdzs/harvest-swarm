#!/bin/sh
# build the unity player and capture stills (and optionally a clip) from a replay.
# usage: scripts/unity_shots.sh <replay.json> <out_dir> [clip_frames]
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
UNITY=${UNITY:-/Applications/Unity/Hub/Editor/6000.6.8f1/Unity.app/Contents/MacOS/Unity}
APP="$ROOT/unity/HarvestSwarm/Build/HarvestSwarm.app/Contents/MacOS/harvest-swarm"
if [ "${SKIP_BUILD:-0}" != "1" ]; then
  "$UNITY" -batchmode -quit -projectPath "$ROOT/unity/HarvestSwarm" -executeMethod HarvestSwarm.BuildTools.Build -logFile "$ROOT/results/logs/unity_build.log"
fi
rm -rf "$2"
if [ -n "$3" ]; then
  "$APP" -replay "$1" -clip "$2/clip" -frames "$3" -logFile "$ROOT/results/logs/player.log"
  ffmpeg -y -loglevel error -framerate 30 -i "$2/clip/f%04d.png" -c:v libx264 -pix_fmt yuv420p -crf 20 "$2/clip.mp4"
  rm -rf "$2/clip"
else
  "$APP" -replay "$1" -shots "$2" -logFile "$ROOT/results/logs/player.log"
fi
