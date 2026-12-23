# Multi-UAV-Agent

[Project page](https://thisislt.github.io/Multi-UAV-Agent/) · [Flight replay](https://thisislt.github.io/Multi-UAV-Agent/index.html#replay) · [Decision analysis](https://thisislt.github.io/Multi-UAV-Agent/index.html#review) · [Scenes](https://thisislt.github.io/Multi-UAV-Agent/scenes/) · [Research guide](https://thisislt.github.io/Multi-UAV-Agent/guide.html) · [Code](https://github.com/ThisIsLT/Multi-UAV-Agent)

Multi-UAV-Agent studies how teams of simulated aircraft search an urban area, track moving targets and coordinate under partial observation. The recordings align camera frames with messages, tool calls and control actions. This makes it possible to compare what an agent knew when it requested a plan with what it knew when the reply arrived.

![Tokyo Station rendered in Procedural Tokyo](assets/cities/tokyo.jpg)

Tokyo Station in [Procedural Tokyo by Yong Su](https://github.com/jeantimex/tokyo). Sources include Project PLATEAU (MLIT Japan), GSI and © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). [Scene credits](scenes/README.md).

## Method

Each aircraft maintains local observations and receives messages from teammates. A planner selects a skill or an action from the available options. The controller checks whether the choice still applies before execution and falls back to local control if necessary. A separate evaluator uses target identities and visibility to score the resulting trajectories.

- **Air search and evasion.** Sixteen searchers and 48 evaders each carry a forward and a downward camera. The [detector](agent/flight/rt_suite/air/focus3_sight.py) combines team colors with simulated depth. The [controller](agent/flight/rt_suite/air/focus3_local.py) updates flights while the planner runs asynchronously. The [evaluator](agent/flight/flight16x48/referee.py) checks whether different observers maintain coverage through a handoff.
- **Vehicle search and tracking.** Sixteen aircraft survey a 240 m square. [Depth projection](agent/flight/rt_suite/ground/vision.py) estimates vehicle positions. [Shape matching](agent/flight/rt_suite/ground/roof.py) proposes classes from a [38-class reference guide](agent/flight/config/atlas.jpg). The [tracker](agent/flight/rt_suite/coast.py) links observations across frames. Instance labels remain on the evaluation side.
- **Team coordination.** [Nine tasks](docs/YARD.md) test coverage, pursuit, navigation, communication, formation control, delivery and goal concealment. Each role receives its own observations, messages and [legal actions](agent/yard/scenario3.py). The [controller](agent/yard/runner.py) records the selected plan and the action it executes.

## Recordings

All 16 [recorded runs](data/runs.json) use Tokyo. The [scene gallery](scenes/index.html) also includes New York City for visual comparison. The two cities have eight [camera presets](scenes/catalog.json) in total.

| Run | Task | Result |
| --- | --- | --- |
| AirRT3Local | 540 s of air search with 4 Hz cameras and 20 Hz physics | 24 of 48 evaders met the discovery criterion |
| StaticStable | Parked vehicles | 96 of 120 jointly correct |
| AtlasExtraStatic | Additional reference views | 105 of 120 jointly correct |
| TaskCodes | Search restricted to 15 requested classes | 25 of 30 eligible vehicles jointly correct |
| MixedV3 | Moving and stationary vehicles | 71 of 76 jointly correct |
| TurnEast | Tracking through turns | 71 of 76 jointly correct, IDF1 0.825 |
| TurnWest | Second turn layout | 68 of 76 jointly correct, IDF1 0.813 |
| Y3PlanA | Nine team tasks | Six succeeded, one failed and two report reward only |

An air discovery requires five continuous seconds within 5 m of a searcher, with direct visibility from a nearby searcher at every camera sample. A vehicle counts as jointly correct when the [scorer](agent/flight/rt_suite/score_ground.py) matches its position within 3 m and verifies its fine class. [Evaluation details](docs/RECORDINGS.md) include false tracks, duplicates and identity retention.

The simulator supplies calibrated depth and distinctive team colors. These results cannot establish performance with RGB alone. Runs also differ in seed and duration. For example, the two parked-vehicle runs lasted 16 and 24 seconds, so their score difference cannot isolate the effect of the reference guide.

## Decision analysis

In a separate audit of [152 model overrides](data/decisions.csv), the model improved six-step reward in 22 cases, matched the local default in 23 and reduced reward in 107. In 84 of those 107 losses, the same proposed action matched or beat the default when evaluated from the earlier request state. Both the agent's state and the available alternative can change while a reply is pending.

A separate [dispatch experiment](data/dispatch.json) measured whether two collectors followed the requested first-pickup order and completed delivery. One initial model assignment met both requirements in 11 of 12 cases. The first-color heuristic met them in seven and the tool baseline in none.

## Reproducibility

The nine-task baseline runs offline with Python 3.10 or later. The second command prints the initial prompt for the first collector. The tests compare recorded and simulated outcomes at the reference seed.

```sh
python agent/yard/run.py --config agent/yard/configs/suite.json --out runs/yard
python agent/yard/run.py --task collection_delivery --prompt 0
python -m unittest agent.yard.test_release agent.yard.aero.protocol_tests
```

The CPU examples exercise air and ground controllers on synthetic observations. The last command renders a delivery event from the preceding task run.

```sh
python -m pip install -r requirements.txt
python agent/flight/run.py check
python agent/flight/run.py demo --details
python agent/yard/render.py runs/yard/collection_delivery/events.jsonl --round 5 --agent 0 --operations --out runs/cargo
```

Full Tokyo simulations require the upstream city assets, mesh cache and surface rasters. The GPU ground simulation uses Windows shared memory. See the [flight experiments](agent/flight/README.md), [team task configurations](agent/yard/README.md) and [validation notes](docs/BUILD.md). Recorded settings for [air](configs/air.json), [ground](configs/ground.json) and [team tasks](configs/yard.json) can differ from the launcher defaults.

The [English examples](data/english.json) show prompts, tool calls and actions from offline tests. Optional Qwen calls use images and text in the flight controller and text alone in the current team task controller. The archived model runs used earlier prompts in Chinese. The English replay presents selected fields and a labeled translation of one air response. The recorded scores do not measure the effect of changing the prompt language.

## Scene and task references

- [Procedural Tokyo](https://github.com/jeantimex/tokyo) by Yong Su. Scene sources include [Project PLATEAU, MLIT Japan](https://www.mlit.go.jp/plateau/) and [GSI](https://maps.gsi.go.jp/development/ichiran.html).
- [Slop New York](https://github.com/mrdoob/slop-newyork) by Mr.doob. The gallery uses a lightweight WebGL 2 renderer, building and road data from [NYC Open Data](https://opendata.cityofnewyork.us/) and selected layers from the upstream project. The upstream project also references [MTA station data](https://data.ny.gov/Transportation/MTA-Subway-Entrances-and-Exits-2024/i9wp-a4ja).
- Both projects include data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under [ODbL](https://opendatacommons.org/licenses/odbl/1-0/). See the [gallery credits](scenes/index.html#credits) and [technical notes](scenes/README.md) for layer details and MIT notices.
- The nine-task simulation is an independent implementation informed by the [AeroWeaver task appendix](https://github.com/Admire-ljb/AeroWeaver/blob/main/docs/PAPER_APPENDIX.md#task-specifications). Its results apply to the rules in this repository.
- The [vehicle inventory](agent/flight/config/vehicles.json) identifies [Mint](https://mint.gg/free-3d-models) models and source digests. [Manrope](https://fontsource.org/fonts/manrope) is bundled under the [SIL Open Font License](assets/manrope-OFL.txt).

<a id="rights"></a>
## Rights and reuse

Third-party code, geographic data, fonts and vehicle meshes retain their own terms. Preserve notices and attribution. The research code and experiment records have no blanket open-source license in this edition. Contact the repository owner for permissions not already granted by a source license.
