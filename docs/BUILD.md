# Setup notes

## Choose a package

The [source ZIP](https://thisislt.github.io/Multi-UAV-Agent/downloads/multi-uav-agent-code.zip) includes the offline controllers, task configurations and tests. Use a [full checkout](https://github.com/ThisIsLT/Multi-UAV-Agent) for the interactive viewer, media and vehicle meshes. City tiles and terrain caches are separate downloads.

## Check the installation

Run these commands from the repository root. The team tests use the standard library. Install `requirements.txt` before running the flight checks.

```sh
python -m unittest agent.yard.test_release agent.yard.aero.protocol_tests
python agent/flight/run.py check
```

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| The task refuses to write output | Select an empty directory with `--out`. |
| A flight demo cannot import a package | Install the requirements with the same Python interpreter used to launch the demo. |
| The renderer cannot find Tokyo tiles | Follow the [flight guide](../agent/flight/README.md) to configure the tile, surface and mesh locations. |
| A local replay cannot find its files | Open the top-level `index.html` in a full checkout and keep `assets/`, `data/` and `scenes/` together. |
| A scene is missing from the city viewer | Check the [scene setup guide](../scenes/README.md) for the renderer and required source assets. |
