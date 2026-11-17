"""versioned message schema shared by the simulator, the logs and unity.

every record carries schema version, sequence number, sim time, agent id,
pose, state, intent and a crc32 checksum over its canonical json. a receiver
that sees a bad checksum or a sequence gap treats the record as lost and
applies the fallback state (SAFE_HOLD for agents, hold-last-pose in unity).
"""
from __future__ import annotations

import json
import zlib
from dataclasses import asdict, dataclass, field

SCHEMA_VERSION = "1.2.0"


def canonical(obj: dict) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


def checksum(obj: dict) -> int:
    body = {k: v for k, v in obj.items() if k != "checksum"}
    return zlib.crc32(canonical(body).encode()) & 0xFFFFFFFF


def seal(obj: dict) -> dict:
    obj["checksum"] = checksum(obj)
    return obj


def verify(obj: dict) -> bool:
    return obj.get("v") == SCHEMA_VERSION and obj.get("checksum") == checksum(obj)


def telemetry_record(seq: int, tick: int, sim_s: float, agent) -> dict:
    """one TelemetryRecord per agent per tick."""
    return seal({
        "v": SCHEMA_VERSION, "type": "telemetry", "seq": seq, "tick": tick, "sim_s": round(sim_s, 2),
        "agent": agent.id, "class": type(agent).__name__,
        "pose": {"cell": agent.pos, "heading": agent.heading},
        "state": agent.state.value, "intent": {"action": agent.intent, "target": agent.target},
        "load_kg": round(agent.load_kg, 1), "fuel_l": round(agent.fuel_l, 2),
    })


def command_message(seq: int, tick: int, agent_id: str, action: str, target: str | None, policy: str) -> dict:
    return seal({"v": SCHEMA_VERSION, "type": "command", "seq": seq, "tick": tick,
                 "agent": agent_id, "action": action, "target": target, "policy": policy})


@dataclass
class AccountabilityRecord:
    """who decided what, on which inputs, under which policy, and what happened.
    maps to accountability/transparency concepts of ieee 7007."""
    tick: int
    actor: str                 # policy name, 'shield', 'supervisor', 'human'
    subject: str               # agent or fleet the decision applies to
    kind: str                  # dispatch, safety_block, directive, override, fallback, crew_change
    decision: str
    rationale: str = ""
    alternatives: list = field(default_factory=list)
    constraint: str | None = None
    v: str = SCHEMA_VERSION

    def to_json(self) -> dict:
        return seal(asdict(self))
