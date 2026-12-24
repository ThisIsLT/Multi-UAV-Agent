# Replay viewer

## Full Tokyo flight records

Open **Full flight record** under a video to inspect the aircraft at the displayed simulation time. A ground video frame between two exposures opens the earlier sensor sample. The inspector covers the full flight even where the video is an excerpt.

| Flight | Aircraft | Sensor times | Samples per aircraft |
| --- | ---: | --- | ---: |
| [Air search and evasion](https://thisislt.github.io/Multi-UAV-Agent/?flight=air&actor=3&frame=385&module=comm#replay) | 32 | 0 to 149.8 s, every 0.2 s | 750 |
| [Stationary localization](https://thisislt.github.io/Multi-UAV-Agent/?flight=static&actor=20&frame=50&module=memory#replay) | 64 | 0 to 48 s, every 0.4 s | 121 |
| [Moving target tracking](https://thisislt.github.io/Multi-UAV-Agent/?flight=moving&actor=79&frame=50&module=plan#replay) | 128 | 0 to 60 s, every 0.4 s | 151 |

Select the aircraft on the map or by ID. Enter a time in seconds or step through each sensor sample. Use **Jump to event** and the arrow buttons next to it to find a change in the selected module. **Copy link** preserves flight, aircraft, sample and module. **View JSON** shows the selected sample and its associated records. Times and identifiers belong to one flight.

- **Perception** shows the current RGB preview, geometry, detections and observation records. Turn off detection boxes to inspect the camera image. Each 480 × 480 preview comes from the corresponding logged exposure. The original depth buffers stay in the local research archive.
- **Memory** shows air tracks, source frames, last peer states and predictions, or the ground fleet's shared tracker. Select a ground track ID to inspect its history up to the current sample. Positions and velocities use X, altitude, Z in metres and metres per second.
- **Communication** links air packets to senders, recipients, queries and replies. A delivery alone establishes no decision impact. For example, U03 received query 14947 at 77 s, issued report 14989 and sent reply 14990. The ground flights used shared observations. The stationary run had no explicit assignment messages. The moving run recorded claims and releases without per-recipient network timestamps.
- **Planning** separates requests, replies and applied controls. Inspect the original prompt, attachments, response if retained, token usage and retries. A missing response remains empty. Ground planning uses one user message. Only the planner sent language prompts. The other modules exchanged structured data.
- **Execution** shows control inputs, commands and the resulting state. Air records include four 0.05 s physics steps per command. The terminal ground view has no subsequent step.
- **Skills & tools** separates logged air tool calls from ongoing flight skills. Ground pilots selected policies at planning times. Their controller function traces include reconstructed arguments and outcomes.

### Record sources

The replay combines recorded observations, messages, commands and model receipts with deterministic reconstruction of intermediate tracker states and steering candidates. Replay used the archived controller, observations and recorded decisions. The resulting camera poses, decisions, communications and controls were checked against the run logs. Air camera and execution geometry are rounded to five decimal places, memory to four. The web viewer does not make model calls. Fleet sensing times and API latency are separate measurements. The archives do not provide independent timings for every module.

The main branch contains the compressed structured records and map data. [Replay media](https://github.com/ThisIsLT/Multi-UAV-Agent/tree/bec9eaa2fefe508830597d05b187b4205afe09de) contains per-aircraft previews and original Qwen image attachments. Image names are SHA-256 digests. For offline playback, use the [setup instructions](BUILD.md). Run `python tools/verify_records.py` in the full checkout to check the records.

## Reference runs

Choose **Reference runs**, then **Air search**, **Ground search** or **Team tasks** in the [reference viewer](https://thisislt.github.io/Multi-UAV-Agent/?run=air#replay). Use **Aircraft** to switch between agents. Each sample shows the selected aircraft's state, the actions it took and the messages available at that point.

## Read the flight paths

Air and ground maps show the route of each aircraft from the start of the flight to the displayed simulation time. Darker sections are newer. The oldest sections remain visible. Seeking backward removes later positions. Changing playback speed leaves the shading unchanged.

The **Trail age** scale below each video map shows seconds before the current frame. Its ticks are closer in time near the present to make recent maneuvers easier to read. The air maps use the recorded 20 Hz positions, including the first 62 seconds before the clip. Ground routes join recorded positions at 0.4 s intervals and end at the displayed pose, interpolated halfway between samples when needed. The tracking chapters return to earlier simulation times to show different aircraft.

## Navigate a reference recording

- Drag the time slider or step one sample at a time with the arrow buttons. The clock shows simulation time.
- In air search, select an observation window to jump to its first sample. The map distinguishes searchers and evaders. Higher aircraft appear larger and lighter. A target qualifies after 5 s of continuous distance coverage within 5 m and positive visibility checks at all 21 exposures. Observers can hand off coverage. The aircraft retires and starts braking on the next 0.25 s boundary. The inspector shows **Stopped** at the first sample after the recorded stop time, or at that time if it falls on a sample. Visibility between exposures is unknown.
- In ground search, switch on **Evaluation layer** to see reference positions on the map. The controller receives local observations. Reference identities and masks stay with the evaluator.
- In team tasks, choose **Overhead view** for paths connecting all recorded rounds. The selected aircraft has a ring and a thicker path. Open the image to inspect the routes at full size. **Save original image** saves the unmarked render. Open **Cargo close-ups** during pickup and delivery to inspect the transfer.
- Select **View JSON** to inspect identifiers and structured fields. **English agent I/O** opens a separate offline example for the selected task.
- Use **Copy replay link** to share the current task, aircraft and sample. A full local checkout also works by opening `index.html`.

## Tokyo flight videos

The [air player](https://thisislt.github.io/Multi-UAV-Agent/#fleet) shows 8 search aircraft and 24 evaders over a 1 km square. The complete flight lasted 150 simulated seconds. Its 32 pairs of cameras recorded 750 exposures each, at 1280 × 1280. Each 0.2 s step produced a fresh render of every view, including cameras on retired aircraft. The full run took 498.8 seconds of wall time on the capture machine.

The video covers 62.0 to 114.0 s, with the last frame at 113.8 s. Use the buttons to step one sample at a time. Both 4K layouts and all aircraft selections share the same 260 timestamps. Each pair has the forward view on the left and the downward view on the right. Choose a camera pair, a symbol on the map or an aircraft in the list to open a 640 × 640 stream for each view. **Map** restores the previous layout. **Map + four cameras** shows the featured pair at 1006 × 1006 per view.

| Video time | Simulation time | Selected pair |
| --- | --- | --- |
| 0:00 | 62 s | U03 and U18 |
| 0:06 | 68 s | U07 and U18 |
| 0:11 | 73 s | U03 and U18 |
| 0:22 | 84 s | U07 and U23 |
| 0:41 | 103 s | U02 and U23 |

Larger symbols indicate higher aircraft. Gray indicates confirmation, which starts braking. The rule requires continuous range coverage within 5 m, checked on the 20 Hz trajectory, and a qualifying view at each of 26 consecutive exposures. U03 observed U18 throughout 75.8–80.8 s. U02 observed U23 throughout 106.6–111.6 s. U07 saw the encounters from farther away. In this flight two of 24 evaders met the criterion.

The [air scenario](../agent/flight/sim/README.md) uses a corrected Tokyo display mesh for the images and visibility test. The display layer excludes 19 of 6,199 building footprints whose overlap with road surfaces reaches 18%. Navigation uses the original height survey. A structure removed from the display may still constrain flight.

## Ground search and follow

Use the [ground player](https://thisislt.github.io/Multi-UAV-Agent/#demos) to switch between the two 2 km squares. **Save frame** exports a 3840 × 2160 image during playback. The two colored IDs identify the aircraft whose views appear to the right of the map. In each row the first view comes from an aircraft. Yellow corners mark a local detection. The second view is an external replay camera directed at the corresponding reference actor. Gray dots on the map show the requested reference locations.

The ground sensors recorded 1536 × 1536 color and lossless depth at 2.5 Hz. At observed instants the first column uses the captured JPEG. At intermediate instants the replay renders the 3D scene from interpolated camera poses. This gives a 5 Hz video. Only the original sensor times count toward detection and following. The external cameras, reference dots and intermediate renders are for review.

- **Localization** uses the first 40 s of a 48 s flight with 64 aircraft. Five pairs illustrate detections in different streets. The running counter measures distinct objects matched at least once. Final scoring requires two or more observation times, one-to-one association and the correct class within 3 m for vehicles or 1 m for people. See [1,000 individual records](../data/static-targets.csv).
- **Tracking** shows selected intervals from a 60 s flight with 128 aircraft. The scene contains 500 moving vehicles and 500 walking people. The six requested classes are fire engines, ambulances, concrete mixers and people with red, yellow or cyan hats and matching shirts. Each class contains 16 subjects. One pilot owns a visual track at a time. A qualifying interval requires the same pilot, track and reference subject for at least 5 s, continuous detections by that pilot at the sensor times, a unique visible owner, a correct fused class and a slant range of at most 50 m. See [96 individual records](../data/moving-targets.csv).

For placement, inputs, attribution and rerun instructions, see the [world builder](../agent/flight/ground2km/world/README.md) and [mission controller](../agent/flight/ground2km/mission/README.md).

### What the counts mean

The [session summaries](../data/video-sessions.json) include the sampling rates, task criteria and the subjects shown in each ground chapter.

The survey localized 476 vehicles and 484 people within their distance thresholds. Of those, 458 vehicles and 484 people also had the correct class. There were [604 unmatched final reports](../data/static-extra.csv). A separate audit re-rendered the last representative view of each report and matched both the original color and depth hashes. Of these, 571 came from background geometry, 17 were extra parts of localized vehicles, 14 were vehicle parts classified as people and two were parts of missed vehicles. Instance masks were used for this offline review only.

In the moving flight, 38 vehicles and 41 people met the full criterion. No physical subject had simultaneous tracking owners in the review. The [target table](../data/moving-targets.csv) includes a reason for each of the other 17 cases. Three were never localized, two lacked the correct class, nine lacked a qualifying observation by an exclusive owner and three lacked close following. The video selects pairs of successful examples and can revisit the same simulation times. The totals cover all requested actors.

## Inspect a model request

Pause a video and select **Inspect Qwen decisions**. The viewer opens the most recent adopted decision for the displayed aircraft at that simulation time. Use the two menus to switch aircraft or inspect a different decision. The request and reply are recorded text. Original model input images are available for every archived request through the pinned media revision. Each entry lists SHA-256 image hashes. The aircraft sample CSV files link simulation times, controls and decision IDs.

The [request log](../data/flight-calls.csv) retains unsuccessful attempts. The [per-aircraft averages](../data/flight-usage.csv) use all requests with provider usage fields, including metered responses that the controller rejected. Calls per aircraft count logical requests, with retries counted separately in the attempts column.

The module timeline, example communication traces and reference runs use separate archived flights. Their aircraft IDs and clocks are local to those runs.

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
