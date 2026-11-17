"""configuration loading and derived physical parameters.

every number used by the simulation comes from a yaml file under configs/.
configs may `extends:` a parent file; children deep-merge over parents.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = ROOT / "configs"


def deep_merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def _resolve(path: str | Path) -> Path:
    p = Path(path)
    if p.exists():
        return p
    q = CONFIG_DIR / p
    if q.exists():
        return q
    raise FileNotFoundError(f"config not found: {path}")


def load_config(path: str | Path = "base.yaml", overrides: dict | None = None) -> dict:
    p = _resolve(path)
    data = yaml.safe_load(p.read_text()) or {}
    parent = data.pop("extends", None)
    if parent:
        data = deep_merge(load_config(p.parent / parent), data)
    if overrides:
        data = deep_merge(data, overrides)
    return data


def config_hash(cfg: dict) -> str:
    return hashlib.sha256(json.dumps(cfg, sort_keys=True, default=str).encode()).hexdigest()[:12]


def set_path(cfg: dict, dotted: str, value) -> dict:
    """return a copy of cfg with cfg[a][b][c] = value for dotted 'a.b.c'."""
    out = copy.deepcopy(cfg)
    node = out
    keys = dotted.split(".")
    for k in keys[:-1]:
        node = node.setdefault(k, {})
    node[keys[-1]] = value
    return out


@dataclass(frozen=True)
class MachineParams:
    """per-class physical parameters converted to simulation units (ticks, kg)."""
    capacity_kg: float
    unload_kg_tick: float
    ticks_per_cell_work: int     # harvesting a crop cell
    ticks_per_cell_move: int     # driving over stubble or bare ground
    fuel_tank_l: float
    fuel_l_tick: dict            # keyed by activity: work, move, idle, road
    ownership_mxn_h: float
    price_usd: float


@dataclass(frozen=True)
class Params:
    """everything the engine needs, derived once from the raw config."""
    dt_s: float
    cell_m: float
    max_ticks: int
    start_hour: float
    harvester: MachineParams
    cart: MachineParams
    road_ticks_per_m: float
    silo_unload_kg_tick: float
    density_kg_l: float
    refuel_ticks: int
    fuel_reserve_frac: float
    crew_change_ticks: int
    trample_loss_frac: float
    crop_cell_cost: float        # planner cost multiplier for driving on standing crop
    replan_ticks: int
    wait_ticks: int
    window: int
    raw: dict

    def ticks(self, seconds: float) -> int:
        return max(1, math.ceil(seconds / self.dt_s))

    def hours(self, ticks: float) -> float:
        return ticks * self.dt_s / 3600.0


def derive(cfg: dict) -> Params:
    sim, mach, grain = cfg["sim"], cfg["machines"], cfg["grain"]
    dt = float(sim["dt_s"])
    cell = float(cfg["field"]["cell_size_m"])
    rho = float(grain["bulk_density_kg_m3"]) / 1000.0  # kg per litre

    def per_cell(speed_kmh: float) -> int:
        # nearest whole tick; the effective speed is reported in docs/parameters.md
        return max(1, round(cell / (speed_kmh / 3.6) / dt))

    def fuel(rates: dict) -> dict:
        return {k: float(v) * dt / 3600.0 for k, v in rates.items()}

    h, c = mach["harvester"], mach["cart"]
    fx = float(cfg["economics"]["usd_mxn"])

    def ownership(m: dict) -> float:
        return m["price_usd"] * fx * float(mach["ownership_frac_per_year"]) / float(m["annual_hours"])
    harvester = MachineParams(
        capacity_kg=h["tank_l"] * rho,
        unload_kg_tick=h["unload_l_s"] * rho * dt,
        ticks_per_cell_work=per_cell(h["harvest_speed_kmh"]),
        ticks_per_cell_move=per_cell(h["field_speed_kmh"]),
        fuel_tank_l=h["fuel_tank_l"],
        fuel_l_tick=fuel(h["fuel_l_h"]),
        ownership_mxn_h=ownership(h),
        price_usd=h["price_usd"],
    )
    cart = MachineParams(
        capacity_kg=c["capacity_l"] * rho,
        unload_kg_tick=c["unload_l_s"] * rho * dt,
        ticks_per_cell_work=per_cell(c["field_speed_kmh"]),
        ticks_per_cell_move=per_cell(c["field_speed_kmh"]),
        fuel_tank_l=c["fuel_tank_l"],
        fuel_l_tick=fuel(c["fuel_l_h"]),
        ownership_mxn_h=ownership(c),
        price_usd=c["price_usd"],
    )
    return Params(
        dt_s=dt,
        cell_m=cell,
        max_ticks=int(sim["max_hours"] * 3600 / dt),
        start_hour=float(sim["start_hour"]),
        harvester=harvester,
        cart=cart,
        road_ticks_per_m=1.0 / (c["road_speed_kmh"] / 3.6) / dt,
        silo_unload_kg_tick=c["unload_l_s"] * rho * dt,
        density_kg_l=rho,
        refuel_ticks=max(1, round(sim["refuel_min"] * 60 / dt)),
        fuel_reserve_frac=float(sim["fuel_reserve_frac"]),
        crew_change_ticks=max(1, round(cfg["labor"]["crew_change_min"] * 60 / dt)),
        trample_loss_frac=float(cfg["crop"]["trample_loss_frac"]),
        crop_cell_cost=float(cfg["planning"]["crop_cell_cost"]),
        replan_ticks=int(cfg["planning"]["replan_ticks"]),
        wait_ticks=int(cfg["planning"]["wait_ticks"]),
        window=int(cfg["planning"]["window"]),
        raw=cfg,
    )
