# Walking models

The four GLBs in `processed/` are optimized copies of Innerscene models based on MakeHuman and MPFB assets. Each publisher page identifies the model as [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).

| Model | Original asset | Clip |
| --- | --- | --- |
| Maya | [Relaxed walk](https://www.innerscene.com/tools/library/3d-parts/relaxed-walk-maya-3d-person-animated-2c6669a2) | Walk_Relaxed |
| Jordan | [Locomotion collection](https://www.innerscene.com/tools/library/3d-parts/locomotion-collection-jordan-3d-person-animated-911f1584) | Walk_Brisk |
| Sam | [Relaxed walk](https://www.innerscene.com/tools/library/3d-parts/relaxed-walk-sam-3d-person-animated-732f1206) | Walk_Relaxed |
| Harper | [Brisk walk](https://www.innerscene.com/tools/library/3d-parts/brisk-walk-harper-3d-person-animated-0efea8f3) | Walk_Brisk |

The [inventory](manifest.assets.json) records SHA-256 digests for these processed copies. Geometry and texture sizes were reduced locally while preserving skins and walking clips. The scene builder samples each clip, applies the task clothing palette and adds a wide-brim hat to the corresponding appearance classes. The MIT license for project code leaves these source asset terms unchanged.
