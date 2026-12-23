# Nine tasks in the flight yard

The task roles, reward equations and completion criteria follow the [AeroWeaver task appendix](https://github.com/Admire-ljb/AeroWeaver/blob/main/docs/PAPER_APPENDIX.md#task-specifications). This independent implementation uses its own layouts and controllers. It evaluates the [reward equations](../agent/yard/aero/rewards.py) directly, without an MPE2 dependency. The first-pickup instructions in the cargo task are a local extension.

Choose a task ID from the sections below. From the repository root, run the following example with Python 3.10 or newer. Use a new or empty output directory each time.

```sh
python agent/yard/run.py --task coverage --out runs/coverage
```

Read `runs/coverage/suite.json` for the task summary and `runs/coverage/config.json` for the settings. The team return averages the cumulative rewards of the controlled agents. Fixed opponents have separate rewards. The reward scale depends on the task. The `world_communication` and `goal_concealment` tasks report a return without a success flag.

The [yard controller](../agent/yard/README.md) uses a 140 by 140 m arena and 0.5 s rounds. The usual limit is 24 rounds. Moving agents travel at up to 7 m/s, except for the faster evader in pursuit and evasion. The [scenario](../agent/yard/scenario3.py) scores horizontal positions. Fixed height lanes separate the rendered aircraft.

## Read an agent decision

Open `runs/coverage/coverage/events.jsonl` and select a round. In `state`, find the agent's visible entities and inbox. In `choices`, check the selected tool and any action constraints. In `execution`, compare the intended destination with the position after movement and follow packet IDs to their recipients.

Each row starts at a simulation boundary. Row 0 contains the starting positions and the first decisions. Its `step` records movement to row 1, where the same events appear in `world.last_events`. The terminal row has no action. When rendering a handover, select the boundary after the action. Add `--labels` to the [render command](../agent/yard/README.md#render-a-recorded-round) to identify aircraft on the map and in the oblique view.

Ordinary sensing reaches 45 m. Radio reaches 55 m and delivers packets the following round. The controller checks legal actions every half second. In online `plan` mode, a choice can remain active for up to three seconds. The English planner receives text. The evaluator's `world` field can include private goals and positions outside the agent's view. Use that field to interpret the map and oblique images.

## Coverage

`--task coverage`

Three searchers choose among three public landmarks. They can balance routes across visible teammates or follow the nearest unclaimed landmark. Every landmark must have an agent within 3 m for the same three consecutive rounds. All searchers share a penalty based on the distance from each landmark to its nearest agent. Each agent also incurs a penalty for every teammate closer than 21 m.

## Pursuit and evasion

`--task pursuit_evasion`

Three pursuers can follow a sighting or a teammate's report. An evader following a fixed policy can move at 8.5 m/s. Each contact below 8.75 m adds 10 points to every pursuer's reward. Success requires at least two pursuers within 6 m simultaneously.

## Guided navigation

`--task guided_navigation`

Only the stationary speaker initially knows which of three landmarks is the goal. The listener waits for the signal and then follows it. Each round costs `(listener distance in meters / 70)^2`. Success requires three consecutive rounds within 3 m.

## Private communication

`--task private_communication`

A stationary sender and receiver share a game key. Only the sender initially knows the four-way symbol. The receiver and observer receive the same token. The receiver can decode it. The fixed observer always guesses zero. After three rounds, success requires a correct reconstruction and an incorrect observer guess. At the default seed the symbol is zero, so the observer guesses correctly even when the receiver reconstructs the symbol. Inspect `result.final.reconstructed` and `result.final.constant_wrong` separately.

## Circular formation

`--task circular_formation`

Five agents each receive a private slot on a public circle of radius 22 m. The controller approaches the assigned slot. Reward measures how closely the team fits an ideal circular arrangement. Success checks each owner's distance to its own slot, at most 3 m for three consecutive rounds.

## Line formation

`--task line_formation`

Five agents occupy assigned slots 14 m apart on a 56 m line. Reward uses the best matching of positions to slots. Each owner must stay **strictly below 3 m** from its assigned slot for three consecutive rounds. The two endpoints are also the outer slots.

## World communication

`--task world_communication`

A leader with 100 m sensing can see into forest cover. Two pursuers help it contact two fixed-policy foragers near food and shelter. A leader report consumes a movement round. Each contact below 8.4 m earns five points, with a small distance penalty.

## Collection and delivery

`--task collection_delivery`

Two collectors can each carry one package. Red and blue receivers may approach compatible carriers. Pickup and handover require an explicit collector action and a distance of at most 3 m after movement. If both collectors claim the same package, the nearer collector wins. Exact ties go to the lower agent ID. Delivered packages remain on the receiver's manifest.

Success requires four deliveries to the correct receivers. The reward counts proximity after transfers, so a contact can score without a delivery. The collector separation penalty applies below 7 m. Use `world.items` for package ownership and `result.final.delivered` for the delivery count.

Use the [dispatch configuration](../agent/yard/configs/dispatch.json) with `--brief-id 0` through `--brief-id 7` to specify a first-pickup instruction. Check `dispatch_score.respected` for adherence to that instruction and `result.success` for completion of all four deliveries.

## Goal concealment

`--task goal_concealment`

Two informed agents know the private landmark. One approaches it and the other selects a decoy. The fixed opponent chooses the landmark nearest to any visible informed agent and patrols if neither is visible. Each round earns the opponent's distance to the true goal minus the nearest friendly distance, divided by 70.
