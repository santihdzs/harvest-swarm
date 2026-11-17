"""course ontology classes and their ieee mapping. the run manifest and every
telemetry record carry these names, so logs are self-describing.
see docs/ontology.md for the justification of each row."""
from __future__ import annotations

ONTOLOGY = {
    "AutonomousAgriculturalRobot": {"code": "sim.agents.AutonomousAgriculturalRobot",
                                    "ieee": "IEEE 1872-2015 CORA:Robot (SUMO Agent + Device)"},
    "CombineHarvester": {"code": "sim.agents.CombineHarvester", "ieee": "CORA:Robot, specialised by function (harvesting)"},
    "GrainCartTractor": {"code": "sim.agents.GrainCartTractor", "ieee": "CORA:Robot, specialised by function (transport)"},
    "HarvestFleet": {"code": "sim.engine.Simulation.agents", "ieee": "CORA:RobotGroup (robots sharing the goal: harvest the field)"},
    "HarvestSystem": {"code": "sim.engine.Simulation", "ieee": "CORA:RoboticSystem (robots + silo station, fuel bowser, radio bus)"},
    "Field": {"code": "world.field.Field", "ieee": "CORA:RoboticEnvironment; IEEE 1873-2015 2D metric grid map with metadata"},
    "SemanticMapCell": {"code": "world.field.SemanticMapCell", "ieee": "IEEE 1873-2015 grid map cell with semantic label"},
    "CoverageGraph": {"code": "decision.coverage.bcd_cells", "ieee": "IEEE 1873-2015 topological map (decomposition cells and links)"},
    "HarvestTask": {"code": "CombineHarvester.route", "ieee": "IEEE 1872.2-2021 behaviour directed at a goal (cover zone)"},
    "ServiceTask": {"code": "engine.Action(serve)", "ieee": "IEEE 1872.2-2021 behaviour; transfer is a CORA/AuR interaction between robots"},
    "DispatchPolicy": {"code": "decision.dispatch.*Policy", "ieee": "IEEE 1872.2-2021 decision function of an autonomous agent"},
    "SafetyConstraint": {"code": "sim.rules.SafetyConstraint", "ieee": "IEEE 7007-2021 norm (safety, legal: LFT shift limits)"},
    "AccountabilityRecord": {"code": "telemetry.schema.AccountabilityRecord", "ieee": "IEEE 7007-2021 accountability and transparency"},
    "TelemetryRecord": {"code": "telemetry.schema.telemetry_record", "ieee": "CORA POS: pose (position + orientation) of a robot"},
    "Operator": {"code": "sim.agents.Operator", "ieee": "SUMO Human; IEEE 7007 stakeholder under human oversight"},
    "Supervisor": {"code": "supervisor.*", "ieee": "IEEE 7007 human oversight layer; 1872.2 deliberative decision making"},
}
