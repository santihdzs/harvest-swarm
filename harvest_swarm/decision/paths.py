"""single-agent planners.

astar: static weighted a* (hart et al. 1968). cost 1 per step, standing crop
costs `crop_cost` for carts so they keep to stubble. manhattan distance is
admissible because every step costs at least 1. o(n log n) for n cells.

st_astar: cooperative space-time a* (silver 2005) with a reservation table of
vertex (t, cell) and edge (t, a, b) entries inside a window of w ticks. past
the window time collapses, so the search finishes as plain a*. states are
(cell, t) so the bound is o(n * w * log(n * w)).
"""
from __future__ import annotations

import heapq
from itertools import count

from ..world.field import CellKind, Field


def _step_cost(field: Field, v: int, crop_cost: float) -> float:
    return crop_cost if field.kind[v] == CellKind.CROP else 1.0


def astar(field: Field, start: int, goal: int, *, crop_cost: float = 1.0,
          avoid: frozenset | set = frozenset()) -> list[int] | None:
    if start == goal:
        return [start]
    if not field.passable(goal):
        return None
    cols = field.cols
    gr, gc = divmod(goal, cols)

    def h(i):
        r, c = divmod(i, cols)
        return abs(r - gr) + abs(c - gc)

    tie = count()
    openq = [(h(start), next(tie), 0.0, start)]
    g = {start: 0.0}
    parent = {start: -1}
    kind, nbrs = field.kind, field.nbrs
    while openq:
        _, _, gu, u = heapq.heappop(openq)
        if u == goal:
            path = [u]
            while parent[path[-1]] >= 0:
                path.append(parent[path[-1]])
            return path[::-1]
        if gu > g.get(u, 1e18):
            continue
        for v in nbrs[u]:
            if kind[v] == CellKind.OBSTACLE or (v in avoid and v != goal):
                continue
            gv = gu + (crop_cost if kind[v] == CellKind.CROP else 1.0)
            if gv < g.get(v, 1e18):
                g[v] = gv
                parent[v] = u
                heapq.heappush(openq, (gv + h(v), next(tie), gv, v))
    return None


def st_astar(field: Field, start: int, goal: int, t0: int, vres: set, eres: set, *,
             window: int, crop_cost: float = 1.0, max_expansions: int = 40_000) -> list[int] | None:
    """returns one cell per tick starting at t0 (the start cell) and ending at goal."""
    if start == goal:
        return [start]
    if not field.passable(goal):
        return None
    cols = field.cols
    gr, gc = divmod(goal, cols)

    def h(i):
        r, c = divmod(i, cols)
        return abs(r - gr) + abs(c - gc)

    tie = count()
    horizon = t0 + window
    openq = [(h(start), next(tie), 0.0, start, t0)]
    g = {(start, t0): 0.0}
    parent: dict = {(start, t0): None}
    kind, nbrs = field.kind, field.nbrs
    exp = 0
    while openq:
        _, _, gu, u, t = heapq.heappop(openq)
        key = (u, t if t <= horizon else -1)
        if gu > g.get(key, 1e18):
            continue
        if u == goal and (goal, t + 1) not in vres:
            out, k = [], key
            while k is not None:
                out.append(k[0])
                k = parent[k]
            out.reverse()
            # past the window time is collapsed, so re-expand to one cell per tick
            return out
        exp += 1
        if exp > max_expansions:
            return None
        t1 = t + 1
        inside = t1 <= horizon
        for v in (u, *nbrs[u]):
            if kind[v] == CellKind.OBSTACLE:
                continue
            if inside and ((t1, v) in vres or (t, v, u) in eres):
                continue
            if v == u and not inside:
                continue                         # no point waiting past the window
            step = 1.0 if v == u else (crop_cost if kind[v] == CellKind.CROP else 1.0)
            gv = gu + step
            kv = (v, t1 if inside else -1)
            if gv < g.get(kv, 1e18):
                g[kv] = gv
                parent[kv] = key
                heapq.heappush(openq, (gv + h(v), next(tie), gv, v, t1))
    return None
