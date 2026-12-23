# Multi-UAV-Agent

An English research site and simulator for multi-agent flight in urban scenes. Inspect a single aircraft, replay a whole team or trace a model decision back to the input and tools that produced it.

[Open the live replay](https://thisislt.github.io/Multi-UAV-Agent/#replay) · [Explore Tokyo and New York](https://thisislt.github.io/Multi-UAV-Agent/scenes/) · [Read the guide](https://thisislt.github.io/Multi-UAV-Agent/guide.html) · [Publish with GitHub Pages](#publish)

![Tokyo Station rendered in Procedural Tokyo](assets/cities/tokyo.jpg)

Tokyo view from [Procedural Tokyo by Yong Su](https://github.com/jeantimex/tokyo), with PLATEAU (MLIT Japan), GSI and © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). [Full scene credits](scenes/README.md).

## What is included

| Part | Contents | Start here |
| --- | --- | --- |
| Air search and evasion | 16 searchers, 48 evaders, 128 synchronized camera feeds, observation windows and radio records | [Air program](agent/flight/run.py) |
| Vehicle search | Six Tokyo recordings, 38 fine classes, stationary and moving targets, filtered instructions and identity tracking | [Vehicle guide](agent/flight/config/atlas.jpg) |
| Team tasks | Nine planar tasks with 135 recorded state boundaries, five local views per controlled aircraft and two survey views | [Task descriptions](docs/YARD.md) |
| Decision review | 152 paired action changes and a separate 12-order dispatch study | [All decisions](data/decisions.csv) |
| Scenes | Eight original camera presets, local render scripts, coordinate transforms and attribution | [Scene catalog](scenes/catalog.json) |
| English agent output | System instructions, planning and step prompts, tool choices, local replies, communications and action records | [Offline examples](data/english.json) |

Open `index.html` in a modern browser. The full site needs no installation, backend or secret. It works from a folder and from a GitHub Pages project URL. For a local HTTP preview, run this from the repository root and visit [the local preview](http://127.0.0.1:8080/).

```sh
python -m http.server 8080 --bind 127.0.0.1
```

The website replays existing evidence. Simulations run in Python on your own computer. The smaller code download on the site omits the historical media and vehicle meshes. Use the full repository to play the recordings or load all 132 CC0 vehicle assets.

## Run the English agents

Use Python 3.10 or newer. Start with offline runs. Choose a fresh output directory for each run. The yard tasks and their tests use the standard library.

```sh
python agent/yard/run.py --config agent/yard/configs/suite.json --out runs/yard
python agent/yard/run.py --task collection_delivery --prompt 0
python -m unittest agent.yard.test_release agent.yard.aero.protocol_tests
```

Install the CPU dependencies for air and ground examples and for local yard rendering. The demo exercises the English controller interfaces on small test inputs. It prints model prompts and simulated responses without contacting a provider.

```sh
python -m pip install -r requirements.txt
python agent/flight/run.py check
python agent/flight/run.py demo --details
python agent/yard/render.py runs/yard/collection_delivery/events.jsonl --round 5 --agent 0 --operations --out runs/cargo
```

For full Tokyo runs, follow the [flight asset and runtime guide](agent/flight/README.md). Download the referenced Tokyo source and prepare the scene, mesh cache and surface rasters locally. The full GPU ground path uses Windows shared memory. Regenerated road surfaces can change placements. The [nine-task guide](agent/yard/README.md) explains seeds, controller modes, optional model calls and offline rendering. [Recorded settings](configs/ground.json) describe historical trials and are separate from [launcher defaults](agent/flight/config/ground.json).

## Agent design

Each flight controller keeps local observations and received information. Camera tools estimate positions from simulated depth, calibrated geometry and image cues. The vehicle pipeline compares surface geometry with studio references. The air detector uses the opposing team's paint and depth measurements. These assumptions make perception easier than general outdoor recognition.

A planner can request a skill or select an allowed option. Controllers validate responses against a local action set and state before execution. Execution logs preserve the tool result, action and radio records. The independent evaluator has access to identities and visibility for scoring. The public ground replay includes a separately labeled evaluation overlay. Keep this website data out of online agent input.

- [Air observation](agent/flight/rt_suite/air/focus3_sight.py), [decision loop](agent/flight/rt_suite/air/focus3_local.py), [aircraft geometry](agent/flight/flight16x48/airframe.py) and [discovery evaluator](agent/flight/flight16x48/referee.py).
- [Candidate extraction](agent/flight/rt_suite/ground/vision.py), [reference matching](agent/flight/rt_suite/ground/roof.py), [tracking](agent/flight/rt_suite/coast.py) and [vehicle evaluation](agent/flight/rt_suite/score_ground.py).
- [Team task rules](agent/yard/scenario3.py), [intent selection](agent/yard/intent3.py), [reply contract](agent/yard/protocol.py), [episode execution](agent/yard/runner.py) and [illustrative renderer](agent/yard/render.py).
- [Publication tools](docs/BUILD.md), [recorded run metadata](data/runs.json), [replay format](docs/RECORDINGS.md) and [publication checker](tools/verify.py).

### Model access and language

Offline is the default. The local Python launchers support optional paid Qwen requests. Set `QWEN_API_KEY` or `DASHSCOPE_API_KEY` in the local process environment and select a compatible `QWEN_MODEL` if needed. Review the relevant guide before enabling `--qwen`. The flight adapter sends images and text. The portable yard adapter sends scoped text observations. Both enforce structured replies with approved English reasons. Invalid replies fall back to local control. Never put a credential in an HTML file, public repository, screenshot or recorded example.

The archived multimodal experiments predate the English port. Replay labels are English renderings of structured fields. One separately labeled air example translates a prior response. Raw provider text is excluded. New English examples come from offline tests. Model quality under English prompts has not been remeasured here.

## Recordings

All 16 recordings are from Tokyo. New York is a second scene with verified rendering and camera presets. The gallery contains no NYC flight scores.

| Recording | Task | Recorded result |
| --- | --- | --- |
| AirRT3Local | 540 s at 4 Hz with 20 Hz physics | 24 of 48 targets qualified |
| StaticStable | Parked vehicles | 96 of 120 jointly correct |
| AtlasExtraStatic | Extra reference views | 105 of 120 jointly correct |
| TaskCodes | Fifteen requested classes | 25 of 30 eligible vehicles jointly correct |
| MixedV3 | Moving and stationary vehicles | 71 of 76 jointly correct |
| TurnEast | Tracking through turns | 71 of 76 jointly correct, IDF1 0.825 |
| TurnWest | Second turn layout | 68 of 76 jointly correct, IDF1 0.813 |
| Y3PlanA | Nine tasks with different scoring rules | Six satisfied, one unsatisfied, two reward-only |

The ground joint metric requires a matching location within 3 m and the correct fine class. False and duplicate tracks remain separate. Read [the scoring and evidence notes](docs/RECORDINGS.md) before comparing rows. A difference across recordings alone cannot establish a module's effect.

## Scene and task references

- [Procedural Tokyo](https://github.com/jeantimex/tokyo) by Yong Su. Scene sources include [Project PLATEAU, MLIT Japan](https://www.mlit.go.jp/plateau/) and [GSI](https://maps.gsi.go.jp/development/ichiran.html).
- [Slop New York](https://github.com/mrdoob/slop-newyork) by Mr.doob. The gallery uses a lightweight WebGL 2 renderer, building and road data from [NYC Open Data](https://opendata.cityofnewyork.us/) and selected layers from the upstream project. The upstream project also references [MTA station data](https://data.ny.gov/Transportation/MTA-Subway-Entrances-and-Exits-2024/i9wp-a4ja).
- Both projects include data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under [ODbL](https://opendatacommons.org/licenses/odbl/1-0/). See the [gallery credits](scenes/index.html#credits) and [technical notes](scenes/README.md) for layer details and MIT notices.
- The nine-task simulation is an independent implementation informed by the [AeroWeaver task appendix](https://github.com/Admire-ljb/AeroWeaver/blob/main/docs/PAPER_APPENDIX.md#task-specifications). Its results apply to the rules in this repository.
- The [vehicle inventory](agent/flight/config/vehicles.json) identifies [Mint](https://mint.gg/free-3d-models) models and source digests. [Manrope](https://fontsource.org/fonts/manrope) is bundled under the [SIL Open Font License](assets/manrope-OFL.txt).

<a id="rights"></a>
## Rights and reuse

Third-party code, geographic data, fonts and vehicle meshes retain their own terms. Preserve notices and attribution. The research code and experiment records have no blanket open-source license in this edition. Contact the repository owner for permissions not already granted by a source license.

<a id="publish"></a>
## Publish

1. Create an empty public GitHub repository. Name it `USERNAME.github.io` for a personal homepage or `Multi-UAV-Agent` for a project site. Substitute your actual GitHub username. Keep GitHub's initial README, license and gitignore options unchecked.
2. Open a terminal **inside the folder that contains this README, index.html and .nojekyll**. Use the full site, including `data`, `assets`, `downloads`, `scenes` and `agent`. Leave private runs and local simulator caches outside this folder.
3. Run the following commands after replacing `USERNAME` and `REPOSITORY`. Review staged files before committing.

```sh
python tools/verify.py
git init -b main
git add .
git status --short
git commit -m "Publish Multi-UAV-Agent"
git remote add origin https://github.com/USERNAME/REPOSITORY.git
git push -u origin main
```

4. Open the repository's **Settings → Pages**. Under **Build and deployment** choose **Deploy from a branch**, then **main** and **/(root)**. Save. [GitHub's publishing instructions](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) explain this setting.
5. Follow **Visit site** after the Pages deployment succeeds. The address is `https://USERNAME.github.io/` or `https://USERNAME.github.io/Multi-UAV-Agent/`. Check the Tokyo/New York switch, play one recording and download the source archive. GitHub's [creation guide](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site) and [site limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) cover the two repository types and size limits.

The site uses relative paths. It can be served below a repository path without editing a base URL. Upload extracted files through Git. A ZIP placed in the repository root is only a download. For an existing site, create a separate project repository to avoid replacing its homepage.
