"""run metrics and the objective J.

J = l_T T + l_D D + l_C N_coll + l_W W_idle + l_E E_fuel + l_S N_double + C_labour + C_crop

every weight is a price in mxn, so J is the cost of the harvest in pesos and
each term is comparable. docs/model.md justifies each weight and its source.
"""
from __future__ import annotations

import numpy as np

from ..sim import labor
from ..world.field import CellKind

TERMS = ["time", "distance", "collision", "idle", "fuel", "soil", "labour", "crop"]


def weights(sim) -> dict:
    cfg, p = sim.cfg, sim.p
    cost, eco, mach = cfg["cost"], cfg["economics"], cfg["machines"]
    nh, nc = len(sim.harvesters), len(sim.carts)
    fx = float(eco["usd_mxn"])

    def auto(key, value):
        v = cost.get(key, "auto")
        return value if v in (None, "auto") else float(v)

    wheat_kg = float(cfg["grain"]["price_mxn_t"]) / 1000.0
    cell_kg = float(np.mean(sim.field.yield_kg[sim.field.yield_kg > 0])) if np.any(sim.field.yield_kg > 0) \
        else sim.initial_kg / max(1, np.count_nonzero(sim.field.kind != CellKind.OBSTACLE))
    repair_h = mach["cart"]["price_usd"] * fx * float(mach["repair_frac_life"]) / float(mach["life_hours"])
    return {
        "time": auto("time_mxn_h", nh * p.harvester.ownership_mxn_h + nc * p.cart.ownership_mxn_h),
        "distance": auto("distance_mxn_km", repair_h / mach["cart"]["field_speed_kmh"]),
        "collision": float(cost["collision_mxn"]),
        "idle": auto("idle_mxn_h", float(eco["harvester_rental_usd_h"]) * fx),
        "fuel": float(eco["diesel_mxn_l"]),
        "soil": auto("double_pass_mxn", cell_kg * wheat_kg * float(cfg["soil"]["compaction_yield_loss"])
                     * float(cfg["soil"]["extra_pass_share"]) * float(cfg["soil"]["track_frac"])),
        "labour": 1.0,
        "crop": wheat_kg,
    }


def operator_pay(sim) -> tuple[float, list[dict]]:
    lab = sim.cfg["labor"]
    wage = float(lab["daily_wage_mxn"])
    shifts = list(sim.m["operator_shifts"])
    for a in sim.agents:
        op = a.operators[-1]
        if op.worked_ticks > 0:
            shifts.append(sim._shift_record(a, op))
    out = [dict(s, **labor.shift_pay(s["start_h"], s["worked_h"], s["night_h"], wage, lab)) for s in shifts]
    return float(sum(s["pay_mxn"] for s in out)), out


def raw_metrics(sim) -> dict:
    f, p = sim.field, sim.p
    end_tick = sim.m["completion_tick"] if sim.m["completion_tick"] is not None else sim.t
    passes = f.passes.copy()
    passes[f.gate] = 0
    remaining = float(f.yield_kg[f.kind == CellKind.CROP].sum())
    on_board = sum(a.load_kg for a in sim.agents)
    labour_mxn, shifts = operator_pay(sim)
    field_km = sum(a.dist_cells for a in sim.agents) * f.cell_m / 1000.0
    road_km = sum(a.road_m for a in sim.agents) / 1000.0
    own = {"h": p.harvester.ownership_mxn_h, "c": p.cart.ownership_mxn_h}
    machine_cost = sum((own["h"] if a.kind == "harvester" else own["c"]) * p.hours(max(0, end_tick - a.joined_tick))
                       for a in sim.agents)
    return {
        "machine_time_mxn": machine_cost,
        "completed": bool(sim.done),
        "T_h": p.hours(end_tick),
        "D_km": field_km + road_km,
        "D_field_km": field_km,
        "D_road_km": road_km,
        "D_cart_field_km": sum(c.dist_cells for c in sim.carts) * f.cell_m / 1000.0,
        "N_collision": int(sim.m["collisions"]),
        "W_idle_h": p.hours(sum(h.idle_ticks for h in sim.harvesters)),
        "cart_idle_h": p.hours(sim.m["cart_idle_ticks"]),
        "downtime_h": p.hours(sim.m["downtime_ticks"]),
        "E_fuel_l": sum(a.fuel_used_l for a in sim.agents),
        "N_double": int(np.maximum(passes - 1, 0).sum()),
        "compacted_cells": int(np.count_nonzero(passes >= 2)),
        "labour_mxn": labour_mxn,
        "operators": len(shifts),
        "crew_changes": int(sim.m["crew_changes"]),
        "trampled_kg": float(sim.m["trampled_kg"]),
        "unharvested_kg": remaining,
        "undelivered_kg": float(on_board),
        "delivered_kg": float(sim.m["delivered_kg"]),
        "harvested_kg": float(sum(h.harvested_kg for h in sim.harvesters)),
        "initial_kg": sim.initial_kg,
        "loads": int(sum(c.trips for c in sim.carts)),
        "shield_blocks": int(sim.m["shield_blocks"]),
        "shield_by_rule": dict(sim.m["shield_by_rule"]),
        "lost_commands": int(sim.m["lost_commands"]),
        "refuels": int(sim.m["refuels"]),
        "decisions": int(sim.m["decisions"]),
        "liveness_overrides": int(sim.m.get("liveness_overrides", 0)),
        "coverage": 1.0 - remaining / max(sim.initial_kg, 1e-9),
        "shifts": shifts,
    }


def j_terms(sim, raw: dict | None = None) -> dict:
    raw = raw or raw_metrics(sim)
    w = weights(sim)
    crop_lost = raw["trampled_kg"] + raw["unharvested_kg"] + raw["undelivered_kg"]
    terms = {
        "time": raw["machine_time_mxn"] if "time_mxn_h" not in sim.cfg["cost"] or sim.cfg["cost"]["time_mxn_h"] in (None, "auto")
        else w["time"] * raw["T_h"],
        "distance": w["distance"] * raw["D_km"],
        "collision": w["collision"] * raw["N_collision"],
        "idle": w["idle"] * raw["W_idle_h"],
        "fuel": w["fuel"] * raw["E_fuel_l"],
        "soil": w["soil"] * raw["N_double"],
        "labour": raw["labour_mxn"],
        "crop": w["crop"] * crop_lost,
    }
    terms["J"] = float(sum(terms[k] for k in TERMS))
    return terms


def summarize(sim) -> dict:
    raw = raw_metrics(sim)
    terms = j_terms(sim, raw)
    return {"seed": sim.seed, "policy": sim.policy_name, "field": sim.field.name,
            "harvesters": len(sim.harvesters), "carts": len(sim.carts),
            **{k: v for k, v in raw.items() if k != "shifts"},
            **{f"J_{k}": v for k, v in terms.items() if k != "J"}, "J": terms["J"],
            "weights": weights(sim)}


def live_terms(sim) -> dict:
    """j so far, for the unity hud. same formulas on the partial run."""
    return j_terms(sim)
