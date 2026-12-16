/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
  // The replay renders only the subpanel. Keep its child hierarchy and original pivot.
  const scene = activeScene();
  const panel = scene.nodes.find(n => n.name === "landing_gear_subpanel");
  const lever = scene.nodes.find(n => n.extras.ocs_control_id === "gear_handle");
  const lamps = JSON.parse(document.getElementById("trace").textContent).fixture.lamps;
  const visible = new Set();
  function include(node) {
    visible.add(node.index);
    for (const i of node.children) include(scene.nodes[i]);
  }
  include(panel);
  for (const n of scene.nodes) if (!visible.has(n.index)) n.mesh = -1;
  scene.roots = [panel.index];
  panel.translation = [0, 0, 0];
  state.target = [0, 0, -0.013];
  const angles = {front:[0,0], angled:[0.67,0.22], side:[1.28,0.06]};
  const views = document.querySelectorAll("[data-view]");
  function camera(key) {
    if (key) [state.orbitYaw, state.orbitPitch] = angles[key];
    for (const b of views) b.setAttribute("aria-pressed", String(b.dataset.view === key));
    state.dirty = true;
  }
  for (const b of views) b.addEventListener("click", () => camera(b.dataset.view));
  new ResizeObserver(() => {
    state.orbitDist = 0.218 * Math.max(1, 0.84 * canvas.clientHeight / canvas.clientWidth);
    state.dirty = true;
  }).observe(canvas);
  let pointer;
  canvas.onpointerdown = e => {
    pointer = [e.clientX, e.clientY];
    canvas.setPointerCapture(e.pointerId);
  };
  canvas.onlostpointercapture = () => { pointer = null; };
  canvas.onpointermove = e => {
    if (!pointer) return;
    state.orbitYaw = Math.max(-1.5, Math.min(1.5, state.orbitYaw - (e.clientX-pointer[0])*0.012));
    state.orbitPitch = Math.max(-1, Math.min(1, state.orbitPitch + (e.clientY-pointer[1])*0.012));
    pointer = [e.clientX, e.clientY];
    camera(null);
  };
  window.addEventListener("pose", e => {
    // UE pitch maps directly to glTF X for this authored hinge, with -42 degrees at up.
    lever.rotation = quatFromAxisAngle("x", e.detail.pitch_deg * Math.PI/180);
    lamps.forEach((id, i) => { state.controlValues[id] = (e.detail.lit_mask >> i) & 1; });
    updateSceneWorldMatrices(scene);
    state.dirty = true;
  });
  camera("angled");
  window.dispatchEvent(new Event("viewer-ready"));
  requestAnimationFrame(loop);
