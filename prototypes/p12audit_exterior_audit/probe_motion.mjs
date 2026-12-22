// SPDX-License-Identifier: LGPL-3.0-only
// Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
// Run the pinned consumer's CPU methods on each original file. No GL context or rendering.
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import assert from "node:assert/strict";
import { parseGlbBinary, WebGl2GlbRenderer } from "../../../ocs-local/web/console/glb_loader.js";

const read = path => readFileSync(new URL(path, import.meta.url));
const { inputs } = JSON.parse(read("captures.json"));
const { levels } = JSON.parse(read("measurements.json"));
const renderer = WebGl2GlbRenderer.prototype;
const round = x => +x.toFixed(6);
const commands = [-20, -17, 0, 5, 17];
const probe = ({ path, sha256 }) => {
  const bytes = read("../../" + path);
  assert.equal(createHash("sha256").update(bytes).digest("hex"), sha256);
  const parsed = parseGlbBinary(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength));
  const model = { parsed };
  const part = name => parsed.parts.get(name);
  const node = name => parsed.nodes[part(name).nodeIndex];
  const pose = state => renderer.applyExteriorArticulation(model, state);
  const result = { parts: parsed.parts.size };
  // All sampled angles have identity rest or a rest turn on the same hinge.
  const angle = name => {
    const q = node(name).rotation;
    const vector = part(name).hinge.reduce((sum, v, i) => sum + v*q[i], 0);
    return round(Math.atan2(vector, q[3])*360/Math.PI);
  };
  for (const name of ["Stabilator_L", "Stabilator_R", "TailplanePivot"]) {
    if (!part(name)) continue;
    result[name] = commands.map(stabilatorDeg => {
      pose({ gearPosFrac: 1, stabilatorDeg });
      return angle(name);
    });
  }
  if (!part("LandingGear_Nose")) return result;
  result.gear = [1, .85, .5, .15, 0].map(gearPosFrac => {
    pose({ gearPosFrac });
    const q = name => node(name).rotation;
    return { gearPosFrac, nose_x: round(q("LandingGear_Nose")[0]), left_main_z: round(q("LandingGear_Main_L")[2]),
      ...(part("NoseDoor_Aft") && { nose_door_z: round(q("NoseDoor_Aft")[2]),
        inner_left_z: round(q("MainDoor_Inboard_L")[2]) }) };
  });
  pose({ gearPosFrac: 0, lefDeg: 24, tefDeg: 20, speedbrakeFrac: 1, stabilatorDeg: -17 });
  result.left_lef_qx = round(node("LeadingEdgeFlap_L").rotation[0]);
  result.left_tef_deg = angle("TrailingEdgeFlap_L");
  result.left_brake_deg = angle("SpeedBrake_L");
  if (part("BrakeRod_L")) {
    const rod = node("BrakeRod_L");
    result.rod = { deg: angle("BrakeRod_L"), scale: [...rod.scale] };
  }
  result.roll = [16.25, 25, 30, -30].map(aileronDeg => {
    pose({ gearPosFrac: aileronDeg === 16.25 ? 0 : 1, aileronDeg });
    return [aileronDeg, angle("Aileron_L"), angle("Aileron_R")];
  });
  return result;
};
const fallback = Object.values(levels).map(({local, sha256}) => probe({path: local, sha256}));
for (const row of fallback) assert.deepEqual(row, fallback[0]);
const result = { stabilator_commands_deg: commands, gear_fields: "local quaternion components",
  roll_columns_deg: ["command", "L", "R"], p06_all_four: fallback[0], p12a: probe(inputs.p12a), p12b: probe(inputs.p12b) };
if (process.argv.includes("--check")) {
  assert.deepEqual(result, JSON.parse(read("motion.json")));
  console.log("Verified CPU motion samples on four P-06 levels and both independent P-12 kits.");
} else {
  console.log(JSON.stringify(result, null, 2));
}
