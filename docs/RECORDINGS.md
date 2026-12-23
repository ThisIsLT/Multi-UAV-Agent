# Recorded flights and evaluation

The site contains selected exports of closed Tokyo simulation runs. The English controller examples are independently generated CPU fixtures. Executing those examples does not reproduce historical Qwen decisions.

## Playback

Select Air search, Ground search or Team tasks. Use the timeline to play, pause or step one sample. Expand the camera image for a paused view with larger tiles. Click a quadrotor or an aircraft's tile in All cameras. A replay link stores the run, sample and aircraft in the URL. Loading a link returns to the chosen state. Film speed depends on image transfer and decoding. The display waits for each frame to avoid mixing observations from different times.

- **View JSON** shows a selected historical record, with free text removed. Language-independent identifiers are preserved. It is a field export, not the entire original API transcript.
- **English agent I/O** presents current offline prompts, actions and tool output for the corresponding program. These are examples from the Python port. They are separate from the time selected on the timeline.
- **Qwen example** in Air search opens U00-Q001. The two 448-pixel JPEG inputs are the archived request images. The action and references come from the accepted structured response. The reason and tool note have been translated to English. Compare the input at 0.00 s with the action at 1.00 s.
- **Vehicle guide** opens the newly rendered overhead and oblique English references. The old model calls used an earlier guide.
- **Cargo close-ups** demonstrates all four pickups and four handovers with eleven intermediate poses each. Interpolation is for illustration. Only state boundaries are simulation observations.

## AirRT3Local

Seed 190581. Searchers U00 through U15 launch within a 50 m square near a corner. U16 through U63 start dispersed. The teams share limits of 4 m/s, 2 m/s² acceleration and 90°/s yaw. The two cameras are mounted forward and downward, with a 30° steering cone and 15°/s slew. Aircraft positions use metres, east X, up Y, south Z. A higher symbol is larger and lighter. Map colours distinguish the teams for readability. Physical airframes have orange and cyan paint.

The simulator computed 10,800 physics updates over 540 s. It collected 2,160 exposure sets, one every 250 ms, giving 276,480 camera views. The flight record measured 17 deadline misses. Qwen requests were asynchronous. Of 2,614 issued requests, 2,530 were adopted, 80 expired with their track and four were retired. A camera tick therefore need not contain a new model call.

A target qualifies after five continuous seconds with a searcher within 5 m and direct image visibility. The evaluator checks the union of close intervals between physics states. At each camera sample at least one close searcher must have a depth-tested pixel of that target. Observers may change. This is an evaluator condition, distinct from the agent's own detection output. The first qualifying interval runs from 62.75 s through 67.75 s for U19. The state becomes effective at 68.00 s. Stopping can take longer. Twenty-four targets qualify.

The map uses an evaluator overview. Distances measured on rounded web coordinates do not certify this condition. The underlying controller receives local RGB and depth-derived observations and messages. The referee uses hidden identity information. The original camera depth and instance buffers are excluded from the website.

## Ground recordings

The survey area is 240 m square. Sixteen aircraft collect images at 4 Hz. Candidate geometry comes from simulated depth and projection. A studio template library suggests classes, so the measured joint score includes a strong geometry prior. The agent is not given an instance segmentation mask. The offline scorer associates evidence to truth, checks a 3 m error gate and evaluates the most frequent confirmed class on the dominant track for each eligible vehicle.

| ID | Eligible | Located | Joint | Moving joint | False tracks | Duplicate tracks | Identity retained at handoff |
| --- | ---: | ---: | ---: | --- | ---: | ---: | --- |
| StaticStable | 120 | 109 | 96 | n/a | 3 | 2 | n/a |
| AtlasExtraStatic | 120 | 111 | 105 | n/a | 5 | 1 | n/a |
| TaskCodes | 30 | 27 | 25 | n/a | 1 | 1 | n/a |
| MixedV3 | 76 | 74 | 71 | 11/12 | 7 | 32 | 53/56 |
| TurnEast | 76 | 74 | 71 | 11/12 | 14 | 12 | 201/207 |
| TurnWest | 76 | 75 | 68 | 9/12 | 11 | 19 | 220/225 |

TaskCodes also produced six off-instruction tracks. The evaluation overlay is off by default. Purple evaluation points in the overview are rendered only on request. Yellow boxes in the camera view are candidate regions. Their leading class is a suggestion, which may differ from the reported track label. Timeline reports can include observations before confirmation.

## Team tasks

The [task guide](YARD.md) details each role, goal and outcome. The Y3PlanA recordings span nine tasks with 126 transitions, 135 state boundaries and a final observation for every task. The historical five-view requests differ from the text-only optional provider in the portable yard program. For fixed opponents the evaluator can show their location, but there is no controlled-agent camera stream.

## Paired decision analysis

[The 152 cases](../data/decisions.csv) come from an earlier override audit. For each changed action, compare the simulated outcome of the model choice with the local default at the time the action was considered. The reward change is model minus default. Positive means improved. Decisions sharing an episode are dependent observations.

- At six steps there are 22 gains, 23 ties and 107 losses. The losses break down into 57 goal concealment, 29 world communication, 13 delivery, seven guidance and one coverage.
- At episode end there are 23 gains, 23 ties and 106 losses. Only one of the 107 six-step losses becomes a final gain.
- Scoring the proposed action from its earlier issue state instead gives 57 gains, 68 ties and 27 losses at six steps. Of the 107 later losses, 84 were neutral or beneficial under that earlier comparison. This suggests stale decisions deserve testing. The issue-time replay changes the starting state and possibly the local alternative, so the contrast cannot isolate network delay.
- [The dispatch check](../data/dispatch.json) is a different experiment. Across 12 orders, first assignment and completion were both correct in 11 episodes with the one-time model assignment, seven with the first-word heuristic, one with the old rule and zero with the tool baseline. An explicitly supplied reference assignment succeeds in 12. This evaluates instruction following on that order set.

## File format

The browser reads `data/runs.js`, the offline companion of [runs.json](../data/runs.json). For each run, `trace-N.js` calls `window.receiveFrames` with a run ID, zero-based chunk number and at most 120 samples. Time in seconds is the sample number divided by the run frequency. `K.jpg` is the corresponding camera sheet at sample K.

- Air positions contain X, Y, Z and yaw. Action fields are skill, request ID, tool, target, command velocity, goal, referenced packet and next forward field of view. Packets list sequence, sender, kind, availability time, recipients and selected fields. The compact recipient codes S and E mean the sender's entire search or evasion team excluding the sender. Air packets are grouped by exposure time. The inspector uses the configured 0.25 s issue offset and availability time. Receipt does not establish use. Camera sheets have 16 columns and eight rows of 96-pixel preview tiles, paired front then down.
- Ground positions contain X, Y and Z. Candidate entries are X, Y, width, height, top class codes, measured position and quality. Packet entries give sender, sequence, availability, recipient count and item count. Reports record source aircraft, track, class, location, moving flag and frame. Evaluation rows carry object ID, class, X, Y, Z and moving flag. Four columns by four rows of 160-pixel tiles preserve aircraft order.
- Yard records contain local inputs, decisions, choices, transmissions, evaluator objects and score. Each row of tiles follows controlled aircraft order. Views are north, east, south, west and down. Separate map and oblique files share the sample index.

The raw archives remain external. [Media export](../tools/build_media.py) and [trace export](../tools/build_traces.py) accept a local historical evidence directory. The dated simulator archives and the separate numeric map are required to rebuild those original exports. They are not needed to read the prebuilt site.
