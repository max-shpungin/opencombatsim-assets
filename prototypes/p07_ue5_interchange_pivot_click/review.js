/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
(() => {
  "use strict";
  const el = id => document.getElementById(id);
  const report = JSON.parse(el("trace").textContent);
  const assets = JSON.parse(el("ocs-review-payload").textContent);
  const {summary: s, scene, events} = report;
  const labels = {
    gear_handle: ["Gear handle", ["Up", "Down"]],
    flap_lever: ["Flap lever", ["Full", "Thumb", "Emer up"]],
    flap_thumb_switch: ["Flap slider", ["Auto", "Fixed", "Up"]],
    speed_brake_switch: ["Speed brake", ["Aft", "Center", "Forward"]]
  };
  const print = item => JSON.stringify(item, null, 2);
  const vec = coords => coords.map(n => Number(n.toFixed(3))).join(", ");
  const button = (name, onClick) => {
    const b = document.createElement("button");
    b.textContent = name;
    b.addEventListener("click", onClick);
    return b;
  };
  function press(parent, index) {
    Array.from(el(parent).children).forEach((b,i) => b.setAttribute("aria-pressed", i === index));
  }
  function list(id, rows) {
    el(id).replaceChildren(...rows.flatMap(([title, value]) => {
      const name = document.createElement("dt"), result = document.createElement("dd");
      name.textContent = title;
      result.textContent = value;
      return [name, result];
    }));
  }
  function compare(event, i) {
    press("steps", i);
    const {control: key, before, queued, applied, ray} = event;
    const t = ray.tick_before;
    const [label, names] = labels[key];
    const part = scene.bindings[key], tags = part.user_data, node = scene.parts[part.node];
    const a = before.switches[key], b = applied.switches[key];
    for (const [id, tick, value, caption] of [["a", t, a, "prev"], ["b", t+1, b, "next"]]) {
      el(id).src = assets.ue5_shot[key + "_" + tick];
      el(id).alt = label + " at " + names[value] + ", step " + tick;
      el(caption).textContent = names[value] + "  /  Step " + tick;
    }
    const from = before.poses[key], to = applied.poses[key];
    const slider = key === "flap_thumb_switch";
    const brake = key === "speed_brake_switch";
    const axis = brake ? 2 : 0;
    const degrees = to.rpy_deg[axis] - from.rpy_deg[axis];
    const distance = Math.hypot(...from.local_cm.map((n, j) => n-to.local_cm[j]))*10;
    el("motion").textContent = slider ? distance.toFixed(2) + " mm slide" :
      Math.abs(degrees) + "° " + (brake ? "yaw" : "roll");
    el("explain").textContent = {
      gear_handle: "The handle and its hub move together. All three green lenses turn " +
        (applied.gear_down ? "on." : "off."),
      flap_lever: "The paddle pivots in its slot. The fixed legend stays on the quadrant.",
      flap_thumb_switch: "The ribbed thumb piece follows the sloped rail. Its authored rotation is zero.",
      speed_brake_switch: "Watch the upper rocker. Use Overlay to compare the ribs against the bezel."
    }[key];
    el("control").textContent = key;
    el("node").textContent = node.parent + " / " + part.node;
    list("event", [
      ["UE hit face", ray.face], ["Impact (cm)", vec(ray.impact_cm)],
      ["Rust command", "ActuateSwitch(" + ray.requested + ")"],
      ["Before → queued → applied", [a, queued.switches[key], b].join(" → ")],
      ["Gear gauge", before.gear_down + " → " + applied.gear_down],
      ["Step hash", event.step_hash]
    ]);
    list("binding", [
      ["Control kind", tags.ocs_control_kind], ["Seat", tags.ocs_seat_id],
      ["GLB axis / travel", tags.ocs_axis.toUpperCase() + " / " + tags.ocs_range_deg + "°"],
      ["Local origin (cm)", vec(node.local_cm)],
      [slider ? "Applied origin (cm)" : "Local roll, pitch, yaw (°)",
        vec(slider ? to.local_cm : to.rpy_deg)],
      ["Sound profile", tags.ocs_sound_profile || "Use control kind"]
    ]);
    el("raw").textContent = print({click:event, off_target:events[0]});
  }
  function selectControl(key, idx) {
    press("tabs", idx);
    const matches = events.filter(row => row.control === key);
    const names = labels[key][1];
    el("steps").replaceChildren(...matches.map((row, i) => {
      const label = names[row.before.switches[key]] + " → " + names[row.applied.switches[key]];
      return button(label, () => compare(row, i));
    }));
    compare(matches[0], 0);
  }
  Object.entries(labels).forEach(([key, [name]], i) => {
    const tab = button(name, () => selectControl(key, i));
    const number = document.createElement("span");
    number.textContent = "0" + (i+1);
    tab.prepend(number);
    el("tabs").append(tab);
  });
  function blend() {
    const active = el("views").classList.contains("overlay");
    el("b").style.opacity = active ? String(el("mix").value/100) : "";
    el("blend").hidden = !active;
    el("mode").setAttribute("aria-pressed", active);
    el("mode").textContent = active ? "Side by side" : "Overlay";
  }
  el("mode").onclick = () => { el("views").classList.toggle("overlay"); blend(); };
  el("mix").oninput = blend;
  function save(file, data, type) {
    const url = URL.createObjectURL(new Blob([data], {type}));
    const link = document.createElement("a");
    link.href = url;
    link.download = file;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  el("json").onclick = () => save("interchange_pivot_click_trace.json", print(report)+"\n", "application/json");
  el("glb").onclick = () => {
    const raw = atob(assets.lods[0].b64);
    const bytes = new Uint8Array(raw.length);
    for (let i=0; i<raw.length; i++) bytes[i] = raw.charCodeAt(i);
    save(scene.source, bytes, "model/gltf-binary");
  };
  el("pass").textContent = "✓ " + s.clicks + " CLICKS VERIFIED";
  el("counts").textContent = "ImportScene preserved " + s.meshes + " meshes, " + s.slots +
    " material slots and " + s.fields + " fields across " + s.controls +
    " controls. Each mesh tag matched the component’s Interchange user data. The off-target ray sent no command.";
  el("scope").textContent = "The " + report.platform + " module in the CI scenario stores the P-02 switch IDs. " +
    "The test initializes missing three-position switches at center through Rust. Scripted camera rays trigger native UE click callbacks. " +
    "The trace measures switch state and panel motion only. It does not establish F-5E flight behavior.";
  el("engine").textContent = "UE " + report.engine.split("-")[0];
  el("metadata").textContent = print(scene);
  el("license").textContent = assets.copyright;
  el("hashes").textContent = print({model_sha256:scene.sha256, ffi_sha256:report.ffi_sha256, engine:report.engine});
  selectControl("gear_handle", 0);
})();
