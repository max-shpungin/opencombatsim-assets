/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
(() => {
  "use strict";
  const id = key => document.getElementById(key);
  const report = JSON.parse(id("trace").textContent);
  const events = report.events;
  const buttons = Array.from(document.querySelectorAll("[data-phase]"));
  const ms = us => (us / 1000).toFixed(2);
  const num = n => String(n).padStart(2, "0");
  const word = value => value ? "Down" : "Up";
  const bars = [];
  let index = 1;
  let phase = "applied";

  id("engine").textContent = report.engine;
  id("median").textContent = ms(report.summary.median_us) + " ms";
  id("peak").textContent = ms(report.summary.max_us) + " ms";
  id("credit").textContent = JSON.parse(id("ocs-review-payload").textContent).copyright;
  id("json").textContent = id("trace").textContent;

  function show(n, step = phase) {
    index = n;
    phase = step;
    const e = events[n], view = e[step];
    const command = e.command?.input.ActuateSwitch;
    const applied = step === "applied";
    id("index").textContent = n ? "Click " + num(n) + " / 12" : "Control trial";
    id("prev").disabled = n === 0;
    id("next").disabled = n === events.length - 1;
    id("action").textContent = command ? "Gear " + word(command.value).toLowerCase() + " request" : "Off-target ray";
    buttons[1].querySelector("span").textContent = n ? "Queued" : "Raycast";
    buttons[2].querySelector("span").textContent = n ? "Applied" : "Next tick";
    for (const button of buttons) {
      button.setAttribute("aria-pressed", String(button.dataset.phase === step));
      button.querySelector("small").textContent = "Tick " +
        (button.dataset.phase === "applied" ? e.tick_after : e.tick_before);
    }
    id("explain").textContent = !command ? "The ray missed the handle. No callback fired and the next tick kept the same state."
      : applied ? "Rust confirmed the new switch and gauge values. UE updated the lever and all three lamps."
      : step === "queued" ? "The click reached Rust. Both readbacks and the UE components still show the previous state."
      : "The lever and lamps show the last confirmed state, just before the ray hits the handle.";
    id("position").textContent = word(view.switch);
    id("sw").textContent = view.switch;
    id("pitch").textContent = view.pitch_deg + "°";
    id("lit").textContent = (view.lit_mask === 7 ? 3 : 0) + " / 3";
    id("route").textContent = command ? "Entity " + e.command.entity_id + "  ·  Seat " + e.command.seat_id
      : "Outside the lever mesh";
    id("intent").textContent = command ? "ActuateSwitch(" + command.control_id + ", " + command.value + ") → tick " + e.command.target_tick : "0 commands sent";
    id("sample").textContent = (n ? "Click " + num(n) : "Miss") + "   ·   " + ms(e.total_us) +
      " ms total   ·   " + e.pick_us.toFixed(1) + " μs to " + (n ? "queue" : "miss");
    id("miss").setAttribute("aria-pressed", String(n === 0));
    id("lights").setAttribute("aria-label", id("lit").textContent + " lamps lit");
    Array.from(id("lights").children).forEach((l, i) => l.classList.toggle("lit", !!(view.lit_mask & (1 << i))));
    bars.forEach((bar, i) => bar.setAttribute("aria-pressed", String(i+1 === n)));
    window.dispatchEvent(new CustomEvent("pose", {detail:view}));
  }

  for (const e of events) {
    const row = id("rows").insertRow();
    const n = e.trial;
    for (const value of [n || "Miss", e.tick_before + " → " + e.tick_after, e.triangle ?? "—",
      e.command?.input.ActuateSwitch.value ?? "—", e.queued.switch, e.applied.switch,
      e.applied.pitch_deg + "°", e.applied.lit_mask ? "3/3" : "0/3",
      ms(e.total_us), ms(report.repeat.total_us[n]), e.sim_hash]) row.insertCell().textContent = value;
    if (!n) continue;
    const bar = document.createElement("button");
    bar.setAttribute("aria-label", "Click " + n + ", " + ms(e.total_us) + " milliseconds");
    const label = document.createElement("b");
    label.textContent = ms(e.total_us);
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 80 100");
    svg.setAttribute("preserveAspectRatio", "none");
    const rect = document.createElementNS(svg.namespaceURI, "rect");
    const height = 100 * e.total_us / report.summary.max_us;
    for (const [k, v] of Object.entries({x:0, y:100-height, width:80, height, rx:3})) rect.setAttribute(k, v);
    svg.append(rect);
    bar.append(label, svg, num(n));
    bar.addEventListener("click", () => show(n, "applied"));
    id("chart").append(bar);
    bars.push(bar);
  }
  for (const b of buttons) b.addEventListener("click", () => show(index, b.dataset.phase));
  id("prev").onclick = () => show(index - 1);
  id("next").onclick = () => show(index + 1);
  id("miss").onclick = () => show(0, "applied");
  window.addEventListener("viewer-ready", () => show(index));
  show(1);
})();
