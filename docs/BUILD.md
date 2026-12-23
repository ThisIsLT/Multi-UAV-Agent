# Maintaining the site

The full release is a static website. No package manager or build command runs on GitHub Pages. The deployed version must keep the file hierarchy and case of the release.

## Rebuild the documentation and source package

From the repository root, install `requirements.txt` and Python Markdown. Generate the offline examples after changing any planner, prompt, label or protocol. The optional Node.js check reads scene poses and image digests. Run the integrity check last.

```sh
python -m pip install -r requirements.txt Markdown
python tools/build_examples.py
node scenes/check.mjs
python tools/package.py
python tools/verify.py
```

The package command updates the web guide, local source previews, small code ZIP and file manifest. The code ZIP includes the two Python packages, runtime configurations, scene adapters, camera presets, gallery, example data, export tools and instructions. The full website additionally includes the historical footage and 132 vehicle meshes. To also write a full release archive into a new location outside the site, append `--archive ../Multi-UAV-Agent-pages.zip`. A full archive contains one enclosing Multi-UAV-Agent folder. The checker looks at the files on disk, compares them with the manifest, and verifies the links, input images, event counts, English data, vehicle inventory and downloadable archive. Reading galleries and playing replays work offline.

Do not add provider credentials, raw simulation runs, unreviewed captures or upstream map caches. The local terrain supplement is private to the experiment setup. Audit new third-party assets before publication. Keep project source permission separate from upstream license notices.

## Re-export recordings

The published traces are derived from the original experiment store. They are already included. For a deliberate rebuild, set the argument to the archived run collection. Keep a copy of the site until you have checked the new outputs.

```sh
python tools/build_media.py /path/to/rt_suite
python tools/build_traces.py /path/to/rt_suite
```

The exporter expects the air run under `air_dev/AirRT3Local`, six ground directories matching the run keys, `Y3PlanA`, `Y3ClearFilms`, `ChoiceReview03`, `Y3HeldProof` and a sibling `flight16x48/tokyo1700.npz`. Only the named structured fields and image previews are published. For another experiment, add a new adapter with matching field definitions and update its labels, scoring, citations and privacy checks. Review translations against the source. Do not describe a new run as identical to the archive solely because a seed is shared.

## Validation scope

The port was tested with local CPU runs and short offscreen GL runs without paid remote calls. The air and static tests used two seconds each, the mixed run three seconds and the tracking run four seconds. These checks exercise rendering, actions and record validation. They cannot measure full-run accuracy or certify the five-second discovery criterion. The nine-task offline run reproduced the tool baseline's round counts, team returns, message counts and outcome flags at the reference seed. The English multimodal flight interface and the English text-only team interface have not been benchmarked against the historical provider.

The camera gallery uses a local Tokyo renderer and an independent WebGL 2 renderer for New York. The original NYC WebGPU renderer did not finish a capture in this setup. Scene commands were validated with existing dependencies. A clean remote package installation was not independently verified.