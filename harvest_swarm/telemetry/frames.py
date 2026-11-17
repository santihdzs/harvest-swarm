"""frames: what unity draws. the live bridge and the json replay use the same
frame schema (docs/interface-contract.md)."""
from __future__ import annotations

from ..sim.agents import CombineHarvester
from ..telemetry.metrics import TERMS, j_terms
from ..world.field import CellKind
from .schema import SCHEMA_VERSION, seal


def agent_view(sim, a) -> dict:
    f = sim.field
    r, c = f.rc(a.pos) if a.pos >= 0 else (-1, -1)
    d = {"id": a.id, "cls": type(a).__name__, "cell": a.pos, "row": r, "col": c, "heading": a.heading,
         "state": a.state.value, "load": round(a.load_kg, 1), "cap": round(a.capacity_kg, 1),
         "fuel": round(a.fuel_l, 1), "fuel_cap": a.fuel_tank_l, "intent": a.intent,
         "target": a.target, "idle_h": round(sim.p.hours(a.idle_ticks), 3)}
    if isinstance(a, CombineHarvester):
        d["server"] = a.server
        d["progress"] = round(a.route_i / max(1, len(a.route)), 4)
    else:
        d["task"] = a.task
        d["serve"] = a.serve
        d["trips"] = a.trips
        d["phase"] = a.off_phase
    return d


def live_metrics(sim) -> dict:
    t = j_terms(sim)
    if not sim.done:
        # mid-run, standing and on-board grain is pending work, not loss
        t["crop"] = sim.m["trampled_kg"] * float(sim.cfg["grain"]["price_mxn_t"]) / 1000.0
        t["J"] = sum(t[k] for k in TERMS)
    m = {f"J_{k}": round(t[k], 1) for k in TERMS}
    m["J"] = round(t["J"], 1)
    f = sim.field
    m["coverage"] = round(1.0 - f.crop_remaining() / max(1, sim.n_crop0), 4)
    m["delivered_t"] = round(sim.m["delivered_kg"] / 1000, 2)
    m["collisions"] = sim.m["collisions"]
    m["double_passes"] = int(((f.passes > 1) * (f.passes - 1)).sum())
    m["idle_h"] = round(sim.p.hours(sum(h.idle_ticks for h in sim.harvesters)), 3)
    m["fuel_l"] = round(sum(a.fuel_used_l for a in sim.agents), 1)
    return m


def frame(sim, cells: list, with_metrics: bool) -> dict:
    fr = {"v": SCHEMA_VERSION, "type": "frame", "seq": sim.t, "tick": sim.t, "sim_s": sim.t * sim.p.dt_s,
          "hour": round(sim.hour_of_day(), 4), "night": sim.is_night(),
          "agents": [agent_view(sim, a) for a in sim.agents], "cells": cells}
    if with_metrics:
        fr["metrics"] = live_metrics(sim)
    return seal(fr)


def field_header(sim) -> dict:
    f = sim.field
    return {"v": SCHEMA_VERSION, "type": "field", "name": f.name, "rows": f.rows, "cols": f.cols,
            "cell_m": f.cell_m, "gate": f.gate, "road_m": f.road_m, "dt_s": sim.p.dt_s,
            "start_hour": sim.p.start_hour, "kinds": sim.initial_kind.tolist(),
            "yield_kg": [round(float(y), 1) for y in sim.initial_yield],
            "zones": [{"r0": int(a), "r1": int(b)} for a, b in sim.zones], "policy": sim.policy_name,
            "kind_names": [k.name for k in CellKind],
            "agents": [{"id": a.id, "cls": type(a).__name__, "cap": a.capacity_kg} for a in sim.agents]}


def replay_document(sim, summary: dict) -> dict:
    return {"v": SCHEMA_VERSION, "type": "replay", "field": field_header(sim),
            "frames": sim.frames, "summary": {k: v for k, v in summary.items() if isinstance(v, (int, float, str))}}
