# Literature notes (verified bibliography)

Every entry in `literature.bib` was checked against Crossref (DOI resolves, authors/venue/pages match), arXiv, PMLR, JMLR or the IEEE SA page. Keys below match the bib. Items marked (arXiv) have no DOI by design.

## A. Agricultural fleet and in-field logistics
- `bochtis2009vrp1`, `bochtis2010vrp2` (Biosyst. Eng. 104, 105): field logistics modelled as a VRP with field-work tracks as the "customers", with capacity-limited units (unloading/refill points). Implement: treat harvest passes as service nodes, grain-cart trips as capacity-constrained routes; objective = non-working travel distance/time.
- `sorensen2010fleet` (Biosyst. Eng. 105, 41-50): conceptual fleet-management model (planning, execution, monitoring layers). Use for the dispatcher/agent architecture framing.
- `jensen2012inter` (Comput. Ind. Eng. 63, 1054-1061): in-field and inter-field path planning for transport units, A*-style routing over a field topology with headland/track constraints. `bochtis2010infield` (Comput. Electron. Agric. 74, 80-90): service-unit navigation aiding, i.e. where the cart should meet the combine.
- `seyyedhasani2017vrp`, `seyyedhasani2018fleet`: VRP with multiple vehicles to cut field completion time; the 2018 paper is a fleet-routing study. Use as baseline/benchmark for makespan metrics.
- Not found/verified: a dedicated CTF/compaction-aware combine-cart scheduling paper. Not cited. (Only the 2017 Springer chapter on CTF route planning surfaced, Sorensen, Rodias, Bochtis; not added to bib.)

## B. Coverage path planning
- `choset2000coverage` (Auton. Robots 9, 247-253): boustrophedon cellular decomposition, complete coverage via cells split at critical points, adjacency graph traversed (Eulerian-style) with back-and-forth sweeps. Implement for non-rectangular fields/obstacles; for a plain rectangle it reduces to a single lawnmower.
- `galceran2013cpp` (RAS 61, 1258-1276): survey; taxonomy of exact/approximate cellular decomposition, grid-based (spanning tree), and Morse. Cite for CPP positioning.
- `oksanen2009cpp` (J. Field Robot. 26, 651-668): CPP for agricultural machines with headlands, field split into trapezoids, track-order optimisation. `jin2010cpp` (Trans. ASABE 53, 283-295): optimal coverage on 2D surfaces, selects driving direction minimising turns/passes. Use for headland turns and pass direction choice.
- `kapoutsis2017darp` (J. Intell. Robot. Syst. 86, 663-680): DARP divides area into equal connected regions per robot (then STC per region); gives balanced multi-combine partitions.

## C. MAPF and search
- `hart1968astar` (IEEE TSSC 4, 100-107): A*; optimal with admissible heuristic; worst case O(b^d).
- `silver2005cooperative` (AIIDE 1, 117-122): HCA*, WHCA* (windowed, reservation table, reverse resumable A* heuristic). Incomplete, fast; fits our dynamic prioritised planner.
- `sharon2015cbs` (AIJ 219, 40-66): CBS, two-level search over a constraint tree; optimal; exponential in number of conflicts. Conflict types: vertex, edge (swap). Implement low-level A* in space-time with vertex/edge constraints.
- `ma2019pbs` (AAAI 33, 7643-7650): PBS, priority-tree search, incomplete but fast. `stern2019mapf` (SoCS 10, 151-158; presented 2019, Crossref indexes online date 2021): MAPF definitions, conflict types (vertex, edge/swap, following, cycle), objectives (makespan, sum of costs), benchmarks. Use as the formal definition.
- `yu2013intractability` (AAAI 27, 1443-1449): optimal MAPF (makespan, and sum of costs) is NP-hard on graphs; justify using heuristics/prioritised planning at scale.

## D. Task allocation
- `gerkey2004taxonomy` (IJRR 23, 939-954): ST/MT, SR/MR, IA/TA taxonomy. Our cart-to-combine dispatch is ST-SR-IA/TA (time-extended when queued): iterated assignment is polynomial (OAP), time-extended is NP-hard.
- `dias2006market` (Proc. IEEE 94, 1257-1270): market-based coordination survey (auctions, bids, leaders). `lagoudakis2005auction` (RSS I): auction-based multi-robot routing; SSI-style sequential single-item auctions with bounded suboptimality for some team objectives. The Koenig et al. AAAI SSI papers could not be confirmed in this session and are not cited; cite Lagoudakis 2005 for SSI.
- `kuhn1955hungarian` (NRL Q. 2, 83-97): Hungarian method, O(n^3) optimal assignment; use for per-step cart-combine matching.

## E. Learning
- `yu2022mappo` (NeurIPS 35, 24611-24624): MAPPO, PPO with centralised value function works strongly in cooperative games. Use as the CTDE learner. `schulman2017ppo` (arXiv 1707.06347), `schulman2016gae` (arXiv 1506.02438, ICLR 2016): clip objective, GAE with lambda ~0.95. `lowe2017maddpg` (arXiv 1706.02275, NIPS 2017): CTDE origin.
- `kool2019attention` (arXiv 1803.08475, ICLR 2019) and `vinyals2015pointer` (arXiv 1506.03134, NIPS 2015): attention/pointer decoders for routing; candidate dispatch policy architecture over open requests.
- `ross2011dagger` (PMLR 15, 627-635): DAgger; imitate a heuristic/CBS expert with on-policy relabelling.
- `bertsekas1997rollout` (J. Heuristics 3, 245-262) and `bertsekas2013rollout` (Handbook of Comb. Opt., 2989-3013): rollout with a base heuristic never worse than the base (sequential improvement). Cheap online improvement over a dispatch heuristic.
- `bengio2021ml4co` (EJOR 290, 405-421): ML for CO taxonomy (end-to-end, learning to configure, in-the-loop). `shahriari2016bo` (Proc. IEEE 104, 148-175): BO for tuning hyperparameters/heuristic weights.
- Venue caveat: ICLR/NIPS venues for the arXiv-only entries come from prior knowledge; the arXiv pages themselves were verified, OpenReview/NIPS pages were not opened.

## F. Hyper-heuristics and GP
- `burke2013hyper` (JORS 64, 1695-1724): selection vs generation hyper-heuristics, constructive vs perturbative. `burke2019classification` (Handbook of Metaheuristics, 453-477; Crossref lists online 2018, book 3rd ed. 2019; the original 2010 chapter exists, DOI 10.1007/978-1-4419-1665-5_15, not in bib).
- `nguyen2017gp` (Complex Intell. Syst. 3, 41-66): GP for production scheduling, dispatching-rule evolution with terminal/function sets. Implement: evolve priority function over (cart distance, queue, fill level, ETA) terminals.
- `koza1992gp` (MIT Press, ISBN 0262111705; verified via Open Library only). `fortin2012deap` (JMLR 13, 2171-2175): DEAP library; use gp.PrimitiveSet.

## G. Ontologies and standards
Official pages were reachable only for 7007; for 1872.2/1873 the IEEE SA detail pages did not return usable text, so scope below comes from search summaries of IEEE/working-group pages. Class-level definitions could NOT be confirmed from standard text (paywalled, full texts blocked). Verify names against the ontology files before citing them as normative.
- `ieee1872_2015` (IEEE Std 1872-2015, published 2015-04-10; DOI 10.1109/IEEESTD.2015.7084073): scope: core ontology (CORA) for representing and reasoning about knowledge in robotics and automation, plus supporting ontologies and the ontology-engineering methodology. Built on SUMO and ISO 8373:2012 (stated in `prestes2013core`, RAS 61, 1193-1204). Related: `schlenoff2012ieee`. Concepts reported by the task brief (Robot, RobotGroup, RoboticSystem, RoboticEnvironment, Device, Agent): consistent with secondary mentions of "robot, device, robotic system", but not confirmed class by class. Status note: IEEE lists a 2025 PAR to supersede it.
- `ieee1872_2_2021` (IEEE Std 1872.2-2021, approved 2021-09-23, published 2022-05-12; DOI 10.1109/IEEESTD.2022.9774339): extends CORA with autonomous-robotics ontologies; aims to identify hardware/software components giving a robot or robot group autonomy; covers design patterns, concepts/axioms, use cases. Secondary: `goncalves2021aur` (IEEE RAM 28, 171-173). Task/Behavior/Function/Capability/Goal/Plan names unconfirmed.
- `ieee1873_2015` (IEEE Std 1873-2015, DOI 10.1109/IEEESTD.2015.7300355): data models and an XML exchange format for 2D metric and topological maps for mobile robot navigation, indoor/outdoor, static maps only, hierarchy of map terms. Overview: `amigoni2018map` (RAM 25, 65-76). IEEE page lists it as Inactive-Reserved (2026-03-26) per search; recheck. Our SemanticMapCell maps to a metric (grid) map element plus semantic attributes; the standard does not cover dynamic objects.
- `ieee7007_2021` (IEEE Std 7007-2021, approved 2021-09-23, published 2021-11-12; DOI 10.1109/IEEESTD.2021.9611206): official page confirms title, year and purpose (ontologies at different abstraction levels with concepts, definitions, axioms and use cases for ethically driven robot design; domain-general). Secondary sources (`prestes2021first7007` RAM 28, 120-124; `houghtaling2024ethical` IEEE TSMC-S 54, 1791-1804): areas are norms and ethical principles, data privacy and protection, transparency and accountability, ethical violation management; axioms in Common Logic. Basis for mapping SafetyConstraint (norm) and AccountabilityRecord (accountability/transparency); exact class names still to be read from `houghtaling2024ethical`.

## H. Mesa
- `kazil2020mesa` (LNCS, SBP-BRiMS 2020, 308-317) and `terhoeven2025mesa3` (JOSS vol. 10, article 7668; DOI 10.21105/joss.07668): Mesa 3 moves to Python-native agent sets (AgentSet), drops the mandatory scheduler, and adds Solara-based visualisation. Speed: avoid per-step Python loops over cells (use numpy for the field grid), keep agents few, run headless with batch_run for experiments. The specific API details are from memory, not re-read from the paper; confirm against the JOSS paper.
