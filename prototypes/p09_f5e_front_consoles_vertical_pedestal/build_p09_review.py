"""Build the shared offline viewer with P-09 camera and motion presets.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Run python build_p09_review.py [--browser-shot _renders/browser.png].
"""
import argparse
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "p02_f5e_gear_flap_panel"))
import build_p02_review as base

# Positions are in exported glTF metres. Macro views can isolate a part
# to keep the console in front of it from blocking the lens.
CAMERA = """
    const cameras = {
      hero:    [[0,-.498,-.257], .14,.71,1.27],
      left:    [[-.355,-.49,-.200], 1.57,1.28,.72, /^(Console_left|Forward stowage|throttle_quadrant_e3|Nose strut|Radar console|Programmer|Stability augmenter|Blanking plate|Anti G test|Left breakers)$/],
      right:   [[ .355,-.49,-.200],-1.57,1.28,.72, /^(Console_right|Oxygen regulator|Caution lights|IFF SIF|Compass|Lighting|Map case|Service cover|Right breakers)$/],
      upperL:  [[-.240,-.500,-.646], .08,.065,.286, /^(Left vertical|Engine start|Vertical carrier L)$/],
      upperR:  [[ .240,-.500,-.646],-.08,.065,.286, /^(Right vertical|Generators and oxygen|Vertical carrier R)$/],
      radio:   [[0,-.48,-.554],-.045,.28,.211, /^(AN ARC-164 UHF|AN ARN-118 TACAN|Center pedestal|Rudder adjustment|Pedestal breakers)$/],
      stack:   [[0,-.55,-.541], .16,.28,.414, /^(AN ARC-164 UHF|AN ARN-118 TACAN|Center pedestal|Rudder adjustment|Pedestal breakers)$/],
      power:   [[-.355,-.435,-.390], .86,.55,.328, /^throttle_quadrant_e3$/],
      grip:    [[-.302,-.390,-.386], 1.22,.24,.109],
      gate:    [[-.409,-.454,-.303], .62,.61,.130],
      gear:    [[-.345,-.323,-.708], .055,.04,.192, /^landing_gear_subpanel$/],
      groove:  [[-.345,-.297,-.7125], 0,0,.054, /^landing_gear_subpanel$/],
      flaps:   [[-.299,-.157,-.684],.07,.06,.065, /^flap_position_window_bezel$/]
    };
    const [target, yaw, pitch, distance, isolate] = cameras[preset];
    state.target = [...target];
    state.orbitYaw = yaw;
    state.orbitPitch = pitch;
    const aspect = canvas.clientWidth / Math.max(1,canvas.clientHeight);
    const span = ["left","right","upperL","upperR"].includes(preset) ? 1.39 : 1.10;
    state.orbitDist = distance * Math.max(1,span/aspect);
    function showBranch(i, visible) {
      sc.nodes[i].hidden = !visible;
      sc.nodes[i].children.forEach(c => showBranch(c, visible));
    }
    for (const i of sc.roots) showBranch(i, !isolate || isolate.test(sc.nodes[i].name));
"""

MOTION = """
          } else if (cid === "uhf_function_knob") {
            q = quatMul(q, quatFromAxisAngle("y", (0.5-val)*rangeDeg*Math.PI/180));
          } else if (cid === "master_arm_sw") {
            q = quatMul(q, quatFromAxisAngle("x", -val*rangeDeg*Math.PI/360));
          } else if (kind === "axis_lever") {
            q = quatMul(q, quatFromAxisAngle("x", (0.5-val)*rangeDeg*Math.PI/180));
          } else if (cid === "speed_brake_switch") {
            q = quatMul(q, quatFromAxisAngle("z", (1-val)*rangeDeg*Math.PI/360));
"""

STYLE = """
  #grp-camera {width:100%;border:0;gap:5px;padding:0}
  .toolbar {padding:10px 14px;flex-wrap:wrap;gap:10px}
  .toolbar button.pill {padding:6px 9px;font-size:11px}
  #grp-camera button {flex:1 0 auto}
  @media(max-width:1390px) {
    #grp-camera button {padding-inline:5px;font-size:10px}
    #grp-camera .tool-label {display:none}
  }
  @media(max-width:1180px) {
    #grp-camera {display:grid;grid-template-columns:repeat(7,minmax(0,1fr))}
    #grp-camera button:first-of-type {grid-column:span 2}
  }
  @media(max-width:600px) {
    #grp-camera {grid-template-columns:repeat(5,minmax(0,1fr))}
    #grp-camera button {padding-inline:2px}
    #grp-camera button:nth-of-type(10) {grid-column:span 2}
  }
  .ctrl-id {font-size:12px}
  .ctrl-row {padding:10px 12px}
  .ctrl-row.selected {border-color:var(--amber)}
  .ctrl-row .ctrl-pills {gap:5px}
  .ctrl-row button {flex:1}
  #tab-controls .hint {margin:0 0 12px}
  .viewport-help {opacity:.76}
  .viewport-hud {pointer-events:none}
  .compare-stage {min-height:0}
  #hdr-class {display:none}
  .compare-box {background:var(--bg-1)}
  @media(max-width:960px) {
    .viewport-pane {min-height:54vh}
    .workspace {grid-template-rows:54vh minmax(0,1fr);overflow:auto}
    .inspector {min-height:300px}
    .toolbar button.pill {font-size:10px;padding:4px}
  }
"""


def adapt(raw):
    # Inherit the same linear PBR, lamp and slider corrections and style
    # hoisting as the prerequisite asset. Reseal after changing both blocks.
    html = base.adapt(raw)
    old_script = base.digest(html.split("<script>")[1].split("</script>")[0])
    old_style = base.digest(html.split("<style>")[1].split("</style>")[0])

    def change(old, new):
        nonlocal html
        if html.count(old) != 1:
            raise ValueError(f"Unexpected shared template near {old[:60]}")
        html = html.replace(old, new)

    def replace_section(start, end, new):
        first = html.index(start)
        change(html[first:html.index(end, first)], new)

    tabs = dict(hero="Assembly", left="Left rail", right="Right rail", upperL="Left panel",
                upperR="Right panel", stack="Pedestal", radio="UHF", power="Throttles",
                grip="Grip", gate="Gate", gear="Gear", groove="Recess", flaps="Flaps")
    replace_section('<button type="button" class="pill" data-cam=', '</div>', "".join(
        f'<button type="button" class="pill" data-cam="{key}">{title}</button>'
        for key, title in tabs.items()))
    change(base.CAMERA, CAMERA)
    change('          } else if (kind !== "indicator_lamp"', MOTION+'          } else if (kind !== "indicator_lamp"')
    # Keep the three inspection lights, with a stronger warm key for
    # daylight and a raking highlight on the front-facing engraving.
    change("sunCol: [1.35, 1.30, 1.20]", "sunCol: [2.95, 2.78, 2.48]")
    change("sunDir: [0.88, 0.24, -0.42]", "sunDir: [0.68, 0.69, 0.13]")
    change("sunCol: [1.65, 1.38, 1.05]", "sunCol: [3.15, 2.62, 2.1]")
    change("vec3 col = direct + amb + envSpec", "vec3 col = direct + amb * 0.76 + envSpec * ao * 0.73")
    change("    const seats = [...new Set(PAYLOAD.controls", """    const order = [
      'front_throttle_l','front_throttle_r','flap_thumb_switch','gear_handle',
      'uhf_function_knob','batt_master_sw','master_arm_sw'
    ];
    const rank = c => order.includes(c.control_id) ? order.indexOf(c.control_id) : order.length;
    PAYLOAD.controls.sort((a,b) => rank(a)-rank(b));
    const seats = [...new Set(PAYLOAD.controls""")
    replace_section('          const view = cid.startsWith("gear_")', '          state.selectedControlId = cid;', """
          const view = cid.startsWith("gear_") ? "gear" : cid.startsWith("front_throttle") ? "power" :
            cid === "master_arm_sw" ? "upperL" : cid === "batt_master_sw" ? "upperR" :
            cid === "uhf_function_knob" ? "radio" : cid === "flap_position_indicator" ? "flaps" :
            cid === "flap_lever" ? "gate" : "grip";
          if (state.camPreset !== view && !(state.camPreset === "groove" && view === "gear"))
            applyCameraPreset(view);
""")
    for name in ("ctrl", "c"):
        change(f'{name}.control_kind === "toggle_3pos" ? 1 : {name}.control_kind === "rotary" ? 0.5 : 0',
               f'''{name}.control_id === "master_arm_sw" ? 0 : {name}.control_id === "uhf_function_knob" ? .33 :
          {name}.control_kind === "toggle_3pos" ? 1 : ["axis_lever","rotary"].includes({name}.control_kind) ? .5 : 0''')
    change('if (ctrl.control_kind === "axis_lever" || ctrl.control_kind === "rotary") {',
           '''if (ctrl.control_id === "uhf_function_knob") {
          const bar = document.createElement("div");
          bar.className = "ctrl-pills";
          const stops = ctrl.detents.split(",").map(Number);
          ["OFF","MAIN","BOTH","ADF"].forEach((text,i) => {
            const button = document.createElement("button");
            button.type = "button";
            button.className = "pill" + (state.controlValues[ctrl.control_id] === stops[i] ? " active" : "");
            button.textContent = text;
            button.onclick = () => {
              Array.from(bar.children).forEach(el => el.classList.toggle("active",el === button));
              selectControl(stops[i]);
            };
            bar.appendChild(button);
          });
          row.appendChild(bar);
        } else if (ctrl.control_kind === "axis_lever" || ctrl.control_kind === "rotary") {''')
    change('sl.step = "25"; sl.setAttribute("aria-label","Flap drum");',
           'sl.step = ctrl.control_kind === "axis_lever" ? "1" : "25"; sl.setAttribute("aria-label",ctrl.control_id);')
    change('const detentNote = " · UP / FXD / AUTO / FULL / Stripes";',
           'const detentNote = ctrl.control_kind === "axis_lever" ? " · Detent at 78%" : " · UP / FXD / AUTO / FULL / Stripes";')
    change('["Down", "Up"]', '(ctrl.control_id === "gear_handle" ? ["Down", "Up"] : ["Off","On"])')
    change('["Aft", "Center", "Forward"]', '["Position 1", "Position 2", "Position 3"]')
    change("  drawFrame();\n  requestAnimationFrame(loop);", "  updateSceneWorldMatrices(activeScene());\n  drawFrame();\n  requestAnimationFrame(loop);")
    change("UE5 comparison is scheduled for P-03.", "P-09 covers the browser preview. No UE5 capture was recorded.")
    change("Pending UE5 Capture (P-03+)", "Outside P-09")
    change("Browser WebGL2 vs UE5 Interchange", "Browser capture")
    change(">Web vs UE5<", ">Capture<")
    change("Check the recess", "P-09 · Assembly view</strong><br>The gear panel and flap window sit in the open bays for the main panel from P-08.<br><br><strong>Inspect the engraving")
    change("</style>", STYLE+"</style>")
    html = re.sub(r"[ \t]+$", "", html, flags=re.MULTILINE)
    change(old_script, base.digest(html.split("<script>")[1].split("</script>")[0]))
    change(old_style, base.digest(html.split("<style>")[1].split("</style>")[0]))
    assert not re.search(r"<select\b|(?:href|src)=[\"']https?:|unsafe-inline", html, re.I)
    assert len(html.encode()) <= 20_000_000
    return html


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser-shot", type=Path)
    args = parser.parse_args()
    path = HERE / "review_packet.html"
    cmd = [sys.executable, str(base.BUILDER), "--manifest", str(HERE / "asset_manifest.toml"), "--out", str(path)]
    if args.browser_shot:
        cmd += ["--browser-shot", str(args.browser_shot.resolve(strict=True))]
    subprocess.run(cmd, check=True)
    packet = adapt(path.read_text(encoding="utf8"))
    path.write_text(packet, encoding="utf8", newline="\n")
    print(f"Sealed P-09 packet, {path.stat().st_size:,} bytes")
