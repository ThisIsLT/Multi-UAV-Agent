# Models and token usage

The replay viewer and offline examples make no model calls. To run online, set `QWEN_API_KEY` or `DASHSCOPE_API_KEY` in your local environment and enable `--qwen`. To use the model identifier in the recordings, set `QWEN_MODEL` to `qwen3.7-flash`.

The recorded model identifier was [`qwen3.7-flash`](https://www.alibabacloud.com/help/en/model-studio/qwen3-7-flash). The recording identifies an alias. Its underlying model snapshot is unknown. For the request format, see the [Chat Completions API](https://www.alibabacloud.com/help/en/model-studio/qwen-api-via-openai-chat-completions). Use the logs below for observed request sizes and timing.

## Current controllers

| Controller | Model selection | What the model does |
| --- | --- | --- |
| [Air search](../agent/flight/flight16x48/provider.py) | Defaults to `qwen3.7-flash` when `QWEN_MODEL` is unset | Uses local observations and images to propose a skill, tool, turn, radio action and track focus. |
| [Ground search](../agent/flight/rt_suite/protocol3.py) | Shares the flight provider and default | Reviews candidate crops against the vehicle guide, selects a local target and class code, and requests a scan, verification or follow action. |
| [Team tasks](../agent/yard/model.py) | Requires an explicit `QWEN_MODEL` with `--mode plan` or `--mode step` | Selects among available actions from a text prompt. |

The recorded team runs included images. The current team client sends text only, so its input counts will differ. See the [flight guide](../agent/flight/README.md) and [team guide](../agent/yard/README.md) for setup.

## Per-call measurements

Each row describes one recording. **Gap** is the mean of consecutive request start times on the same aircraft, pooled over all such pairs. The clock is simulated time. **Input**, **Image** and **Output** are mean tokens per request with a complete provider report. **Share** is the proportion of input tokens attributable to images. Images are already included in input. A dash means there were no consecutive calls on any aircraft.

| Recording | Gap | Input | Image | Share | Output |
| --- | ---: | ---: | ---: | ---: | ---: |
| Search and evasion | 11.86 s | 3,564.9 | 404.5 | 11.35% | 73.5 |
| Static vehicles | 8.00 s | 2,979.9 | 2,126.7 | 71.37% | 30.1 |
| Extended gallery | 8.13 s | 2,981.7 | 2,120.9 | 71.13% | 30.3 |
| Class filter | 8.00 s | 3,095.7 | 2,191.3 | 70.79% | 26.9 |
| Moving vehicles | 8.00 s | 3,034.7 | 2,197.6 | 72.41% | 29.6 |
| East turns | 8.03 s | 3,025.1 | 2,191.3 | 72.44% | 29.5 |
| West turns | 8.05 s | 3,090.2 | 2,233.4 | 72.27% | 29.1 |
| Coverage | 3.00 s | 1,282.4 | 330.0 | 25.73% | 39.0 |
| Pursuit and evasion | — | 918.0 | 330.0 | 35.95% | 36.3 |
| Guided navigation | 3.00 s | 1,016.0 | 330.0 | 32.48% | 36.0 |
| Private communication | — | 851.0 | 330.0 | 38.78% | 37.5 |
| Circle formation | 3.00 s | 1,601.8 | 330.0 | 20.60% | 38.5 |
| Line formation | 3.00 s | 1,470.7 | 330.0 | 22.44% | 38.0 |
| Team communication | 3.00 s | 1,403.2 | 330.0 | 23.52% | 35.7 |
| Pickup and delivery | 3.00 s | 1,334.8 | 330.0 | 24.72% | 38.9 |
| Goal concealment | 3.00 s | 1,164.0 | 330.0 | 28.35% | 37.9 |
| District B | 12.00 s | 3,599.2 | 809.5 | 22.49% | 67.4 |

The [task averages](../data/usage.csv) cover each full recording. The six ground recordings have six missing usage reports. District B has five. Those calls count for timing, and their token counts remain unknown. District B is a separate, slower recording. Its median gap was 12.00 s in simulation and 40.85 s on the wall clock.

## Tokyo video requests

The aircraft in each of the three Tokyo videos use `qwen3.7-flash` for discrete decisions. Onboard code handles tracking, control and collision checks between requests. The airborne search uses a nominal 10 s schedule and two cameras per pilot. The two ground missions request a plan every 20 simulated seconds, with a camera view and optional crop. The controller can reject an output. [Request records](../data/flight-calls.csv) list each attempt. [Pilot summaries](../data/flight-usage.csv) distinguish logical requests, attempts, metered returns and adoption.

## Reference air controller timing

In AirRT3Local, each aircraft takes camera samples at 4 Hz. Physics advances at 20 Hz. The [scheduler](../agent/flight/rt_suite/air/fly.py) staggers the first requests and usually waits 12 s from the preceding request. If a plan is rejected, it schedules the next request 6 s after processing that reply. It stops issuing requests after 535 s or when the aircraft retires.

Of 2,550 same-aircraft intervals, 2,471 were exactly 12 s. The other 79 measured 6.75 to 9.75 s. The mean was 11.86 s in both simulation and wall time. Across 64 aircraft, the fleet averaged 4.84 calls per second. The mean per aircraft was 45.00 calls for searchers and 39.46 for evaders. Evaders could retire early.

| Aircraft | Gap | Text | Image | Input | Image share | Output |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 16 searchers | 11.96 s | 1,855.5 | 412.4 | 2,267.9 | 18.18% | 71.1 |
| 48 evaders | 11.82 s | 3,656.5 | 401.4 | 4,057.9 | 9.89% | 74.4 |

The forward and downward views used 396 image tokens together. The optional crop added 66 tokens in 335 requests. Each request listed 15.0 peer states on average for searchers and 46.9 for evaders. Of the 1,894 evader requests, 1,891 listed all 47 peers and 1,606 included historical entries for retired aircraft. Provider counts separate text and images. They do not attribute a precise number of tokens to the peer list.

See [individual aircraft](../data/aircraft.csv) and the [air request log](../data/air-calls.csv). The first request on each aircraft has no preceding gap. Simulation times use seconds from the start of the flight. `wall_gap_s` uses consecutive dispatch timestamps. A request that returned after its track expired still incurred usage.
