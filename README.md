# Tokyo flight replay media

This branch stores the camera files used in the [flight records](https://thisislt.github.io/Multi-UAV-Agent/#replay) in [Multi-UAV-Agent](https://github.com/ThisIsLT/Multi-UAV-Agent). The site reads a fixed revision of this branch.

The requests directory contains the original JPEG attachments for the three recorded Qwen flights. Filenames are SHA-256 hashes. Identical attachments share one file. See requests.sha256 for the checksums.

Scene and model credits are listed in the [project documentation](https://github.com/ThisIsLT/Multi-UAV-Agent/blob/main/README.md). These renders retain the applicable source attributions and terms.

## Aircraft recordings

The media directory contains one silent H.264 preview per aircraft. Air search pairs the forward and downward views at 5 Hz. Each ground recording follows one camera at 2.5 Hz. The preview resolution is 480 by 480 pixels per view. The compressed previews use the same exposures as the sensor logs. The Qwen images in requests retain their original resolutions.

For offline use, copy media and requests into a folder named replay-media alongside index.html in a full project checkout. The viewer also supports the hosted files. See the [viewer guide](https://github.com/ThisIsLT/Multi-UAV-Agent/blob/main/docs/RECORDINGS.md).
