# Ground missions

These commands use the Tokyo mesh and the aircraft templates in the same source tree. Prepare the scene as described in [the world instructions](../world/README.md) first. The renderer needs a working headless OpenGL context. Run the commands from the repository root with Python 3.10 or later.

```sh
python -m pip install -r agent/flight/ground2km/mission/requirements.txt
python agent/flight/ground2km/mission/run.py moving runs/camera-check --sensor-check --limit 4 --duration 0.4
```

Set `DASHSCOPE_API_KEY` in the process environment before running the full missions. The client also accepts `UAV0_VLM_API_KEY` through `UAV7_VLM_API_KEY` for rotating credentials. Keep credentials out of command arguments, configuration files, and logs. Each live mission calls a paid service and transmits camera images and local reports. The camera check makes no API requests. Use separate, empty output paths and allow about 45 GB for the two complete archives.

```sh
python agent/flight/ground2km/mission/run.py static runs/static64
python agent/flight/ground2km/mission/run.py moving runs/moving128
python agent/flight/ground2km/mission/audit.py runs/static64 --full
python agent/flight/ground2km/mission/audit.py runs/moving128 --full
python agent/flight/ground2km/mission/evaluate.py runs/moving128
python agent/flight/ground2km/mission/highlights.py runs/moving128
python agent/flight/ground2km/mission/test_evaluation.py
```

## Mission settings

| Setting | Static survey | Moving search and follow |
| --- | --- | --- |
| Map | 2 km x 2 km | 2 km x 2 km |
| Aircraft | 64 | 128 |
| Ground population | 500 vehicles and 500 people | 500 moving vehicles and 500 walking people |
| Requested contacts | All | 48 vehicles and 48 people |
| Duration | 48 s | 60 s |
| Sensor cadence | 2.5 Hz | 2.5 Hz |
| Camera | 1536 x 1536 RGB-D | 1536 x 1536 RGB-D |
| Qwen planning | 0, 20, 40 s | 0, 20, 40 s |

The six requested moving classes are fire engines, ambulances, concrete mixers, and pedestrians wearing red, yellow, or cyan shirts with matching wide-brim hats. Each requested class contains 16 actors. Motion between observations belongs to the simulator. A presentation rendered at a higher frame rate does not increase the observation rate.

## What the controllers see

The aircraft start above separate survey sectors. The public terrain, road and roof map supports coverage planning and clearance. Each camera supplies colour, axial depth, calibration and pose. The renderer disables the instance-ID readback. The detector estimates the pavement under each candidate, projects visible points, compares roof profiles to the public vehicle atlas and measures garment hue and brim area. Raw appearance is analysed before JPEG compression. The archived camera images are quality-96 JPEGs. Depth is lossless. For a bit-exact copy of each image submitted to the model, use the corresponding entry in `requests/`.

The transport sends an independent visual request for each aircraft to `qwen3.7-flash`. Each request includes the current view, local reports, sector choices and previous decision reference. An offered contact can include a cropped image from a peer. The model chooses the next patrol corner, turn direction and contact preference. It can accept or decline a new offer and maintain or release an existing lock. A patrol order permits acquisition of subsequent validated matches. Between planning rounds the flight controller performs tracking, steering, collision checks and zoom updates. Simulation time pauses for the planning round. Wall-clock response latency is recorded separately.

A shared report ledger estimates positions, velocities and class votes. A minimum-distance assignment provides one exclusive offer per available pilot. A geometric reservation suppresses fresh tracks that overlap an existing claim. Other cameras can report observations, but only the owner's own detections count toward a continuous follow. The target list, actor IDs and true poses are reserved for the offline evaluator.

## Archive and checks

- `config.json` records units, clock and image settings. `frames.jsonl` contains one synchronized snapshot per time, including the action reference, camera pose, projected detections and file hashes. Coordinates are metres in east, elevation and south order. Pixel boxes use an exclusive right and bottom edge. Aircraft indices start at zero.
- `frames/tNNNN/uNNN.jpg` stores the colour frame. The matching `.depth.zst` contains Zstandard-compressed row differences of little-endian unsigned 16-bit centimetre depth. Use `audit.read_depth(data, side)` to decode a frame.
- `requests.jsonl`, `requests/`, `receipts.jsonl` and `applied.jsonl` link prompts and image hashes to provider responses, token usage, latency and applied commands. `communication.jsonl` records claims, declines and releases. Per-camera track IDs in `frames.jsonl` identify shared measurements.
- `evaluation/targets.csv` covers every requested physical target, including misses. `ownership.jsonl` inside that folder records simultaneous physical claims, including possible overlaps from position prediction alone. `episodes.jsonl` and `handoffs.json` separate changes of owner and interruptions. `summary.json` reports the evaluation. To inspect every archived image and reconstruct each depth map, add `--decode-all` to the audit command.

The offline evaluator associates same-kind reports by horizontal distance, with gates of 3 m for vehicles and 1 m for people. It applies a one-to-one spatial match before checking the category. Static reports require at least two observation times. A moving success requires one aircraft and one track, a correct fused class, a measured detection in the owner's own image at every step, a unique visible owner and a slant range of at most 50 m in the follow state. A change of aircraft, a new track or a missing observation resets the interval. The five-second threshold requires at least 14 consecutive samples at 2.5 Hz. Re-running the evaluator only reads the completed observation and reference archives and writes the derived scores.


## Scope of the offline diagnostics

The default static run retains the original detector and the two-exposure admission rule. It does not reject contacts based on a street map or elevation agreement. The moving controller additionally rejects candidates whose estimated base differs from the public terrain height by more than 0.65 m. These rejected moving proposals are recorded in `off_grade`.

The following commands require completed archives. Each writes derived files under `review/` and preserves the original frames, actions, `evaluation/` and `summary.json`.

```sh
python agent/flight/ground2km/mission/usage.py runs/static64
python agent/flight/ground2km/mission/usage.py runs/moving128
python agent/flight/ground2km/mission/moving_review.py runs/moving128
python agent/flight/ground2km/mission/survey_check.py runs/static64
python agent/flight/ground2km/mission/static_review.py runs/static64
python agent/flight/ground2km/mission/static_review.py runs/static64 --render
```

- `usage.csv` lists per-aircraft averages across applied decisions. Gaps use simulated seconds between successive calls. Provider latency is wall time. Image share is the fraction of input tokens attributed to images. Returned token counts include discarded responses if the service returned usage. Connection failures without usage cannot be assigned a token count.
- `follow.json` splits every moving aircraft observation in the follow state into verified frames, missing measurements, off-target claims and other rejection reasons. `outcomes.csv` includes every requested actor, and `follow_tracks.csv` lists the observed displacement and physical IDs of each claimed track. A static-looking contact is flagged for review only. It does not change the original score.
- `survey.json` compares three **post-flight** selections on the same frozen static reports. The first retains all original reports, the second keeps reports within 0.65 m of terrain grade, and the third also requires proximity to a surveyed road or sidewalk within a three-cell dilation on the 1 m map. The selections preserve the same observations, paths and class decisions. They cannot establish how an online controller would fly after changing a filter.
- `spatial.json` separates nearby duplicates from extra reports outside the matching gate. The optional rendering pass needs the original city cache and GPU. It reconstructs one final source component per extra track using the archived optical depth. It reads the renderer's instance attachment only in this offline audit. A replay must reproduce the camera JPEG hash and the original depth map before attributing the connected component to fixed geometry or an actor. This attribution applies to the final representative observation. See `masks.json` and `static_extra_masks.csv`.
