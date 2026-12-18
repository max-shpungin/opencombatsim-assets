"""Build the offline seat review with installed views and a full-aft B-8.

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
# Share the compact instrument review CSS with the adjacent B-8 station.
sys.dont_write_bytecode = True
sys.path.insert(0,str(HERE.parent/'p10b_f5e_b8_flight_stick_boot'))
from build_p10b_review import STYLE

# Eye-relative Blender mm. Target, offset and vertical field of view.
VIEWS = {
    'hero': ('Overview', [0,-20,-385], [-848,1370,586], 42),
    'front': ('Front', [0,-30,-352], [0,1580,308], 41),
    'side': ('Profile', [0,0,-350], [1522,81,179], 42),
    'rear': ('Rear', [0,-105,-355], [617,-1498,248], 40),
    'base': ('Underside', [0,0,-735], [-410,518,-835], 39),
    'seam': ('Topstitch', [49,-117,78], [74,133,46], 30),
    'piercers': ('Piercers', [-4,-207,111], [-128,161,121], 35),
    'blade': ('Blade foot', [50,-205,113], [104,46,66], 33),
    'head': ('Headrest', [0,-170,-18], [-244,580,115], 39),
    'warning': ('Canister', [-175,-189,-61], [-386,154,99], 44),
    'port': ('Port rear', [-120,-228,-92], [-366,-283,200], 46),
    'plate': ('Data plate', [0,-231,-21], [-133,-408,146], 43),
    'gun': ('Drogue gun', [163,-192,-96], [249,94,54], 32),
    'hoses': ('Anti-G', [-163,-94,-293], [-310,197,64], 37),
    'dual': ('Dual manifold', [-173,-150,-301], [178,153,29], 44),
    'oxygen': ('Oxygen', [167,-48,-418], [389,540,134], 44),
    'upper': ('Oxygen inlet', [174,-137,-247], [116,181,112], 34),
    'socket': ('Disconnect', [161,36,-639], [-117,147,111], 38),
    'bracket': ('Supply elbow', [170,35,-668], [-134,118,21], 37),
    'clamps': ('Clamps', [167,-67,-403], [235,54,8], 46),
    'adel': ('Clamp bolt', [173,-121,-372], [96,33,28], 35),
    'back': ('Rivets', [85,-160,-356], [124,359,0], 48),
    'koch': ('Koch fitting', [93,-126,-449], [84,184,40], 36),
    'fold': ('Koch loops', [94,-123,-447], [-147,97,2], 45),
    'slide': ('Thumb slide', [94,-114,-444], [47,93,27], 30),
    'lumbar': ('Lumbar seam', [16,-71,-609], [-23,75,112], 38),
    'pan': ('Cushion', [0,95,-749], [64,202,588], 45),
    'weave': ('Piping', [-125,238,-741], [63,138,96], 32),
    'lap': ('Lap belt', [0,96,-739], [-81,-121,247], 37),
    'flap': ('Lift flap', [0,112,-722], [-22,-41,78], 32),
    'return': ('Lap seam', [-73,112,-732], [79,-68,43], 31),
    'anchor': ('Hip anchor', [-170,112,-719], [123,110,103], 35),
    'crown': ('Seat pan', [0,149,-749], [-139,216,166], 42),
    'tangs': ('Link tangs', [0,74,-735], [57,60,145], 30),
    'arm': ('Elbow pad', [-219,-14,-580], [-269,188,295], 46),
    'cap': ('Armrest tip', [-220,79,-629], [-140,75,58], 33),
    'left': ('Harness lock', [-219,265,-647], [43,-68,152], 35),
    'right': ('Seat switch', [219,266,-647], [-28,-70,147], 35),
    'trough': ('Grip pocket', [219,181,-660], [-62,114,211], 34),
    'handle': ('Handgrip', [-220,161,-608], [-273,140,153], 37),
    'trigger': ('Trigger', [220,161,-607], [244,141,68], 35),
    'installed': ('In tub', [0,-26,-286], [0,550,1070], 56),
    'pilot': ('Pilot view', [0,397,-355], [0,-513,885], 56),
    'notch': ('Full aft', [0,228,-766], [-135,-160,510], 44),
}

CAMERA = """
    const [,focus,offset,fov] = poses[preset];
    const frame = ([x,y,z]) => [x/1000,z/1000,-y/1000];
    state.target = frame(focus);
    const d = frame(offset);
    state.orbitDist = Math.hypot(...d);
    state.orbitPitch = Math.asin(d[1]/state.orbitDist);
    state.orbitYaw = Math.atan2(d[0],d[2]);
    state.lens = fov;
    state.installed = ["installed","notch","pilot"].includes(preset);
    if (state.installed) {
      if (!context.length) {
        for (const data of PAYLOAD.context) context.push(buildGlSceneFromLod(data));
      }
      state.controlValues.front_stick_pitch_roll = preset==="notch" ? 1 : .5;
      for (const layer of context) updateSceneWorldMatrices(layer);
    }
"""

MOTION = """
          const f = kind==="toggle_3pos" ? (val-1)*.5 :
                    (kind==="toggle_2pos" || cid==="front_stick_pitch_roll") ? val-.5 : val;
          q = quatMul(q,quatFromAxisAngle(axis,f*rangeDeg*Math.PI/180));
        }

"""
HEAD = """
        const [caption, labels] = {
          ejection_handgrip_l:["Left handgrip",["Stowed","Raised"]],
          ejection_handgrip_r:["Right handgrip",["Stowed","Raised"]],
          firing_trigger_l:["Left trigger",["Rest","Squeeze"]],
          firing_trigger_r:["Right trigger",["Rest","Squeeze"]],
          shoulder_harness_lock:["Shoulder harness",["Lock","Auto"]],
          seat_adjust:["Seat adjustment",["Up","Hold","Down"]]
        }[ctrl.control_id.slice(6)];
        head.title = ctrl.control_id;
        head.innerHTML = '<span class="ctrl-id">'+caption+'</span>';
"""
BUTTONS = """
        const bank = document.createElement("div");
        bank.className = "ctrl-pills";
        labels.forEach((label,i) => {
          const button = document.createElement("button");
          button.type = "button";
          button.textContent = label;
          button.className = "pill"+(state.controlValues[ctrl.control_id]===i ? " active":"");
          button.onclick = () => {
            const cid = ctrl.control_id;
            if (cid.includes("firing_trigger") && i)
              state.controlValues[cid.replace("firing_trigger","ejection_handgrip")] = 1;
            if (cid.includes("handgrip") && !i)
              state.controlValues[cid.replace("ejection_handgrip","firing_trigger")] = 0;
            selectControl(i);
            renderControlsPanel();
          };
          bank.appendChild(button);
        });
        row.appendChild(bank);
"""
# Orthographic depth from the light. Only the seat casts here, including
# its nested movable hardware. A small PCF kernel smooths sub-texel edges.
SHADOW = """
  const depth = gl.createTexture(), shadow = gl.createFramebuffer();
  gl.bindTexture(gl.TEXTURE_2D,depth);
  gl.texStorage2D(gl.TEXTURE_2D,1,gl.DEPTH_COMPONENT24,2048,2048);
  for (const pname of [gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER])
    gl.texParameteri(gl.TEXTURE_2D,pname,gl.LINEAR);
  for (const pname of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])
    gl.texParameteri(gl.TEXTURE_2D,pname,gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_COMPARE_MODE,gl.COMPARE_REF_TO_TEXTURE);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_COMPARE_FUNC,gl.LEQUAL);
  gl.bindFramebuffer(gl.FRAMEBUFFER,shadow);
  gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.TEXTURE_2D,depth,0);
  gl.drawBuffers([gl.NONE]);
  gl.readBuffer(gl.NONE);
  if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)
    throw Error("Seat depth buffer unavailable");
  gl.bindFramebuffer(gl.FRAMEBUFFER,null);
  function cast(sc,sun,w,h) {
    const at=[0,-.35,0];
    const dir=mat4LookAt(at.map((v,i)=>v+sun[i]),at,[0,1,0]);
    const proj=new Float32Array([1.6,0,0,0, 0,1.6,0,0, 0,0,-.8,0, 0,0,-.8*Math.hypot(...sun),1]);
    const clip=mat4Mul(proj,dir);
    gl.bindFramebuffer(gl.FRAMEBUFFER,shadow);
    gl.viewport(0,0,2048,2048);
    gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.useProgram(gridProg);
    gl.uniformMatrix4fv(gl.getUniformLocation(gridProg,"u_proj"),false,clip);
    gl.enable(gl.POLYGON_OFFSET_FILL);
    gl.polygonOffset(1.5,2);
    for (const node of sc.nodes) {
      if(node.mesh<0) continue;
      gl.uniformMatrix4fv(gl.getUniformLocation(gridProg,"u_view"),false,node.worldMat);
      for(const part of sc.meshes[node.mesh]) {
        gl.bindVertexArray(part.vao);
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,part.ebo);
        gl.drawElements(gl.TRIANGLES,part.indexCount,gl.UNSIGNED_INT,0);
      }
    }
    gl.disable(gl.POLYGON_OFFSET_FILL);
    gl.bindFramebuffer(gl.FRAMEBUFFER,null);
    gl.viewport(0,0,w,h);
    gl.activeTexture(gl.TEXTURE4);
    gl.bindTexture(gl.TEXTURE_2D,depth);
    gl.useProgram(pbrProg);
    gl.uniform1i(gl.getUniformLocation(pbrProg,"u_shadow"),4);
    gl.uniformMatrix4fv(gl.getUniformLocation(pbrProg,"u_clip"),false,clip);
  }
"""
LIGHT = """
    vec3 uvz = (u_clip*vec4(v_world_pos,1.)).xyz*.5+.5;
    float vis = 1.;
    if(all(greaterThan(uvz,vec3(0.))) && all(lessThan(uvz,vec3(1.)))) {
      uvz.z -= .00024;
      vis = 0.;
      for(int x=-1;x<=1;x++) for(int y=-1;y<=1;y++)
        vis += texture(u_shadow,uvz+vec3(float(x),float(y),0.)/1620.)/9.;
    }
    float key = mix(.075,1.,vis);
    direct *= key;
    amb *= .81+.19*vis;
    vec3 R = reflect(-V,N);
    float blur = .07+.57*rough*rough;
    float strip = exp(-pow(abs(R.x+.67)/blur,2.))*smoothstep(-.2,.84,R.z);
    float fill = exp(-pow(abs(R.z+.57)/blur,2.))*smoothstep(-.45,.7,R.x);
    vec3 softbox = (vec3(.84,.91,1.)*strip+vec3(1.,.92,.79)*fill+max(0.,R.y-.47))
                 * F0 * pow(1.-rough,2.) * 2.4;
    vec3 col = (direct + amb + envSpec*.54 + softbox + vec3(.09,.13,.18)*fresnelRim)*ao + emis;
    col = col / (col + vec3(.61));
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
            raise ValueError('Expected one template match near '+old[:80])
        html = html.replace(old,new)

    def span(start,end,content):
        at = html.index(start)
        change(html[at:html.index(end,at)],content)

    neighbors = []
    for prefix in ('p08_','p09_','p10a_','p10b_'):
        path, = HERE.parent.glob(prefix+'*/*.glb')
        neighbors.append(dict(label=prefix,level=0,b64=base64.b64encode(path.read_bytes()).decode()))
    change('  function applyCameraPreset(preset)', '  const context = [];\n  function applyCameraPreset(preset)')
    span('<button type="button" class="pill active" data-cam=', '</div>', ''.join(
        f'<button type="button" class="pill" data-cam="{k}">{v[0]}</button>' for k,v in VIEWS.items()))
    span('    const setEyeLook =','    document.querySelectorAll("#grp-camera',
         '    const poses = '+json.dumps(VIEWS)+';'+CAMERA)
    span('    const fovDeg =','    const proj =',"""
    // Keep the cockpit lens fixed and limit widening in tall detail panes.
    const aspectScale = Math.min(1.22,Math.max(1,1.15*h/w));
    const fovDeg = state.installed ? state.lens :
      360/Math.PI*Math.atan(Math.tan(state.lens*Math.PI/360)*aspectScale);
    const zNear = .0015;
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
    change('else gl.clearColor(0.035, 0.055, 0.08, 1.0);','else gl.clearColor(.235,.281,.326,1);')
    change('sunDir: [0.46, 0.84, 0.32], sunCol: [1.35, 1.30, 1.20]',
           'sunDir: [-.67,.84,-.57], sunCol: [2.8,2.62,2.37]')
    change('  function drawFrame() {',SHADOW+'  function drawFrame() {')
    change('    const light = lightingParams();','    const light = lightingParams(); cast(sc,light.sunDir,w,h);')
    change('  uniform sampler2D u_base_tex;', '''
  uniform sampler2D u_base_tex;
  uniform highp sampler2DShadow u_shadow;
  uniform mat4 u_clip;''')
    span('    vec3 col = direct + amb','    col = pow(max(col',LIGHT)
    span('          if (kind === "momentary") {','        if (nd.motion',MOTION)
    change('>Interactive ocs_control_id<','>Seat controls<')
    change('Left-Drag: Orbit · Right-Drag: Pan · Wheel: Zoom · WASD: Fly · Q/E: Turn · C/V: Look Up/Down · Z/X: Up/Down · Shift/Alt: Speed',
           'Free-Fly ON · WASD move · QE turn · CV look · ZX rise / descend · Shift / Alt speed · Drag orbit · Right drag pan · Wheel zoom')
    change('  function defaultControlValue(ctrl) {','  function defaultControlValue(ctrl) {\n    if(ctrl.control_id.includes("handgrip")) return 0;')
    span('        const axisTxt =','        row.appendChild(head);',HEAD)
    span('        if (ctrl.control_kind === "axis_lever"','        host.appendChild(row);',BUTTONS)
    change('Snap -> Slot A','Save PNG')
    span('    state.slotAImg = canvas.toDataURL','  }\n  document.getElementById("btn-snap-slot-a")',"""
    const file = document.createElement("a");
    file.href = canvas.toDataURL("image/png");
    file.download = "Northrop-"+state.camPreset+".png";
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
    out.write_text(html,encoding='utf8',newline='\n')
    print('Sealed seat review',out.stat().st_size,'bytes')


if __name__=='__main__':
    build()
