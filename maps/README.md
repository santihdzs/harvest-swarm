# map formats

## yaml grid (hand-made fields)

```yaml
name: starter-15x15
cell_size_m: 12.2      # optional, defaults to field.cell_size_m in the config
silo_road_m: 500       # road distance from the gate to the silo
yield_t_ha: 6.33       # scalar, or
yield_map: yield.csv   # rows x cols csv of t/ha next to this file
layout: |
  S....#....
  ..........
```

symbols: `.` standing wheat, `#` obstacle or outside the field, `S` gate to the silo
road (exactly one), `_` bare yard, `,` already harvested. every drivable cell must be
reachable from the gate, or the loader refuses the map.

## geojson (real fields)

a `Polygon` or `MultiPolygon` in wgs84 longitude/latitude. the exterior ring is the
field, interior rings and any feature with `"obstacle": true` are obstacles, and an
optional `"gate": [lon, lat]` property places the gate (nearest field cell). the
boundary is rasterised at the configured cell size with a local equirectangular
projection; pockets unreachable from the gate are sealed. example: `field.geojson`.

use either from a config:

```yaml
extends: base.yaml
field: {map: maps/your_field.geojson}
```
