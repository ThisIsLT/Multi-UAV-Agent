# Flight simulation

Run the commands below from `agent/flight/` with Python 3.10 or newer. Start with the CPU examples to inspect the controller inputs, actions and messages. To record a new flight in Tokyo, prepare the city files and choose a simulation mode.

## Start with the CPU examples

The CPU examples run offline after you install the dependencies. They require no API key, city tiles or vehicle meshes.

```sh
python -m pip install -r requirements.txt
python run.py check
python run.py demo
python run.py demo air --details
python run.py demo tracking --details
python flight16x48/discover_check.py --selftest
```

Use `check` to validate the packaged source files, English response format and controller examples. A successful check ends with `CPU fixtures and English output checks passed.` The checks use a local response stub and do not contact a model service. They skip local recordings, downloaded scenes and Python environments.

Use `demo` to print one JSON object per mode. Pass a mode name to select one example and add `--details` to include prompts, actions and messages. The air example uses a flat surface, synthetic camera patches and scripted decisions. The ground examples project a synthetic vehicle roof into a depth image. The tracking example also passes a previous observation to a second pilot.

## Tokyo video scenarios

The [32-aircraft flight](sim/README.md) records 64 camera streams at 5 Hz. For the 64-aircraft static and 128-aircraft moving tasks, see the [2 km world](ground2km/world/README.md) and [mission guide](ground2km/mission/README.md). These use separate output directories and validation scripts.

## Choose a simulation

| Mode | Default task | Main modules |
| --- | --- | --- |
| `air` | 16 orange searchers and 48 blue aircraft in a 1,500 m square | [Controller](rt_suite/air/focus3_local.py), [radio](rt_suite/air/fly.py), [referee](flight16x48/referee.py) |
| `static` | 16 observers, 38 parked vehicles, 240 m square | [Ground driver](rt_suite/run_ground.py), [placement](rt_suite/ground/placement.py) |
| `moving` | 38 vehicles including 8 moving vehicles, motion recognition and class reporting | [Traffic](rt_suite/ground/traffic.py), [perception](rt_suite/ground/perceive.py) |
| `tracking` | Same mixed traffic, with local follow actions, handovers and observer-side track restoration | [Track controller](rt_suite/tracks.py), [turn-aware ledger](rt_suite/turn_test.py) |

Air starts use the northwest 50 m square for the searchers and 48 other grid cells for the blue team. The two teams share the same 4 m/s speed limit and common motion bounds. Each aircraft has front and downward cameras with a 30 degree cone around each mounting axis. Cameras sample at 4 Hz, physics advances at 20 Hz and the nominal model request interval is 12 s per pilot. Air discovery requires 21 consecutive exposures across five seconds, with a visible pixel from an observer within 5 m at each exposure. The referee checks continuous distance coverage between samples. Handover can preserve continuity. Visibility between exposures is unmeasured.

The ground detector uses simulated metric depth, camera calibration and a [2,560-example shape bank](config/roof7.npz). A 3D fit produces a shortlist. A ground model request contains a 384 by 384 JPEG. When it has candidates, the request also includes labeled crops, the [class guide](config/atlas.jpg), the measured dimensions, motion flags and candidate class codes. A pilot's local track key can span frames. The key is independent of the vehicle class and team track ID. The controller can use the preceding exposure's peer reports to choose a handoff. The team report ledger cannot issue commands to a pilot. Instance masks and reference layouts stay on the rendering and evaluation side. Keep depth and camera calibration available when replacing the input source.

## Prepare local Tokyo assets

The full ground simulation uses Windows named shared memory and background workers. All full modes require a working standalone OpenGL 3.3 context. Install the larger dependency set only when needed.

```sh
python -m pip install -r requirements-full.txt
```

Use the [Tokyo scene project by Yong Su](https://github.com/jeantimex/tokyo) and the [scene notice](../../scenes/licenses/tokyo.txt). Follow the upstream instructions to obtain compatible source and public data. This adapter expects the Tokyo Station scene, tile format 7, 256 m tiles, and the matching aerial texture index. Check the [scene catalog](../../scenes/catalog.json) for the coordinate reference and sources. Obtain the city tiles and orthophotos separately. The full repository includes the [vehicle models](vehicles/README.md) required for ground simulation. The compact source archive omits the GLB files.

The default tree is relative to the current working directory, except for the included vehicle directory. Override any item with the corresponding environment variable.

| Variable | Default | Required contents |
| --- | --- | --- |
| `FLEET_DATA` | `data` | Parent for Tokyo assets and rasters |
| `FLEET_TOKYO` | `data/tokyo` | Scene root with `src/shared/tileformat.js`, `src/shared/decks.js`, `src/world/meshing.js`, `public/tiles/tokyo/manifest.json` and `public/ortho/tokyo/index.json` |
| `FLEET_MESH` | `data/AirTilesV1` | Generated mesh buffers and `geometry.json` |
| `FLEET_TERRAIN` | `data/tokyo1700.npz` | Air elevation surface, 3,400 by 3,400 at 0.5 m |
| `FLEET_SURVEY` | `data/ground/tokyo.npz` | Ground elevation and road classes, 2,048 by 2,048 across 1,050 m |
| `FLEET_VEHICLES` | `vehicles` beside this README | `models` with GLBs listed in [the inventory](config/vehicles.json) |
| `FLEET_RUNS` | `runs` | Destination for new recordings |

Run the following from this directory after placing the Tokyo source and public files under `data/tokyo`. Use Node.js with ES module support for mesh generation. If a cache or survey is already available, skip that step. Use a fresh output directory for a rebuild.

```sh
node flight16x48/airtiles.mjs
python build_surveys.py both
```

Use `python build_surveys.py air` or `python build_surveys.py ground` to generate just one raster. Use `--output` to choose the parent directory and set `FLEET_TERRAIN` or `FLEET_SURVEY` to the new file path if needed. The air builder combines the highest visible surface with terrain elevations. The ground builder assigns code 7 to road and road-paint layers and code 0 to other surfaces. This mask controls where vehicles can park.

Keep the generated rasters with their source tile versions. The archived ground layouts used a separate semantic road survey. Rebuilding that layer from the mesh may change parking locations and routes even with the same seed. Preserve the upstream map, imagery and database notices when redistributing derivatives.

### Reconstruct the display layer

For an offline illustration, point `FLEET_MESH` at a new, empty directory and run `node flight16x48/airtiles.mjs --presentation`. The [street filter](flight16x48/streets.mjs) samples footprints against carriageways across tile boundaries, omits structures with at least 18% overlap and smooths road grades. It adjusts water and bridge elevations for the Tokyo Station display. Both renderers recognize `display.json` in this cache and load the [display shader](flight16x48/display.glsl). The audit file lists the excluded source objects by tile and zero-based index.

These are visual approximations. The overlap test can also suppress real structures at different elevations. For the original reference simulations, restore the original `FLEET_MESH` setting. The 32-aircraft scenario uses this filtered mesh for sensors and visibility, while retaining the original navigation survey. See the [scenario notes](sim/README.md).

## Run and audit

Choose one of the following commands after preparing the required assets. Give each run a unique name. These examples limit recording to 12 simulated seconds.

```sh
python run.py air Air01 --seconds 12
python run.py static Parked01 --seconds 12
python run.py moving Mixed01 --seconds 12
python run.py tracking Follow01 --seconds 12
```

Allow enough disk space for camera recordings. The air default is 540 seconds and the ground default is 24 seconds. Start with a short run. The air archive stores a 128 by 128 JPEG preview of each of the 128 camera views per exposure. The model receives the front and downward JPEGs from its own aircraft and an optional crop. The detector uses full 448 by 448 RGB and depth. The referee reads visibility masks and sends retirement notices after confirmation.

Use `--seed` to set the layout. On the ground, `--n` accepts square team counts up to 64, `--count` accepts 1 through 120 vehicles and `--moving` selects up to 24 eligible vehicles in mixed modes. Some combinations exceed the available small vehicle variants or street capacity. The placement code rejects those cases. Use `--filter 13 14` to prioritize box and refrigerated trucks. Other vehicles remain in the scene. See [class codes](config/catalog.json), [air settings](config/air.json) and [ground settings](config/ground.json).

## Load a recorded scenario

The [air settings in the project root](../../configs/air.json) summarize the featured flight. The runtime reads [the local air settings](config/air.json). The two use the same seed, duration and motion limits. Model calls require explicit opt-in. Ground runs use [local defaults](config/ground.json) unless you choose a preset from [the six recorded configurations](../../configs/ground.json).

```sh
python run.py static Parked02 --preset StaticStable
python run.py static Gallery02 --preset AtlasExtraStatic
python run.py static Filter02 --preset TaskCodes
python run.py moving Mixed02 --preset MixedV3
python run.py tracking East02 --preset TurnEast
python run.py tracking West02 --preset TurnWest
```

Presets load the recorded task parameters, filter and controller flags. For example, `MixedV3` allows peer following, while the default `moving` example disables it. `TurnEast` and `TurnWest` use the turn-aware reporting ledger. Command-line parameters such as `--seconds` and `--seed` override the preset. These commands start new runs. The English prompts, available assets and asynchronous model response times can change the resulting trajectories and reports.

## Optional Qwen calls

The offline controller is the default. For a paid model run, supply `QWEN_API_KEY` or `DASHSCOPE_API_KEY` in the environment, select an available vision model with `QWEN_MODEL`, and append `--qwen`. Use `QWEN_BASE_URL` for a compatible HTTPS service root ending in the API version. The [transport](flight16x48/provider.py) appends the chat completions path. This option sends images and prompts to the chosen provider. Keep credentials out of the repository and browser. The English transport requires a single JSON decision, a valid tool vocabulary and a rationale chosen from a fixed English list. Invalid responses get an English rejection status. The policy then checks the skill pair, local key, shortlist and timing as applicable.

## Inspect a recording

After a run finishes, pass its name to the auditor. For example, use the following command for `Air01`.

```sh
python run.py audit Air01
```

The auditor reads a completed local run under `FLEET_RUNS` without rewriting results. Keep the same flight code, class guide and shape bank for ground audits. Keep the original `FLEET_TERRAIN` raster for air audits. The website replay extracts do not include the raw evidence needed for this command. A successful audit prints `Audit passed for Air01`.

Air recordings include actions, wire packets, delivery records, tool use, requests, camera evidence and referee outcomes. Ground recordings include frame metadata, image hashes, reports and action histories. Per-frame private evaluation data stays in the local run directory. Keep these directories separate from public examples.

## Read the ground scores

The [offline evaluator](rt_suite/ground/offline.py) associates each proposal with the instance at its anchor pixel and requires a 3D center error of at most 3 m. For each vehicle in one camera exposure it keeps the closest eligible proposal. The [team scorer](rt_suite/score_ground.py) checks the 3 m limit again on the reported position.

* **Moving-track IDF1** applies the [identity F1 formula of Ristani et al. (2016)](https://arxiv.org/abs/1609.01775) to those associations. It counts moving predictions with at least two observations, quality of at least 0.35 and at least one strong fit. Unmatched predictions and moving predictions on static vehicles count toward the prediction total. The reference total counts every moving vehicle at every 4 Hz step, including occluded steps. Each true ID and predicted track contributes a count of matched steps. A single maximum-weight one-to-one assignment across the sequence gives IDTP. The score is `2 * IDTP / (reference steps + predicted steps)`. Class agreement is not required. The class filter does not restrict this metric. Use moving scenarios for comparisons.
* **Motion recall** uses the lowest-error eligible team report per vehicle and step, then checks the motion flag. Joint motion recall also requires the correct class at that step. The identity assignment does not enter either recall score.
* **Handoffs** count changes of reporter between successive matched moving reports, including across gaps. **Identity retained** counts the subset that kept the same team track ID. These counters alone cannot establish that a peer packet caused the transfer.
* **Joint vehicle count** uses the most frequent confirmed track per vehicle and the most frequent class on that track. It does not enforce a global assignment between vehicles and tracks. The `error_m` summary covers matched samples within the distance gate, so it omits missed vehicles and rejected reports.

The CPU check includes a track split and a missed step. The separate discovery self-test checks the air referee geometry and braking on an in-memory surface.

## Regenerate the vehicle guide

Use the full vehicle pack and the larger dependency set. Install Segoe UI or DejaVu Sans for labels. These commands generate new outputs and leave the packaged guide intact.

```sh
python render_guide.py new-guide.jpg
python build_prior.py new-prior
```

The CPU [gallery renderer](render_guide.py) uses a depth buffer for both views and fits each model separately. Image scale is illustrative. The [prior builder](build_prior.py) samples independent studio variants. See [vehicle credits](vehicles/README.md) for the Mint CC0 sources.
