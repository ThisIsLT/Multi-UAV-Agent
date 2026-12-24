# Tokyo aerial search demo

Eight search aircraft and 24 avoidance aircraft start together in a 1 km square. The searchers take off from different positions and altitudes in a 50 m corner square. One avoidance aircraft starts in each of the other 24 cells. The three adjacent cells favor nearer starts. Coordinates are meters east, up and south. The map spans X 0 to 1000 and Z 50 to 1050.

## Run

Use a fresh process in `agent/flight`. The adapter sets the team sizes before importing the shared flight modules. See [the asset guide](../README.md) for the Tokyo Station source, tile files, orthophotos and prerequisites. The [Tokyo scene](https://github.com/jeantimex/tokyo) and [its notices](../../../scenes/licenses/tokyo.txt) are separate from the simulation code.

Prepare the original mesh and survey once. Skip the two build commands if those assets are already available.

```sh
python -m pip install -r requirements-full.txt
node flight16x48/airtiles.mjs
python build_surveys.py air
```

Use a second cache for the demo. The following commands use PowerShell. Choose an empty directory for the first build. Reuse that directory for subsequent runs and skip the Node command.

```powershell
$env:FLEET_MESH = "data/TokyoDemoMesh"
node flight16x48/airtiles.mjs --presentation
python sim/fly32.py --out runs/camera-check --duration 1
python sim/audit32.py runs/camera-check
```

The camera check uses local control. For the full demo, provide `QWEN_API_KEY` or `DASHSCOPE_API_KEY` through the environment and keep it out of scripts and logs. The next command sends paid requests for all 32 aircraft. Use a new output directory each time. Plan for about 20 GB of local storage for a 150 s run, with headroom for scene-dependent JPEG sizes.

```sh
python sim/fly32.py --out runs/tokyo32 --qwen --seed 126254 --duration 150
python sim/audit32.py runs/tokyo32 --save runs/tokyo32/audit.json
```

For a running recording, inspect a committed prefix with `python sim/audit32.py runs/tokyo32 --through 60` after the 60 s mark. This checks the first 60 simulated seconds. Only a full audit checks the final byte count, final pose and use of model actions across all 32 pilots. Creating an empty file named `STOP` in the run directory requests an early stop. Audit an interrupted run as a prefix.

## Inputs and clocks

- Physics advances at 20 Hz. Both groups have 4 m/s speed, 2 m/s^2 acceleration, 90 deg/s yaw and 2 m minimum separation. Each front or downward camera can turn 30 degrees off its mounting axis at up to 15 deg/s.
- All 64 cameras render at every 0.2 s of simulation time, including camera views after retirement. Each exposure has native 1280 by 1280 RGB and simulated metric depth. Color and range detection, pilot updates and flight commands run at 5 Hz. Wall-clock throughput depends on the GPU and storage.
- The two teams use separate radio groups. A message becomes eligible after 0.1 s and is processed at the next pilot update. Each aircraft has its own local track keys. A peer report contains observations with source and time.
- With `--qwen`, each active pilot requests a skill, tool, turn, radio action and optional local focus. The default model is `qwen3.7-flash`. Full-resolution front and down JPEGs and an optional local crop accompany the prompt. Calls are staggered with a nominal 10 s interval per pilot. A pilot can retry sooner before its first accepted plan. Arrivals with invalid fields, expired track references or excessive simulation age are rejected. The local controller handles the intervening motion and obstacle avoidance. API scheduling and responses may change a repeat flight.
- The referee requires an aircraft within 5 m to see the subject in at least one camera at each of 26 consecutive exposures. It verifies uninterrupted range across the 100 physics steps between the first and last exposure. A handover can preserve the interval. Visibility between exposures is unmeasured. A confirmed subject brakes to a hover under the common acceleration bound.

This demonstration uses the presentation mesh for RGB, depth, occlusion and evaluator visibility during the flight. Its [street filter](../flight16x48/streets.mjs) removes building footprints with at least 18 percent road overlap and adjusts road and bridge elevations. The original `tokyo1700.npz` remains the public elevation raster and collision surface. The two layers can differ, so a pilot may avoid a structure missing in the image. Use the original cache for the separate baseline. Restore `FLEET_MESH` to its previous setting after running the demo.

## Read a recording

| File | Contents |
| --- | --- |
| `tracks.jsonl` | Time and 32 poses in ID order every 0.05 s, including the final state |
| `frames.jsonl` and `camera.bin` | Time, aircraft ID, lens, calibration, detections, image digests and JPEG byte ranges. Each tick has U00 front, U00 down, through U31 down. Stored images use JPEG quality 94. |
| `timing.jsonl` | One committed row per exposure time, with camera byte count, nearest active pair and visible subjects in range |
| `requests/` and `frames/` | Model receipts, exact request JPEGs, crop references, latency, provider token fields and adoption status |
| `actions.jsonl`, `tools.jsonl` | Pilot commands, request references and tool arguments and results |
| `wire.jsonl`, `delivery.jsonl` | Team messages and consumed sequence numbers |
| `discoveries.jsonl` | Confirmed subject, start, end, observing pilots and pixel counts |
| `config.json`, `renderer.json`, `scene.json`, `summary.json` | Scenario settings, render and mesh details, per-pilot call summaries and flight totals |

For example, read the first camera JPEG with Python.

```python
from pathlib import Path
import json

run = Path("runs/tokyo32")
with (run / "frames.jsonl").open(encoding="utf8") as rows:
    view = json.loads(next(rows))
offset, length = view["jpeg"]
with (run / "camera.bin").open("rb") as stream:
    stream.seek(offset)
    jpeg = stream.read(length)
Path(view["frame"] + ".jpg").write_bytes(jpeg)
```

The optional `mask` range references a nonempty search-camera PNG for the referee. Its pixel values encode aircraft ID plus one. The detector and Qwen receive no instance labels. Full depth is used during sensing and saved as a digest. JPEG checks verify the archived image, which can differ from the pre-encoding optical buffer. Keep request records and recordings local unless reviewed for distribution.
