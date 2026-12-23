/**
 * Multi-UAV-Agent camera bridge for right-handed, +Y-up scenes.
 * Coordinates are [x, y, z] in metres. Angles in this API are degrees.
 * A zero heading points along -Z. Positive heading turns toward +X.
 * Vertical FOV is the perspective angle of the whole frame.
 */
const rad = Math.PI / 180;
const wrap = degrees => ((degrees % 360) + 360) % 360;

function vector(value, name) {
  if (!Array.isArray(value) || value.length !== 3 || !value.every(Number.isFinite)) {
    throw new TypeError(name + ' must contain three finite coordinates in metres.');
  }
  return value;
}

function checkFov(fov) {
  if (!Number.isFinite(fov) || fov <= 0 || fov >= 180) {
    throw new RangeError('Vertical field of view must lie between 0 and 180 degrees.');
  }
}

/** Convert a position and look point to optical-axis heading and elevation. */
export function describe({ from, at, fov }, gridNorthDeg = 0) {
  vector(from, 'from');
  vector(at, 'at');
  checkFov(fov);
  if (!Number.isFinite(gridNorthDeg)) throw new TypeError('Invalid grid bearing.');
  const [dx, dy, dz] = at.map((v, i) => v - from[i]);
  const ground = Math.hypot(dx, dz);
  const distanceM = Math.hypot(dx, dy, dz);
  if (!distanceM) throw new RangeError('Camera and look point must differ.');
  const headingDeg = ground < 1e-9 ? null : wrap(Math.atan2(dx, -dz) / rad);
  return {
    headingDeg,
    bearingDeg: headingDeg === null ? null : wrap(headingDeg + gridNorthDeg),
    elevationDeg: Math.atan2(dy, ground) / rad,
    distanceM,
    verticalFovDeg: fov
  };
}

/** The heading and elevation describe the optical axis after applying the gimbal. */
export function viewFromAngles({ position, headingDeg, elevationDeg, distanceM = 100, verticalFovDeg, fov = verticalFovDeg ?? 50 }) {
  vector(position, 'position');
  checkFov(fov);
  // A vertical optical axis has no heading. Preserve the exact nadir or zenith
  // when converting the result of describe() back into a camera preset.
  if (headingDeg === null && Math.abs(elevationDeg) === 90) headingDeg = 0;
  if (![headingDeg, elevationDeg, distanceM].every(Number.isFinite) ||
      Math.abs(elevationDeg) > 90 || distanceM <= 0) {
    throw new RangeError('Supply a heading, elevation within ±90 degrees and positive range.');
  }
  const heading = headingDeg * rad;
  const elevation = elevationDeg * rad;
  const horizontal = Math.abs(elevationDeg) === 90 ? 0 : distanceM * Math.cos(elevation);
  const at = [position[0] + horizontal * Math.sin(heading),
              position[1] + distanceM * Math.sin(elevation),
              position[2] - horizontal * Math.cos(heading)];
  return { from: [...position], at, fov };
}

/** Convert an east/north/up displacement to scene axes. No geographical origin is assumed. */
export function sceneOffset(enu, gridNorthDeg = 0) {
  const [east, north, up] = vector(enu, 'enu');
  if (!Number.isFinite(gridNorthDeg)) throw new TypeError('Invalid grid bearing.');
  const c = Math.cos(gridNorthDeg * rad);
  const s = Math.sin(gridNorthDeg * rad);
  return [east * c - north * s, up, -east * s - north * c];
}

/**
 * Keep this function self-contained for use with Playwright page.evaluate.
 * Call describe() before transferring a pose across the browser boundary.
 * Tokyo's orbit controls can constrain a pose. Always read the resulting camera.
 */
export function applyView({ city, view }) {
  if (city === 'tokyo') {
    const a = window.__app;
    if (!a?.camera || !a.controls || !a.clockTime) throw new Error('Tokyo camera hook unavailable.');
    a.clockTime.live = false;
    a.clockTime.play = false;
    a.clockTime.hour = view.time;
    a.controls.target.set(...view.at);
    a.camera.position.set(...view.from);
    a.camera.lookAt(...view.at);
    a.camera.fov = view.fov;
    a.camera.updateProjectionMatrix();
    a.controls.update();
  } else if (city === 'nyc' && window.fleetNYC) {
    window.fleetNYC.pose = view;
    window.fleetNYC.setTime(view.time);
  } else {
    throw new Error('Unknown scene or missing New York camera hook.');
  }
}

/** Read the actual exposure geometry from a live camera after the scene has settled. */
export function readView(city) {
  const a = city === 'tokyo' ? window.__app : window.fleetNYC;
  const camera = a.camera;
  return {
    from: camera.position.toArray(),
    at: city === 'tokyo' ? a.controls.target.toArray() : a.pose.at,
    fov: camera.fov,
    aspect: camera.aspect,
    time: city === 'tokyo' ? a.clockTime.hour : a.pose.time,
    quaternionXYZW: camera.quaternion.toArray(),
    ...(city === 'tokyo' ? { loadedTiles: a.streamer?.stats?.loaded } : { frame: a.frame })
  };
}

/** Compare the measured camera with the selected view, including its optical axis. */
export function checkCamera({ view, actual, viewport, mode }) {
  const angles = describe(view);
  const near = (a, b, tolerance = 1e-6) => Number.isFinite(a) && Math.abs(a - b) <= tolerance;
  const mismatch = field => { throw new Error('Capture differs from the requested ' + field + '.'); };
  if (!actual || !viewport || !(viewport.width > 0 && viewport.height > 0)) mismatch('viewport');
  for (const key of ['from','at']) {
    if (vector(actual[key],key).some((v,i) => !near(v,view[key][i]))) mismatch(key + ' position');
  }
  if (!near(actual.fov,view.fov)) mismatch('field of view');
  if (!near(actual.aspect,viewport.width/viewport.height)) mismatch('aspect ratio');
  if (actual.time !== view.time) mismatch('lighting');
  const q = actual.quaternionXYZW;
  if (!Array.isArray(q) || q.length !== 4 || !q.every(Number.isFinite) || !near(Math.hypot(...q),1)) {
    mismatch('unit quaternion');
  }
  // Rotate the local viewing direction (0, 0, -1) by the measured quaternion.
  const [x,y,z,w] = q;
  const forward = [-2*(x*z+w*y), 2*(w*x-y*z), 2*(x*x+y*y)-1];
  if (forward.some((v,i) => !near(v, (view.at[i] - view.from[i]) / angles.distanceM))) mismatch('orientation');
  if (mode === 'tokyo' && !(Number.isInteger(actual.loadedTiles) && actual.loadedTiles > 0)) {
    throw new Error('Tokyo tiles have not loaded. Check the local build and FLEET_SETTLE_MS.');
  }
}

/**
 * Patch the camera update in a served copy only. Keep controller, traffic, lights
 * and culling in the upstream animation loop. A changed upstream source fails closed.
 */
export function instrumentNewYork(source, { fastStart = false } = {}) {
  function replaceOnce(marker, text) {
    const sections = source.split(marker);
    if (sections.length !== 2) throw new Error('Unexpected New York source. Check the pinned revision.');
    source = sections.join(text);
  }
  replaceOnce('cameraSystem.update(dt, elapsed);', `
    const bridge = window.fleetNYC ??= {
      camera: cameraSystem.camera, setTime: selectTime, frame: 0, pose: null
    };
    if (bridge.pose) {
      const { from, at, fov } = bridge.pose;
      cameraSystem.currentPos.set(...from);
      bridge.camera.position.copy(cameraSystem.currentPos);
      bridge.camera.fov = fov;
      bridge.camera.updateProjectionMatrix();
      bridge.camera.lookAt(...at);
      bridge.camera.updateMatrixWorld();
    } else {
      cameraSystem.update(dt, elapsed);
    }
    bridge.frame++;
  `);
  if (fastStart) {
    replaceOnce('await precompileShaders();', '');
    replaceOnce('let warmedUp = false;', 'let warmedUp = true;');
  }
  return source;
}
