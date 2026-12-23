# Nine tasks in the flight yard

Run these commands from the repository root with Python 3.10 or newer. The offline controller uses the standard library. Rendering and online model calls are optional.

## Run a task

```sh
python agent/yard/run.py --task collection_delivery --out runs/first
```

Open `runs/first/suite.json` for the episode summary. Inspect `runs/first/collection_delivery/events.jsonl` for individual actions. Choose a new or empty output directory for each run.

Use `--prompt` to print a role's initial text prompt without sending it or starting a simulation. Agent IDs start at zero. Fixed opponents and observers have no model prompt.

```sh
python agent/yard/run.py --task collection_delivery --seed 4721603 --prompt 0
```

In Python, import `prompt_for` from `agent.yard` and call `prompt_for("collection_delivery", 4721603, 0, brief_id=0)` to include a dispatch instruction.

## Choose a task

Use any task ID below with `--task`. Running `python agent/yard/run.py` without arguments selects all nine tasks and writes to `runs/yard`. See the [task rules](../../docs/YARD.md) for distances, timing and scoring.

| Task ID | Objective |
| --- | --- |
| `coverage` | Cover three landmarks simultaneously. |
| `pursuit_evasion` | Bring two pursuers within range of the same evader. |
| `guided_navigation` | Use a speaker's signal to reach the designated landmark. |
| `private_communication` | Convey a symbol without the observer guessing it. |
| `circular_formation` | Hold individual positions on a circle. |
| `line_formation` | Hold individual positions on a line. |
| `world_communication` | Use leader reports to locate foragers near cover. |
| `collection_delivery` | Deliver four packages to receivers of the matching color. |
| `goal_concealment` | Reach a private goal and draw the opponent away. |

These tasks follow the descriptions in [AeroWeaver, Section IV](https://arxiv.org/html/2609.18520v1) and the [authors' task appendix](https://github.com/Admire-ljb/AeroWeaver/blob/main/docs/PAPER_APPENDIX.md#task-specifications). The local implementation defines its own simulation and scoring rules.

## Configure a run

Use `--config` to load JSON defaults. Command-line options override the configuration. Set `--seed` to reuse a layout.

```sh
python agent/yard/run.py --config agent/yard/configs/suite.json --out runs/suite
python agent/yard/run.py --task coverage --mode local --no-reports --out runs/local
python agent/yard/run.py --config agent/yard/configs/dispatch.json --brief-id 0 --out runs/dispatch
```

### Roles, timing and communication

- The arena spans 140 by 140 m. A round advances 0.5 simulated seconds. All observations freeze before actions are submitted. Altitude lanes affect rendering. Scoring uses horizontal distances.
- An agent sees nearby actors within 45 m, subject to forest cover. The world communication leader has a 100 m radius and can see into cover. Public landmarks and private task fields follow role-specific rules.
- Radio packets travel up to 55 m and become available next round. `--no-reports` disables optional intent and target reports. Required guidance and symbol transmissions remain active. `--paced` waits for scheduled round boundaries. Provider delays can slow the run.
- `aero/catalog.py` lists roles, objectives and 22 skills. `aero/arena.py` builds observations and legal options. `scenario3.py` adds layouts, rendezvous, ownership and receipts. `aero/rewards.py` and `sky/rules_check.py` independently compute and audit transitions. `intent3.py`, `sky_v2.py` and `sky/dispatch.py` implement the planning and execution checks.

### Controllers

`tools` runs the local conditional policy. `local` runs the simpler per-step baseline. `firstword` uses the first color mentioned in a cargo dispatch as a deliberately literal control. Try `--config agent/yard/configs/dispatch.json` and override `--brief-id` with an integer from 0 to 7. Cargo success counts deliveries. The separate `dispatch_score` field records each collector's first pickup and checks it against the requested order after the episode ends.

### Optional Qwen calls

Online calls are optional, may incur charges and send local simulation observations to the provider. Supply `QWEN_API_KEY` or `DASHSCOPE_API_KEY` and the desired `QWEN_MODEL` through your environment. The adapter uses the DashScope mainland China compatible endpoint. Only the explicit command-line switch `--qwen` enables network requests.

```sh
python agent/yard/run.py --task collection_delivery --mode plan --brief-id 0 --qwen --out runs/online
```

Each controlled role receives a separate **text-only** prompt every six rounds. The runner queries roles concurrently and waits for that round's responses. In `plan` mode a valid choice lasts at most three simulated seconds and is checked against the current phase and available tools. In `step` mode a reply proposes one action at the query boundary. Local control handles intervening rounds. Both modes require a JSON object with exactly two fields. The model selects a legal `label` and copies one of the English reasons listed for that label into `why`. The prompt and validator use the same [reason catalog](protocol.py). The reason records a choice from a fixed menu. Invalid labels, unlisted or mismatched reasons, duplicate fields, late replies and provider failures trigger local control. The log excludes rejected text. Allow for provider latency when using `--paced`.

## Read the output

`config.json` preserves the run settings. `suite.json` records returns, message counts, model status and the digest of each event stream. The team return averages the controlled agents' cumulative rewards without discounting. Each task directory contains two files.

- `events.jsonl` has one row at every boundary, including the terminal observation. `state` contains the separate local views. `choices` lists the selected tools and guard outcomes. `execution` links each skill to its parameters, motion, packet IDs and events. `step` records the resulting transition. `world` is the detached evaluator snapshot and can contain hidden goals.
- `requests.jsonl` contains individual prompts, options and request status. Offline records are explicitly marked `preview`. Terminal packets appear in the last observation and have no subsequent decision.

## Render a recorded round

The optional software renderer uses NumPy and Pillow. It draws the original yard meshes on a simplified concrete surface. It omits city textures. Use `--round all --agent all` to render every stored view, including the terminal frame.

```sh
python -m pip install -r agent/yard/requirements-render.txt
python agent/yard/render.py runs/first/collection_delivery/events.jsonl --round 5 --side 1024 --agent 0 --operations --out runs/cargo
```

Open `runs/cargo/005-map.png` and `005-oblique.png` for the evaluator views. Use `--side` to select a resolution from 96 to 1024 pixels per side. The default is 320. The five local views use one actor's observation, facing north, east, south, west and down. `--operations` adds 11-frame GIFs for pickup and delivery events at selected boundaries. These illustrations align a suspended load with a pallet or receiver tray. The generated intermediate poses are separate from recorded motion and scoring. No replay image enters the planner.

## Run the offline checks

```sh
python -m unittest agent.yard.test_release agent.yard.aero.protocol_tests
```
