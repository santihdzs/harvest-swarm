"""coverage path planning for the harvesters.

1. partition: the field is cut into horizontal bands of equal expected grain,
   one per harvester, so zones finish together. o(rows * cols).
2. decomposition: inside a band, boustrophedon cellular decomposition (choset
   2000) on the grid. a row segment is a maximal run of drivable cells. segments
   in consecutive rows that overlap one-to-one are merged into one bcd cell; a
   split or merge (an obstacle event) closes the cell. o(rows * cols).
3. ordering: bcd cells are visited greedily, each entered at the corner (top
   or bottom row, left or right end) nearest to the current position. o(k^2)
   for k cells.
4. sweeping: each bcd cell is covered lane by lane, alternating direction, one
   lane per row because a cell is one header width. lanes are joined by a*
   transitions, which are the only place a harvester can pass a cell twice.
"""
from __future__ import annotations

import numpy as np

from ..world.field import CellKind, Field
from .paths import astar


def partition_rows(field: Field, n: int) -> list[tuple[int, int]]:
    """split rows into n contiguous bands of near-equal expected grain."""
    y = field.yield_kg.reshape(field.rows, field.cols).sum(axis=1)
    cum = np.cumsum(y)
    total = cum[-1]
    cuts, start = [], 0
    for k in range(1, n):
        target = total * k / n
        r = int(np.searchsorted(cum, target)) + 1
        r = min(max(r, start + 1), field.rows - (n - k))
        cuts.append((start, r))
        start = r
    cuts.append((start, field.rows))
    return cuts


def _segments(field: Field, r: int) -> list[tuple[int, int]]:
    """maximal runs [c0, c1] of drivable cells in row r that contain crop."""
    out, c, cols = [], 0, field.cols
    base = r * cols
    while c < cols:
        if field.kind[base + c] in (CellKind.OBSTACLE, CellKind.GATE):
            c += 1
            continue
        c0 = c
        while c < cols and field.kind[base + c] not in (CellKind.OBSTACLE, CellKind.GATE):
            c += 1
        if np.any(field.kind[base + c0: base + c] == CellKind.CROP):
            out.append((c0, c - 1))
    return out


def bcd_cells(field: Field, r0: int, r1: int) -> list[list[tuple[int, int, int]]]:
    """boustrophedon decomposition of rows [r0, r1). each cell is a list of
    (row, c0, c1) lanes in increasing row order."""
    rows = {r: _segments(field, r) for r in range(r0, r1)}

    def overlaps(a, b):
        return a[0] <= b[1] and b[0] <= a[1]

    cells: list[list[tuple[int, int, int]]] = []
    open_cells: dict[tuple[int, int], int] = {}     # segment in the previous row -> cell id
    for r in range(r0, r1):
        new_open = {}
        prev = list(open_cells.keys())
        for seg in rows[r]:
            ups = [p for p in prev if overlaps(p, seg)]
            if len(ups) == 1:
                downs = [s for s in rows[r] if overlaps(ups[0], s)]
                if len(downs) == 1:
                    cid = open_cells[ups[0]]
                    cells[cid].append((r, seg[0], seg[1]))
                    new_open[seg] = cid
                    continue
            cells.append([(r, seg[0], seg[1])])
            new_open[seg] = len(cells) - 1
        open_cells = new_open
    return cells


def _sweep(cell: list[tuple[int, int, int]], from_top: bool, left_first: bool, cols: int) -> list[int]:
    lanes = cell if from_top else cell[::-1]
    out, ltr = [], left_first
    for r, c0, c1 in lanes:
        cs = range(c0, c1 + 1) if ltr else range(c1, c0 - 1, -1)
        out.append([r * cols + c for c in cs])
        ltr = not ltr
    return out


def _join(field: Field, route: list[int], nxt: list[int]) -> None:
    """append nxt to route, inserting an a* transition when they are not adjacent."""
    if not nxt:
        return
    if route and route[-1] != nxt[0] and not field.adjacent(route[-1], nxt[0]):
        link = astar(field, route[-1], nxt[0])
        if link is None:
            raise RuntimeError("coverage transition unreachable")
        route.extend(link[1:-1])
    if route and route[-1] == nxt[0]:
        nxt = nxt[1:]
    route.extend(nxt)


def zone_route(field: Field, r0: int, r1: int, start_hint: int) -> list[int]:
    cells = bcd_cells(field, r0, r1)
    cols = field.cols
    route: list[int] = []
    pos = start_hint
    left = set(range(len(cells)))
    while left:
        best = None
        for cid in left:
            cell = cells[cid]
            for from_top in (True, False):
                for left_first in (True, False):
                    lane = cell[0] if from_top else cell[-1]
                    entry = lane[0] * cols + (lane[1] if left_first else lane[2])
                    d = field.manhattan(pos, entry)
                    if best is None or d < best[0]:
                        best = (d, cid, from_top, left_first)
        _, cid, from_top, left_first = best
        left.discard(cid)
        for lane in _sweep(cells[cid], from_top, left_first, cols):
            _join(field, route, lane)
        pos = route[-1]
    return route


def plan_coverage(field: Field, n: int) -> tuple[list[list[int]], list[tuple[int, int]]]:
    """one route per harvester. each zone is entered at the corner nearest the gate,
    so the stubble corridor to the silo opens first."""
    zones = partition_rows(field, n)
    routes = [zone_route(field, r0, r1, field.gate) for r0, r1 in zones]
    for k, rt in enumerate(routes):
        i = 0
        while i < len(rt) - 1 and field.kind[rt[i]] != CellKind.CROP:
            i += 1
        routes[k] = rt[i:]
    for rt in routes:
        for a, b in zip(rt, rt[1:]):
            assert field.adjacent(a, b), "coverage route must be contiguous"
    return routes, zones


def route_stats(field: Field, routes: list[list[int]]) -> dict:
    visits = np.zeros(field.n, dtype=np.int32)
    for rt in routes:
        for c in rt:
            visits[c] += 1
    crop = field.kind == CellKind.CROP
    covered = int(np.count_nonzero(visits[crop] > 0))
    return {"crop_cells": int(crop.sum()), "covered": covered,
            "revisits": int(np.maximum(visits - 1, 0).sum()),
            "route_len": int(sum(len(r) for r in routes))}
