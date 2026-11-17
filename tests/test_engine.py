"""engine-level checks: rules hold over whole runs, plus capacity, transfers,
fuel, labour, J, fallback, coverage, planners, maps and determinism."""
import math

import numpy as np
import pytest

from harvest_swarm.config import load_config, set_path
from harvest_swarm.decision.coverage import plan_coverage, route_stats
from harvest_swarm.decision.dispatch import make_policy
from harvest_swarm.decision.paths import astar, st_astar
from harvest_swarm.sim import labor
from harvest_swarm.sim.agents import OFF_GRID, State
from harvest_swarm.sim.engine import Action, Simulation
from harvest_swarm.telemetry import metrics
from harvest_swarm.telemetry.schema import AccountabilityRecord, checksum, command_message, verify
from harvest_swarm.world.field import CellKind
from harvest_swarm.world.maps import build_field, from_layout, load_geojson


@pytest.fixture(scope="module")
def cfg():
    return load_config("starter.yaml", {"fleet": {"harvesters": 2, "carts": 2}})


@pytest.fixture(scope="module")
def recorded(cfg):
    sim = Simulation(cfg, seed=3, record=True)
    res = sim.run(make_policy("auction", cfg))
    return sim, res


def test_run_completes_and_covers_field(recorded):
    sim, res = recorded
    assert res["completed"] and res["coverage"] == pytest.approx(1.0)
    assert res["delivered_kg"] == pytest.approx(res["harvested_kg"], rel=1e-9)


def test_rules_hold_at_every_tick(recorded):
    sim, _ = recorded
    f = sim.field
    by_tick = {}
    for r in sim.records:
        by_tick.setdefault(r["tick"], {})[r["agent"]] = r["pose"]["cell"]
    prev = None
    for t in sorted(by_tick):
        pos = by_tick[t]
        cells = [c for c in pos.values() if c != OFF_GRID]
        assert len(cells) == len(set(cells)), f"shared cell at tick {t}"
        for c in cells:
            assert 0 <= c < f.n and f.kind[c] != CellKind.OBSTACLE
        if prev:
            moves = {(prev[a], pos[a]) for a in pos if a in prev and prev[a] >= 0 and pos[a] >= 0 and prev[a] != pos[a]}
            for s, d in moves:
                assert f.adjacent(s, d)
                assert (d, s) not in moves, f"edge swap at tick {t}"
        prev = pos
    assert sim.m["collisions"] == 0


def test_capacity_never_exceeded(recorded):
    sim, _ = recorded
    caps = {a.id: a.capacity_kg for a in sim.agents}
    assert all(r["load_kg"] <= caps[r["agent"]] + 0.1 for r in sim.records)
    assert all(r["load_kg"] >= -0.1 for r in sim.records)


def test_harvester_waits_instead_of_overflowing(cfg):
    sim = Simulation(cfg, seed=0)
    h = sim.harvesters[0]
    h.load_kg = h.capacity_kg - 1.0                   # no room for the next cell
    for c in sim.carts:
        sim.apply(c, Action("wait"), "test")
    for _ in range(5):
        sim.step()
    assert h.state == State.FULL and h.load_kg <= h.capacity_kg


def test_transfer_only_when_adjacent(cfg):
    sim = Simulation(cfg, seed=0)
    h, c = sim.harvesters[0], sim.carts[0]
    h.load_kg = 5000.0
    sim.apply(c, Action("serve", h.id), "test")
    sim.apply(sim.carts[1], Action("wait"), "test")
    while not sim.field.adjacent(c.pos, h.pos):
        load_before = c.load_kg
        sim.step()
        if not sim.field.adjacent(c.pos, h.pos):
            assert c.load_kg == load_before            # no grain moves across a gap
    sim.step()
    assert c.load_kg > 0


def test_fuel_never_negative_and_refuels(cfg):
    low = set_path(cfg, "machines.harvester.fuel_tank_l", 4.0)
    sim = Simulation(low, seed=1, record=True)
    res = sim.run(make_policy("auction", low))
    assert all(r["fuel_l"] >= 0 for r in sim.records)
    assert res["refuels"] > 0


def test_labour_rules():
    lab = load_config()["labor"]
    assert labor.jornada(8.0, lab) == ("diurna", 8.0)
    assert labor.jornada(21.0, lab) == ("nocturna", 7.0)
    assert labor.jornada(15.0, lab) == ("mixta", 7.5)       # 15-23 has 3 h of night
    assert labor.jornada(14.0, lab)[0] == "mixta"
    assert labor.legal_cap_h(8.0, lab) == 11.0
    pay = labor.shift_pay(8.0, 10.0, 0.0, 400.0, lab)
    assert pay["overtime_h"] == 2.0 and pay["pay_mxn"] == pytest.approx(400 + 2 * 50 * 2)
    night = labor.shift_pay(21.0, 7.0, 7.0, 400.0, lab)
    assert night["pay_mxn"] == pytest.approx(400.0)          # same wage, shorter jornada


def test_crew_change_enforced_at_legal_cap(cfg):
    long = set_path(set_path(cfg, "sim.start_hour", 8.0), "labor.overtime_max_h", 0.0)
    long = set_path(long, "labor.day_shift_h", 0.05)          # 3 minute shifts force changes
    sim = Simulation(long, seed=0)
    sim.run(make_policy("auction", long), max_ticks=400)
    assert sim.m["crew_changes"] > 0
    cap = labor.legal_cap_h(8.0, long["labor"])
    for s in sim.m["operator_shifts"]:
        assert s["worked_h"] <= cap + 2 * sim.p.dt_s / 3600


def test_j_is_sum_of_terms(recorded):
    sim, res = recorded
    total = sum(res[f"J_{k}"] for k in metrics.TERMS)
    assert res["J"] == pytest.approx(total)
    assert res["J_collision"] == 0
    w = metrics.weights(sim)
    assert res["J_fuel"] == pytest.approx(w["fuel"] * res["E_fuel_l"])
    assert res["J_time"] == pytest.approx(w["time"] * res["T_h"])
    assert res["J_idle"] == pytest.approx(w["idle"] * res["W_idle_h"])


def test_j_weights_follow_config(cfg):
    sim = Simulation(cfg, seed=0)
    w = metrics.weights(sim)
    fx = cfg["economics"]["usd_mxn"]
    assert w["fuel"] == cfg["economics"]["diesel_mxn_l"]
    assert w["idle"] == pytest.approx(cfg["economics"]["harvester_rental_usd_h"] * fx)
    expect = (2 * sim.p.harvester.ownership_mxn_h + 2 * sim.p.cart.ownership_mxn_h)
    assert w["time"] == pytest.approx(expect)
    over = set_path(cfg, "cost.idle_mxn_h", 123.0)
    assert metrics.weights(Simulation(over, seed=0))["idle"] == 123.0


def test_lost_command_triggers_safe_hold(cfg):
    lossy = set_path(cfg, "comm.drop_prob", 1.0)
    sim = Simulation(lossy, seed=0)
    c = sim.carts[0]
    sim.apply(c, Action("serve", sim.harvesters[0].id), "test")
    assert c.state == State.SAFE_HOLD and sim.m["lost_commands"] == 1
    assert any(r.kind == "fallback" for r in sim.accountability)


def test_message_checksum():
    m = command_message(1, 2, "C0", "serve", "H1", "auction")
    assert verify(m)
    m["target"] = "H0"
    assert not verify(m)
    rec = AccountabilityRecord(5, "shield", "C1", "safety_block", "WAIT").to_json()
    assert rec["checksum"] == checksum(rec)


def test_coverage_routes_cover_all_crop():
    cfg = load_config()
    for seed in range(5):
        f = build_field(cfg, seed)
        routes, zones = plan_coverage(f, 3)
        st = route_stats(f, routes)
        assert st["covered"] == st["crop_cells"]
        for rt in routes:
            assert all(f.adjacent(a, b) for a, b in zip(rt, rt[1:]))


def test_astar_optimal_and_space_time_respects_reservations():
    f = from_layout("S....\n.###.\n.....", cell_m=12.2, road_m=0)
    path = astar(f, f.idx(0, 1), f.idx(2, 3))
    assert len(path) - 1 == 6
    start, goal = f.idx(0, 1), f.idx(0, 3)
    vres = {(1, f.idx(0, 2)), (2, f.idx(0, 2))}
    st = st_astar(f, start, goal, 0, vres, set(), window=10)
    assert st[0] == start and st[-1] == goal
    assert all((t, c) not in vres for t, c in enumerate(st))


def test_yaml_and_geojson_maps(cfg):
    f = build_field(cfg, 0)
    assert (f.rows, f.cols) == (15, 15)
    assert int((f.kind == CellKind.OBSTACLE).sum()) == 11
    base = load_config()
    g = load_geojson("maps/field.geojson", base)
    assert g.kind[g.gate] == CellKind.GATE
    assert 0 < int((g.kind == CellKind.OBSTACLE).sum()) < g.n


def test_bad_map_rejected():
    with pytest.raises(ValueError):
        from_layout("....\n....", cell_m=12.2, road_m=0)              # no gate
    with pytest.raises(ValueError):
        from_layout("S.#.\n..#.\n.##.", cell_m=12.2, road_m=0)       # sealed crop


def test_same_seed_same_result():
    cfg = load_config()
    a = Simulation(cfg, seed=4).run(make_policy("auction", cfg))
    b = Simulation(cfg, seed=4).run(make_policy("auction", cfg))
    assert a["J"] == b["J"] and a["T_h"] == b["T_h"]
    c = Simulation(cfg, seed=5).run(make_policy("auction", cfg))
    assert c["J"] != a["J"]


def test_every_policy_is_safe():
    cfg = load_config()
    for name in ["random", "nearest", "fullest", "earliest_fill", "auction"]:
        res = Simulation(cfg, seed=7).run(make_policy(name, cfg))
        assert res["completed"] and res["N_collision"] == 0, name


def test_face_to_face_deadlock_is_broken():
    """regression: two combines facing each other with a cart alongside used to
    block forever (shield: safe but no progress). the sidestep rule breaks it."""
    cfg = set_path(load_config("scenarios/train_clustered.yaml"), "fleet.carts", 2)
    sim = Simulation(cfg, seed=10005)
    res = sim.run(make_policy("auction", cfg))
    assert res["completed"] and res["N_collision"] == 0
    assert any(r.kind == "deadlock" for r in sim.accountability)
