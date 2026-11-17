"""coordination demo: hand-built conflict scenarios.

each scenario forces machines into the same cells at the same time and is run
twice: with cooperative space-time a* reservations (window 24) and with plain
a* only (window 0), where the shield alone must keep the rules. both must end
with zero collisions; the difference shows what the reservations buy.

  A  narrow crossing: two carts meet head-on at the only gap in a ditch
  B  gate rush: two loaded carts race for the single gate cell while a third idles on it
  C  unload on the go at a headland turn: a cart follows a moving combine around a lane end
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harvest_swarm.config import load_config, set_path  # noqa: E402
from harvest_swarm.decision.dispatch import make_policy  # noqa: E402
from harvest_swarm.sim.agents import State  # noqa: E402
from harvest_swarm.sim.engine import Action, Simulation  # noqa: E402
from harvest_swarm.telemetry.frames import replay_document  # noqa: E402
from harvest_swarm.world.maps import from_layout  # noqa: E402

OUT = ROOT / "results" / "conflicts"

SCENARIOS = {
    "A_narrow_crossing": """
_____________
_____________
______..._____
######_######
_____________
S____________
""",
    "B_gate_rush": """
,,,,,,,,,,,,
,,,,,,,,,,,,
S,,,,,,,,,,,
,,,,,,,,,,,,
,,,,,,......
""",
    "C_headland_follow": """
,,,,,,,,,,,,
,..........,
,..........,
,..........,
S,,,,,,,,,,,
""",
}


class Scripted:
    """issues the scripted actions once, then behaves like the auction."""
    name = "scripted"

    def __init__(self, cfg, plan):
        self.plan = dict(plan)
        self.base = make_policy("auction", cfg)

    def decide(self, sim, c):
        if c.id in self.plan:
            return self.plan.pop(c.id)
        return Action("wait") if sim.t < 400 else self.base.decide(sim, c)


def setup(name: str, window: int):
    cfg = load_config("base.yaml", {"fleet": {"harvesters": 1, "carts": 3 if name != "C_headland_follow" else 1},
                                    "planning": {"window": window}})
    f = from_layout(SCENARIOS[name], cell_m=12.2, road_m=300, yield_t_ha=6.33, name=name)
    sim = Simulation(cfg, seed=0, field=f, record=True)
    H = sim.harvesters[0]
    C = sim.carts
    plan = {}
    if name == "A_narrow_crossing":
        # c0 below the ditch must reach the combine above; c1 above, loaded, must reach the gate below
        C[0].pos = f.idx(4, 9)
        C[1].pos, C[1].load_kg = f.idx(1, 6), 25000.0
        C[2].pos = f.idx(5, 12)
        plan = {"C0": Action("serve", "H0"), "C1": Action("silo"), "C2": Action("wait")}
    elif name == "B_gate_rush":
        C[0].pos, C[0].load_kg = f.idx(1, 1), 28000.0
        C[1].pos, C[1].load_kg = f.idx(3, 1), 28000.0
        C[2].pos = f.gate                       # idle on the gate: must clear it
        plan = {"C0": Action("silo"), "C1": Action("silo"), "C2": Action("wait")}
    else:
        H.load_kg = 7000.0
        C[0].pos = f.idx(0, 4)
        plan = {"C0": Action("serve", "H0")}
    sim.occ = {a.pos: a.id for a in sim.agents if a.pos >= 0}
    return cfg, sim, plan


def main() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    report = {}
    for name in SCENARIOS:
        for window in (24, 0):
            cfg, sim, plan = setup(name, window)
            res = sim.run(Scripted(cfg, plan), max_ticks=700)
            key = f"{name}/{'reserved' if window else 'shield_only'}"
            waits = sum(1 for r in sim.accountability if r.kind == "safety_block")
            report[key] = {"collisions": res["N_collision"], "shield_blocks": res["shield_blocks"],
                           "shield_by_rule": res["shield_by_rule"], "safety_records": waits,
                           "ticks": sim.t, "delivered_kg": res["delivered_kg"],
                           "transferred": any(c.load_kg > 0 or c.delivered_kg > 0 for c in sim.carts)}
            if window:
                d = OUT / name
                d.mkdir(exist_ok=True)
                (d / "replay.json").write_text(json.dumps(replay_document(sim, res), separators=(",", ":")))
                (d / "accountability.jsonl").write_text(
                    "\n".join(json.dumps(r.to_json(), default=str) for r in sim.accountability) + "\n")
                (d / "positions.json").write_text(json.dumps(
                    [{"tick": r["tick"], "agent": r["agent"], "cell": r["pose"]["cell"]} for r in sim.records]))
            assert res["N_collision"] == 0, key
    (OUT / "report.json").write_text(json.dumps(report, indent=2))
    for k, v in report.items():
        print(f"{k:40s} collisions={v['collisions']} blocks={v['shield_blocks']} {v['shield_by_rule']} ticks={v['ticks']}")
    return report


if __name__ == "__main__":
    main()
