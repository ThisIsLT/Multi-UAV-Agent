# Setup notes

## Choose a package

The [source ZIP](https://thisislt.github.io/Multi-UAV-Agent/downloads/multi-uav-agent-code.zip) includes the offline controllers, task configurations and tests. Use a [full checkout](https://github.com/ThisIsLT/Multi-UAV-Agent) for the interactive viewer, media, pedestrian rigs and vehicle meshes. City tiles and terrain caches are separate downloads.

## Offline flight records

The main checkout contains the structured logs. A current browser with gzip stream decompression can read them directly. To include all 224 camera previews and original prompt attachments offline, place the pinned [media archive](https://github.com/ThisIsLT/Multi-UAV-Agent/archive/bec9eaa2fefe508830597d05b187b4205afe09de.zip) in a directory named `replay-media` next to `index.html`. Extract the archive so that `replay-media/media` and `replay-media/requests` are direct children. The viewer looks there when opened from disk or localhost.

With Git, run these commands inside a fresh full checkout with no existing `replay-media` directory.

```sh
git clone --single-branch --branch replay-media https://github.com/ThisIsLT/Multi-UAV-Agent.git replay-media
git -C replay-media checkout --detach bec9eaa2fefe508830597d05b187b4205afe09de
```

The media branch includes checksums in `streams.sha256` and `requests.sha256`. The site fetches a single aircraft preview when it is selected. The model attachments are loaded when needed.

## Check the installation

Run these commands from the repository root. The team tests use the standard library. Install `requirements.txt` before running the flight checks.

```sh
python -m unittest agent.yard.test_release agent.yard.aero.protocol_tests
python agent/flight/run.py check
```

## Check a full checkout

Use `python tools/verify.py` to verify the file hashes, links, replay samples, packet receipts and model usage tables. It uses the standard library. Run `node scenes/check.mjs` for the gallery records. For the optional rendering tests, install `agent/yard/requirements-render.txt` and run `python -m unittest agent.yard.test_render`.

To regenerate the examples and guide, install `requirements.txt` and Python Markdown. Run the following commands only in a full checkout. The packaging tool reads tracked files from the working tree. Stage new project files first. It replaces the generated guide, source preview, source ZIP and checksum list.

```sh
python -m pip install "Markdown>=3.5,<4"
python tools/build_examples.py
python tools/package.py
python tools/verify.py
```

The compact ZIP supports the offline examples. The HTML template in `docs/` is a reference for the full site. Large recordings and model meshes are separate.

## Working with archived logs

The optional exporters require the original simulator archive, which is separate from the public files. `tools/build_traces.py` reads the flight, receipt, task and evaluation logs and requires the adjacent Tokyo height cache. `tools/build_media.py` creates small diagnostic contact sheets. Both require `--out` pointing to a new or empty directory under `runs/` or outside the project. Keep the output separate from the original archive. The Tokyo demonstration flights have separate [air](../agent/flight/sim/README.md) and [ground](../agent/flight/ground2km/mission/README.md) recording commands.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| The task refuses to write output | Select an empty directory with `--out`. |
| A flight demo cannot import a package | Install the requirements with the same Python interpreter used to launch the demo. |
| The renderer cannot find Tokyo tiles | Follow the [flight guide](../agent/flight/README.md) to configure the tile, surface and mesh locations. |
| A local replay cannot find its files | Open the top-level `index.html` in a full checkout and keep `assets/`, `data/` and `scenes/` together. |
| A scene is missing from the city viewer | Check the [scene setup guide](../scenes/README.md) for the renderer and required source assets. |
