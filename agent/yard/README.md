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

The nine tasks are adapted from [AeroWeaver, Section IV](https://arxiv.org/html/2609.18520v1) and the authors' [task specifications](https://github.com/Admire-ljb/AeroWeaver/blob/main/docs/PAPER_APPENDIX.md#task-specifications). This project implements the [task rules](scenario3.py) and [reward equations](aero/rewards.py) locally. It supplies its own seeded layouts, controllers, cargo dispatch instructions and replay renderer.

## Configure a run

Use `--config` to load JSON defaults. Command-line options override the configuration. Set `--seed` to reuse a layout. The files in [this directory's configs folder](configs/) are runnable. The repository-level [yard.json](../../configs/yard.json) describes the archived replay roles and controller modes. Those flights used a separate planner with images. Running the offline suite reproduces the local rules and layouts, with its own actions and returns.

```sh
python agent/yard/run.py --config agent/yard/configs/suite.json --out runs/suite
python agent/yard/run.py --task coverage --mode local --no-reports --out runs/local
python agent/yard/run.py --config agent/yard/configs/dispatch.json --brief-id 0 --out runs/dispatch
```

### Roles, timing and communication

- The arena spans 140 by 140 m. A round advances 0.5 simulated seconds. All observations freeze before actions are submitted. Altitude lanes affect rendering. Scoring uses horizontal distances.
- An agent sees nearby actors within 45 m, subject to forest cover. The world communication leader has a 100 m radius and can see into cover. Public landmarks and private task fields follow role-specific rules.
- Radio packets travel up to 55 m and become available next round. `--no-reports` disables optional intent and target packets. It leaves the action menu unchanged, so choosing `signal_target` still consumes a movement round. Required guidance and symbol transmissions remain active. `--paced` waits for scheduled round boundaries. Provider delays can slow the run.
- `aero/catalog.py` lists roles, objectives and 22 skills. `aero/arena.py` builds observations and legal options. `scenario3.py` adds layouts, rendezvous, ownership and receipts. `aero/rewards.py` and `sky/rules_check.py` independently compute and audit transitions. `intent3.py`, `sky_v2.py` and `sky/dispatch.py` implement the planning and execution checks.

### Controllers

| Mode | Decision at a query boundary | Between queries |
| --- | --- | --- |
| `tools` | Local assignment and task rules | Recompute each round |
| `local` | Per-role baseline | Recompute each round |
| `firstword` | Use the first color mentioned in the dispatch | Check pickup phase each round |
| `plan` with `--qwen` | Ask for a conditional plan | Recheck its phase and legal options |
| `step` with `--qwen` | Ask for one action | Use local control |

For cargo dispatches, choose `--brief-id` from 0 through 7. The `tools` baseline balances travel without interpreting the dispatch. The deliberately literal `firstword` baseline ignores negation. For example, dispatch 0 starts with "Do not send blue boxes in the first batch." It requests red, while `firstword` selects blue. Only `plan` passes the instruction to an online model. The referee checks each collector's first pickup in `dispatch_score` separately from completion of all four deliveries.

### Optional Qwen calls

Online calls are optional, may incur charges and send local simulation observations to the provider. Supply `QWEN_API_KEY` or `DASHSCOPE_API_KEY` and the desired `QWEN_MODEL` through your environment. The adapter uses the DashScope mainland China compatible endpoint. Only the explicit command-line switch `--qwen` enables network requests.

```sh
python agent/yard/run.py --task collection_delivery --mode plan --brief-id 0 --qwen --out runs/online
```

Each controlled role receives a separate **text-only** prompt every six rounds. The runner queries roles concurrently and waits for that round's responses. In `plan` mode a valid choice lasts at most three simulated seconds and is checked against the current phase and available tools. In `step` mode a reply proposes one action at the query boundary. Local control handles intervening rounds. Both modes require a JSON object with exactly two fields. The model selects a legal `label` and copies one of the English reasons listed for that label into `why`. The prompt and validator use the same [reason catalog](protocol.py). The reason records a choice from a fixed menu. Invalid labels, unlisted or mismatched reasons, duplicate fields, late replies and provider failures trigger local control. The log excludes rejected text. Allow for provider latency when using `--paced`.

## Read the output

`config.json` preserves the run settings. Pass it back to `--config` with a fresh output folder to repeat a run. Online modes still require explicit `--qwen` and may produce different responses. `suite.json` records returns, packet counts, controller mode and SHA-256 digests for both JSONL files. The team return averages the controlled agents' cumulative rewards without discounting. Each task directory contains two files.

- `events.jsonl` has one row at every boundary, including the terminal observation. `state` contains the separate local views. `choices` lists the selected tools and guard outcomes. `execution` links each skill to its parameters, motion, packet IDs and events. `step` records the resulting transition. `world` is the detached evaluator snapshot and can contain hidden goals.
- `requests.jsonl` contains individual prompts, options and request status. When `preview_only` is true, these are offline examples of the conditional planning menu. No model is called. Terminal packets appear in the last observation and have no subsequent decision. The count in `sent` equals `received` plus `terminal_packets`.

## Render a recorded round

The optional software renderer uses NumPy and Pillow. It draws the original yard meshes on a simplified concrete surface. It omits city textures. Use `--round all --agent all` to render every stored view, including the terminal frame.

```sh
python -m pip install -r agent/yard/requirements-render.txt
python agent/yard/render.py runs/first/collection_delivery/events.jsonl --round 5 --side 1024 --agent 0 --labels --operations --out runs/cargo
```

Open `runs/cargo/005-map.png` and `005-oblique.png` for the evaluator views. The oblique view fits the actors and task objects. `--labels` identifies aircraft in these two views only. Use `--side` to select a resolution from 96 to 1024 pixels per side. The default is 320. The five local views use one actor's observation, facing north, east, south, west and down.

The `--operations` option adds 11-frame GIFs and pose metadata at pickup and delivery boundaries. With the default seed and `tools` controller, round 2 shows the first pickups and round 5 shows the first deliveries. For other runs, choose a round with a nonempty `world.last_events`. The illustrated winch movements do not affect the recorded positions or scores. The local planner receives no replay images.

## Run the offline checks

```sh
python -m unittest agent.yard.test_release agent.yard.aero.protocol_tests
```

After installing the optional renderer dependencies, run `python -m unittest agent.yard.test_render` to check framing, local camera isolation and cargo alignment.
