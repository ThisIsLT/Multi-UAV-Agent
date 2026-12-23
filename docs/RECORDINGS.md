# Replay viewer

Choose **Air search**, **Ground search** or **Team tasks** in the [viewer](https://thisislt.github.io/Multi-UAV-Agent/#replay). Use **Aircraft** to switch between agents. Each sample shows the selected aircraft's state, the actions it took and the messages available at that point.

## Navigate a recording

- Drag the time slider or step one sample at a time with the arrow buttons. The clock shows simulation time.
- In air search, select an observation window to jump to its first sample. The map distinguishes searchers and evaders. Higher aircraft appear larger and lighter.
- In ground search, switch on **Evaluation layer** to see reference positions on the map. The controller receives local observations. Reference identities and masks stay with the evaluator.
- In team tasks, switch between the overhead and oblique views. Open **Cargo close-ups** during pickup and delivery to inspect the transfer.
- Select **View JSON** to inspect identifiers and structured fields. **English agent I/O** opens a separate offline example for the selected task.
- Use **Copy replay link** to share the current task, aircraft and sample. A full local checkout also works by opening `index.html`.

## Camera views

The [demo clips](https://thisislt.github.io/Multi-UAV-Agent/#demos) show selected views rendered at 1280 × 1280. Use the native video controls to pause, seek and enter full screen. **Save frame** exports the displayed frame at its encoded resolution.

The flight clips use recorded camera poses at four samples per second. Team views use the stored scene state. The cargo sequence uses interpolated poses to illustrate the transfer. These visualizations are separate from the camera inputs used by the controller.

## Read a sample

The **Agent inspector** follows the selected aircraft. Air messages include a packet number, sender and availability time. Ground observations include class candidates and position estimates. Team tasks expose the available actions, chosen tool and execution parameters. The last team sample contains a terminal observation without a subsequent action.

The viewer presents selected fields in English. A model request and its executed action may occur at different samples. Use the request identifier and timestamps to follow the same decision.
