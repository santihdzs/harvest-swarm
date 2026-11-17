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

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from ..world.field import CellKind, Field


def _edges(field: Field):
    """static directed 4-neighbour edge list, built once per field."""
    if getattr(field, "_edges", None) is None:
        src, dst = [], []
        for u in range(field.n):
            for v in field.nbrs[u]:
                src.append(u)
                dst.append(v)
        field._edges = (np.array(src), np.array(dst))
    return field._edges


def cost_to_go(field: Field, goal: int, crop_cost: float, predecessors: bool = False):
    """exact static cost from every cell to goal (the true-distance heuristic of
    hierarchical cooperative a*, silver 2005). dijkstra on the reversed graph in c.
    with predecessors=True also returns, for every cell, its next hop towards goal."""
    src, dst = _edges(field)
    kind = field.kind
    w = np.where(kind[dst] == CellKind.CROP, crop_cost, 1.0)
    ok = (kind[src] != CellKind.OBSTACLE) & (kind[dst] != CellKind.OBSTACLE)
    g = csr_matrix((w[ok], (dst[ok], src[ok])), shape=(field.n, field.n))
    return dijkstra(g, indices=goal, return_predecessors=predecessors)


def hops_along(pred: np.ndarray, start: int, goal: int, limit: int = 10_000) -> int:
    """number of steps on the cost-optimal path from start to goal."""
    n, u = 0, start
    while u != goal and u >= 0 and n < limit:
        u = int(pred[u])
        n += 1
    return n if u == goal else limit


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
             window: int, crop_cost: float = 1.0, max_expansions: int = 40_000,
             weight: float = 1.0) -> list[int] | None:
    """returns one cell per tick starting at t0 (the start cell) and ending at goal.
    weight > 1 inflates the heuristic (weighted a*): cost <= weight * optimal."""
    if start == goal:
        return [start]
    if not field.passable(goal):
        return None
    ctg = cost_to_go(field, goal, crop_cost)
    if not np.isfinite(ctg[start]):
        return None
    hv = (weight * ctg).tolist()
    h = hv.__getitem__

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
