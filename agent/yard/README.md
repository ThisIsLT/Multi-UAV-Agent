# Nine tasks in the flight yard

Run from the repository root with Python 3.10 or newer. The offline simulation and tests use the standard library. Each command writes to a new or empty directory.

```sh
python agent/yard/run.py --config agent/yard/configs/suite.json --out runs/yard
python agent/yard/run.py --task collection_delivery --seed 4721603 --prompt 0
python agent/yard/run.py --task coverage --mode local --no-reports --out runs/local
python -m unittest agent.yard.test_release agent.yard.aero.protocol_tests
```

The second command prints the exact round-zero text prompt without sending a request. In Python, use `from agent.yard import prompt_for` and `prompt_for("collection_delivery", 4721603, 0, brief_id=0)`. Agent numbers start at zero. Fixed opponents and observers have no model prompts.

## What runs

This independent implementation follows the task descriptions in [AeroWeaver, Section IV](https://arxiv.org/html/2609.18520v1) and the [authors' task appendix](https://github.com/Admire-ljb/AeroWeaver/blob/main/docs/PAPER_APPENDIX.md#task-specifications). It ports the local V3 planar rules, seeded layouts, conditional controllers, reward checks and cargo geometry to a standalone package. Team return is the mean undiscounted cumulative reward over controlled agents. The figures below come from one offline regression at seed 4721603. They measure reproducibility on this layout.

| Task | Team objective | Rounds | Team return | Outcome |
| --- | --- | ---: | ---: | --- |
| `coverage` | Cover three landmarks within 3 m for three rounds | 16 | -9.5280 | Satisfied |
| `pursuit_evasion` | Two pursuers within 6 m of the evader simultaneously | 5 | 60.0000 | Satisfied |
| `guided_navigation` | Follow the speaker's signal and stay within 3 m for three rounds | 15 | -1.8364 | Satisfied |
| `private_communication` | Reconstruct the symbol while the constant observer guesses incorrectly | 3 | 0.0000 | Unsatisfied |
| `circular_formation` | Hold assigned slots on a 22 m radius circle for three rounds | 16 | -4.5861 | Satisfied |
| `line_formation` | Stay strictly below 3 m from assigned slots on a 56 m line for three rounds | 10 | -2.2363 | Satisfied |
| `world_communication` | Use leader reports to maintain contact with foragers under cover | 24 | 94.3849 | Score only |
| `collection_delivery` | Deliver four packages to color-matched receivers | 13 | 24.7565 | Satisfied |
| `goal_concealment` | Reach a private goal and draw the opponent away | 24 | 8.5082 | Score only |

In the symbol game, the receiver correctly reconstructed the symbol. The constant observer also guessed correctly. The two score-only tasks have no success flag. The tests compare each team return with the archived tools run for this seed.

### Roles, timing and communication

- The arena spans 140 by 140 m. A round advances 0.5 simulated seconds. All observations freeze before actions are submitted. Altitude lanes affect rendering. Scoring uses horizontal distances.
- An agent sees nearby actors within 45 m, subject to forest cover. The world communication leader has a 100 m radius and can see into cover. Public landmarks and private task fields follow role-specific rules.
- Radio packets travel up to 55 m and become available next round. `--no-reports` disables optional intent and target reports. Required guidance and symbol transmissions remain active. `--paced` waits for scheduled round boundaries. Provider delays can slow the run.
- `aero/catalog.py` lists roles, objectives and 22 skills. `aero/arena.py` builds observations and legal options. `scenario3.py` adds layouts, rendezvous, ownership and receipts. `aero/rewards.py` and `sky/rules_check.py` independently compute and audit transitions. `intent3.py`, `sky_v2.py` and `sky/dispatch.py` implement the planning and execution checks.

### Controllers

`tools` runs the local conditional policy. `local` runs the simpler per-step baseline. `firstword` uses the first color mentioned in a cargo dispatch as a deliberately literal control. Try `--config agent/yard/configs/dispatch.json` and override `--brief-id` with an integer from 0 to 7. Cargo success counts deliveries. The separate `dispatch_score` field records each collector's first pickup and checks it against the requested order after the episode ends.

Online calls are optional, may incur charges and send local simulation observations to the provider. Supply `QWEN_API_KEY` or `DASHSCOPE_API_KEY` and the desired `QWEN_MODEL` through your environment. The adapter uses the DashScope mainland China compatible endpoint. Only the explicit command-line switch `--qwen` enables network requests.

```sh
python agent/yard/run.py --task collection_delivery --mode plan --brief-id 0 --qwen --out runs/online
```

Each controlled role receives a separate **text-only** prompt every six rounds. The runner queries roles concurrently and waits for that round's responses. In `plan` mode a valid choice lasts at most three simulated seconds and is checked against the current phase and available tools. In `step` mode a reply proposes one action at the query boundary. Local control handles intervening rounds. Both modes require a JSON object with exactly two fields. The model selects a legal `label` and copies one of the English reasons listed for that label into `why`. The prompt and validator use the same [reason catalog](protocol.py). The reason records a choice from a fixed menu. Invalid labels, unlisted or mismatched reasons, duplicate fields, late replies and provider failures trigger local control. The log excludes rejected text. The offline tests use a mock provider. Live Qwen behavior and end-to-end real-time deadlines remain unverified.

### Evidence and replay

`config.json` preserves the run settings. `suite.json` records returns, message counts, model status and the digest of each event stream. Each task directory contains two files.

- `events.jsonl` has one row at every boundary, including the terminal observation. `state` contains the separate local views. `choices` lists the selected tools and guard outcomes. `execution` links each skill to its parameters, motion, packet IDs and events. `step` records the resulting transition. `world` is the detached evaluator snapshot and can contain hidden goals.
- `requests.jsonl` contains individual prompts, options and request status. Offline records are explicitly marked `preview`. Terminal packets appear in the last observation and have no subsequent decision.

The optional software renderer uses NumPy and Pillow. It draws the original yard meshes on a simplified concrete surface. It omits city textures. Use `--round all --agent all` to render every stored view, including the terminal frame.

```sh
python -m pip install -r agent/yard/requirements-render.txt
python agent/yard/render.py runs/yard/collection_delivery/events.jsonl --round 5 --agent 0 --operations --out runs/cargo
```

The map and oblique view use the evaluator snapshot. The five local views use one actor's observation, facing north, east, south, west and down. `--operations` adds 11-frame GIFs for pickup and delivery events at selected boundaries. These illustrations align a suspended load with a pallet or receiver tray. The generated intermediate poses are separate from recorded motion and scoring. No replay image enters the planner.
