"""Build the offline P-08 review from the repository template, optionally with --browser-shot.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""

import argparse
import base64
import hashlib
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILDER = HERE.parents[1] / 'tools' / 'asset_review' / 'build_review_packet.py'


def comparison():
    """Run the shared, marked reference sheet separately from the public review."""
    from unittest.mock import patch
    sys.path.insert(0, str(HERE.parents[1] / 'tools' / 'blender'))
    import render_ref_comparison as renderer

    def select_views(pack):
        refs, shots = [], []
        for prefix, preset in [('owner_01', 'front_ortho'), ('owner_02', 'pilot_eye'),
                               ('03_manual', 'three_quarter'), ('owner_09', 'side_profile')]:
            path, = (pack / 'views').glob(prefix + '_*')
            refs.append((path, 'REF  ' + path.name))
            shots.append(dict(slug=preset, camera_preset=preset))
        return refs, shots

    # The generic "ortho_front" helper uses perspective. Match the two
    # orthographic review views and use the design eye for the seated view.
    camera = """    cam_data.type = 'PERSP'
    cam_data.lens = 32
    if preset in ('front_ortho', 'side_profile'):
        cam_data.type = 'ORTHO'
        cam_data.ortho_scale = .82 if preset == 'front_ortho' else .68
        cam_obj.location = c + Vector((0, -1, 0) if preset == 'front_ortho' else (1, 0, 0))
    elif preset == 'pilot_eye':
        cam_obj.location = Vector((0, 0, 0))
        c.x = 0
    else:
        cam_obj.location = c + Vector((.51, -.74, .26))"""
    helper = renderer.BLENDER_HELPER_CODE.replace('    cam_obj.location = c + dir_v * s', camera)
    assert helper != renderer.BLENDER_HELPER_CODE
    renders = HERE / '_renders'
    renders.mkdir(exist_ok=True)
    argv = ['render_ref_comparison.py', '--glb', str(HERE / 'f5e_front_main_panel.glb'),
            '--pack', 'f5e_f2_full_cockpit_2seat', '--out', str(renders / 'ref_vs_model_sheet.png')]
    with (patch.object(sys, 'argv', argv), patch.object(tempfile, 'tempdir', str(renders)),
          patch.object(renderer, 'select_comparison_refs', select_views),
          patch.object(renderer, 'BLENDER_HELPER_CODE', helper)):
        return renderer.main()


CONTROLS = """
  const rows = new Map(), timers = new Map();
  const search = document.getElementById("part-search");
  const filters = document.querySelectorAll("[data-category]");
  const categoryOf = ctrl => ({rotary:"Knobs", indicator_lamp:"Lamps"}[ctrl.control_kind] || "Switches");
  const home = ctrl => ["rotary", "toggle_3pos"].includes(ctrl.control_kind) ? 0.5 : 0;
  let category = "All";

  function filterControls(next) {
    category = next;
    const query = search.value.toLowerCase().trim().replaceAll("_", " ");
    let count = 0;
    for (const {ctrl, row} of rows.values()) {
      const text = (ctrl.control_id + " " + ctrl.node_name + " " + row.querySelector(".ctrl-meta").textContent)
        .toLowerCase().replaceAll("_", " ");
      row.hidden = (next !== "All" && categoryOf(ctrl) !== next) || !text.includes(query);
      if (!row.hidden) count++;
    }
    for (const b of filters) {
      const active = b.dataset.category === next;
      b.classList.toggle("active", active);
      b.setAttribute("aria-pressed", active);
    }
    document.getElementById("control-count").textContent = count + " / " + rows.size;
    document.getElementById("empty-controls").hidden = count !== 0;
  }

  function activate(id, value) {
    const entry = rows.get(id);
    state.controlValues[id] = value;
    rows.get(state.selectedControlId)?.row.classList.remove("selected");
    state.selectedControlId = id;
    entry.row.classList.add("selected");
    entry.refresh();
    document.getElementById("hud-active-ctrl").textContent = id + " · " + entry.status();
    updateSceneWorldMatrices(activeScene());
    state.dirty = true;
  }

  function pulse(id) {
    clearTimeout(timers.get(id));
    activate(id, 1);
    timers.set(id, setTimeout(() => {
      timers.delete(id);
      // A late release must not steal selection from another control.
      if (state.selectedControlId === id) activate(id, 0);
      else {
        state.controlValues[id] = 0;
        rows.get(id).refresh();
        updateSceneWorldMatrices(activeScene());
        state.dirty = true;
      }
    }, 400));
  }

  function renderControlsPanel() {
    const host = document.getElementById("controls-list");
    const legends = {rwr_sep_btn:"ACT/PWR", rwr_pwr_btn:"POWER", rwr_low_alt_btn:"ALTITUDE",
                     panel_bit_test_sw:"1-BIT-2", panel_light_knob:"PNL LT",
                     sight_reticle_depr_knob:"RET DEPR", sight_reticle_int_knob:"RET INT"};
    for (const ctrl of PAYLOAD.controls) {
      const id = ctrl.control_id, kind = ctrl.control_kind;
      state.controlValues[id] = home(ctrl);
      const row = document.createElement("div");
      row.className = "ctrl-row";
      row.dataset.cid = id;
      host.appendChild(row);
      const add = (tag, cls, text) => {
        const el = document.createElement(tag);
        el.className = cls;
        if (text) el.textContent = text;
        row.appendChild(el);
        return el;
      };
      const head = add("button", "ctrl-id", id);
      head.onclick = () => activate(id, state.controlValues[id]);
      const meta = [legends[id], kind.replaceAll("_", " "), ctrl.range_deg ? ctrl.range_deg+"°" : ""];
      add("div", "ctrl-meta", meta.filter(Boolean).join(" · "));
      const entry = {ctrl, row};
      rows.set(id, entry);
      const value = () => state.controlValues[id];
      const stops = ctrl.detents.split(",").map(Number);
      if (kind === "rotary") {
        const slider = add("input", "ctrl-slider");
        slider.type = "range";
        slider.setAttribute("aria-label", id);
        slider.min = 0;
        slider.max = 100;
        slider.step = stops.length > 2 ? (stops[1] - stops[0])*100 : 1;
        const output = add("output", "ctrl-meta");
        entry.status = () => Math.round(100*value()) + "%";
        entry.refresh = () => {
          slider.value = value()*100;
          output.textContent = entry.status() + (stops.length > 2 ? " · " + stops.length + " stops" : "");
        };
        slider.oninput = () => activate(id, Number(slider.value)/100);
        entry.pick = reverse => {
          const step = Number(slider.step);
          let next = Math.round(value()*100) + (reverse ? -1 : 1)*Math.max(10, step);
          activate(id, (next > 100 ? 0 : next < 0 ? 100 : next)/100);
        };
      } else if (kind === "momentary") {
        const b = add("button", "pill amber", id === "drag_chute_handle" ? "Pull" : "Depress");
        entry.status = () => value() ? b.textContent : "Released";
        entry.refresh = () => b.classList.toggle("active", !!value());
        entry.pick = b.onclick = () => pulse(id);
      } else {
        const labels = kind === "indicator_lamp" ? ["OFF", "LIT"] : ["1", "BIT", "2"];
        const buttons = labels.map((label, i) => {
          const b = add("button", "pill", label);
          b.onclick = () => activate(id, stops[i]);
          return b;
        });
        entry.status = () => labels[stops.indexOf(value())];
        entry.refresh = () => buttons.forEach((b,i) => {
          b.classList.toggle("active", value() === stops[i]);
          b.setAttribute("aria-pressed", value() === stops[i]);
        });
        entry.pick = reverse => activate(id, stops[(stops.indexOf(value()) + (reverse ? -1 : 1)
                                                   + stops.length) % stops.length]);
      }
      entry.refresh();
    }
    for (const b of filters) b.onclick = () => filterControls(b.dataset.category);
    search.oninput = () => filterControls(category);
    filterControls("All");
  }

  document.getElementById("btn-reset-controls").onclick = () => {
    for (const timer of timers.values()) clearTimeout(timer);
    timers.clear();
    for (const [id, entry] of rows) {
      state.controlValues[id] = home(entry.ctrl);
      entry.refresh();
      entry.row.classList.remove("selected");
    }
    state.selectedControlId = null;
    document.getElementById("hud-active-ctrl").textContent = "Controls reset";
    updateSceneWorldMatrices(activeScene());
    state.dirty = true;
  };
"""


PICKING = """
  // A one-pixel, single-sample target avoids edge blending between pick IDs.
  // Reuse the visible camera, VAOs and posed world matrices, including inserts.
  const pickProgram = compileProgram(gl, PBR_VS, `#version 300 es
    precision highp float;
    uniform float u_id;
    out vec4 color;
    void main() { color = vec4(u_id / 255.0, 0.0, 0.0, 1.0); }`);
  const pickTarget = gl.createFramebuffer();
  gl.bindFramebuffer(gl.FRAMEBUFFER, pickTarget);
  for (const [slot, format] of [[gl.COLOR_ATTACHMENT0, gl.RGBA8], [gl.DEPTH_ATTACHMENT, gl.DEPTH_COMPONENT24]]) {
    const buffer = gl.createRenderbuffer();
    gl.bindRenderbuffer(gl.RENDERBUFFER, buffer);
    gl.renderbufferStorage(gl.RENDERBUFFER, format, 1, 1);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, slot, gl.RENDERBUFFER, buffer);
  }
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);

  function pickMesh(sc, view, proj, w, h, x, y) {
    const pixel = new Uint8Array(4);
    gl.bindFramebuffer(gl.FRAMEBUFFER, pickTarget);
    try {
      gl.viewport(-x, -y, w, h);
      gl.disable(gl.BLEND);
      gl.enable(gl.DEPTH_TEST);
      gl.depthMask(true);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.useProgram(pickProgram);
      const uniform = name => gl.getUniformLocation(pickProgram, name);
      gl.uniformMatrix4fv(uniform("u_view"), false, view);
      gl.uniformMatrix4fv(uniform("u_proj"), false, proj);
      const model = uniform("u_model"), id = uniform("u_id");
      for (const nd of sc.nodes) {
        if (nd.mesh < 0) continue;
        gl.uniformMatrix4fv(model, false, nd.worldMat);
        // Fixed geometry writes depth with ID 0, occluding controls behind it.
        gl.uniform1f(id, nd.owner ? nd.owner.index + 1 : 0);
        for (const pr of sc.meshes[nd.mesh]) {
          if (pr.material.alphaBlend) continue;
          gl.bindVertexArray(pr.vao);
          gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, pr.ebo);
          gl.drawElements(gl.TRIANGLES, pr.indexCount, gl.UNSIGNED_INT, 0);
        }
      }
      gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel);
      return sc.nodes[pixel[0]-1]?.extras.ocs_control_id;
    } finally {
      gl.bindVertexArray(null);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      gl.viewport(0, 0, w, h);
    }
  }

  let press = null;
  canvas.addEventListener("pointerdown", e => {
    press = e.button === 0 && !e.shiftKey ? e : null;
  });
  canvas.addEventListener("pointercancel", () => { press = null; dragMode = null; });
  canvas.addEventListener("pointerup", e => {
    const start = press;
    press = null;
    if (!start || start.pointerId !== e.pointerId ||
        Math.hypot(e.clientX-start.clientX, e.clientY-start.clientY) > 4) return;
    const box = canvas.getBoundingClientRect();
    const x = Math.floor((e.clientX-box.left)*canvas.width/box.width);
    const y = canvas.height-1-Math.floor((e.clientY-box.top)*canvas.height/box.height);
    const entry = rows.get(drawFrame([x,y]));
    if (!entry) return;
    document.querySelector('[data-tab="controls"]').click();
    if (entry.row.hidden) {
      search.value = "";
      filterControls("All");
    }
    entry.pick(e.ctrlKey);
    entry.row.scrollIntoView({block:"nearest"});
  });
"""



def specialize(page):
    """The standalone front panel lacks the seat bounds assumed by the full cockpit viewer."""
    def replace(old, new):
        nonlocal page
        if old not in page:
            raise ValueError(f'Review template changed near {old!r}')
        page = page.replace(old, new)

    replace('data-cam="hero">3/4 Hero', 'data-cam="panel">Front Ortho')
    replace('data-cam="wso">WSO / Aft', 'data-cam="hero">3/4')
    replace('data-cam="top">Top', 'data-cam="side">Side')
    replace('applyCameraPreset("hero")', 'applyCameraPreset("panel")')
    seats = page.index('if (preset === "pilot" && sc.pilotSeatBounds) {')
    top = page.index('} else if (preset === "top") {', seats)
    replace(page[seats:top], """if (preset === "panel" || preset === "side") {
      const aspect = canvas.clientWidth / Math.max(1, canvas.clientHeight);
      const side = preset === "side";
      const halfWidth = side ? (sc.boundsMax[2] - sc.boundsMin[2]) / 2
                             : Math.max(-sc.boundsMin[0], sc.boundsMax[0]);
      const halfHeight = (sc.boundsMax[1] - sc.boundsMin[1]) / 2;
      const distance = Math.max(halfHeight, halfWidth / aspect) * 2.45;
      const target = [0, sc.center[1], sc.center[2]];
      setEyeLook(side ? [distance, target[1], target[2]]
                      : [0, target[1], target[2] + distance], target);
    } else if (preset === "pilot") {
      setEyeLook([0, 0, 0], [0, sc.center[1], sc.center[2]]);
    """)
    replace('? 68 : 50;', '? 49 : 50;')
    replace('state.orbitDist = sc.radius * 2.15;', 'state.orbitDist = sc.radius * 1.87;')
    # In front elevation equal X coordinates must project to the same pixel at
    # every depth. Keep perspective on the pilot, detail and three-quarter views.
    perspective = 'mat4Perspective((fovDeg * Math.PI) / 180, w / h, 0.02, 200.0)'
    replace('const proj = ' + perspective + ';', """const scale = 1 / (state.orbitDist * Math.tan(fovDeg * Math.PI / 360));
    const ortho = state.camPreset === "panel" || state.camPreset === "side";
    const proj = ortho ? new Float32Array([
      scale * h / w, 0, 0, 0,
      0, scale, 0, 0,
      0, 0, -1, 0,
      0, 0, -state.orbitDist, 1
    ]) : """ + perspective + ';')
    # The stock world grid is at eye height and cuts through the instrument faces.
    grid = page.index('    // Subtle reference floor grid')
    lighting = page.index('    const light = lightingParams();', grid)
    replace(page[grid:lighting], '')
    # The glTF default multiplier on a base-color texture is white.
    replace('pbr.baseColorFactor || [0.55, 0.58, 0.62, 1.0]', 'pbr.baseColorFactor || [1, 1, 1, 1]')
    replace('(pbr.baseColorFactor && pbr.baseColorFactor[3] < 0.99)',
            '((pbr.baseColorFactor?.[3] ?? 1) < 0.99)')
    # Expose the recessed printing for inspection. Leave the combiner clear
    # of the generic digital display sample while retaining its GLB binding.
    # Tone-map an illuminated lens with one gain for all channels to preserve
    # the lens hue. The standard per-channel curve pushes amber towards white.
    replace('col = col / (col + vec3(1.0));', '''if (any(greaterThan(u_emissive, vec3(0.0)))) {
      col /= max(col.r, max(col.g, col.b)) + 0.58;
    } else {
      col = col / (col + vec3(0.58));
    }''')
    replace('if (isDisp) {', 'if (isDisp && name !== "OCS_HUD") {')
    # Reveal the recessed dial printing beneath the glass in the normals pass.
    replace('if (opaquePass === m.alphaBlend) continue;', '''if (opaquePass === m.alphaBlend) continue;
          if (state.shadeMode === "normal" && m.name === "Domed instrument crystal") continue;''')
    # Printed inserts inherit picking and selection, never lens emission.
    replace('const visit = (idx, parentMat) => {', 'const visit = (idx, parentMat, owner) => {')
    replace('for (const ch of nd.children) visit(ch, nd.worldMat);',
            '''nd.owner = nd.extras.ocs_control_id ? nd : owner;
      for (const ch of nd.children) visit(ch, nd.worldMat, nd.owner);''')
    motion = page.index('          const axis = nd.extras.ocs_axis')
    end = page.index('        local = mat4FromTRS', motion)
    replace(page[motion:end], """          // Blender +Y points into the panel (glTF -Z). BIT hinges on X.
          if (kind === "momentary") {
            t[2] -= val * nd.extras.ocs_travel_mm * .001;
          } else if (kind !== "indicator_lamp") {
            const intoPanel = nd.extras.ocs_axis === "y";
            const angle = (val-.5) * nd.extras.ocs_range_deg * Math.PI / 180;
            q = quatMul(q, quatFromAxisAngle(intoPanel ? "z" : "x", intoPanel ? -angle : angle));
          }
        }
""")
    highlight = page.index('        const cid = nd.extras?.ocs_control_id;', page.index('const drawPass ='))
    end = page.index('        gl.uniformMatrix4fv(locModel', highlight)
    replace(page[highlight:end], """        const control = nd.owner?.extras;
        const cid = control?.ocs_control_id;
        const lamp = control?.ocs_control_kind === "indicator_lamp";
        const isSel = !lamp && cid && cid === state.selectedControlId ? 1 : 0;
""")
    # The FIRE print is an opaque decal in front of the red lens. When lit,
    # cut out its dark background (88/255 red), retaining the ink (206/255).
    # Only the underlying lens receives emission. No shared material changes.
    replace('uniform vec3 u_emissive;', 'uniform vec3 u_emissive;\n  uniform bool u_fire_ink;')
    replace('    // glTF baseColorFactor is linear', '''    if (u_fire_ink && baseSample.r < 0.5) discard;
    // glTF baseColorFactor is linear''')
    replace('    const locEmis =', '''    const fireInk = gl.getUniformLocation(pbrProg, "u_fire_ink");
    const locEmis =''')
    replace('const emis = isLampLit ? [0.25, 0.95, 0.55] : m.emissive;',
            '''const on = lamp && state.controlValues[cid] > .5;
          gl.uniform1i(fireInk, on && nd !== nd.owner && m.baseTex ? 1 : 0);
          const lit = on && m.name === control.ocs_lens_material;
          const emis = lit ? m.baseColor.slice(0,3).map(c => 4*c) : m.emissive;''')

    replace('Left-Drag: Orbit', 'Click: Operate · Ctrl-click: Reverse · Drag: Orbit')
    replace('  function drawFrame() {', '  function drawFrame(pick = null) {')
    replace('    gl.viewport(0, 0, w, h);\n    gl.clearColor',
            '''    if (pick) return pickMesh(sc, view, proj, w, h, ...pick);
    gl.viewport(0, 0, w, h);
    gl.clearColor''')
    replace('    if (!dragMode) return;', '''    if (!dragMode) return;
    if (press) {
      if (Math.hypot(e.clientX-press.clientX, e.clientY-press.clientY) <= 4) return;
      press = null;
    }''')
    start = page.index('  // Interactive ocs_control_id panel')
    end = page.index('  // ---------- Browser vs UE5', start)
    replace(page[start:end], CONTROLS + PICKING)
    replace('Interactive ocs_control_id', 'Pilot controls')
    buttons = ''.join(f'<button class="pill" data-category="{name}">{name}</button>'
                      for name in ('All', 'Switches', 'Knobs', 'Lamps'))
    replace('<div id="controls-list"></div>', f'''<div class="filters">{buttons}
          <span class="ctrl-meta" id="control-count" aria-live="polite"></span>
          <input type="search" id="part-search" placeholder="Find a control or lamp" aria-label="Filter controls">
        </div>
        <div id="empty-controls" class="card" hidden>No matching controls</div>
        <div id="controls-list"></div>''')
    replace('</style>', '''  #tab-controls.active { display:flex; flex-direction:column; min-height:0; }
  .filters { display:flex; align-items:center; flex-wrap:wrap; gap:5px; margin-bottom:10px; }
  #control-count { margin-left:auto; color:var(--text-1); }
  #part-search { width:100%; margin-top:4px; padding:8px; border:1px solid var(--border);
    border-radius:5px; background:var(--bg-0); color:var(--text-0); color-scheme:dark; }
  #controls-list { overflow-y:auto; padding-right:4px; }
  .ctrl-id { background:none; padding:0; border:0; cursor:pointer; }
  .ctrl-id:hover { color:var(--emerald-bright); }
  .ctrl-row .ctrl-meta { color:var(--text-1); margin:4px 0 7px; }
  .ctrl-row .pill { margin-right:6px; }
  #gl-canvas { touch-action:none; }
</style>''')
    return page


def seal(page):
    """Allow just the two embedded code blocks and local image data, without unsafe-inline."""
    rules = []

    def move_style(match):
        style = match.group(1)
        if '$' in style:
            # No second image or comparison wipe in P-08.
            return ''
        key = f'p08-{len(rules)}'
        rules.append('[data-layout="' + key + '"] {' + style + '}')
        return ' data-layout="' + key + '"'

    page = re.sub(r' style="([^"]*)"', move_style, page)
    page = page.replace('</style>', '\n'.join(rules) + '\n</style>')

    def digest(tag):
        (body,) = re.findall(f'<{tag}>(.*?)</{tag}>', page, flags=re.S)
        return "'sha256-" + base64.b64encode(hashlib.sha256(body.encode()).digest()).decode() + "'"

    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'; "
              f"script-src {digest('script')}; style-src {digest('style')}; img-src data:")
    meta = '<meta http-equiv="Content-Security-Policy" content="' + policy + '" />'
    page = page.replace('<head>', '<head>\n' + meta)
    assert meta in page and '<select' not in page.lower()
    assert len(page.encode()) <= 20_000_000
    return page


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--browser-shot', type=Path)
    parser.add_argument('--comparison', action='store_true', help='Render only the ignored study sheet')
    args = parser.parse_args()
    if args.comparison:
        raise SystemExit(comparison())
    result = HERE / 'review_packet.html'
    cmd = [sys.executable, str(BUILDER), '--manifest', str(HERE / 'asset_manifest.toml'),
           '--out', str(result)]
    if args.browser_shot:
        cmd.extend(['--browser-shot', str(args.browser_shot)])
    subprocess.run(cmd, check=True)
    result.write_text(seal(specialize(result.read_text(encoding='utf-8'))), encoding='utf-8', newline='\n')
    print(f'Sealed P-08 packet in {result} ({result.stat().st_size} bytes)')
