// Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
//
// Dual-Frustum Near-Cockpit Depth Pass Helper for OpenCombatSim Browser Prototyping (`P-00` / `P-01+`).
// Renders a depth-cleared `[0.04 m .. 8.0 m]` cockpit pass directly over the `[2.5 m .. 46,000 m]`
// Out-The-Window (OTW) world pass while preserving pixel-exact FOV/aspect registration and keeping
// `web/console/flyable3d.js` untouched and regression-free.

export const OTW_NEAR_M = 2.5;
export const OTW_FAR_M = 46_000.0;
export const COCKPIT_NEAR_M = 0.04;
export const COCKPIT_FAR_M = 8.0;

/**
 * Standard right-handed OpenGL/WebGL2 column-major perspective projection matrix.
 * Matches `web/console/flyable3d.js` `makePerspectiveMat4` conventions.
 */
export function makePerspectiveMat4(fovYRad, aspect, near, far) {
  if (!(fovYRad > 0 && fovYRad < Math.PI)) {
    throw new RangeError(`fovYRad must be in (0, PI), got ${fovYRad}`);
  }
  if (!(aspect > 0)) {
    throw new RangeError(`aspect must be > 0, got ${aspect}`);
  }
  if (!(near > 0 && far > near)) {
    throw new RangeError(`invalid frustum near=${near}, far=${far}`);
  }
  const f = 1.0 / Math.tan(fovYRad * 0.5);
  const nf = 1.0 / (near - far);
  return new Float32Array([
    f / aspect, 0, 0, 0,
    0, f, 0, 0,
    0, 0, (far + near) * nf, -1,
    0, 0, 2 * far * near * nf, 0,
  ]);
}

/**
 * Converts a Blender authoring coordinate (`+X` Right, `+Y` Forward, `+Z` Up, meters)
 * to glTF 2.0 `export_yup=True` space (`+X` Right, `+Y` Up, `-Z` Forward, meters).
 */
export function blenderToGltfVec3(v) {
  return [v[0], v[2], -v[1]];
}

/**
 * Builds a right-handed view matrix (column-major Float32Array) for a cockpit-local camera
 * positioned at `eyeGltf` (`[x, y, z]` in glTF meters) looking along `-Z` (forward) with
 * optional head-look `yawRad` (+right) and `pitchRad` (+up).
 */
export function makeCockpitViewMat4(eyeGltf = [0, 0.9, -0.4], yawRad = 0, pitchRad = 0) {
  const cy = Math.cos(yawRad);
  const sy = Math.sin(yawRad);
  const cp = Math.cos(pitchRad);
  const sp = Math.sin(pitchRad);

  // Camera basis in glTF space (+X right, +Y up, -Z forward):
  const fwdX = sy * cp;
  const fwdY = sp;
  const fwdZ = -cy * cp;

  const rightX = cy;
  const rightY = 0;
  const rightZ = sy;

  // up = cross(right, fwd)
  const upX = rightY * fwdZ - rightZ * fwdY;
  const upY = rightZ * fwdX - rightX * fwdZ;
  const upZ = rightX * fwdY - rightY * fwdX;

  const ex = eyeGltf[0];
  const ey = eyeGltf[1];
  const ez = eyeGltf[2];

  // View matrix maps world -> camera (+X right, +Y up, -Z fwd)
  return new Float32Array([
    rightX, upX, -fwdX, 0,
    rightY, upY, -fwdY, 0,
    rightZ, upZ, -fwdZ, 0,
    -(rightX * ex + rightY * ey + rightZ * ez),
    -(upX * ex + upY * ey + upZ * ez),
    fwdX * ex + fwdY * ey + fwdZ * ez,
    1,
  ]);
}

/**
 * Analytical 24-bit depth buffer quantization step `dz` at distance `z` for `[near, far]`.
 * Demonstrates why a dedicated `[0.04..8.0 m]` cockpit depth pass eliminates near-panel z-fighting.
 */
export function depthStep24BitMeters(z, near, far) {
  const maxDepth = (1 << 24) - 1;
  return (z * z * (far - near)) / (near * far * maxDepth);
}

/**
 * Dual-Frustum WebGL2 Compositor:
 *   Pass 1 (OTW):     clears COLOR + DEPTH, renders terrain/runways/sky with `[2.5 m .. 46,000 m]`.
 *   Pass 2 (Cockpit): preserves OTW color, clears DEPTH_BUFFER_BIT ONLY, renders cockpit/canopy
 *                     with `[0.04 m .. 8.0 m]` using identical FOV & aspect ratio.
 */
export class DualFrustumCockpitCompositor {
  constructor(options = {}) {
    this.otwNearM = options.otwNearM ?? OTW_NEAR_M;
    this.otwFarM = options.otwFarM ?? OTW_FAR_M;
    this.cockpitNearM = options.cockpitNearM ?? COCKPIT_NEAR_M;
    this.cockpitFarM = options.cockpitFarM ?? COCKPIT_FAR_M;
  }

  buildProjections(fovYRad, aspect) {
    return {
      otwProj: makePerspectiveMat4(fovYRad, aspect, this.otwNearM, this.otwFarM),
      cockpitProj: makePerspectiveMat4(fovYRad, aspect, this.cockpitNearM, this.cockpitFarM),
      fovYRad,
      aspect,
    };
  }

  /**
   * Executes Pass 1 (OTW) followed by Pass 2 (depth-cleared near cockpit) on a WebGL2 context.
   */
  composeFrame(gl, frameOpts, otwDrawFn, cockpitDrawFn) {
    const fovYRad = frameOpts.fovYRad;
    const aspect = frameOpts.aspect;
    const width = frameOpts.width ?? gl.canvas?.width ?? 1280;
    const height = frameOpts.height ?? gl.canvas?.height ?? 720;
    const clearColor = frameOpts.clearColor ?? [0.04, 0.07, 0.11, 1.0];

    const { otwProj, cockpitProj } = this.buildProjections(fovYRad, aspect);

    gl.viewport(0, 0, width, height);
    gl.depthMask(true);
    gl.enable(gl.DEPTH_TEST);
    gl.depthFunc(gl.LESS);
    gl.disable(gl.BLEND);

    // Pass 1: Out-The-Window world [2.5 m .. 46,000 m]
    gl.clearColor(clearColor[0], clearColor[1], clearColor[2], clearColor[3]);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    if (typeof otwDrawFn === "function") {
      otwDrawFn({
        gl,
        proj: otwProj,
        nearM: this.otwNearM,
        farM: this.otwFarM,
        fovYRad,
        aspect,
        pass: "otw",
      });
    }

    // Pass 2: Near Cockpit [0.04 m .. 8.0 m] — clear DEPTH ONLY so OTW color stays intact
    gl.depthMask(true);
    gl.enable(gl.DEPTH_TEST);
    gl.depthFunc(gl.LESS);
    gl.clear(gl.DEPTH_BUFFER_BIT);
    if (typeof cockpitDrawFn === "function") {
      cockpitDrawFn({
        gl,
        proj: cockpitProj,
        nearM: this.cockpitNearM,
        farM: this.cockpitFarM,
        fovYRad,
        aspect,
        pass: "cockpit",
      });
    }

    return {
      otwProj,
      cockpitProj,
      otwNearM: this.otwNearM,
      otwFarM: this.otwFarM,
      cockpitNearM: this.cockpitNearM,
      cockpitFarM: this.cockpitFarM,
      depthClearedBetweenPasses: true,
    };
  }

  computeDepthPrecisionReport(
    otwDistancesM = [500, 5000, 20000],
    cockpitDistancesM = [0.1, 0.5, 1.5]
  ) {
    const otw = otwDistancesM.map((d) => {
      const singleFrustumM = depthStep24BitMeters(d, this.cockpitNearM, this.otwFarM);
      const dualOtwM = depthStep24BitMeters(d, this.otwNearM, this.otwFarM);
      return {
        distance_m: d,
        single_frustum_step_m: Number(singleFrustumM.toFixed(4)),
        dual_otw_step_m: Number(dualOtwM.toFixed(4)),
        precision_gain_x: Number((singleFrustumM / Math.max(dualOtwM, 1e-12)).toFixed(1)),
      };
    });
    const cockpit = cockpitDistancesM.map((d) => {
      const dualCockpitMm = depthStep24BitMeters(d, this.cockpitNearM, this.cockpitFarM) * 1000.0;
      return {
        distance_m: d,
        dual_cockpit_step_mm: Number(dualCockpitMm.toFixed(6)),
      };
    });
    return { otw, cockpit };
  }
}
