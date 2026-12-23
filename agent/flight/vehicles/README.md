# Vehicle pack

The full repository includes 132 GLB files under `vehicles/models`. The 71 deployment variants and 61 reference variants use disjoint keys. A reference and a deployment variant can share an underlying source mesh. This split does not establish transfer to unseen vehicle models.

[Vehicle provenance](../config/vehicles.json) links every exported key to its Mint model page, usage, English class label and SHA-256 digest. Local acquisition records map all 132 exports to 56 source models from the [Mint free model collection](https://mint.gg/free-3d-models). The source collection is released under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). The included mesh variants use the same dedication. They include project adjustments to scale, color, body accessories or finish. This dedication covers the vehicle models only.

The compact source package can omit the GLBs. Obtain the full directory from the same repository version and keep its `models` subdirectory intact. Point `FLEET_VEHICLES` to the directory containing `models` to use a separate copy.

From the flight directory, run `python run.py check` to verify the installed model hashes and run the CPU examples. The [reference gallery](../config/atlas.jpg) and [English catalog](../config/catalog.json) are available independently.

