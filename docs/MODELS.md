# Models and token usage

The replay viewer and offline examples make no model calls. To run online, set `QWEN_API_KEY` or `DASHSCOPE_API_KEY` in your local environment and enable `--qwen`. To use the model identifier in the recordings, set `QWEN_MODEL` to `qwen3.7-flash`.

## Current controllers

| Controller | Model selection | What the model does |
| --- | --- | --- |
| [Air search](../agent/flight/flight16x48/provider.py) | Defaults to `qwen3.7-flash` when `QWEN_MODEL` is unset | Uses local observations and images to propose a skill, tool, turn, radio action and track focus. |
| [Ground search](../agent/flight/rt_suite/protocol3.py) | Shares the flight provider and default | Reviews candidate crops against the vehicle guide, selects a local target and class code, and requests a scan, verification or follow action. |
| [Team tasks](../agent/yard/model.py) | Requires an explicit `QWEN_MODEL` with `--mode plan` or `--mode step` | Selects among available actions from a text prompt. |

The recorded team runs included images. The current team client sends text only, so its input counts will differ. See the [flight guide](../agent/flight/README.md) and [team guide](../agent/yard/README.md) for setup.

## Recorded usage

The [per-run CSV](../data/usage.csv) covers complete simulations, including portions outside the video excerpts. All recorded model identifiers are `qwen3.7-flash`. The first 16 IDs match the [replay index](../data/runs.json). District B is an earlier, separate recording.

| Runs | Requests | Measured | Input | Of which image | Output | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Air (1) | 2,614 | 2,614 | 9,318,574 | 1,057,254 | 192,029 | 9,510,603 |
| Ground (6) | 543 | 537 | 1,636,168 | 1,179,080 | 15,712 | 1,651,880 |
| Team (9) | 77 | 77 | 102,995 | 25,410 | 2,907 | 105,902 |
| **Replay total (16)** | **3,234** | **3,228** | **11,057,737** | **2,261,744** | **210,648** | **11,268,385** |
| District B (archive) | 2,558 | 2,553 | 9,188,813 | 2,066,670 | 172,172 | 9,360,985 |

**Measured** counts calls with recorded input, output and total token counts, including replies the controller did not apply. **Input includes image tokens.** Total equals input plus output. Six ground requests and five District B requests lack complete usage reports. Their token counts remain unknown and are excluded from the sums.
