# Tokyo ground world

This offline scene builder supplies both [ground missions](../mission/README.md) in a 2 km by 2 km area. It supports a static inventory and a 60 second moving inventory. Both contain 500 vehicles and 500 pedestrians. Coordinates are in metres, with +X east, +Y up and +Z south. The mission area spans -500 to 1500 in X and -700 to 1300 in Z.

## Prepare the inputs

Work from the repository root. Install Python 3.10 or later, Node.js with ES modules and a graphics driver that supports standalone OpenGL 3.3, 8192 by 8192 depth textures and multiple floating-point render targets.

Use the [Tokyo Station data instructions](../../README.md#prepare-local-tokyo-assets) and [Tokyo scene notice](../../../../scenes/licenses/tokyo.txt). Place the matching [upstream Tokyo project](https://github.com/jeantimex/tokyo), its installed npm dependencies and its public city data under `data/tokyo`, or set `FLEET_TOKYO` to their root. The mesh needs format 7 tiles of 256 m centred on Tokyo Station at longitude 139.76712, latitude 35.68124. The walking rig importer uses Three.js from that project's `node_modules` directory. Testing used Three.js 0.186.1.

The vehicle library is documented [here](../../vehicles/README.md). The four included [pedestrian rigs](assets/README.md) have their own source and license information. Obtain the Tokyo tiles, facade textures and orthophotos separately.

## Build and verify

The default cache is `agent/flight/ground2km/world/cache`. Set `FLEET_MESH` to another empty directory for a separate build. A complete local cache needs approximately 2 GB, excluding source city data and recordings. Use a dedicated directory for this task because its tile extent differs from the aerial tasks.

```sh
python -m pip install -r agent/flight/requirements-full.txt
node agent/flight/ground2km/world/mesh.mjs
node agent/flight/ground2km/world/bake.mjs
python agent/flight/ground2km/world/textures.py
python agent/flight/ground2km/world/survey.py
python agent/flight/ground2km/world/routes.py
python agent/flight/ground2km/world/layout.py
python agent/flight/ground2km/world/check.py
```

The build uses the [street reconstruction](../../flight16x48/streets.mjs) and [facade shader](../../flight16x48/display.glsl) over a 10 by 10 tile grid with a margin around the mission area. The generated `display.json` records street-grade repairs and rejected building footprints. The survey combines road and sidewalk polygons with unobstructed mesh samples. Road users follow predetermined routes at constant arc speeds. The simulation has no traffic signals.

`check.py` rereads the saved poses. It checks asset hashes, requested labels, motion, oriented body separation, roadway and sidewalk clearance and the distance from each actor origin to the sampled ground. The checks use a 0.25 m road raster, a 0.5 m elevation raster and 601 moving samples at 10 Hz. These are discrete checks. The elevation residual refers to each model origin. It does not estimate individual tyre or sole penetration into triangles.

Read `validation.json` for the counts and checksums of your build. Keep this file with the matching scene cache. The placement seeds are 82023 for static and 82024 for moving. Changes to urban geometry, rasterization and contour ordering can change the saved tracks.

Inspect six city views, selected close-ups and evaluator boundaries with the following commands.

```sh
python agent/flight/ground2km/world/probe.py static
python agent/flight/ground2km/world/probe.py moving
```

These diagnostic photographs use saved actor poses to select inspection angles. They are separate from mission camera frames.

## Use the sensor

Run Python from `agent/flight/ground2km` with an absolute `FLEET_TOKYO` path or add that package directory to the Python path. If set, `FLEET_MESH` should also be absolute when changing directories.

```python
from world import Map, World

survey = Map()
scene = World("moving", side=1536, include_ids=False)
try:
    scene.begin(8.0)
    view = {"pos": [620, 260, 885], "aim": [620, 0, 885], "fov": 64}
    bgr, axial_depth_cm, unused = scene.camera(view)
    assert unused is None
finally:
    scene.close()
```

Camera frames are square. The view uses world positions and a full field of view in degrees. With a nadir orientation, north is up and east is right. Color uses BGR bytes and axial depth uses unsigned 16-bit centimetres. Zero depth denotes sky. A display-only oblique view may set `level=True` in the view dictionary to use world up.

Call `begin` once per exposure time and render all camera views for that instant. The static case uses a single frozen state. Moving poses are interpolated from the 10 Hz timeline. Each rig uses twenty baked samples of its walking clip. Camera capture rates and planner request rates are configured separately by the mission.

## Evaluation boundary

- The static case requests all instances. It uses 38 vehicle classes and 12 pedestrian classes. A shirt in red, yellow, green, cyan, blue or magenta is paired with either a bare head or a matching wide-brim hat. For example, `ped_red` denotes red clothing without a hat and `ped_red_hat` includes the hat.
- The moving case requests 16 instances of each of `fire_engine`, `ambulance`, `cement_mixer`, `ped_red_hat`, `ped_yellow_hat` and `ped_cyan_hat`. All 1,000 actors move. The moving inventory excludes the parked-only tipper, bucket truck with extended stabilizers and articulated trailer.
- The simulator and offline evaluator own `actors`, `poses`, reference identities, saved trajectories and the optional ID image. Use `include_ids=False` in the mission loop. An evaluation image uses IDs 1 through 1000 with background 0.
- The public survey stores terrain and roof elevations and road and sidewalk masks on a one-metre grid. Index it by `[floor(z+700), floor(x+500)]`. The survey has no actor annotations.
