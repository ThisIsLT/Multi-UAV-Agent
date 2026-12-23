# Flight simulation

This directory contains four local simulation modes, their agent code, recording tools and an English vehicle guide. The web pages display recorded results. Run the Python programs locally to create new recordings.

## Start with the CPU examples

Use Python 3.10 or newer. Run these commands from the directory containing this README.

```sh
python -m pip install -r requirements.txt
python run.py check
python run.py demo
python run.py demo air --details
python run.py demo tracking --details
```

The examples make no network requests. The air example uses a flat test surface, scripted English decisions and generated camera patches. It runs 64 pilots, 128 camera views, radio delivery and 20 physics steps. The three ground examples project a synthetic roof into a depth image and use the real proposal filter, studio prior and local tracking code. The tracking example passes a previous exposure to a second pilot. These tests establish that the code paths run. The synthetic observations do not measure mission accuracy.

The checks also exercise a valid handover, a sight interruption, a range gap, stale local keys, unmatched tools and malformed English responses. The full repository includes [vehicle models](vehicles/README.md). The compact source download can omit those meshes. The CPU examples still work without them.

## Choose a simulation

| Mode | Default task | Main modules |
| --- | --- | --- |
| `air` | 16 orange searchers and 48 blue aircraft in a 1,500 m square | [Controller](rt_suite/air/focus3_local.py), [radio](rt_suite/air/fly.py), [referee](flight16x48/referee.py) |
| `static` | 16 observers, 38 parked vehicles, 240 m square | [Ground driver](rt_suite/run_ground.py), [placement](rt_suite/ground/placement.py) |
| `moving` | 38 vehicles including 8 moving vehicles, motion recognition and class reporting | [Traffic](rt_suite/ground/traffic.py), [perception](rt_suite/ground/perceive.py) |
| `tracking` | Same mixed traffic, with local follow actions, handovers and observer-side track restoration | [Track controller](rt_suite/tracks.py), [turn-aware ledger](rt_suite/turn_test.py) |

Air starts use the northwest 50 m square for the searchers and 48 other grid cells for the blue team. The two teams share the same 4 m/s speed limit and common motion bounds. Each aircraft has front and downward cameras with a 30 degree cone around each mounting axis. Cameras sample at 4 Hz, physics advances at 20 Hz and the nominal model request interval is 12 s per pilot. Air discovery requires 21 consecutive exposures across five seconds, with a visible pixel from an observer within 5 m at each exposure. The referee checks continuous distance coverage between samples. Handover can preserve continuity. Visibility between exposures is unmeasured.

The ground detector uses simulated metric depth, camera calibration and a [2,560-example shape bank](config/roof7.npz). A 3D fit produces a shortlist. Agents receive the [class guide](config/atlas.jpg), measured proposals and current images when a candidate is present. Frame-local keys and class codes serve different purposes. A report ledger aggregates local observations. It cannot issue commands to a pilot. Instance masks and reference layouts reside on the renderer and evaluation side. They are excluded from online pilot inputs. These conditions matter when comparing scores to RGB-only experiments.

## Prepare local Tokyo assets

The full ground simulation uses Windows named shared memory and background workers. All full modes require a working standalone OpenGL 3.3 context. Install the larger dependency set only when needed.

```sh
python -m pip install -r requirements-full.txt
```

Use the [Tokyo scene project by Yong Su](https://github.com/jeantimex/tokyo) and the [scene notice](../../scenes/licenses/tokyo.txt). Follow the upstream instructions to obtain compatible source and public data. This adapter expects the Tokyo Station scene, tile format 7, 256 m tiles, and the matching aerial texture index. Check the [scene catalog](../../scenes/catalog.json) for the coordinate reference and sources. A different checkout or different imagery can change the results. The public release excludes the city tiles, orthophotos and historical surveys.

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

The projection program also accepts `air` or `ground`. The air builder projects the highest visible surface and merges terrain elevations. The ground builder projects road and road-paint layers into code 7 and all remaining surfaces into code 0. The historical ground survey used a separate semantic renderer. The new ground projection can change parking locations and scores. Store both input rasters with the experiment when exact replication matters. The command `--output` controls the parent directory for both generated rasters.

The original mesh and height inputs used in local validation produced 56 buffers and 5,151,328 triangles. The air raster regenerated byte for byte on that setup. Other environments may differ in floating-point rasterization. Treat generated city data separately from the vehicle pack and retain the upstream map, imagery and database notices when redistributing derivatives.

## Run and audit

```sh
python run.py air Air01 --seconds 12
python run.py static Parked01 --seconds 12
python run.py moving Mixed01 --seconds 12
python run.py tracking Follow01 --seconds 12
python run.py audit Air01
python run.py audit Follow01
```

Choose a new run name every time. Full recording can consume considerable disk space. The air default is 540 seconds and the ground default is 24 seconds. Start with a short run. The air camera archive includes all 128 views per exposure.

Use `--seed` to set the layout. On the ground, `--n` accepts square team counts up to 64, `--count` accepts 1 through 120 vehicles and `--moving` selects up to 24 eligible vehicles in mixed modes. Some combinations exceed the available small vehicle variants or street capacity. The placement code rejects those cases. Use `--filter 13 14` to prioritize box and refrigerated trucks. Other vehicles remain in the scene. See [class codes](config/catalog.json), [air settings](config/air.json) and [ground settings](config/ground.json).

The offline controller is the default. For a paid model run, supply `QWEN_API_KEY` or `DASHSCOPE_API_KEY` in the environment, select an available vision model with `QWEN_MODEL`, and append `--qwen`. Use `QWEN_BASE_URL` for a compatible HTTPS service root ending in the API version. The [transport](flight16x48/provider.py) appends the chat completions path. This option sends images and prompts to the chosen provider. Keep credentials out of the repository and browser. The English transport requires a single JSON decision, a valid tool vocabulary and a rationale chosen from a fixed English list. Invalid responses get an English rejection status. The policy then checks the skill pair, local key, shortlist and timing as applicable. This stricter protocol can change model behavior relative to earlier experiments.

Air recordings include actions, wire packets, delivery records, tool use, requests, camera evidence and referee outcomes. Ground recordings include frame metadata, image hashes, reports and action histories. Per-frame private evaluation data stays in the local run directory. Confirm the closed run with `audit` before drawing conclusions. Do not commit run directories.

## Regenerate the vehicle guide

Use the full vehicle pack and the larger dependency set. Install Segoe UI or DejaVu Sans for labels. These commands generate new outputs and leave the packaged guide intact.

```sh
python render_guide.py new-guide.jpg
python build_prior.py new-prior
```

The CPU [gallery renderer](render_guide.py) uses a depth buffer for both views and fits each model separately. Image scale is illustrative. The [prior builder](build_prior.py) samples independent studio variants. See [vehicle credits](vehicles/README.md) for the Mint CC0 sources.

## Scope of validation

The English port passed CPU checks and short offscreen simulations with the local Tokyo assets and no online calls. Air and static ran for two seconds each, moving for three seconds and tracking for four seconds. Each recording passed its closed-run audit. A two-second tracking run using the newly projected ground survey also passed. The air checks were too short to satisfy the five-second discovery rule. They test recording and execution. These checks do not establish longer-run performance or English Qwen accuracy.

