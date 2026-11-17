"""the field: a 4-connected grid of SemanticMapCells.

cells are addressed by flat index i = r * cols + c for speed. one cell is one
harvester pass wide (cell size = header width), so covering a cell once is
exactly one combine pass.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import IntEnum

import numpy as np


class CellKind(IntEnum):
    CROP = 0        # standing wheat
    HARVESTED = 1   # stubble, drivable
    OBSTACLE = 2    # trees, poles, ponds, out-of-field
    GATE = 3        # field access to the silo road
    BARE = 4        # yard or headland with no crop, drivable


@dataclass(frozen=True)
class SemanticMapCell:
    """ontology view of one cell, used in logs and the unity bridge."""
    index: int
    row: int
    col: int
    kind: str
    yield_kg: float
    passes: int
    trampled: bool


class Field:
    def __init__(self, kind: np.ndarray, yield_kg: np.ndarray, gate: int, *,
                 cell_m: float, road_m: float, name: str = "field"):
        assert kind.ndim == 2 and kind.shape == yield_kg.shape
        self.rows, self.cols = kind.shape
        self.n = self.rows * self.cols
        self.kind = kind.astype(np.int8).ravel().copy()
        self.yield_kg = yield_kg.astype(np.float64).ravel().copy()
        self.yield_kg[self.kind != CellKind.CROP] = 0.0
        self.passes = np.zeros(self.n, dtype=np.int32)
        self.trampled = np.zeros(self.n, dtype=bool)
        self.gate = int(gate)
        self.cell_m = float(cell_m)
        self.road_m = float(road_m)
        self.name = name
        assert self.kind[self.gate] == CellKind.GATE
        self.nbrs: list[tuple[int, ...]] = [self._nbrs(i) for i in range(self.n)]

    def _nbrs(self, i: int) -> tuple[int, ...]:
        r, c = divmod(i, self.cols)
        out = []
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            rr, cc = r + dr, c + dc
            if 0 <= rr < self.rows and 0 <= cc < self.cols:
                out.append(rr * self.cols + cc)
        return tuple(out)

    def idx(self, r: int, c: int) -> int:
        return r * self.cols + c

    def rc(self, i: int) -> tuple[int, int]:
        return divmod(i, self.cols)

    def in_bounds(self, i: int) -> bool:
        return 0 <= i < self.n

    def passable(self, i: int) -> bool:
        return 0 <= i < self.n and self.kind[i] != CellKind.OBSTACLE

    def adjacent(self, a: int, b: int) -> bool:
        ra, ca = divmod(a, self.cols)
        rb, cb = divmod(b, self.cols)
        return abs(ra - rb) + abs(ca - cb) == 1

    def manhattan(self, a: int, b: int) -> int:
        ra, ca = divmod(a, self.cols)
        rb, cb = divmod(b, self.cols)
        return abs(ra - rb) + abs(ca - cb)

    def crop_remaining(self) -> int:
        return int(np.count_nonzero(self.kind == CellKind.CROP))

    def crop_cells(self) -> np.ndarray:
        return np.flatnonzero(self.kind == CellKind.CROP)

    def cell(self, i: int) -> SemanticMapCell:
        r, c = self.rc(i)
        return SemanticMapCell(i, r, c, CellKind(self.kind[i]).name, float(self.yield_kg[i]),
                               int(self.passes[i]), bool(self.trampled[i]))

    def bfs(self, src: int) -> np.ndarray:
        """hop distance from src over passable cells, -1 when unreachable."""
        dist = np.full(self.n, -1, dtype=np.int32)
        dist[src] = 0
        q = deque([src])
        kind, nbrs = self.kind, self.nbrs
        while q:
            u = q.popleft()
            du = dist[u] + 1
            for v in nbrs[u]:
                if dist[v] < 0 and kind[v] != CellKind.OBSTACLE:
                    dist[v] = du
                    q.append(v)
        return dist

    def copy(self) -> "Field":
        f = Field.__new__(Field)
        f.__dict__.update(self.__dict__)
        f.kind = self.kind.copy()
        f.yield_kg = self.yield_kg.copy()
        f.passes = self.passes.copy()
        f.trampled = self.trampled.copy()
        return f

    def layout(self) -> str:
        sym = {CellKind.CROP: ".", CellKind.HARVESTED: ",", CellKind.OBSTACLE: "#",
               CellKind.GATE: "S", CellKind.BARE: "_"}
        k = self.kind.reshape(self.rows, self.cols)
        return "\n".join("".join(sym[CellKind(v)] for v in row) for row in k)
