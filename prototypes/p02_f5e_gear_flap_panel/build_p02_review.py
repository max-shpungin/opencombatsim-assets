"""P-02 framing, physical control travel and CSP for the shared offline viewer.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Run with Python after building the GLB. An optional --browser-shot may point
at the clean WebGL canvas. Do not pass the reference comparison sheet.
"""
import argparse
import base64
import hashlib
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BUILDER = HERE.parents[1] / "tools/asset_review/build_review_packet.py"

# glTF world space. Preserve the design-eye offsets in the model itself.
CAMERA = """
    const cameras = {
      hero:   [[-.355,-.367,-.390], .79, .54, .365],
      grip:   [[-.306,-.296,-.388], 1.19, .29, .114],
      gate:   [[-.411,-.377,-.302], .66, .56, .139],
      top:    [[-.355,-.345,-.390], 0, 1.48, .296],
      gear:   [[-.245,-.225,-.700], .035, .04, .198],
      groove: [[-.245,-.196,-.7125], 0, 0, .060],
      flaps:  [[-.180,-.060,-.684], .08, .06, .071],
      layout: [[-.277,-.260,-.505], .51, .39, .73]
    };
    const [target, yaw, pitch, distance] = cameras[preset];
    state.target = [...target];
    state.orbitYaw = yaw;
    state.orbitPitch = pitch;
    state.orbitDist = distance;
    // Only Layout shows the full design-eye arrangement. Other cameras
    // isolate one assembly, even on wide monitors and during orbit.
    const visible = preset === "layout" ? null :
      ["gear","groove"].includes(preset) ? "landing_gear_subpanel" :
      preset === "flaps" ? "flap_position_window_bezel" : "throttle_quadrant_e3";
    function showBranch(index, show) {
      const node = sc.nodes[index];
      node.hidden = !show;
      node.children.forEach(i => showBranch(i, show));
    }
    for (const i of sc.roots) showBranch(i, !visible || sc.nodes[i].name === visible);
"""

MOTION = """
          if (kind === "momentary") {
            const axisIndex = cid === "microphone_button" ? 0 : 2;
            t[axisIndex] -= val * .0018;
          } else if (cid === "flap_thumb_switch") {
            t[2] -= (val-1) * .0042;
            t[1] -= (val-1) * .00122;
          } else if (cid === "flap_lever") {
            q = quatMul(q, quatFromAxisAngle("x", (1-val)*rangeDeg*Math.PI/360));
          } else if (cid === "gear_handle") {
            q = quatMul(q, quatFromAxisAngle("x", -val*rangeDeg*Math.PI/180));
"""

STYLE = """
  .tab-bar {grid-template-columns: repeat(3, 1fr)}
  #grp-lod, button[data-tab=audio], .ctrl-pills:has([data-cmp]) {display:none}
  .ctrl-head {flex-wrap:wrap; row-gap:4px}
  #gl-canvas {touch-action:none}
  .tool-group {flex-wrap:wrap}
  .viewport-hud {font-size:10px}
  .toolbar {gap:8px}
  .toolbar button.pill {padding-inline:5px}
  .tool-group {padding-right:7px}
  .ctrl-row .ctrl-meta {line-height:1.45}
  #meta-kv {grid-template-columns:80px minmax(0,1fr)}
  .viewport-help {top:12px; bottom:auto}
  .compare-stage {aspect-ratio:auto}
  .compare-slot-grid {grid-template-columns:minmax(0,1fr); height:auto}
  .compare-box {min-height:96px}
  .compare-box img {height:auto}
  .compare-box .ctrl-meta {padding-top:20px; font-size:12px}
  .kv-v, #meta-copyright {overflow-wrap:anywhere}
  .hint {line-height:1.5; color:var(--text-1); font-size:12px}
  .hint strong {color:var(--emerald-bright)}
  @media(max-width:1300px) {
    #hdr-class, #hdr-offline, .viewport-help, #hud-metrics {display:none}
  }
  @media(max-width:960px) {
    .workspace {grid-template-columns:minmax(0,1fr)}
    .header-meta, #ftr-build, .viewport-hud, #hdr-copyright {display:none}
    .toolbar {gap:5px; padding:6px}
    .tool-group {border:0; padding:0}
    .tool-label {display:none}
    .toolbar button.pill {font-size:10px; padding:4px 6px}
    .brand-title {white-space:normal}
  }
"""


def digest(content):
    value = hashlib.sha256(content.encode("utf-8")).digest()
    return "'sha256-" + base64.b64encode(value).decode("ascii") + "'"


def adapt(html):
    # Fail visibly if a future upstream template stops matching this adapter.
    def change(old, new):
        nonlocal html
        if html.count(old) != 1:
            raise ValueError(f"Unexpected viewer template at {old[:60]}")
        html = html.replace(old, new, 1)

    def between(start, end, replacement):
        first = html.index(start)
        last = html.index(end, first)
        change(html[first:last], replacement)

    labels = {"hero": "Quadrant", "grip": "Grip", "gate": "Flap gate", "top": "Plan", "gear": "Gear",
              "groove": "Recess", "flaps": "Flaps", "layout": "Layout"}
    between('<button type="button" class="pill active" data-cam=', '</div>', "".join(
        f'<button type="button" class="pill" data-cam="{key}">{label}</button>'
        for key, label in labels.items()))
    between("    const setEyeLook =", '    document.querySelectorAll("#grp-camera', CAMERA)
    change("Math.max(0.12, Math.min(80.0", "Math.max(0.03, Math.min(2.0")
    change("w / h, 0.02, 200.0", "w / h, 0.002, 3.0")
    change('gl.drawArrays(gl.LINES, 0, gridVerts.length / 3);', '')
    html = html.replace("gl.clearColor(0.035, 0.055, 0.08, 1.0);", "gl.clearColor(0.07, 0.105, 0.14, 1.0);")
    # Fixed exposure for every preset, with the same light vectors and
    # tangent-space convention as the shared viewer. No control tint in PBR.
    change("col = col / (col + vec3(1.0));", "col = col / (col + vec3(0.53));")
    # glTF defaults white when the factor is omitted. The atlas contains
    # the actual colors. Disambiguate opaque materials in the two-pass draw.
    change("pbr.baseColorFactor || [0.55, 0.58, 0.62, 1.0]", "pbr.baseColorFactor || [1, 1, 1, 1]")
    change("opaquePass === m.alphaBlend", "opaquePass === Boolean(m.alphaBlend)")
    change("if (nd.mesh < 0) continue;", "if (nd.hidden || nd.mesh < 0) continue;")
    change("gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);",
           "gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ZERO, gl.ONE);")
    change('const emis = isLampLit ? [0.25, 0.95, 0.55] : m.emissive;',
           '''const emis = !isLampLit ? m.emissive :
              m.name === "Ruby lamp" ? [5.0,0.015,0.005] :
              m.name.endsWith("_LensMat") ? [.09,2.45,.54] : m.emissive;''')
    change("gl.uniform1f(locHi, isSel);", 'gl.uniform1f(locHi, state.shadeMode === "wire" ? isSel : 0.0);')
    between('          if (kind === "momentary") {', '          } else if (kind !==', MOTION)
    for name in ("ctrl", "c"):
        change(f'{name}.control_kind === "axis_lever" || {name}.control_kind === "rotary" ? 0.5 : 0',
               f'{name}.control_kind === "toggle_3pos" ? 1 : {name}.control_kind === "rotary" ? 0.5 : 0')
    change('sl.max = "100";', 'sl.max = "100"; sl.step = "25"; sl.setAttribute("aria-label","Flap drum");')
    change('const detentNote = ctrl.detents ? ` · detent @ ${ctrl.detents}` : "";',
           'const detentNote = " · UP / FXD / AUTO / FULL / Stripes";')
    change('["POS 0", "POS 1", "POS 2"].forEach', '''(ctrl.control_id === "flap_thumb_switch"
            ? ["AUTO", "FXD", "UP"] : ctrl.control_id === "flap_lever"
            ? ["Full", "Thumb", "Emer up"] : ["Aft", "Center", "Forward"]).forEach''')
    change('["OFF / 0", "ON / 1"]', '["Down", "Up"]')
    # Bring the relevant hardware into view on first use of each control.
    change("state.selectedControlId = ctrl.control_id;", '''const cid = ctrl.control_id;
          const view = cid.startsWith("gear_") ? "gear" :
            cid === "flap_position_indicator" ? "flaps" : cid === "flap_lever" ? "gate" : "grip";
          if (state.camPreset !== "layout" && state.camPreset !== view &&
              !(state.camPreset === "groove" && view === "gear")) applyCameraPreset(view);
          state.selectedControlId = cid;''')
    change('const axisTxt = ctrl.axis ?', 'const axisTxt = ctrl.control_id === "flap_thumb_switch" ? "slide" : ctrl.axis ?')
    change(">Interactive ocs_control_id<", ">Control preview<")
    change('<div id="controls-list">', '''<div class="card hint"><strong>Check the recess</strong><br>
      Choose Recess and switch between Noon, Overcast and Glint.
      Look for a bright lower inner edge on the curved groove below LG UP.</div>
      <div id="controls-list">''')
    change("Snap -> Slot A", "Capture")
    change("OpenGL +Y -> UE5 Interchange Parity", "OpenGL +Y verified in WebGL2. UE5 pending.")
    change('addEventListener("click", captureSlotA);\n  document.getElementById("btn-snap-slot-a-2")',
           '''addEventListener("click", () => {
      captureSlotA();
      document.querySelector('[data-tab=compare]').click();
    });
    document.getElementById("btn-snap-slot-a-2")''')
    change("Pass <code>--ue5-shot &lt;png&gt;</code> during P-03+ to populate UE5 Interchange capture",
           "UE5 comparison is scheduled for P-03.")
    change("</style>", STYLE + "</style>")
    # Hoist static inline styles before hashing the exact LF-normalized blocks.
    rules = []
    def move_style(match):
        i = len(rules)
        rules.append(f"[data-css='{i}'] {{{match[1]}}}")
        return f'data-css="{i}"'

    html = re.sub(r'style="([^"$]+)"', move_style, html)
    change("</style>", "\n".join(rules) + "\n</style>")
    change('style="width:${pct}%;"', '')
    change('    } else {\n      wipeCtrl.style.display = "none";',
           '      document.getElementById("wipe-overlay").style.width = pct + "%";\n'
           '    } else {\n      wipeCtrl.style.display = "none";')
    script = digest(html.split("<script>")[1].split("</script>")[0])
    style = digest(html.split("<style>")[1].split("</style>")[0])
    policy = (f"default-src 'none'; base-uri 'none'; form-action 'none'; script-src {script}; "
              f"style-src {style}; img-src data:; connect-src 'none'; object-src 'none'")
    change('<meta charset="utf-8" />', '<meta charset="utf-8" />\n'
           f'<meta http-equiv="Content-Security-Policy" content="{policy}">')
    return html


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser-shot", type=Path)
    args = parser.parse_args()
    output = HERE / "review_packet.html"
    command = [sys.executable, str(BUILDER), "--manifest", str(HERE / "asset_manifest.toml"),
               "--out", str(output)]
    if args.browser_shot:
        command += ["--browser-shot", str(args.browser_shot.resolve(strict=True))]
    subprocess.run(command, check=True)
    packet = adapt(output.read_text(encoding="utf-8"))
    if len(packet.encode("utf-8")) > 20_000_000 or "<select" in packet.lower():
        raise ValueError("Review packet violates the size or UI contract")
    output.write_text(packet, encoding="utf-8", newline="\n")
    print(f"Sealed {output.name} with script and style hashes ({output.stat().st_size:,} bytes).")
