"""field construction: hand-written yaml maps, geojson field boundaries, and
the procedural scenario generator.

yaml map format (see maps/README.md):
    name: starter
    cell_size_m: 12.2          # optional, defaults to the config value
    silo_road_m: 500           # road distance gate -> silo
    yield_t_ha: 6.0            # scalar, or
    yield_map: yield.csv       # rows x cols grid of t/ha, relative to the yaml
    layout: |
      S....#....
      ..........
symbols: '.' crop, '#' obstacle, 'S' gate, '_' bare yard, ',' harvested.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import yaml
from scipy.ndimage import gaussian_filter, label

from .field import CellKind, Field

SYMBOLS = {".": CellKind.CROP, "#": CellKind.OBSTACLE, "S": CellKind.GATE,
           "_": CellKind.BARE, ",": CellKind.HARVESTED}


def cell_yield_kg(t_ha: np.ndarray | float, cell_m: float) -> np.ndarray | float:
    return np.asarray(t_ha) * 1000.0 * (cell_m * cell_m) / 10_000.0


def from_layout(layout: str, *, cell_m: float, road_m: float, yield_t_ha=6.0,
                name: str = "map") -> Field:
    lines = [ln.rstrip() for ln in layout.strip("\n").splitlines() if ln.strip()]
    width = max(len(ln) for ln in lines)
    kind = np.full((len(lines), width), CellKind.OBSTACLE, dtype=np.int8)
    for r, ln in enumerate(lines):
        for c, ch in enumerate(ln):
            if ch not in SYMBOLS:
                raise ValueError(f"unknown map symbol {ch!r} at row {r} col {c}")
            kind[r, c] = SYMBOLS[ch]
    gates = np.argwhere(kind == CellKind.GATE)
    if len(gates) != 1:
        raise ValueError(f"map needs exactly one gate 'S', found {len(gates)}")
    t_ha = np.broadcast_to(np.asarray(yield_t_ha, dtype=float), kind.shape)
    gate = int(gates[0][0] * width + gates[0][1])
    f = Field(kind, cell_yield_kg(t_ha, cell_m), gate, cell_m=cell_m, road_m=road_m, name=name)
    _check_reachable(f)
    return f


def load_yaml_map(path: str | Path, cfg: dict) -> Field:
    path = Path(path)
    spec = yaml.safe_load(path.read_text())
    cell_m = float(spec.get("cell_size_m", cfg["field"]["cell_size_m"]))
    road_m = float(spec.get("silo_road_m", cfg["field"]["silo_road_m"]))
    if "yield_map" in spec:
        t_ha = np.loadtxt(path.parent / spec["yield_map"], delimiter=",")
    else:
        t_ha = float(spec.get("yield_t_ha", cfg["field"]["yield_t_ha"]))
    return from_layout(spec["layout"], cell_m=cell_m, road_m=road_m, yield_t_ha=t_ha,
                       name=spec.get("name", path.stem))


def load_geojson(path: str | Path, cfg: dict, *, gate_lonlat: tuple[float, float] | None = None) -> Field:
    """rasterize a field boundary polygon (lon/lat, wgs84) at the configured cell size.

    the exterior ring is the field, interior rings and any feature with
    properties.obstacle = true become obstacles. a local equirectangular
    projection is used; its error is negligible for fields a few km across.
    """
    from matplotlib.path import Path as MplPath

    gj = json.loads(Path(path).read_text())
    feats = gj["features"] if gj.get("type") == "FeatureCollection" else [gj]
    field_rings, obstacle_rings = [], []
    for ft in feats:
        geom = ft["geometry"]
        props = ft.get("properties") or {}
        polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        for poly in polys:
            if props.get("obstacle"):
                obstacle_rings.append(poly[0])
            else:
                field_rings.append(poly[0])
                obstacle_rings.extend(poly[1:])
        if gate_lonlat is None and "gate" in props:
            gate_lonlat = tuple(props["gate"])
    if not field_rings:
        raise ValueError("geojson has no field polygon")
    allpts = np.array([p for ring in field_rings for p in ring], dtype=float)
    lon0, lat0 = allpts[:, 0].mean(), allpts[:, 1].mean()
    kx = 111_320.0 * math.cos(math.radians(lat0))
    ky = 110_540.0

    def proj(ring):
        a = np.asarray(ring, dtype=float)
        return np.column_stack([(a[:, 0] - lon0) * kx, (a[:, 1] - lat0) * ky])

    fields = [MplPath(proj(r)) for r in field_rings]
    holes = [MplPath(proj(r)) for r in obstacle_rings]
    xy = np.vstack([proj(r) for r in field_rings])
    cell_m = float(cfg["field"]["cell_size_m"])
    xmin, ymin = xy.min(0)
    xmax, ymax = xy.max(0)
    cols = int(math.ceil((xmax - xmin) / cell_m))
    rows = int(math.ceil((ymax - ymin) / cell_m))
    cx = xmin + (np.arange(cols) + 0.5) * cell_m
    cy = ymax - (np.arange(rows) + 0.5) * cell_m       # row 0 is the north edge
    gx, gy = np.meshgrid(cx, cy)
    pts = np.column_stack([gx.ravel(), gy.ravel()])
    inside = np.zeros(len(pts), dtype=bool)
    for p in fields:
        inside |= p.contains_points(pts)
    for p in holes:
        inside &= ~p.contains_points(pts)
    kind = np.where(inside, CellKind.CROP, CellKind.OBSTACLE).astype(np.int8).reshape(rows, cols)
    if gate_lonlat is not None:
        g = proj([gate_lonlat])[0]
        d = np.hypot(pts[:, 0] - g[0], pts[:, 1] - g[1])
        d[~inside] = np.inf
        gate = int(np.argmin(d))
    else:
        gate = int(np.flatnonzero(inside)[0])
    kind.ravel()[gate] = CellKind.GATE
    t_ha = float(cfg["field"]["yield_t_ha"])
    f = Field(kind, np.full(kind.shape, cell_yield_kg(t_ha, cell_m)), gate, cell_m=cell_m,
              road_m=float(cfg["field"]["silo_road_m"]), name=Path(path).stem)
    _seal_unreachable(f)
    return f


def _check_reachable(f: Field) -> None:
    d = f.bfs(f.gate)
    bad = np.flatnonzero((d < 0) & (f.kind != CellKind.OBSTACLE))
    if len(bad):
        raise ValueError(f"{len(bad)} drivable cells are unreachable from the gate, e.g. {f.rc(int(bad[0]))}")


def _seal_unreachable(f: Field) -> None:
    d = f.bfs(f.gate)
    bad = (d < 0) & (f.kind != CellKind.OBSTACLE)
    f.kind[bad] = CellKind.OBSTACLE
    f.yield_kg[bad] = 0.0


def generate(fcfg: dict, seed: int) -> Field:
    """procedural field from a scenario family spec. same (spec, seed) -> same field."""
    rng = np.random.default_rng(seed)
    rows, cols = int(fcfg["rows"]), int(fcfg["cols"])
    cell_m = float(fcfg["cell_size_m"])
    kind = np.full((rows, cols), CellKind.CROP, dtype=np.int8)

    shape = fcfg.get("shape", "rect")
    if shape == "l_shape":
        kind[: rows // 2, cols - cols // 3:] = CellKind.OBSTACLE
    elif shape == "trapezoid":
        for r in range(rows):
            cut = int(round((cols // 4) * (1 - r / max(1, rows - 1))))
            if cut:
                kind[r, cols - cut:] = CellKind.OBSTACLE

    n_obs = int(round(float(fcfg.get("obstacle_frac", 0.0)) * rows * cols))
    layout = fcfg.get("obstacle_layout", "scattered")
    interior = (slice(1, rows - 1), slice(1, cols - 1))
    if n_obs and layout == "scattered":
        cand = np.argwhere(kind[interior] == CellKind.CROP) + 1
        pick = cand[rng.choice(len(cand), size=min(n_obs, len(cand)), replace=False)]
        kind[pick[:, 0], pick[:, 1]] = CellKind.OBSTACLE
    elif n_obs and layout == "clustered":
        placed = 0
        while placed < n_obs:
            r0, c0 = rng.integers(2, rows - 2), rng.integers(2, cols - 2)
            rad = rng.uniform(1.0, 2.6)
            rr, cc = np.ogrid[:rows, :cols]
            blob = (rr - r0) ** 2 + (cc - c0) ** 2 <= rad * rad
            blob &= kind == CellKind.CROP
            blob[0, :] = blob[-1, :] = False
            blob[:, 0] = blob[:, -1] = False
            kind[blob] = CellKind.OBSTACLE
            placed += int(blob.sum())
    elif n_obs and layout == "linear":
        # a drainage ditch with crossings: a long run of obstacles along one row
        r0 = int(rng.integers(rows // 4, 3 * rows // 4))
        cs = np.arange(2, cols - 2)
        gaps = rng.choice(cs, size=max(2, len(cs) // 8), replace=False)
        for c in cs[: min(len(cs), n_obs)]:
            if c not in gaps:
                kind[r0, c] = CellKind.OBSTACLE

    side = fcfg.get("silo_side", "west")
    pos = float(fcfg.get("silo_pos", 0.5))
    if side == "random":
        side = ["west", "north", "east", "south"][int(rng.integers(4))]
        pos = float(rng.uniform(0.1, 0.9))
    gate = _edge_cell(kind, side, pos)
    kind[gate] = CellKind.GATE

    t_ha = float(fcfg["yield_t_ha"])
    cv = float(fcfg.get("yield_cv", 0.0))
    noise = rng.standard_normal((rows, cols))
    corr = float(fcfg.get("yield_corr_cells", 4.0))
    if corr > 0:
        noise = gaussian_filter(noise, corr, mode="reflect")
    noise = (noise - noise.mean()) / (noise.std() + 1e-12)
    t_map = np.clip(t_ha * (1.0 + cv * noise), 0.2 * t_ha, None)

    gidx = gate[0] * cols + gate[1]
    f = Field(kind, cell_yield_kg(t_map, cell_m), gidx, cell_m=cell_m,
              road_m=float(fcfg["silo_road_m"]), name=f"{fcfg.get('family', 'gen')}-{seed}")
    _seal_unreachable(f)
    _make_yard(f, int(fcfg.get("yard_cells", 4)))
    return f


def _edge_cell(kind: np.ndarray, side: str, pos: float) -> tuple[int, int]:
    rows, cols = kind.shape
    if side in ("west", "east"):
        c = 0 if side == "west" else cols - 1
        order = sorted(range(rows), key=lambda r: abs(r - pos * (rows - 1)))
        cells = [(r, c) for r in order]
    else:
        r = 0 if side == "north" else rows - 1
        order = sorted(range(cols), key=lambda c: abs(c - pos * (cols - 1)))
        cells = [(r, c) for c in order]
    for rc in cells:
        if kind[rc] == CellKind.CROP:
            return rc
    raise ValueError(f"no drivable edge cell on side {side}")


def _make_yard(f: Field, n: int) -> None:
    """clear a few cells next to the gate where carts park at the start."""
    from collections import deque
    seen, q, made = {f.gate}, deque([f.gate]), 0
    while q and made < n:
        u = q.popleft()
        for v in f.nbrs[u]:
            if v not in seen and f.kind[v] == CellKind.CROP:
                seen.add(v)
                f.kind[v] = CellKind.BARE
                f.yield_kg[v] = 0.0
                made += 1
                q.append(v)
                if made >= n:
                    break


def obstacle_components(f: Field) -> int:
    lab, n = label(f.kind.reshape(f.rows, f.cols) == CellKind.OBSTACLE)
    return int(n)


def build_field(cfg: dict, seed: int) -> Field:
    """the single entry point: a map file if configured, else the generator."""
    fcfg = cfg["field"]
    src = fcfg.get("map")
    if src:
        from ..config import ROOT
        p = Path(src) if Path(src).is_absolute() else ROOT / src
        if p.suffix in (".geojson", ".json"):
            return load_geojson(p, cfg)
        return load_yaml_map(p, cfg)
    return generate(fcfg, seed)
