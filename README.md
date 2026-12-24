# Multi-UAV-Agent

[Project page](https://thisislt.github.io/Multi-UAV-Agent/) · [Air search](https://thisislt.github.io/Multi-UAV-Agent/#fleet) · [Ground search](https://thisislt.github.io/Multi-UAV-Agent/#demos) · [Replay viewer](https://thisislt.github.io/Multi-UAV-Agent/#replay) · [Scene gallery](https://thisislt.github.io/Multi-UAV-Agent/scenes/) · [User guide](https://thisislt.github.io/Multi-UAV-Agent/guide.html) · [Citation](#citation)

Python tools for multi-UAV search, vehicle tracking and team coordination. Run a task locally, inspect the messages and actions for each aircraft, or open the [replay viewer](https://thisislt.github.io/Multi-UAV-Agent/#replay) without installing anything.

[![Tokyo air search with 32 aircraft and 64 synchronized views](data/fleet/wall.jpg)](https://thisislt.github.io/Multi-UAV-Agent/#fleet)

## Quick start

Use Python 3.10 or later. Download and extract the [source package](https://thisislt.github.io/Multi-UAV-Agent/downloads/multi-uav-agent-code.zip) for the offline examples. Run the following commands from the folder that contains `agent/`. The first example only uses the Python standard library.

```sh
python agent/yard/run.py --task collection_delivery --out runs/first
```

Open `runs/first/suite.json` for the task summary. To follow a single aircraft, read `runs/first/collection_delivery/events.jsonl` one line at a time. Each record groups observations by aircraft ID in `state`. Look up the same ID in `choices` for the selected tool and check `execution` for the resulting action. The last record contains the terminal observation. Use a new or empty output directory for each run.

## Render a frame

Install the optional image dependencies and render round 5 of the task above.

```sh
python -m pip install -r agent/yard/requirements-render.txt
python agent/yard/render.py runs/first/collection_delivery/events.jsonl --round 5 --agent 0 --side 1024 --labels --out runs/cargo
```

Open `runs/cargo/005-oblique.png` for the scene or `005-U00-front.png` for the forward view. The local renderer uses a simplified yard. `--labels` marks the aircraft on the overview. Add `--operations` for pickup and delivery illustrations.

## Select a task

| Goal | Command |
| --- | --- |
| List task and controller options | `python agent/yard/run.py --help` |
| Preview a collector’s initial prompt | `python agent/yard/run.py --task collection_delivery --prompt 0` |
| Run one task with a fixed seed | `python agent/yard/run.py --task coverage --seed 42 --out runs/coverage` |
| Run all nine team tasks | `python agent/yard/run.py --config agent/yard/configs/suite.json --out runs/yard` |

See [team tasks](docs/YARD.md) for the roles and rules. The [controller guide](agent/yard/README.md) describes the input format, communication settings and output files.

## Run the flight examples

For a full checkout with the replay assets and vehicle meshes, clone the repository. If you already have the source package, skip this step for the CPU examples.

```sh
git clone https://github.com/ThisIsLT/Multi-UAV-Agent.git
cd Multi-UAV-Agent
```

```sh
python -m pip install -r requirements.txt
python agent/flight/run.py check
python agent/flight/run.py demo air --details
python agent/flight/run.py demo tracking --details
```

The CPU examples print JSON using synthetic observations. Replace `air` with `static`, `moving` or `tracking` to change tasks. For 3D simulation, follow the [flight setup guide](agent/flight/README.md) to prepare the Tokyo tiles, mesh cache and ground surfaces. The ground simulator uses Windows shared memory. To reuse a recorded layout and controller settings, choose one of the six [ground presets](configs/ground.json) with `--preset`. See the [run commands](agent/flight/README.md) for each task.

## How an aircraft makes a decision

![Onboard perception, memory, planning, execution and communication](assets/architecture/agent.svg)

The reference air controller processes two views and simulated depth at 4 Hz. Each aircraft combines its observations with delivered reports in a local track store. Qwen selects a skill and a tool while the previous plan remains active. Execution checks the proposal against current tracks and computes the next flight and camera commands. Physics advances at 20 Hz.

Open the [interactive trace](https://thisislt.github.io/Multi-UAV-Agent/#trace) to follow a report from U58 to U36. Select **Qwen request** for the prompt summary and original images, then **Tool call** for the route calculation. Use the [30-second module timeline](https://thisislt.github.io/Multi-UAV-Agent/#timing) to step through the flight at 250 ms intervals. Choose [U11 tracking](assets/architecture/timing.svg) or [U36 responding to alerts](assets/architecture/timing36.svg) and open a cycle on the map. See the [message exchange](assets/architecture/exchange.svg) and [skill definitions](https://thisislt.github.io/Multi-UAV-Agent/#skills).

## Optional Qwen integration

The examples above run offline. For a model-backed task, set `QWEN_API_KEY` or `DASHSCOPE_API_KEY` and `QWEN_MODEL` in your local environment. Keep keys out of configuration files and browser code.

```sh
python agent/yard/run.py --task collection_delivery --mode plan --brief-id 0 --qwen --out runs/online
```

The `--qwen` flag sends observations to the configured provider and may incur charges. The team controller sends text. The flight controller can also send camera images.

The Tokyo videos use `qwen3.7-flash`. Each aircraft makes its own requests. See [per-aircraft intervals and token counts](https://thisislt.github.io/Multi-UAV-Agent/#usage) and the [model guide](docs/MODELS.md).

## Browse scenes and replays

Open the [Tokyo air recording](https://thisislt.github.io/Multi-UAV-Agent/#fleet) for the overhead map and 64 synchronized camera views at 5 Hz. Choose **Map + four cameras** for a closer view. Select any aircraft to enlarge its forward and downward cameras. **Inspect Qwen decisions** shows recorded inputs, replies and application times. See the [8 vs. 24 run instructions](agent/flight/sim/README.md).

The [ground player](https://thisislt.github.io/Multi-UAV-Agent/#demos) switches between a 64-aircraft survey and a 128-aircraft search for six moving classes. To rerun either flight, prepare the [Tokyo ground scene](agent/flight/ground2km/world/README.md) and follow the [mission instructions](agent/flight/ground2km/mission/README.md). The ground cameras capture at 2.5 Hz. Replay adds intermediate 3D renders for 5 Hz playback.

In the air and ground maps, each line follows an aircraft from takeoff to the displayed time. Darker sections show more recent positions. Use the **Trail age** scale in the videos to read elapsed seconds.

Open the [Tokyo and New York City gallery](https://thisislt.github.io/Multi-UAV-Agent/scenes/) to select a viewpoint or download its camera pose. Tokyo is the flight environment. New York City is available for viewing and rendering.

In [Flight records](https://thisislt.github.io/Multi-UAV-Agent/#replay), select any of the 224 aircraft and enter a simulation time. The map and cameras follow the selected sample. Use the module buttons to inspect observations, memory, communication, model requests, execution and tool calls. Try a [query and reply](https://thisislt.github.io/Multi-UAV-Agent/?flight=air&actor=3&frame=385&module=comm#replay), a [shared track](https://thisislt.github.io/Multi-UAV-Agent/?flight=static&actor=20&frame=50&module=memory#replay) or a [tracking decision](https://thisislt.github.io/Multi-UAV-Agent/?flight=moving&actor=79&frame=50&module=plan#replay).

Choose **Reference runs** for the earlier recordings. Select a task and aircraft, then move the time slider. **View JSON** opens the selected sample. **Copy replay link** saves the current task, time and aircraft in a URL. See [viewer controls](docs/RECORDINGS.md) and [setup notes](docs/BUILD.md).

### Selected reference runs

| Recording | Measure | Result |
| --- | --- | --- |
| AirRT3Local (16 vs. 48) | Within 5 m for 5 s and visible at all 21 samples | 24 of 48 aircraft |
| Extended gallery | Correct fine class and position within 3 m | 105 of 120 vehicles |
| East and west turns | [Moving-track IDF1](agent/flight/README.md#read-the-ground-scores), 3 m | 0.825 and 0.813 |
| Team tasks | Binary success | 6 of 7 tasks, with two additional reward-only tasks |

Each entry describes an individual run or the indicated set of tasks. The [run summaries](data/runs.json) include false tracks, duplicate reports and identity switches where applicable.

## Citation

If you use the software or a recording, cite the repository and include the commit and recording ID in your methods. For example, `TurnEast` identifies the east-turn tracking sequence in [the run catalog](data/runs.json).

```bibtex
@misc{thisislt2026multiuavagent,
  author       = {{ThisIsLT}},
  title        = {{Multi-UAV-Agent}},
  year         = {2026},
  howpublished = {Computer software, GitHub},
  url          = {https://github.com/ThisIsLT/Multi-UAV-Agent}
}
```

[Software BibTeX](CITATION.bib) · [Citation File Format](CITATION.cff) · [References BibTeX](docs/references.bib)

## References

- **Team tasks.** Jiabin Lou et al. [AeroWeaver](https://arxiv.org/abs/2609.18520) (2026). The nine tasks are independently implemented from the [task specifications](https://github.com/Admire-ljb/AeroWeaver/blob/main/docs/PAPER_APPENDIX.md#task-specifications). The [task guide](docs/YARD.md) describes local rules and extensions.
- **Identity tracking.** Ergys Ristani et al. [Performance Measures and a Data Set for Multi-Target, Multi-Camera Tracking](https://arxiv.org/abs/1609.01775) (2016). The [ground evaluator](agent/flight/rt_suite/score_ground.py) uses the IDF1 formula with project-specific spatial associations.
- **Language model.** Alibaba Cloud Model Studio, [qwen3.7-flash](https://www.alibabacloud.com/help/en/model-studio/qwen3-7-flash). The [request statistics](docs/MODELS.md) come from recorded provider responses.
- **Tokyo.** The simulator and gallery use a modified local build of Yong Su’s [Procedural Tokyo](https://github.com/jeantimex/tokyo/tree/1984760653e4800adeadcb3505b1e92347415dc3). Sources include [Project PLATEAU, MLIT Japan](https://www.mlit.go.jp/plateau/) and [GSI](https://maps.gsi.go.jp/development/ichiran.html).
- **New York City.** The gallery uses selected layers from Mr.doob’s [Slop New York](https://github.com/mrdoob/slop-newyork/tree/e35c06c0d896052a80ff117aefe8b99e978913d4) and [NYC Open Data](https://opendata.cityofnewyork.us/).
- **Map data.** Both projects include data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under [ODbL](https://opendatacommons.org/licenses/odbl/1-0/). See the [scene credits](scenes/index.html#credits), [source revisions and checksums](scenes/sources.json) and [technical notes](scenes/README.md) for layer details and MIT notices.
- **Models and typography.** The [pedestrian rigs](agent/flight/ground2km/world/assets/README.md) are from Innerscene under CC0. The [vehicle inventory](agent/flight/config/vehicles.json) lists the individual [Mint](https://mint.gg/free-3d-vehicle-models) sources, file hashes and licenses. [Manrope](https://fontsource.org/fonts/manrope) is bundled under the [SIL Open Font License](assets/manrope-OFL.txt).

<a id="rights"></a>
## Rights and reuse

The original code and software documentation are available under the [MIT License](LICENSE).

Third-party code, geographic data, fonts, pedestrian rigs and vehicle meshes retain their respective terms. See the [scene credits](scenes/index.html#credits) and [vehicle inventory](agent/flight/config/vehicles.json). For permission to reuse project recordings, screenshots or other research data beyond their applicable source terms, contact the repository owner.
