"""Build the B-8 owner packet with macro lenses and optional cockpit context.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BUILDER = HERE.parents[1]/'tools/asset_review/build_review_packet.py'

# Blender mm, target, eye relative to target, vertical FOV in degrees
CAMERAS = {
    'hero': ('Assembly', [0,281,-645], [-385,-589,210], 42),
    'grip': ('Grip', [-1,275,-523], [-228,-167,86], 40),
    'profile': ('B-8 profile', [-5,282,-526], [-181,-211,73], 40),
    'crown': ('Crown', [-4,292,-458], [-52,-86,83], 31),
    'fore': ('Forward', [1,299,-457], [49,110,49], 32),
    'cheek': ('Left cheek', [-7,286,-484], [-145,-89,66], 39),
    'hat': ('Trim profile', [4,290,-449], [94,-14,17], 29),
    'spine': ('Spine', [0,269,-522], [24,-269,34], 43),
    'trigger': ('Trigger', [0,308,-495], [20,123,-11], 28),
    'throat': ('Chin', [0,305,-496], [120,37,-3], 30),
    'palm': ('Palm', [11,278,-536], [205,-102,44], 40),
    'rocker': ('Search', [-24,298,-518], [-54,31,15], 23),
    'socket': ('Bezel', [-24,298,-518], [-35,-22,43], 27),
    'stem': ('Stem', [-24,298,-518], [-55,-5,1], 23),
    'fairing': ('Pod underside', [-18,291,-535], [-71,52,-48], 31),
    'taper': ('Pod profile', [-20,293,-537], [-84,-10,-21], 32),
    'pivot': ('Hinge', [0,313,-480], [54,28,-10], 24),
    'heel': ('Heel', [9,269,-582], [61,-94,18], 27),
    'clevis': ('Clevis', [4,284,-619], [65,36,5], 24),
    'case': ('Switch case', [0,283,-621], [31,55,-30], 23),
    'adapter': ('Adapter band', [14,265,-622], [34,-40,11], 22),
    'drive': ('Cuff band', [20,295,-725], [34,-40,10], 22),
    'nws': ('Steering', [11,289,-571], [43,53,3], 23),
    'base': ('Shaft', [0,279,-638], [161,128,8], 55),
    'paddle': ('Cutoff', [3,288,-600], [31,118,2], 35),
    'boot': ('Boot', [0,288,-788], [162,-315,159], 39),
    'corner': ('Floor seam', [59,203,-845], [47,-65,13], 27),
    'screw': ('Fastener', [71,205,-846], [19,-22,22], 21),
    'cuff': ('Cuff', [0,295,-729], [84,-87,30], 29),
    'zip': ('Zipper', [1,261,-750], [33,-101,49], 29),
    'detail': ('Checkering', [17,272,-562], [56,-8,4], 26),
    'pull': ('Pull tab', [0,260,-750], [-67,-60,38], 31),
    'cockpit': ('Cockpit', [0,418,-409], [-103,-572,422], 68),
    'installed': ('In tub', [0,293,-624], [-115,-397,249], 61),
}
STYLE = """
  #grp-camera {flex-basis:100%;flex-wrap:wrap;border:0}
  #grp-camera button.pill {padding:4px 7px}
  #grp-lod,[data-tab=audio],[data-tab=compare],.ctrl-heading+.empty {display:none}
  .tab-bar {grid-template-columns:1fr 1fr}
  .viewport-help {max-width:92%;white-space:normal;line-height:1.6}
  .ctrl-id {font:600 14px var(--font-sans)}
  .ctrl-meta {font-size:11px}
  .ctrl-row {border-radius:8px;padding:11px 13px}
  .ctrl-head {flex-wrap:wrap}
  .ctrl-slider {accent-color:var(--emerald-bright)}
  .kv-v,#meta-copyright {overflow-wrap:anywhere}
  .toolbar {gap:8px}
  .tool-group {flex-wrap:wrap}
  button:focus-visible,input:focus-visible {outline:2px solid var(--amber-bright)}
  @media(max-width:1030px) {
    .header-meta,.viewport-help,.tool-label,#hud-metrics,#ftr-build {display:none}
    .toolbar {gap:4px;padding:5px}
    button.pill {font-size:10px;padding:4px}
    .tool-group {border:0;padding:0}
  }
  @media(max-width:800px) {
    .workspace {grid-template-columns:minmax(0,1fr);grid-template-rows:62% 38%}
    .viewport-hud {display:none}
  }
"""
LOOK = """
    const [,focus,offset,lens] = poses[preset];
    const frame = ([x,y,z]) => [x/1000,z/1000,-y/1000];
    state.target = frame(focus);
    const d = frame(offset);
    state.orbitDist = Math.hypot(...d);
    state.orbitPitch = Math.asin(d[1]/state.orbitDist);
    state.orbitYaw = Math.atan2(d[0],d[2]);
    state.lens = lens;
    state.installed = ["cockpit","installed"].includes(preset);
    if (state.installed && !context.length) {
      for (const item of PAYLOAD.context) context.push(buildGlSceneFromLod(item));
    }
"""
LABELS = """
        const id = ctrl.control_id.slice(6);
        const [caption, travel] = {
          stick_pitch_roll:["Stick pitch","Forward · Aft"],
          stick_roll:["Stick roll","Left · Right"],
          trim_pitch:["Pitch trim","Forward · Aft"],
          trim_roll:["Roll trim","Left · Right"],
          radar_search:["Dogfight / search","Forward · Aft"],
          stick_trigger:["Trigger","Two stages"],
          weapon_release:["Weapon release","2.6 mm"],
          pitch_damper_cutoff:["Pitch damper cutoff","6°"],
          nosewheel_steering:["Nosewheel steering","1.5 mm"]
        }[id];
        head.title = ctrl.control_id;
        head.innerHTML = '<span class="ctrl-id">'+caption+'</span><span class="ctrl-meta">'+travel+'</span>';
"""
# Emit all controls in a common normalized space, except the template's
# three-position switch, whose UI uses the integer indices 0, 1 and 2.
MOTION = """
          if (nd.extras.ocs_travel_m) {
            t = t.map((c,i) => c + val*nd.extras.ocs_travel_m[i]);
          } else {
            const u = kind==="momentary" ? val : kind==="toggle_3pos" ? (val-1)/2 : val-.5;
            q = quatMul(q,quatFromAxisAngle(axis,u*rangeDeg*Math.PI/180));
          }
        }

"""
# Two long soft sources reflected by the phenolic grip. Tangent relief
# and roughness are sampled in the shared viewer before evaluating the lobes.
LIGHT = """
    vec3 R = reflect(-V,N);
    float spread = .022 + .44*rough*rough;
    float strip = exp(-pow(abs(R.x+.62)/spread,2.0))*smoothstep(.15,.8,R.z);
    float fill = exp(-pow(abs(R.z+.52)/(spread*1.6),2.0))*smoothstep(.28,.78,R.x);
    float top = max(0.,R.y-.52);
    vec3 bounce = (vec3(.83,.91,1.)*strip+vec3(1.,.89,.78)*fill+top*1.25)
        * F0 * pow(1.-rough,2.0) * 3.6;
    vec3 col = (direct + amb + envSpec*.55 + bounce + vec3(.09,.13,.18)*fresnelRim)*ao + emis;
    col = col / (col + vec3(.56));
"""


def build():
    out = HERE/'review_packet.html'
    scratch = HERE/'_renders'
    scratch.mkdir(exist_ok=True)
    temp = scratch/'base.html'
    subprocess.run([sys.executable,str(BUILDER),'--manifest',str(HERE/'asset_manifest.toml'),
                    '--out',str(temp)],check=True)
    html = temp.read_text(encoding='utf8')

    def change(old,new):
        nonlocal html
        if html.count(old)!=1:
            raise ValueError('Unexpected viewer template near '+old[:80])
        html = html.replace(old,new)

    def span(start,end,content):
        first = html.index(start)
        change(html[first:html.index(end,first)],content)

    # Keep the four original GLBs separate. Only the B-8 contributes controls,
    # asset information or geometry counts. Decode the others on first use.
    neighbors = []
    for prefix in ('p08_', 'p09_', 'p10a_'):
        path, = HERE.parent.glob(prefix+'*/*.glb')
        neighbors.append(dict(label=prefix,level=0,b64=base64.b64encode(path.read_bytes()).decode()))
    change('  function applyCameraPreset(preset)', '  const context = [];\n  function applyCameraPreset(preset)')
    span('<button type="button" class="pill active" data-cam=', '</div>', ''.join(
        f'<button type="button" class="pill" data-cam="{k}">{v[0]}</button>' for k,v in CAMERAS.items()))
    span('    const setEyeLook =','    document.querySelectorAll("#grp-camera',
         '    const poses = '+json.dumps(CAMERAS)+';'+LOOK)
    span('    const fovDeg =','    const proj =',"""
    const fovDeg = 360/Math.PI*Math.atan(Math.tan(state.lens*Math.PI/360)*Math.max(1,1.1*h/w));
    const zNear = .001;
""")
    change('zNear, 200.0','zNear, 10.0')
    change('const drawPass = (opaquePass)', 'const drawPass = (sc,opaquePass)')
    change('    drawPass(true);\n    drawPass(false);', '''
    const visible = state.installed ? [sc,...context] : [sc];
    for (const layer of visible) drawPass(layer,true);
    for (const layer of visible) drawPass(layer,false);''')
    change('opaquePass === m.alphaBlend','opaquePass === Boolean(m.alphaBlend)')
    change('gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);',
           'gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA,gl.ZERO,gl.ONE);')
    change('gl.uniform1f(locHi, isSel);','gl.uniform1f(locHi, state.shadeMode==="wire" ? isSel : 0);')
    change('    if (!tiger) gl.drawArrays(gl.LINES, 0, gridVerts.length / 3);','')
    change('else gl.clearColor(0.035, 0.055, 0.08, 1.0);','else gl.clearColor(.27,.315,.355,1);')
    change('sunDir: [0.46, 0.84, 0.32], sunCol: [1.35, 1.30, 1.20]',
           'sunDir: [-.58,.78,.31], sunCol: [2.45,2.33,2.19]')
    change('sunDir: [0.88, 0.24, -0.42]', 'sunDir: [.63,.73,-.37]')
    span('    vec3 col = direct + amb','    col = pow(max(col',LIGHT)
    span('          if (kind === "momentary") {','        if (nd.motion',MOTION)
    change('>Interactive ocs_control_id<','>B-8 controls<')
    change('Left-Drag: Orbit · Right-Drag: Pan · Wheel: Zoom · WASD: Fly · Q/E: Turn · C/V: Look Up/Down · Z/X: Up/Down · Shift/Alt: Speed',
           'Drag to orbit · Right drag to pan · Wheel to zoom · WASD fly · QE turn · CV look · ZX rise / descend · Shift / Alt change speed')
    change('    const visibleControls = PAYLOAD.controls.filter(controlFilterMatches);', """
    const order = ["stick_pitch_roll","stick_roll","trim_pitch","trim_roll","weapon_release",
                   "stick_trigger","radar_search","nosewheel_steering","pitch_damper_cutoff"];
    const rank = c => order.indexOf(c.control_id.slice(6));
    const visibleControls = PAYLOAD.controls.filter(controlFilterMatches).sort((a,b)=>rank(a)-rank(b));""")
    span('        const axisTxt =','        row.appendChild(head);',LABELS)
    change('sl.max = "100";','sl.max = "100"; sl.setAttribute("aria-label",caption);')
    change('["POS 0", "POS 1", "POS 2"]','["DM", "Resume search", "DG"]')
    span('          const b = document.createElement("button");\n          b.type = "button";\n          b.className = "pill amber";',
         '        } else {\n          const pills',"""
          const labels = id==="stick_trigger" ? ["Rest","Stage 1","Stage 2"] : ["Rest","Press"];
          const bank = document.createElement("div");
          bank.className = "ctrl-pills";
          labels.forEach((label,i) => {
            const b = document.createElement("button");
            const value = i/(labels.length-1);
            b.type = "button";
            b.textContent = label;
            b.className = "pill"+(state.controlValues[ctrl.control_id]===value ? " active":"");
            b.onclick = () => {
              for(const other of bank.children) other.classList.toggle("active",other===b);
              selectControl(value);
            };
            bank.appendChild(b);
          });
          row.appendChild(bank);
""")
    change('Snap -> Slot A','Save PNG')
    span('    state.slotAImg = canvas.toDataURL','  }\n  document.getElementById("btn-snap-slot-a")',"""
    const file = document.createElement("a");
    file.href = canvas.toDataURL("image/png");
    file.download = "B8-"+state.camPreset+".png";
    file.click();
""")
    change('</style>',STYLE+'</style>')
    for tag in ('script','style'):
        source = html.split('<'+tag+'>')[1].split('</'+tag+'>')[0]
        digest = base64.b64encode(hashlib.sha256(source.encode()).digest()).decode()
        html = re.sub(tag+"-src 'sha256-[^']+'",tag+"-src 'sha256-"+digest+"'",html)
    change('id="ocs-review-payload" type="application/json">{',
           'id="ocs-review-payload" type="application/json">{"context":'+json.dumps(neighbors)+',')
    assert not re.search(r'<select|unsafe-inline|(?:href|src)="https?:',html,re.I)
    assert len(html.encode())<=20_000_000
    sealed = scratch/'sealed.html'
    sealed.write_text(html,encoding='utf8',newline='\n')
    sealed.replace(out)
    print('Sealed B-8 review',out.stat().st_size,'bytes')


if __name__=='__main__':
    build()
