"""physical rules as SafetyConstraints, and the shield that enforces them.

every joint move goes through `resolve`. decision layers (rules, auction,
learned policies, the llm supervisor) only propose; the shield decides. no
policy can produce a move that breaks a rule, because a rejected proposal
becomes a wait.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from ..world.field import CellKind, Field


@dataclass(frozen=True)
class SafetyConstraint:
    id: str
    description: str


R_BOUNDS = SafetyConstraint("R1_BOUNDS", "every move targets a cell inside the map")
R_OBSTACLE = SafetyConstraint("R2_OBSTACLE", "no move targets an obstacle cell")
R_STEP = SafetyConstraint("R3_STEP", "a move is a wait or one step to a 4-neighbour")
R_VERTEX = SafetyConstraint("R4_VERTEX", "two agents never share a cell")
R_SWAP = SafetyConstraint("R5_EDGE_SWAP", "two agents never swap cells in one tick")
R_CYCLE = SafetyConstraint("R6_ROTATION", "no rotation cycles of three or more agents")
R_TRANSFER = SafetyConstraint("R7_TRANSFER", "grain moves only between 4-adjacent agents, "
                              "delta = min(q_h, Qmax_r - q_r, mu*dt)")
R_CAPACITY = SafetyConstraint("R8_CAPACITY", "no agent ever holds more than its capacity")
R_FUEL = SafetyConstraint("R9_FUEL", "an agent with an empty tank cannot move")
R_LABOR = SafetyConstraint("R10_LABOR", "operators never exceed the legal shift plus overtime")

ALL_CONSTRAINTS = [R_BOUNDS, R_OBSTACLE, R_STEP, R_VERTEX, R_SWAP, R_CYCLE,
                   R_TRANSFER, R_CAPACITY, R_FUEL, R_LABOR]


def move_violation(field: Field, src: int, dst: int, fuel_l: float) -> SafetyConstraint | None:
    """single-agent checks. returns the first violated constraint or None."""
    if dst == src:
        return None
    if not field.in_bounds(dst):
        return R_BOUNDS
    if field.kind[dst] == CellKind.OBSTACLE:
        return R_OBSTACLE
    if not field.adjacent(src, dst):
        return R_STEP
    if fuel_l <= 0.0:
        return R_FUEL
    return None


def transfer_amount(q_h: float, q_r: float, qmax_r: float, rate: float = math.inf) -> float:
    """the brief's delta(t) = min(q_h, Qmax_r - q_r), capped by the auger flow per tick."""
    return max(0.0, min(q_h, qmax_r - q_r, rate))


def resolve(field: Field, proposals: dict[str, tuple[int, int, float]], priority: list[str],
            occupied: dict[int, str] | None = None) -> tuple[dict[str, int], list[tuple[str, SafetyConstraint]]]:
    """resolve one tick of simultaneous moves.

    proposals: agent -> (src, dst, fuel). priority: agents, highest first.
    occupied: cells held by agents outside this resolution (they do not move).
    returns final cell per agent and the list of (agent, constraint) rejections.
    """
    occupied = occupied or {}
    rank = {a: i for i, a in enumerate(priority)}
    order = sorted(proposals, key=lambda a: rank.get(a, len(rank)))
    dst = {}
    blocked: list[tuple[str, SafetyConstraint]] = []
    for a in order:
        src, d, fuel = proposals[a]
        v = move_violation(field, src, d, fuel)
        if v is not None:
            blocked.append((a, v))
            d = src
        dst[a] = d
    src_of = {a: proposals[a][0] for a in order}
    holder = {src_of[a]: a for a in order}

    def stop(a, why):
        if dst[a] != src_of[a]:
            dst[a] = src_of[a]
            blocked.append((a, why))
            return True
        return False

    changed = True
    while changed:
        changed = False
        claimed: dict[int, str] = {}
        for a in order:                          # stayers claim first, they cannot yield
            if dst[a] == src_of[a]:
                claimed[dst[a]] = a
        for a in order:
            d = dst[a]
            if d == src_of[a]:
                continue
            if d in occupied or d in claimed:
                changed |= stop(a, R_VERTEX)
                continue
            b = holder.get(d)
            if b is not None and b != a and dst[b] == src_of[a]:
                changed |= stop(a, R_SWAP)
                changed |= stop(b, R_SWAP)
                continue
            claimed[d] = a
        if not changed:
            # rotation cycles: a -> b's cell -> c's cell -> a's cell
            nxt = {a: holder.get(dst[a]) for a in order if dst[a] != src_of[a]}
            for a0 in list(nxt):
                seen, a = [], a0
                while a in nxt and nxt[a] is not None and a not in seen:
                    seen.append(a)
                    a = nxt[a]
                if a == a0 and len(seen) >= 3:
                    for b in seen:
                        changed |= stop(b, R_CYCLE)
    return dst, blocked


def joint_move_valid(field: Field, before: dict[str, int], after: dict[str, int]) -> list[SafetyConstraint]:
    """independent post-hoc audit of a committed joint move. the engine counts any
    hit as a collision; with the shield in place it must stay at zero."""
    errs = []
    cells = [c for c in after.values() if c >= 0]
    if len(cells) != len(set(cells)):
        errs.append(R_VERTEX)
    for a, d in after.items():
        s = before.get(a, d)
        if s < 0 or d < 0:
            continue
        if not field.in_bounds(d):
            errs.append(R_BOUNDS)
        elif field.kind[d] == CellKind.OBSTACLE:
            errs.append(R_OBSTACLE)
        elif d != s and not field.adjacent(s, d):
            errs.append(R_STEP)
    inv = {(before[a], after[a]) for a in after if a in before and before[a] >= 0 and after[a] >= 0 and before[a] != after[a]}
    for s, d in inv:
        if (d, s) in inv:
            errs.append(R_SWAP)
            break
    return errs
