#!/usr/bin/env node
// Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

import assert from "node:assert/strict";
import {
  COCKPIT_FAR_M,
  COCKPIT_NEAR_M,
  DualFrustumCockpitCompositor,
  OTW_FAR_M,
  OTW_NEAR_M,
  blenderToGltfVec3,
  makeCockpitViewMat4,
} from "./dual_frustum_cockpit_pass.js";

const events = [];
const mockGl = {
  COLOR_BUFFER_BIT: 0x4000,
  DEPTH_BUFFER_BIT: 0x0100,
  DEPTH_TEST: 0x0b71,
  LESS: 0x0201,
  BLEND: 0x0be2,
  canvas: { width: 1280, height: 720 },
  viewport(x, y, w, h) { events.push(["viewport", x, y, w, h]); },
  depthMask(flag) { events.push(["depthMask", flag]); },
  enable(cap) { events.push(["enable", cap]); },
  disable(cap) { events.push(["disable", cap]); },
  depthFunc(fn) { events.push(["depthFunc", fn]); },
  clearColor(r, g, b, a) { events.push(["clearColor", r, g, b, a]); },
  clear(mask) { events.push(["clear", mask]); },
};

const comp = new DualFrustumCockpitCompositor();
let otwCtx = null;
let cockpitCtx = null;
const res = comp.composeFrame(
  mockGl,
  { fovYRad: (58 * Math.PI) / 180, aspect: 16 / 9 },
  (ctx) => {
    otwCtx = ctx;
    events.push(["draw_otw"]);
  },
  (ctx) => {
    cockpitCtx = ctx;
    events.push(["draw_cockpit"]);
  }
);

assert.equal(res.otwNearM, OTW_NEAR_M);
assert.equal(res.otwFarM, OTW_FAR_M);
assert.equal(res.cockpitNearM, COCKPIT_NEAR_M);
assert.equal(res.cockpitFarM, COCKPIT_FAR_M);
assert.equal(otwCtx.nearM, 2.5);
assert.equal(otwCtx.farM, 46_000.0);
assert.equal(cockpitCtx.nearM, 0.04);
assert.equal(cockpitCtx.farM, 8.0);

// Verify exact clear sequence: Pass 1 clears COLOR|DEPTH, Pass 2 clears DEPTH ONLY
const clears = events.filter((e) => e[0] === "clear").map((e) => e[1]);
assert.deepEqual(clears, [mockGl.COLOR_BUFFER_BIT | mockGl.DEPTH_BUFFER_BIT, mockGl.DEPTH_BUFFER_BIT]);
const otwIdx = events.findIndex((e) => e[0] === "draw_otw");
const ckpIdx = events.findIndex((e) => e[0] === "draw_cockpit");
const midClearIdx = events.findIndex((e, i) => i > otwIdx && e[0] === "clear" && e[1] === mockGl.DEPTH_BUFFER_BIT);
assert.ok(otwIdx >= 0 && midClearIdx > otwIdx && ckpIdx > midClearIdx, "depth-only clear must occur strictly between OTW and cockpit draws");

// Identical focal scale (FOV & aspect registration) between OTW and cockpit projections
assert.ok(Math.abs(otwCtx.proj[0] - cockpitCtx.proj[0]) < 1e-6);
assert.ok(Math.abs(otwCtx.proj[5] - cockpitCtx.proj[5]) < 1e-6);

// Coordinate conversion & precision gain sanity checks
assert.deepEqual(blenderToGltfVec3([0.3, 1.2, 0.9]), [0.3, 0.9, -1.2]);
const view = makeCockpitViewMat4([0, 0.9, -0.4], 0, 0);
assert.equal(view.length, 16);
const report = comp.computeDepthPrecisionReport([500, 5000], [0.5, 1.5]);
assert.ok(report.otw[1].precision_gain_x > 50.0, `expected >50x OTW precision gain at 5 km, got ${report.otw[1].precision_gain_x}x`);
assert.ok(report.cockpit[1].dual_cockpit_step_mm < 0.01, `expected <0.01 mm cockpit step at 1.5 m, got ${report.cockpit[1].dual_cockpit_step_mm}`);

console.log("PASS [dual-frustum] Two-pass [2.5..46000 m] OTW + depth-cleared [0.04..8.0 m] cockpit verified.");
