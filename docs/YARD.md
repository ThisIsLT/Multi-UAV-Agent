# Nine tasks in the flight yard

The [replay summaries](../data/runs.json) cover one **Y3PlanA** run per task at seed **4721603**. Six tasks met their success conditions, the symbol game failed, and two tasks report a score only. Each return below averages the controlled agents' cumulative rewards. Fixed opponents have separate scores. Reward scales differ across tasks.

All nine simulations use a 140 by 140 m arena and 0.5 s rounds. The usual limit is 24 rounds. Moving agents travel at up to 7 m/s, with one faster evader. The [scenario](../agent/yard/scenario3.py) scores horizontal positions. Fixed height lanes separate the rendered aircraft.

## Reading a decision

Each controlled agent had its own planner. Archived `qwen3.7-flash` requests included five local views facing north, east, south, west and down. The accompanying text described the role, private assignments, visible entities, delivered messages, recent decisions and available plans. Ordinary sensing reaches 45 m. Radio reaches 55 m and delivers packets the following round. A plan could remain active for three seconds, while the controller checked legal actions every half second.

The evaluator sees all positions, hidden goals, ownership, rewards and final outcomes. Map and oblique views show that broader world. To understand a choice, inspect the selected agent at **request time**, then compare its inbox and legal actions at **execution time**.

All 77 requests returned. The controller applied 69 replies. Three arrived after a mission change and five after an episode ended. Only six of 401 controlled actions differed from the tool default, all during one decoy plan. An applied reply can endorse the action the controller already preferred.

The archived prompts were in Chinese. The [English release](../agent/yard/README.md) provides new English prompts and text-only model calls. The recorded scores describe the archived runs. The portable CPU renderer creates separate review images.

## Coverage

Three searchers choose among three public landmarks. They can balance routes across visible teammates or follow the nearest unclaimed landmark. Each landmark needs an agent within 3 m for three consecutive rounds. Distance and pair separation below 21 m cost points.

**Satisfied in 16 rounds. Return -9.5280.** All final gaps were zero. Earlier movement and 12 close-pair observations across rounds still counted against the team.

## Pursuit and evasion

Three pursuers can follow a sighting or a teammate's report. An evader following a fixed policy can move at 8.5 m/s. Each pursuer closer than 8.75 m earns the team a contact worth 10 points. Success requires at least two pursuers within 6 m simultaneously.

**Satisfied in 5 rounds. Return 60.0000.** All three pursuers saw the evader initially and finished within 6 m. The team earned six contacts. This run offers little evidence about recovering a lost target.

## Guided navigation

Only the stationary speaker initially knows which of three landmarks is the goal. The listener waits for the signal and then follows it. Each round costs `(listener distance in meters / 70)^2`. Success requires three consecutive rounds within 3 m.

**Satisfied in 15 rounds. Return -1.8364.** The listener waited once, followed the signal to L0 for 14 rounds and ended on the landmark. The speaker sent 15 packets, including one at the terminal boundary.

## Private communication

A stationary sender and receiver share a game key. Only the sender initially knows the four-way symbol. The receiver decodes a delivered token. A fixed observer always guesses zero. After three rounds, success requires a correct reconstruction and an incorrect observer guess.

**Unsatisfied after 3 rounds. Return 0.0000.** The receiver recovered the symbol. The observer also guessed correctly, so the protocol's second condition failed. One of two model replies arrived after the run ended.

## Circular formation

Five agents each receive a private slot on a public circle of radius 22 m. The controller approaches the assigned slot. Reward measures how closely the team fits an ideal circular arrangement. Success checks each owner's distance to its own slot, at most 3 m for three consecutive rounds.

**Satisfied in 16 rounds. Return -4.5861.** All five final owner gaps were zero. A visually regular ring alone would leave ownership unverified.

## Line formation

Five agents occupy assigned slots 14 m apart on a 56 m line. Reward uses the best matching of positions to slots. Each owner must stay **strictly below 3 m** from its assigned slot for three consecutive rounds. The two endpoints are also the outer slots.

**Satisfied in 10 rounds. Return -2.2363.** All five final gaps were zero. The strict cutoff matters when testing an agent exactly 3 m away.

## World communication

A leader with 100 m sensing can see into forest cover. Two pursuers help it contact two fixed-policy foragers near food and shelter. A leader report consumes a movement round. Each contact below 8.4 m earns five points, with a small distance penalty.

**Score only after 24 rounds. Return 94.3849.** The team recorded 19 contacts. Two leader broadcasts produced four recipient packets. One pursuer explicitly followed a report in the next round. Packet counts alone cannot establish the value of those reports.

## Collection and delivery

Two collectors carry one package each. Red and blue receivers can approach compatible carriers. Pickup and handover require an explicit skill within 3 m. All four packages must reach the correct receivers. Contact rewards and penalties for close collectors also affect return.

**Satisfied in 13 rounds. Return 24.7565.** T0 and T1 reached their receivers at 2.5 s, T2 at 5.5 s and T3 at 6.5 s. This run had no priority instruction. The winch animations illustrate the handovers between recorded states.

**Dispatch example.** The separate [dispatch configuration](../agent/yard/configs/dispatch.json) asks both collectors to avoid blue on their first trip. The literal first-color control picks blue twice. It still delivers all four packages. Check `dispatch_score.respected` separately from `result.success`. The [12-episode dispatch comparison](../data/dispatch.json) reports both collectors following the order in 7 of 12 literal-control episodes.

## Goal concealment

Two informed agents know the private landmark. One approaches it and the other selects a decoy. The fixed opponent infers a goal from visible motion. Each round earns the opponent's distance to the true goal minus the nearest friendly distance, divided by 70. No radio packets were sent.

**Score only after 24 rounds. Return 3.0559.** Agent 1 switched from L0 to L1 for six actions before returning to L0. The first informed agent reached L2 at 5 s and the opponent at 7.5 s. The [tools run on this seed](../agent/yard/README.md) scored 8.5082. One paired layout cannot establish how often the model helps or hurts.
