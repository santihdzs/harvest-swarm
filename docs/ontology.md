# Ontology and IEEE mapping

The course vocabulary is used as class names in code and as the `class` field in every telemetry record. The single source of the mapping is [harvest_swarm/ontology.py](../harvest_swarm/ontology.py), and each run manifest embeds it so logs are self-describing.

## Verification status of the IEEE concepts

The four standards are paywalled. We verified concept names against open material: working-group slides, lecture notes on the standard, and the standard authors' papers. **Verified** means the concept name and definition appear in an open source listed below. **Partial** means the standard's scope covers the concept, but we could not see its exact class name.

| standard | concept | definition used | status | source |
|---|---|---|---|---|
| IEEE 1872-2015 (CORA) | Robot | agentive device (SUMO Agent + Device) meant to act in the physical world | verified | [OVGU notes on 1872-2015](https://www.ci.ovgu.de/is_media/Teaching/IntelligentAgents/lect+2_5-p-2550.pdf), [Schlenoff, structure of the IEEE RA ontologies](https://www.ieee-ras.org/images/Standards_strategy_Meeting_19_May_2019/1b-Schlenoff-CORA.pdf) |
| 1872-2015 | RobotGroup | robots organised to achieve at least one common goal (SUMO Group) | verified | same |
| 1872-2015 | RoboticSystem | artificial system of one or more robots plus at least one supporting device | verified | same |
| 1872-2015 | RoboticEnvironment | physical environment equipped with a robotic system | verified | same |
| 1872-2015 (POS) | Position, Orientation, Pose | the standard's position sub-ontology | partial | prestes2013core, schlenoff2012ieee |
| IEEE 1872.2-2021 (AuR) | Behaviour, Interaction, object-centred environment, Function | autonomy patterns extending CORA; behaviour is the outcome of an agent's actions towards a goal | partial (WG drafts) | [1872.2 WG slides](https://www.ieee-ras.org/images/IEEE_WG_Presentation_-_IEEE_P1872.2_-_Autonomous_Robotics_Veera_Ragavan.pdf), [IEEE SA extra material](https://sagroups.ieee.org/1872-2/wp-content/uploads/sites/9/2021/03/Oct-2-2018_Official_extraMaterial.pdf), goncalves2021aur |
| IEEE 1873-2015 | 2D grid (metric) map, topological map, map metadata, LocalMap, pose uncertainty, XML exchange | data models and an XML format for 2D robot maps | verified (scope and element names) | [Amigoni et al. 2018](https://oru.diva-portal.org/smash/get/diva2:1174906/FULLTEXT02), [IEEE SA page](https://standards.ieee.org/standard/1873-2015.html) |
| IEEE 7007-2021 | norms, transparency, accountability, responsibility, privacy | ontologies for ethically driven robotics, axioms in Common Logic | partial (scope verified) | [IEEE SA 7007](https://standards.ieee.org/ieee/7007/7070/), [Houghtaling et al. 2024](https://acmit.at/wp-content/uploads/2023/12/Standardizing_an_Ontology_for_Ethically_Aligned_Robotic_and_Autonomous_Systems.pdf), prestes2021first7007 |

Status note: the IEEE SA page lists 1873-2015 as inactive-reserved since 2026-03-26, with P2751 (3D maps) as successor work. Our maps are 2D, so 1873 remains the right reference.

## Mapping of our classes

| our class (code) | IEEE concept | justification |
|---|---|---|
| `AutonomousAgriculturalRobot` (base agent) | CORA Robot | every machine senses (telemetry), decides (policy or route) and acts physically (moves, transfers grain). That is CORA's agentive device |
| `CombineHarvester`, `GrainCartTractor` | CORA Robot, specialised | they differ only in function and capacity, so they are subclasses rather than new top-level concepts |
| `HarvestFleet` (all agents) | CORA RobotGroup | the machines pursue one shared goal: harvest and deliver the field at minimum J |
| `HarvestSystem` (the `Simulation`) | CORA RoboticSystem | robots plus supporting devices that are not robots: the silo unloading station, the fuel bowser, the radio command bus |
| `Field` | CORA RoboticEnvironment and 1873 2D metric grid map | a physical environment equipped for the robotic system (gate, yard, road to the silo). Its grid with cell size and geo-reference (GeoJSON loader) is a 1873 metric map with metadata |
| `SemanticMapCell` | 1873 grid map cell plus semantic label | each cell carries kind, standing yield, pass count and trampled flag: an occupancy-style cell enriched with semantics |
| `CoverageGraph` (boustrophedon cells) | 1873 topological map | decomposition cells are nodes and lane transitions are edges |
| `HarvestTask` (coverage route) | 1872.2 behaviour towards a goal | the route is the harvester's planned behaviour for its goal of covering its zone |
| `ServiceTask` (serve h) and grain transfer | 1872.2 behaviour; CORA/AuR interaction | the transfer is a physical interaction between two robots, gated by the R7 adjacency rule |
| `DispatchPolicy` (rules, auction, learned, GP, selection) | 1872.2 decision making of an autonomous agent | every policy maps the same observation to the same action set, which makes the autonomy level comparable |
| `SafetyConstraint` (R1 to R10) | 7007 norms | R1 to R9 are safety norms of the physical world. R10 is a legal norm (LFT shift limits) protecting human operators |
| `AccountabilityRecord` | 7007 accountability and transparency | records who decided (actor), on what (subject), what (decision), why (rationale, alternatives) and which norm applied (constraint) |
| `TelemetryRecord` | CORA POS pose | position (cell) plus orientation (heading) per robot per tick |
| `Operator` | SUMO Human; 7007 stakeholder | humans whose working time the system must protect. Crew changes are logged |
| `Supervisor` | 7007 human oversight; 1872.2 deliberative layer | slow strategic directives, every one validated against norms and logged |

## Glossary of the four "kinds of thing"

The brief asks us to separate four terms that were often confused in past cohorts. We use them this way everywhere (docs, code, paper, slides):

| term | meaning here | example |
|---|---|---|
| **agent** | a decision-making entity in the *model*: it has state x_k(t) and acts through the action set | cart C1 choosing SERVE(H0) |
| **robot** | the *ontology* concept (CORA Robot) an agent instantiates. It belongs to the description, not the code | "C1 is a Robot of the HarvestFleet RobotGroup" |
| **Unity object** | a GameObject in the visualisation that renders an agent. It has no logic of its own and only interpolates telemetry | the `Cart_C1` prefab instance |
| **software component** | a module of the program: world, simulation, decision, telemetry, bridge, supervisor, learn, hh, unity | `harvest_swarm/decision/dispatch.py` |

Other terms: a **machine** is the physical vehicle (an S7 700 or an 8R + Kinze 1121). A **policy** is a dispatch decision function. The **shield** is the rule-enforcing move resolver. A **run** is one seed of one configuration. A **family** is a scenario generator spec.
