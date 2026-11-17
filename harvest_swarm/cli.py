"""command line entry point: `uv run harvest-swarm <command>`.

  run        one simulation, optional full telemetry + unity replay
  serve      live websocket bridge for unity
  reproduce  every experiment, table and figure (scripts/reproduce.py)
"""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from .config import ROOT, config_hash, load_config
from .ontology import ONTOLOGY
from .sim.engine import Simulation
from .telemetry.frames import replay_document
from .telemetry.schema import SCHEMA_VERSION


def cmd_run(a) -> dict:
    from .decision.dispatch import make_policy
    cfg = load_config(a.config)
    sim = Simulation(cfg, seed=a.seed, record=a.record)
    kw = {"model": a.model} if a.model else {}
    policy = make_policy(a.policy, cfg, **kw)
    if a.supervisor:
        from .supervisor.runner import run_supervised
        res = run_supervised(sim, policy, a.supervisor)
    else:
        res = sim.run(policy)
    res.pop("weights", None)
    print(json.dumps({k: v for k, v in res.items() if not isinstance(v, (dict, list))}, indent=1, default=float))
    if a.out:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        manifest = {"schema_version": SCHEMA_VERSION, "config": a.config, "config_hash": config_hash(cfg),
                    "seed": a.seed, "policy": a.policy, "supervisor": a.supervisor, "ontology": ONTOLOGY,
                    "summary": res, "resolved_config": cfg}
        (out / "manifest.json").write_text(json.dumps(manifest, indent=1, default=float))
        (out / "accountability.jsonl").write_text(
            "\n".join(json.dumps(r.to_json(), default=str) for r in sim.accountability) + "\n")
        if a.record:
            (out / "telemetry.jsonl").write_text("\n".join(json.dumps(r) for r in sim.records) + "\n")
            (out / "replay.json").write_text(json.dumps(replay_document(sim, res), separators=(",", ":")))
        print(f"wrote {out}")
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(prog="harvest-swarm")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--config", default="base.yaml")
    r.add_argument("--seed", type=int, default=0)
    r.add_argument("--policy", default="auction")
    r.add_argument("--model", default=None, help="model name for learned policies")
    r.add_argument("--supervisor", default=None, help="rule | llm | none")
    r.add_argument("--record", action="store_true")
    r.add_argument("--out", default=None)
    s = sub.add_parser("serve")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8765)
    sub.add_parser("reproduce")
    a = ap.parse_args(argv)
    if a.cmd == "run":
        cmd_run(a)
    elif a.cmd == "serve":
        from .bridge.server import serve
        serve(a.host, a.port)
    else:
        import runpy
        runpy.run_path(str(ROOT / "scripts" / "reproduce.py"), run_name="__main__")


if __name__ == "__main__":
    main()
