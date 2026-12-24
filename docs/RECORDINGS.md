# Replay viewer

Choose **Air search**, **Ground search** or **Team tasks** in the [viewer](https://thisislt.github.io/Multi-UAV-Agent/#replay). Use **Aircraft** to switch between agents. Each sample shows the selected aircraft's state, the actions it took and the messages available at that point.

## Navigate a recording

- Drag the time slider or step one sample at a time with the arrow buttons. The clock shows simulation time.
- In air search, select an observation window to jump to its first sample. The map distinguishes searchers and evaders. Higher aircraft appear larger and lighter. A target qualifies after 5 s of continuous distance coverage within 5 m and positive visibility checks at all 21 exposures. Observers can hand off coverage. The aircraft retires and starts braking on the next 0.25 s boundary. The inspector shows **Stopped** at the first sample after the recorded stop time, or at that time if it falls on a sample. Visibility between exposures is unknown.
- In ground search, switch on **Evaluation layer** to see reference positions on the map. The controller receives local observations. Reference identities and masks stay with the evaluator.
- In team tasks, switch between the overhead and oblique views. Open **Cargo close-ups** during pickup and delivery to inspect the transfer.
- Select **View JSON** to inspect identifiers and structured fields. **English agent I/O** opens a separate offline example for the selected task.
- Use **Copy replay link** to share the current task, aircraft and sample. A full local checkout also works by opening `index.html`.

## 64 aircraft and 128 cameras

The [large player](https://thisislt.github.io/Multi-UAV-Agent/#fleet) opens with a 3840 × 2160 video of the 1.5 km square and 64 pairs of views. Each pair has a forward camera on the left and a downward camera on the right. Select an aircraft on the map, a camera tile or an ID to open both views from a separate 448 × 448 stream per camera. **Map** returns to the same sample. **Map + four cameras** shows the encounter pair at 988 × 988 per view. Use the arrow buttons to step by 0.25 s and **Full screen** for a larger display.

| Video | Simulation | Aircraft | End of qualifying window |
| --- | --- | --- | --- |
| 0 to 12 s | 56 to 68 s | U11 and U19 | 67.75 s |
| 12 to 24 s | 68 to 80 s | U13 and U63 | 79.25 s |
| 24 to 36 s | 418 to 430 s | U08 and U58 | 428.75 s |
| 36 to 44 s | 430 to 438 s | U11 and U60 | 433.00 s |

The two layouts share the same 176 samples. They reconstruct the logged camera orientations and fields of view with illustrative materials. The range, corner marks and five-second progress bar are review overlays. Map symbols grow with altitude. Short leaders separate nearby symbols while keeping the recorded positions visible. The log includes poses for retired aircraft, shown in gray. Only the original attachments in the agent trace represent images supplied with a model request.

## Video chapters

Choose a [recording](https://thisislt.github.io/Multi-UAV-Agent/#demos), then use the chapter links to skip to a particular interaction. **Save frame** exports a 1920 × 1080 image. **Open flight record** selects the corresponding aircraft and sample. For a team task it opens the source round. Before playback both controls refer to the poster.

| Recording | Source | Chapter times in the video |
| --- | --- | --- |
| Air search · 56 s | AirRT3Local, external views reconstructed from 20 Hz flight states | Departure at 0 s, descent at 16 s, approach at 23 s, alert at 36 s, response at 42 s, second approach at 49 s |
| Flight log · 86 s | District B, excerpts of the original map at 4 Hz with a synchronized local view | Departure at 0 s, renewed contact at 22 s, shared observation at 50 s |
| Vehicle tracking · 42 s | TurnEast, paired camera poses at 4 Hz | U08 to U04 at 0 s, U00 to U01 at 18 s, U01 to U02 at 31 s |
| Team tasks · 52 s | Circle formation, guided navigation and delivery | Formation at 0 s, radio guidance at 16 s, transfer at 32.125 s |

The air video uses illustrative facades, an external camera and enlarged aircraft in some shots. Its clock shows simulation time. District B uses a different run and has no matching map in the viewer. The ground video uses evaluation overlays to identify the same vehicle across camera views. The vehicle outline and route are for inspection only. The team video illustrates winch motion and interpolates between recorded rounds.

The public HD reconstructions use a separate [display layer](../agent/flight/README.md#reconstruct-the-display-layer). In the 56 Tokyo flight tiles it omits 19 of 6,199 footprints that overlap a carriageway by at least 18%. The full city gallery covers a larger area. The team task views also adjust three bridge decks. The source tiles, flight paths, model attachments and evaluation records remain unchanged.

## Inspect five modules

Choose an aircraft in the [module timeline](https://thisislt.github.io/Multi-UAV-Agent/#timing). Each interval has 120 control cycles and three model requests. Select a column or jump to an event. Expand the record to compare a control decision with the previous command in flight. The chart uses simulation time. Sensing and control times are fleet measurements. Model latency is elapsed API time.

- [U11, 53 to 83 s](../assets/architecture/timing.svg) shows local detections, requests to follow and a change of track after a report from U00.
- [U36, 395 to 425 s](../assets/architecture/timing36.svg) shows an interval with no onboard detections. The aircraft uses reports from its own team, including U58's alert at 409.25 s.

The [timeline data](../data/timing.js) include observation identifiers, local tracks, packet numbers and command references. Memory updates count keys with fresh evidence in a replay of the local inbox and observations. A packet counts as read when the receiving controller consumes it. A track reference requires an explicit source or route reference. The two counts measure different events.

## Follow a decision

Open the [five-module trace](https://thisislt.github.io/Multi-UAV-Agent/#trace). The numbered events use simulation time. **Play events** slows the sequence for reading. Select a number for the input, output and source reference. **Map** jumps to the aircraft that performed the selected step. For a query and its reply, follow the sender and the receiving inbox separately. **Timing, packets and source records** shows cycle durations, the active request, delivery times and original image hashes.

- **U58 alert to U36** follows a sparse detection through local track L036, a cover route, a query and a reply. The model receives a summary of local tracks. The packet number remains available to the controller for auditing.
- **U63 alert to U34** shows a different interval between receiving a peer observation and adopting a plan.
- **U11 follows and answers U06** shows the two cameras and a crop sent with the request. The execution tool reads a more recent observation. A later reply points to a report already sent.

Each **Qwen request** shows the original request images and an English summary of the archived prompt. Other camera views are reconstructions from the logged poses. The [prompt library](https://thisislt.github.io/Multi-UAV-Agent/#skills) uses current English examples. Communication, track updates and command checks are controller operations. A received message alone does not establish that a later action depended on it.

## Read a sample

The **Agent inspector** follows the selected aircraft. Air messages include the sender, packet ID, scheduled arrival and recorded inbox read time. The inspector shows the last 2.5 s. The JSON lists the intended recipients (`S` or `E` denotes the sender's teammates), the delivery count and any recipients excluded at read time. A pending message has no read time yet. The map displays headings in the range 0–359 degrees. JSON retains the recorded yaw. Ground observations include class candidates and position estimates. Team tasks expose the available actions, chosen tool and execution parameters. The last team sample contains a terminal observation without a subsequent action.

The tool event field `observed` counts active local tracks, which can include earlier peer reports. The viewer presents selected fields in English. A model request and its executed action may occur at different samples. Use the request identifier and timestamps to follow the same decision.

## Moving-track IDF1

The score uses the identity F1 formula of [Ristani et al. (2016)](https://arxiv.org/abs/1609.01775). This project associates a [source proposal](../agent/flight/rt_suite/ground/offline.py) with an object using an evaluation-only instance mask and a 3 m distance threshold. The [scorer](../agent/flight/rt_suite/score_ground.py) checks the reported position again and matches reference IDs to predicted track IDs once across the whole sequence. The denominator includes every moving vehicle at every sample, even during occlusion, plus all qualifying moving predictions.

Use `2 × IDTP / (reference steps + predicted steps)` with the [recorded counts](../data/runs.json). IDTP counts the matched steps after the one-to-one assignment. The score measures identity continuity independently of vehicle class. Static-only runs have no moving reference trajectories and are omitted here.

| Recording | Reference steps | Predicted steps | IDTP | IDF1 |
| --- | ---: | ---: | ---: | ---: |
| MixedV3 | 1,536 | 1,243 | 1,165 | 0.83843 |
| TurnEast | 4,320 | 3,355 | 3,167 | 0.82528 |
| TurnWest | 4,320 | 3,315 | 3,102 | 0.81257 |

## Other records

The [decision comparison](../data/decisions.csv) and [dispatch summary](../data/dispatch.json) come from separate historical task runs. Each comparison changes one decision and then resumes the same local policy in both branches. Subtract the default branch's cumulative team return from the model branch's return, starting at the round when the decision takes effect. `d6` covers up to six rounds, ending earlier if the task terminates. `dend` covers each branch through its terminal round. These selected changes cannot be used to estimate the overall success rate. In the dispatch summary, `correct` counts individual first pickups and `both` counts episodes where both collectors followed the requested order.
