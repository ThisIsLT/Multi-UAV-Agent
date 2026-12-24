# Tokyo and New York scenes

Open the [camera gallery](index.html) to switch cities and select a view. On a thumbnail, use the left and right arrow keys to move between views. Home and End select the first and last views. Use the expand button for the 1920 × 1080 image or **Save camera JSON** for the preset, measured pose, coordinate frame, viewport and image checksum. The gallery works offline without credentials or package installation. The upstream demos open separate websites.

These eight images show the city models under controlled camera settings. The flight replays use Tokyo. New York is available for viewing and rendering.

| Scene | Camera views | Image source |
| --- | --- | --- |
| [Tokyo Station](index.html?city=tokyo) | [Overview](../assets/cities/tokyo.jpg) · [Rail corridor](../assets/cities/tokyo-corridor.jpg) · [Roofs](../assets/cities/tokyo-detail.jpg) · [Afternoon](../assets/cities/tokyo-evening.jpg) | The local Procedural Tokyo build after tile streaming |
| [Midtown Manhattan](index.html?city=nyc) | [Overview](../assets/cities/nyc.jpg) · [From the east](../assets/cities/nyc-east.jpg) · [Street grid](../assets/cities/nyc-grid.jpg) · [Golden hour](../assets/cities/nyc-evening.jpg) | Multi-UAV-Agent WebGL 2 rendering of geographic layers from Slop New York |

## Verify the scene images

With Node.js installed, run from the project root.

```sh
node scenes/check.mjs
```

The check verifies the offline configuration, JPEG dimensions and SHA-256 digests. It compares each camera’s measured position, viewing direction, field of view and lighting with its preset. It also tests coordinate conversions and checks the code notices. Each image has a matching record, such as the [Tokyo Station record](records/tokyo.jpg.json) or the [Midtown record](records/nyc.jpg.json). Animated traffic, tile timing, browser and driver differences can change a new rendering.

## Programs and settings

| File | Purpose |
| --- | --- |
| [catalog.json](catalog.json) | Scene identifiers, references, grid frames, tile settings and eight camera presets |
| [sources.json](sources.json) | Upstream revisions, authors, code notices and SHA-256 comparisons for selected source files |
| [bridge.mjs](bridge.mjs) | Convert between angles and look points, transform local displacements, and control or read a Three.js camera |
| [capture.mjs](capture.mjs) | Load a local scene in a private headless browser, apply presets, capture JPEGs and write camera records |
| [tokyo.mjs](tokyo.mjs) | Prepare an in-memory display layer from Tokyo format 7 tiles |
| [manhattan.mjs](manhattan.mjs) | Render Midtown footprints, roofs, streets, parks and tree locations with procedural materials and shadows |
| [index.html](index.html), [gallery.js](gallery.js), [gallery.css](gallery.css) | Offline gallery, keyboard controls, full-resolution views and pose exports |
| [check.mjs](check.mjs) | Validate the configuration, images and records using Node.js built-ins |

### Camera coordinates

A view contains the camera centre `from`, a look point `at`, the vertical field of view `fov` in degrees, and a lighting setting `time`. Coordinates use metres. The look point sets direction and may lie inside geometry.

| Property | Tokyo | New York |
| --- | --- | --- |
| Origin | Tokyo Station, 139.76712° E, 35.68124° N | Fifth Avenue and 42nd Street centreline intersection |
| Axis order | East, up, south | Grid east, up, grid south |
| Grid north | True north | 29.02° clockwise from true north |
| Vertical reference | Tokyo Peil elevation | Local model height |
| Lighting | Decimal hours in Japan Standard Time | `midday` or `golden` |

Heading is zero along negative Z and increases toward positive X. The gallery adds the grid rotation for true bearing. Downward elevation is negative. A vertical view has no unique bearing. The bridge takes optical-axis angles after the gimbal adjustment. Camera height can differ from terrain clearance.

```js
import { describe, sceneOffset, viewFromAngles } from './scenes/bridge.mjs';

const position = sceneOffset([50, 30, 120], 29.02);
const view = viewFromAngles({
  position, headingDeg: 35, elevationDeg: -42, distanceM: 170, fov: 50
});
console.log(describe(view, 29.02));
```

## Update a gallery view

1. Edit the preset in [catalog.json](catalog.json). Render that view to a separate folder using the commands below.
2. Inspect the result. Copy the JPEG to `assets/cities/` and its matching `.jpg.json` file to `scenes/records/`, keeping their filenames.
3. Run `node scenes/check.mjs --sync` from the repository root. It checks all images and records before rebuilding [catalog.js](catalog.js) for offline viewing. If a check fails, the existing offline catalog stays in place.
4. Run `node scenes/check.mjs` again and open the gallery to verify the view and its camera download.

## Render from local sources

Keep downloaded projects, compiled tiles, browser binaries and dependencies outside the source directory. The commands start in the Multi-UAV-Agent project root and use sibling directories for city sources and captures. Use a separate working copy for rendering.

### Optional dependencies

Use Node.js 22 or later, Git, npm and a browser with WebGL 2. The [package manifest](package.json) pins Playwright, Three.js and polygon-clipping.

```sh
npm --prefix scenes install
cd scenes
npx playwright install chromium
cd ..
```

Alternatively, set `FLEET_BROWSER` to the executable of an installed Chromium browser. The renderer opens its own headless session. Its request handler serves local scene files without binding a port. A capture replaces files with matching camera names in the chosen output folder. Choose a new folder for each run you want to retain.

### New York

The [Slop New York source revision](https://github.com/mrdoob/slop-newyork/tree/e35c06c0d896052a80ff117aefe8b99e978913d4) supplies the geographic layers for the included renderer. The [city geography](https://github.com/mrdoob/slop-newyork/blob/e35c06c0d896052a80ff117aefe8b99e978913d4/js/nyc-geodata.js), [building decoder](https://github.com/mrdoob/slop-newyork/blob/e35c06c0d896052a80ff117aefe8b99e978913d4/js/building-geodata.js), [tree decoder](https://github.com/mrdoob/slop-newyork/blob/e35c06c0d896052a80ff117aefe8b99e978913d4/js/tree-geodata.js) and both compressed datasets match the pinned archive byte for byte. Keep the upstream directory structure intact.

```sh
git clone https://github.com/mrdoob/slop-newyork.git ../scene-nyc
git -C ../scene-nyc checkout --detach e35c06c0d896052a80ff117aefe8b99e978913d4
node scenes/capture.mjs nyc ../scene-nyc ../renders-nyc
```

Append `midtown`, `east`, `grid` or `evening` for one preset. The renderer loads the upstream building and tree decoders, their compressed data and the city geography module from `js/`. It triangulates building outlines and uses reported roof heights. Glazing, equipment, vehicle shapes, tree crowns and lighting are illustrative. The preview omits moving traffic, the player and the full upstream effects pipeline.

The renderer treats streets as a single surface. It uses [polygon-clipping](https://github.com/mfogel/polygon-clipping) to trim road surfaces at building footprints and keep vehicles outside walls. Each rooftop fixture must fit on its host roof, clear of courtyards. The preview does not model underpasses or provide a routable street network.

An experimental `nyc-native` mode instruments the camera update in a served copy of the upstream program. It uses the installed Three.js package in place of the remote development build. The original checkout remains unchanged. The WebGPU renderer did not deliver a verified frame in the release test. All New York gallery images use the tested `nyc` mode. See the [upstream demo](https://mrdoob.github.io/slop-newyork/) for the original interactive city.

### Tokyo

The archived [Procedural Tokyo source](https://github.com/jeantimex/tokyo/tree/1984760653e4800adeadcb3505b1e92347415dc3) identifies the revision used below. The local build that produced the gallery keeps the upstream [Tokyo Station origin](https://github.com/jeantimex/tokyo/blob/1984760653e4800adeadcb3505b1e92347415dc3/tools/pipeline/config.mjs) and [coordinate transform](https://github.com/jeantimex/tokyo/blob/1984760653e4800adeadcb3505b1e92347415dc3/src/shared/geo.js). Its client entry point and package manifest differ from the archive. The commands below build the upstream version. A fresh compilation of the full dataset remains untested.

```sh
git clone https://github.com/jeantimex/tokyo.git ../scene-tokyo
git -C ../scene-tokyo checkout --detach 1984760653e4800adeadcb3505b1e92347415dc3
cd ../scene-tokyo
npm install
node tools/assets/fetch_textures.mjs
npm run fetch -- --area=tokyo
npm run compile -- --area=tokyo
npm run build
cd ../Multi-UAV-Agent
node scenes/capture.mjs tokyo ../scene-tokyo/dist ../renders-tokyo
```

Adjust the return path if your checkout uses a different directory name. Upstream estimates several gigabytes for the Tokyo downloads. The build must contain `index.html`, the renderer assets, textures and `tiles/tokyo/manifest.json`. Our manifest used 256 m tiles, format 7, and the station origin above. The gallery capture radius was 1,900 m. The compiled bounds in the catalog describe this tile build. The experiment's flight area is configured separately.

Append `station`, `corridor`, `detail` or `evening` for one camera. On slower machines increase `FLEET_SETTLE_MS` to allow imagery to load. Inspect the image as well as the tile count. The capture program checks for missing local resources and camera hook failures.

The gallery uses the [street overlap test](../agent/flight/flight16x48/streets.mjs) across tile boundaries. For display it drops a building when at least 18% of its sampled footprint overlaps the carriageway. The supplied build omits 35 structures across 26 tiles. A two-dimensional overlap can also represent a real crossing at different elevations. The filter only changes the tiles served to the capture browser. The archived sensor inputs, source tiles and evaluation results stay intact.

## Data and credits

These independent renders process and combine third-party data. The upstream MIT notices apply to project code. Geographic layers, textures and other resources retain their own terms.

### Tokyo sources

- [Procedural Tokyo](https://github.com/jeantimex/tokyo) by Yong Su. See the [MIT notice](licenses/tokyo.txt) and [interactive demo](https://jeantimex.github.io/tokyo/).
- The model processes CityGML, building surfaces, roof photos, bridges and street furniture from [Project PLATEAU](https://www.mlit.go.jp/plateau/), Ministry of Land, Infrastructure, Transport and Tourism, Japan. See the [PLATEAU terms](https://www.mlit.go.jp/plateau/site-policy/).
- Terrain and imagery were compiled and reprojected from [Geospatial Information Authority of Japan tiles](https://maps.gsi.go.jp/development/ichiran.html). See the [GSI terms](https://www.gsi.go.jp/ENGLISH/page_e30286.html). Multi-UAV-Agent created the perspective renders.
- Roads, railways and places use OpenStreetMap. Other resources include [Poly Haven](https://polyhaven.com/license) textures under CC0, [ez-tree](https://github.com/dgreenheck/ez-tree) trees and [takram three-geospatial](https://github.com/takram-design-engineering/three-geospatial) atmosphere and cloud resources under their respective MIT terms.

### New York sources

- [Slop New York](https://github.com/mrdoob/slop-newyork) by Mr.doob. See the [MIT notice](licenses/nyc.txt), [upstream credits](https://github.com/mrdoob/slop-newyork#license-and-data) and [geographic transformation](https://github.com/mrdoob/slop-newyork/blob/e35c06c0d896052a80ff117aefe8b99e978913d4/tools/geo-base.mjs).
- [NYC Open Data](https://opendata.cityofnewyork.us/) supplies [building footprints and heights](https://data.cityofnewyork.us/City-Government/BUILDING/5zhs-2jue), [tree locations](https://data.cityofnewyork.us/Environment/Forestry-Tree-Points/hn5i-inap), [street centerlines](https://data.cityofnewyork.us/d/inkn-q76z), [park properties](https://data.cityofnewyork.us/d/enfh-gkve) and [borough boundaries](https://data.cityofnewyork.us/d/gthc-hcne).
- The full upstream scene includes [MTA subway entrances](https://data.ny.gov/Transportation/MTA-Subway-Entrances-and-Exits-2024/i9wp-a4ja). The preview renderer does not draw that layer. OpenStreetMap contributes additional mapped features in the upstream geography.

### Shared sources

Both cities use data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Keep attribution with the views. Multi-UAV-Agent distributes rendered images and camera metadata without the raw or compiled geographic databases. The Tokyo project identifies a redistributed compiled area as an ODbL derived database. Consult upstream terms before distributing a rebuilt database. Graphics use [Three.js](https://threejs.org/) and local capture uses [Playwright](https://playwright.dev/).
