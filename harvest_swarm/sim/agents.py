"""agents in the model. class names follow the course ontology vocabulary
(see docs/ontology.md for the ieee 1872 / 1872.2 mapping)."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

OFF_GRID = -1


class State(str, Enum):
    # harvester
    HARVESTING = "HARVESTING"
    TRANSIT = "TRANSIT"
    FULL = "FULL"                  # tank full, waiting for a cart
    UNLOADING = "UNLOADING"        # stationary transfer to a cart
    FINISHED = "FINISHED"          # route done, grain still on board
    EXITING = "EXITING"
    # cart
    IDLE = "IDLE"
    EN_ROUTE = "EN_ROUTE"
    SERVING = "SERVING"
    TO_GATE = "TO_GATE"
    ROAD = "ROAD"                  # off grid, gate <-> silo
    SILO = "SILO"                  # off grid, queueing or unloading
    # shared
    BLOCKED = "BLOCKED"
    REFUELING = "REFUELING"
    CREW_CHANGE = "CREW_CHANGE"
    BROKEN = "BROKEN"
    SAFE_HOLD = "SAFE_HOLD"        # fallback after a lost or corrupt command
    DONE = "DONE"


@dataclass
class Operator:
    """a human operator under ley federal del trabajo shift rules."""
    start_tick: int
    worked_ticks: int = 0
    night_ticks: int = 0


@dataclass
class AutonomousAgriculturalRobot:
    id: str
    pos: int
    capacity_kg: float
    fuel_l: float
    fuel_tank_l: float
    load_kg: float = 0.0
    heading: int = 0                # 0 east, 1 south, 2 west, 3 north
    state: State = State.IDLE
    cooldown: int = 0               # ticks left dwelling in the current cell
    timer: int = 0                  # ticks left in a timed state
    intent: str = ""
    target: int = -1
    operators: list = field(default_factory=list)
    hold_ticks: int = 0
    # accumulators
    dist_cells: int = 0
    road_m: float = 0.0
    fuel_used_l: float = 0.0
    idle_ticks: int = 0
    active: bool = True
    joined_tick: int = 0            # >0 for machines called in during the run
    blocked: int = 0                # consecutive ticks a proposed move was rejected
    kind: str = "robot"

    @property
    def on_grid(self) -> bool:
        return self.pos != OFF_GRID


@dataclass
class CombineHarvester(AutonomousAgriculturalRobot):
    kind: str = "harvester"
    route: list = field(default_factory=list)    # coverage path, flat cell ids
    route_i: int = 1                              # index of the next cell to enter
    harvested_kg: float = 0.0
    server: str | None = None                     # id of the cart assigned to it
    breakdown_at: int = -1
    breakdown_ticks: int = 0

    def next_cell(self) -> int:
        return self.route[self.route_i] if self.route_i < len(self.route) else -1

    def remaining_route(self) -> int:
        return max(0, len(self.route) - self.route_i)


@dataclass
class GrainCartTractor(AutonomousAgriculturalRobot):
    kind: str = "cart"
    task: str = "idle"             # idle, serve, silo, wait
    serve: str | None = None       # harvester id when serving
    path: list = field(default_factory=list)      # planned (tick, cell) pairs
    replan_at: int = 0
    decide_at: int = 0             # next tick a decision is due while waiting
    trips: int = 0
    delivered_kg: float = 0.0
    off_phase: str = ""            # out, queue, unload, back
