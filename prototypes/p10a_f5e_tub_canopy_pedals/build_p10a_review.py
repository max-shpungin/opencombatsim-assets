"""Build the shared WebGL2 viewer with local F-5E cameras, kinematics and hash-only CSP.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import argparse
import base64
import hashlib
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
BUILDER = HERE.parents[1]/'tools/asset_review/build_review_packet.py'
VIEWS = {'hero':'Interior', 'pilot':'Pilot eye', 'shell':'Canopy',
         'nose':'Windscreen', 'plan':'Top', 'side':'Profile', 'seal':'Seal',
         'pin':'Hinge', 'compass':'Compass', 'lever':'Handle', 'pedals':'Pedals', 'toe':'Casting',
         'mount':'Clamps', 'liner':'Liner', 'ribs':'Ribs', 'seam':'Recess',
         'chart':'Card', 'cover':'Cover', 'aft':'Sill', 'pan':'Heel pan', 'bar':'Pivot',
         'port':'Left bow', 'stbd':'Right bow', 'hub':'Hub', 'lug':'Trunnion',
         'web':'Lower cover', 'lip':'Pan rails'}
CAMERAS = """
    // Positions and targets in glTF metres. The eye is the station datum.
    const poses = {
      hero: [[-.16,.07,.197],[.051,-.246,-.535],71],
      pilot: [[0,0,0],[0,-.166,-.67],66],
      shell: [[-1.98,.78,1.11],[0,-.21,-.385],48],
      nose: [[-1.33,.86,-2.57],[0,-.293,-.716],34],
      plan: [[0,2.62,-.937],[0,-.14,-.938],24],
      side: [[-4,-.3,-.486],[0,-.3,-.486],21],
      seal: [[-.107,.026,-.067],[-.317,.009,-.53],40],
      pin: [[.622,-.137,.384],[.44,-.205,.301],33],
      compass: [[.202,-.047,-.377],[.29,-.045,-.568],34],
      lever: [[.052,-.251,-.421],[.416,-.37,-.426],39],
      pedals: [[.006,-.473,-.331],[0,-.696,-.84],44],
      toe: [[-.257,-.53,-.465],[-.176,-.676,-.84],35],
      mount: [[-.158,-.069,-.508],[-.354,-.037,-.52],43],
      liner: [[-.018,-.25,-.262],[.43,-.383,-.344],67],
      ribs: [[-.141,-.63,-.15],[.287,-.717,-.194],76],
      seam: [[.219,-.637,-.405],[.285875,-.638,-.405],32],
      chart: [[-.075,-.212,-.118],[-.431,-.305,-.099],47],
      cover: [[-.202,-.329,-.069],[-.434,-.433,-.202],35],
      aft: [[.268,-.102,.151],[.409,-.216,.277],33],
      pan: [[-.176,-.5,-.472],[-.176,-.849,-.495],44],
      bar: [[-.15,-.746,-.54],[-.176,-.791,-.838],36],
      port: [[-.159,-.167,-.351],[-.425,-.225,-.6],32],
      stbd: [[.172,-.313,-.382],[.429,-.208,-.61],32],
      hub: [[.256,-.382,-.345],[.407,-.432,-.433],25],
      lug: [[-.006,-.726,-.709],[-.08,-.827,-.84],28],
      web: [[-.022,-.71,-.037],[.286,-.706,-.16],45],
      lip: [[.014,-.369,-.477],[-.176,-.847,-.507],62]
    };
    const [eye,target,lens] = poses[preset];
    const delta = eye.map((n,i) => n-target[i]);
    state.target = target.slice();
    state.orbitDist = Math.hypot(...delta);
    state.orbitPitch = Math.asin(delta[1]/state.orbitDist);
    state.orbitYaw = Math.atan2(delta[0],delta[2]);
    state.lens = lens;
"""

# Keep the owner's local keyboard navigation when regenerating this packet
# from a shared viewer that predates the free-flight controls.
FLIGHT = """  // ---------- Free-Fly Keyboard Navigation (WASD / QE / ZX) ----------
  const FLY_KEYS = new Set(["KeyW", "KeyS", "KeyA", "KeyD", "KeyQ", "KeyE", "KeyC", "KeyV", "KeyZ", "KeyX"]);
  const keysDown = new Set();
  let flyShift = false;
  let flyAlt = false;
  let lastLoopMs = performance.now();

  function isTypingTarget(el) {
    if (!el) return false;
    if (el.isContentEditable) return true;
    if (el.tagName === "TEXTAREA" || el.tagName === "SELECT") return true;
    if (el.tagName === "INPUT") {
      const t = (el.type || "text").toLowerCase();
      return !["range", "checkbox", "radio", "button", "submit", "reset"].includes(t);
    }
    return false;
  }

  window.addEventListener("keydown", (e) => {
    flyShift = e.shiftKey;
    flyAlt = e.altKey;
    if (e.ctrlKey || e.metaKey) return;
    if (document.querySelector("dialog[open]")) return;
    if (isTypingTarget(e.target)) return;
    if (FLY_KEYS.has(e.code)) {
      e.preventDefault();
      keysDown.add(e.code);
    }
  });
  window.addEventListener("keyup", (e) => {
    flyShift = e.shiftKey;
    flyAlt = e.altKey;
    keysDown.delete(e.code);
  });
  window.addEventListener("blur", () => {
    keysDown.clear();
    flyShift = false;
    flyAlt = false;
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      keysDown.clear();
      flyShift = false;
      flyAlt = false;
    }
  });

  function stepFreeFly(dt) {
    if (!keysDown.size || !activeScene()) return;
    if (document.querySelector("dialog[open]")) {
      keysDown.clear();
      return;
    }
    const sc = activeScene();
    const speedMult = flyShift ? 3.0 : (flyAlt ? 0.25 : 1.0);
    const turnMult = flyShift ? 1.8 : (flyAlt ? 0.35 : 1.0);
    const moveSpeed = Math.max(0.35, Math.min(8.0, (sc.radius || 1.2) * 0.65)) * speedMult;
    const turnSpeed = 1.35 * turnMult;

    const turnDir = (keysDown.has("KeyQ") ? 1 : 0) - (keysDown.has("KeyE") ? 1 : 0);
    const pitchDir = (keysDown.has("KeyV") ? 1 : 0) - (keysDown.has("KeyC") ? 1 : 0);
    if (turnDir !== 0 || pitchDir !== 0) {
      const cp0 = Math.cos(state.orbitPitch), sp0 = Math.sin(state.orbitPitch);
      const cy0 = Math.cos(state.orbitYaw), sy0 = Math.sin(state.orbitYaw);
      const eyeX = state.target[0] + state.orbitDist * cp0 * sy0;
      const eyeY = state.target[1] + state.orbitDist * sp0;
      const eyeZ = state.target[2] + state.orbitDist * cp0 * cy0;
      state.orbitYaw += turnDir * turnSpeed * dt;
      state.orbitPitch = Math.max(-1.48, Math.min(1.48, state.orbitPitch + pitchDir * turnSpeed * dt));
      const cp1 = Math.cos(state.orbitPitch), sp1 = Math.sin(state.orbitPitch);
      const cy1 = Math.cos(state.orbitYaw), sy1 = Math.sin(state.orbitYaw);
      state.target[0] = eyeX - state.orbitDist * cp1 * sy1;
      state.target[1] = eyeY - state.orbitDist * sp1;
      state.target[2] = eyeZ - state.orbitDist * cp1 * cy1;
      state.dirty = true;
    }
    const cp = Math.cos(state.orbitPitch), sp = Math.sin(state.orbitPitch);

    const fwdIn = (keysDown.has("KeyW") ? 1 : 0) - (keysDown.has("KeyS") ? 1 : 0);
    const strafeIn = (keysDown.has("KeyD") ? 1 : 0) - (keysDown.has("KeyA") ? 1 : 0);
    const vertIn = (keysDown.has("KeyZ") ? 1 : 0) - (keysDown.has("KeyX") ? 1 : 0);
    if (fwdIn !== 0 || strafeIn !== 0 || vertIn !== 0) {
      const cy = Math.cos(state.orbitYaw), sy = Math.sin(state.orbitYaw);
      const mx = (-cp * sy) * fwdIn + cy * strafeIn;
      const my = (-sp) * fwdIn + vertIn;
      const mz = (-cp * cy) * fwdIn + (-sy) * strafeIn;
      const mlen = Math.hypot(mx, my, mz);
      if (mlen > 1e-6) {
        const step = (moveSpeed * dt) / mlen;
        state.target[0] += mx * step;
        state.target[1] += my * step;
        state.target[2] += mz * step;
        state.dirty = true;
      }
    }
  }

"""

STYLE = """
  #grp-lod, [data-tab=audio], .ctrl-pills:has([data-cmp]), .compare-box:has(.ue5) {display:none}
  .tab-bar {grid-template-columns:repeat(3,1fr)}
  .tool-group {flex-wrap:wrap}
  #grp-camera {flex-basis:100%;border:0}
  .ctrl-row {padding:10px 12px; border-radius:8px}
  .ctrl-id {font:600 13px var(--font-sans)}
  .ctrl-head {align-items:center;flex-wrap:wrap}
  .ctrl-meta {font-size:11px}
  .ctrl-row input {accent-color:var(--emerald-bright)}
  .ctrl-row input:focus-visible, button:focus-visible {outline:2px solid var(--amber-bright)}
  .brief {color:var(--text-1);line-height:1.48;font-size:12px;margin:0 0 14px}
  .brief b {color:var(--emerald-bright)}
  .compare-stage {height:auto;aspect-ratio:auto}
  .compare-slot-grid {grid-template-columns:1fr;height:auto}
  .compare-box {min-height:130px}
  .compare-box img {height:auto;cursor:zoom-in}
  dialog {width:min(1050px,92vw);padding:12px;background:var(--bg-1);border:1px solid var(--border)}
  dialog::backdrop {background:#040911dc}
  dialog img {display:block;max-width:100%;max-height:80vh;margin:10px auto 0;cursor:zoom-out}
  .kv-v, #meta-copyright {overflow-wrap:anywhere}
  .viewport-help {top:12px;bottom:auto}
  canvas {touch-action:none}
  @media(max-width:1200px) {
    #hdr-class,#hdr-offline,.viewport-help,#hud-metrics {display:none}
    .toolbar {gap:6px}
    button.pill {padding:4px 6px}
  }
  @media(max-width:960px) {
    .workspace {grid-template-columns:minmax(0,1fr);grid-template-rows:60% 40%}
    .header-meta,#ftr-build,.viewport-hud,.tool-label,#hdr-copyright {display:none}
    .toolbar {padding:5px 6px;gap:4px}
    .tool-group {border:0;padding:0}
    button.pill {font-size:10px;padding:3px 5px}
  }
"""


def digest(text):
    return "'sha256-"+base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()+"'"


def adapt(html):
    def change(old,new):
        nonlocal html
        if html.count(old)!=1:
            raise ValueError('Shared viewer changed at '+old[:64])
        html = html.replace(old,new,1)

    def replace_span(first,end,value):
        start = html.index(first)
        change(html[start:html.index(end,start)], value)

    replace_span('<button type="button" class="pill active" data-cam=', '</div>', ''.join(
        f'<button type="button" class="pill" data-cam="{k}">{name}</button>' for k,name in VIEWS.items()))
    replace_span('    const setEyeLook =', '    document.querySelectorAll("#grp-camera', CAMERAS)
    replace_span('    const fovDeg =', '    const proj =', """
    const fovDeg = 360 / Math.PI * Math.atan(Math.tan(state.lens*Math.PI/360)*Math.max(1,1.26*h/w));
""")
    change('w / h, 0.02, 200.0','w / h, 0.002, 20.0')
    change('Math.max(0.12, Math.min(80.0','Math.max(0.035, Math.min(6')
    change('gl.drawArrays(gl.LINES, 0, gridVerts.length / 3);','')
    # Defaults on the atlas are unit multipliers. Opaque surfaces must write depth only once.
    change('pbr.baseColorFactor || [0.55, 0.58, 0.62, 1.0]','pbr.baseColorFactor || [1,1,1,1]')
    change('opaquePass === m.alphaBlend','opaquePass === Boolean(m.alphaBlend)')
    change('gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);',
           'gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ZERO, gl.ONE);')
    change('gl.uniform1f(locHi, isSel);','gl.uniform1f(locHi, state.shadeMode==="wire" ? isSel : 0);')
    html = html.replace('gl.clearColor(0.035, 0.055, 0.08, 1.0);','gl.clearColor(.084,.119,.155,1);')
    # Use the card's padded atlas region to preview the lamp on its graduations.
    change('  uniform vec3 u_cam_pos;', '  uniform float u_card_lamp;\n  uniform vec3 u_cam_pos;')
    change('    gl.useProgram(pbrProg);', '''    gl.useProgram(pbrProg);
    gl.uniform1f(gl.getUniformLocation(pbrProg,"u_card_lamp"),state.controlValues.compass_light_sw);''')
    change('vec3 emis = u_emissive;', """vec3 emis = u_emissive;
    if (u_has_base_tex > .5 && v_uv.x > 1520./2048. && v_uv.y > .125 && v_uv.y < .28125) {
      emis += vec3(1.,.54,.18) * u_card_lamp * (.035 + 1.6 * baseTexLin.r);
    }""")
    change('sunCol: [1.35, 1.30, 1.20]', 'sunCol: [2.86, 2.73, 2.53]')
    change('sunDir: [0.88, 0.24, -0.42]', 'sunDir: [-0.76, 0.51, 0.41]')
    change('sunCol: [1.65, 1.38, 1.05]', 'sunCol: [3.4, 2.8, 2.17]')
    change('col = col / (col + vec3(1.0));','col = col / (col + vec3(.54));')
    change('vec3 col = direct + amb + envSpec','vec3 col = direct + amb + envSpec * .67')
    change('float fresnelRim = pow(1.0 - NdotV, 3.5)', 'float fresnelRim = pow(1.0 - NdotV, 3.5) * .46')
    replace_span('          if (kind === "momentary") {','        local = mat4FromTRS',"""
          const centered = cid.includes("rudder_pedal") || cid === "compass_light_sw";
          const a = (val - (centered ? .5 : 0)) * rangeDeg * Math.PI / 180;
          q = quatMul(q,quatFromAxisAngle(axis,a));
        }
""")
    change('if (ctrl.control_kind === "axis_lever" || ctrl.control_kind === "rotary") return 0.5;',
           'if (ctrl.control_id.includes("rudder_pedal")) return .5;')
    change('>Interactive ocs_control_id<','>Control travel<')
    change('<div id="controls-list">','''<p class="brief"><b>F-5E · Front station</b><br>
      Move the handle and canopy independently to check the seal. Each toe brake travels with its rudder pedal.
      The panel and consoles belong to separate modules.<br>
      <b>Recess</b> shows the stamped seam. Under Glint, check the bright lower edge.</p><div id="controls-list">''')
    replace_span('        const axisTxt =','        row.appendChild(head);',"""
        const id = ctrl.control_id;
        const [name, view] = {
          front_canopy_clamshell: ["Clamshell canopy","shell"],
          canopy_lever: ["Canopy handle","lever"],
          compass_light_sw: ["Compass light","compass"],
          front_rudder_pedal_l: ["Left rudder pedal","pedals"],
          front_rudder_pedal_r: ["Right rudder pedal","pedals"],
          front_toe_brake_l: ["Left toe brake","toe"],
          front_toe_brake_r: ["Right toe brake","pedals"]
        }[id];
        head.title = id;
        head.innerHTML = `<span class="ctrl-id">${name}</span><span class="ctrl-meta">${Math.abs(ctrl.range_deg)}°</span>`;
""")
    change('state.selectedControlId = ctrl.control_id;',"""
          const retain = view==="shell" && ["seal","pin","nose","plan","side","mount","aft","port","stbd"].includes(state.camPreset)
            || view==="lever" && state.camPreset==="hub"
            || id.endsWith("_l") && ["pedals","toe","bar","pan","lip","lug"].includes(state.camPreset);
          if (!retain && state.camPreset!==view) applyCameraPreset(view);
          state.selectedControlId = id;""")
    change('["OFF / 0", "ON / 1"]','id==="canopy_lever" ? ["Closed","Open"] : ["Off","On"]')
    change('sl.max = "100";','sl.max = "100"; sl.setAttribute("aria-label",name);')
    change('const detentNote = ctrl.detents ? ` · detent @ ${ctrl.detents}` : "";',
           '''const detentNote = id.includes("rudder") ? " · Aft / Neutral / Forward" :
            view==="shell" ? " · Closed / Open" : " · Released / Pressed";''')
    change('    state.slotAImg = canvas.toDataURL("image/png");',
           '''    state.slotAImg = canvas.toDataURL("image/png");
    document.querySelector('[data-tab="compare"]').click();''')
    change('Snap -> Slot A','Capture')
    change('Web vs UE5','Capture')
    change('</body>', '''<dialog id="full-capture">
      <form method="dialog"><button class="pill" type="submit">Close</button></form>
      <img alt="WebGL2 capture enlarged">
    </dialog></body>''')
    change('  function captureSlotA() {', '''  document.getElementById("compare-stage").addEventListener("click", event => {
    if (event.target.tagName !== "IMG") return;
    const dialog = document.getElementById("full-capture");
    const image = dialog.querySelector("img");
    image.src = event.target.src;
    image.onclick = () => dialog.close();
    dialog.showModal();
  });
  function captureSlotA() {''')
    change('Browser WebGL2 vs UE5 Interchange','WebGL2 capture')
    change('Snap -&gt; Slot A','Capture')
    change('Pending UE5 Capture (P-03+)','Outside P-10a')
    change('OpenGL +Y -> UE5 Interchange Parity','OpenGL +Y')
    if 'function stepFreeFly(' not in html:
        change('<div class="viewport-help">Left-Drag: Orbit · Shift-Drag / Right-Drag: Pan · Wheel: Zoom</div>',
               '<div class="viewport-help">Left-Drag: Orbit · Right-Drag: Pan · Wheel: Zoom · WASD: Fly · Q/E: Turn · C/V: Look Up/Down · Z/X: Up/Down · Shift/Alt: Speed</div>')
        marker = '  // ---------- Render Loop'
        change(marker,FLIGHT+marker)
        change('  function loop() {',"""  function loop(now) {
    const tNow = typeof now === "number" ? now : performance.now();
    const dt = Math.min(0.05, Math.max(0.0, (tNow - lastLoopMs) / 1000));
    lastLoopMs = tNow;
    stepFreeFly(dt);""")
    # Hoist all inline styles, including markup added by the template at runtime.
    change('style="width:${pct}%;"','')
    rules = []
    def rule(m):
        i = len(rules)
        rules.append(f'[data-look="{i}"] {{{m[1]}}}')
        return f'data-look="{i}"'
    html = re.sub(r'style="([^"]+)"',rule,html)
    change('</style>',STYLE+'\n'.join(rules)+'\n</style>')
    html = re.sub(r'[ \t]+$', '', html,flags=re.M)
    script,style = [digest(html.split('<'+tag+'>')[1].split('</'+tag+'>')[0]) for tag in ('script','style')]
    policy = (f"default-src 'none'; script-src {script}; style-src {style}; img-src data:; "
              "connect-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'")
    change('<meta charset="utf-8" />',f'<meta charset="utf-8" />\n<meta http-equiv="Content-Security-Policy" content="{policy}">')
    assert not re.search(r"""<select|unsafe-inline|(?:href|src)=['"]https?:""",html,re.I)
    assert len(html.encode())<=20_000_000
    return html


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--browser-shot',type=Path)
    args = parser.parse_args()
    scratch = HERE/'_renders'
    scratch.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=scratch) as tmp:
        dest = Path(tmp)/'review_packet.html'
        command = [sys.executable,str(BUILDER),'--manifest',str(HERE/'asset_manifest.toml'),'--out',str(dest)]
        if args.browser_shot:
            command.extend(['--browser-shot',str(args.browser_shot.resolve(strict=True))])
        subprocess.run(command,check=True)
        sealed = adapt(dest.read_text(encoding='utf8'))
        dest.write_text(sealed,encoding='utf8',newline='\n')
        dest.replace(HERE/dest.name)
        print('P-10a sealed packet',len(sealed.encode()),'bytes')
