"""one test per physical rule (brief section 3 and 6.4)."""
import math

import numpy as np
import pytest

from harvest_swarm.sim.rules import (R_BOUNDS, R_CYCLE, R_FUEL, R_OBSTACLE, R_STEP, R_SWAP, R_VERTEX,
                                     joint_move_valid, move_violation, resolve, transfer_amount)
from harvest_swarm.world.maps import from_layout

LAYOUT = """
S....
..#..
.....
"""


@pytest.fixture
def field():
    return from_layout(LAYOUT, cell_m=12.2, road_m=500)


def ix(f, r, c):
    return f.idx(r, c)


def test_r1_bounds_rejected(field):
    corner = ix(field, 0, 4)
    assert move_violation(field, corner, field.n + 3, 100) is R_BOUNDS
    assert move_violation(field, 0, -1, 100) is R_BOUNDS
    final, blocked = resolve(field, {"a": (corner, field.n, 100)}, ["a"])
    assert final["a"] == corner and blocked[0][1] is R_BOUNDS


def test_r2_obstacle_rejected(field):
    src, obs = ix(field, 1, 1), ix(field, 1, 2)
    assert move_violation(field, src, obs, 100) is R_OBSTACLE
    final, _ = resolve(field, {"a": (src, obs, 100)}, ["a"])
    assert final["a"] == src


def test_r3_only_unit_steps(field):
    assert move_violation(field, ix(field, 0, 0), ix(field, 2, 0), 100) is R_STEP
    assert move_violation(field, ix(field, 0, 1), ix(field, 1, 0), 100) is R_STEP  # no diagonals
    assert move_violation(field, ix(field, 0, 1), ix(field, 0, 2), 100) is None


def test_r4_no_shared_cells(field):
    a, b, target = ix(field, 0, 1), ix(field, 0, 3), ix(field, 0, 2)
    final, blocked = resolve(field, {"a": (a, target, 1), "b": (b, target, 1)}, ["a", "b"])
    assert final == {"a": target, "b": b}
    assert blocked == [("b", R_VERTEX)]
    # moving into a cell held by an agent that stays is rejected
    final, _ = resolve(field, {"a": (a, target, 1)}, ["a"], occupied={target: "x"})
    assert final["a"] == a


def test_r5_no_edge_swaps(field):
    a, b = ix(field, 2, 1), ix(field, 2, 2)
    final, blocked = resolve(field, {"a": (a, b, 1), "b": (b, a, 1)}, ["a", "b"])
    assert final == {"a": a, "b": b}
    assert {r for _, r in blocked} == {R_SWAP}


def test_following_is_allowed_but_rotation_is_not(field):
    a, b, c = ix(field, 2, 0), ix(field, 2, 1), ix(field, 2, 2)
    final, _ = resolve(field, {"a": (a, b, 1), "b": (b, c, 1)}, ["a", "b"])
    assert final == {"a": b, "b": c}
    p, q, r, s = ix(field, 0, 3), ix(field, 0, 4), ix(field, 1, 4), ix(field, 1, 3)
    props = {"p": (p, q, 1), "q": (q, r, 1), "r": (r, s, 1), "s": (s, p, 1)}
    final, blocked = resolve(field, props, list(props))
    assert final == {"p": p, "q": q, "r": r, "s": s}
    assert all(rule is R_CYCLE for _, rule in blocked)


def test_r7_transfer_formula():
    # brief: delta(t) = min(q_h(t), Qmax_r - q_r(t))
    assert transfer_amount(5000, 0, 30000) == 5000
    assert transfer_amount(5000, 28000, 30000) == 2000
    assert transfer_amount(0, 0, 30000) == 0
    assert transfer_amount(5000, 30000, 30000) == 0
    # with the auger flow cap mu * dt
    assert transfer_amount(5000, 0, 30000, rate=351) == 351
    assert transfer_amount(100, 0, 30000, rate=351) == 100
    assert transfer_amount(5000, 0, 30000, rate=math.inf) == 5000


def test_r9_empty_tank_cannot_move(field):
    a, b = ix(field, 2, 0), ix(field, 2, 1)
    assert move_violation(field, a, b, 0.0) is R_FUEL
    final, _ = resolve(field, {"a": (a, b, 0.0)}, ["a"])
    assert final["a"] == a


def test_audit_catches_every_violation(field):
    a, b = ix(field, 2, 1), ix(field, 2, 2)
    assert joint_move_valid(field, {"x": a, "y": b}, {"x": b, "y": a})
    assert joint_move_valid(field, {"x": a, "y": ix(field, 2, 3)}, {"x": b, "y": b})
    assert joint_move_valid(field, {"x": ix(field, 1, 1)}, {"x": ix(field, 1, 2)})
    assert not joint_move_valid(field, {"x": a}, {"x": b})


def test_randomized_resolution_never_breaks_rules(field):
    rng = np.random.default_rng(0)
    free = [i for i in range(field.n) if field.passable(i)]
    for _ in range(2000):
        cells = rng.choice(free, size=5, replace=False)
        props = {}
        for k, s in enumerate(cells):
            opts = [s, *[v for v in field.nbrs[s]]]
            props[f"a{k}"] = (int(s), int(rng.choice(opts)), 1.0)
        final, _ = resolve(field, props, list(props))
        before = {a: p[0] for a, p in props.items()}
        assert not joint_move_valid(field, before, final)
