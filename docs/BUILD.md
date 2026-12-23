# Reproducibility and validation

## Simulation checks

At seed 4721603, the English offline controller reproduced the archived tool baseline's round counts, team returns, message counts and outcomes across all nine tasks. These comparisons use a single layout per task. The recorded Qwen runs used a different controller.

Short offscreen OpenGL runs tested the full Tokyo rendering and logging paths without model calls. Air search and static vehicle search ran for 2 seconds each, mixed traffic for 3 seconds and tracking for 4 seconds. Each passed its replay audit. The air run ended before the five-second discovery threshold, so these checks establish execution and recording integrity only.

## Scene and sensor assumptions

The [flight simulator](../agent/flight/README.md) uses a terrain surface for flight and a road mask for vehicle placement. Regenerating the air surface reproduced the reference file exactly on the validation system. The projected road mask differs from the historical semantic raster and can change where vehicles appear, even with the same seed.

The [scene gallery](../scenes/README.md) uses the Procedural Tokyo renderer and a separate WebGL 2 renderer for New York. The original New York WebGPU renderer did not complete a capture. All eight camera presets and corresponding images passed the [scene checks](../scenes/check.mjs). Only Tokyo has flight recordings.

## Model inputs

The archived team planner received five camera views per request. The current English team planner receives role-specific text. The English flight planner accepts images and text. Live English Qwen performance remains unmeasured. The [offline examples](../data/english.json) demonstrate the input and output formats.
