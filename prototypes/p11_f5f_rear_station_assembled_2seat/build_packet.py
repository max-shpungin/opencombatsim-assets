"""Wrap the shared offline reviewer with matched F-2 views and linked controls.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import base64
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from PIL import Image, ImageStat

sys.dont_write_bytecode = True
from views import VIEWS, PAIRS, PANEL_DETAILS, INSTRUMENTS, ENCLOSURE, POLISH, VR_DETAILS
from views import lean_views, enclosure_views
HERE = Path(__file__).resolve().parent
OUT = HERE/'_renders'
ROOT = HERE.parents[1]
TARGET = HERE/'review_packet.html'
BUILDER = ROOT/'tools/asset_review/build_review_packet.py'


def evidence():
    report = json.loads((OUT/'editor.json').read_bytes())
    log = (OUT/'ue.log').read_text('utf8',errors='replace')
    report['mesh_diagnostics'] = sorted(set(re.findall(
        r'LogStaticMesh: [A-Za-z]+: (SM_\S+ has (?:some nearly zero|degenerate tangent).*?)\r?\n',log)))
    assert report['sha256']==hashlib.sha256((HERE/'f5f_2seat.glb').read_bytes()).hexdigest()
    assert report['actors']==report['source_nodes']+1
    assert len(report['bindings'])==len({v['ocs_control_id'] for v in report['bindings'].values()})
    assert report['engine'].startswith('5.9') and not report['errors'], report['errors'][:4]
    assert 'OCS_HUD' in report['combiner_materials'].values()
    assert len(report['normal_maps'])==7
    assert all(m['flip_green'] and not m['srgb'] for m in report['normal_maps'].values())
    for key,eye in [('Shell_Front',[0,0,0]),('Shell_Rear',[-143,0,13])]:
        assert all(abs(a-b)<.001 for a,b in zip(report['design_eye_uu'][key],eye))
    pairs = {}
    report['captures'] = {}
    report['panel_details'] = {}
    for key in PAIRS+PANEL_DETAILS:
        group = 'captures' if key in PAIRS else 'panel_details'
        row = report[group][key] = dict(view=VIEWS[key])
        for engine in ('web','ue'):
            path = OUT/f'{engine}_{key}.png'
            im = Image.open(path).convert('RGB')
            assert im.size==(1200,800) and ImageStat.Stat(im.convert('L')).stddev[0]>5
            png = path.read_bytes()
            if key in PAIRS:
                pairs.setdefault(key,[]).append('data:image/png;base64,'+base64.b64encode(png).decode())
            row[engine] = dict(png_sha256=hashlib.sha256(png).hexdigest())
            if engine=='ue' and key in ('pilot','wso'):
                # Both design eyes frame the mirror glass near the upper
                # corners. Sample inside the reflective faces, away from rims.
                gray = im.convert('L')
                mirrors = [round(ImageStat.Stat(gray.crop((x,45,x+32,105))).mean[0],2)
                           for x in (14,1154)]
                row[engine]['mirror_luminance'] = mirrors
                assert min(mirrors)>65,(key,mirrors)
            if key=='groove':
                gray = im.convert('L')
                high,low = [round(ImageStat.Stat(gray.crop((586,y,614,y+6))).mean[0],2)
                            for y in (410,425)]
                row[engine].update(upper=high,lower=low)
                assert low-high>10,(engine,high,low)
    report['mirror_sampling'] = dict(left_x=14,right_x=1154,y=45,width=32,height=60)
    report['groove_sampling'] = dict(x=586,width=28,height=6,upper_y=410,lower_y=425)
    report['key_light_direction_gltf'] = [0.46,0.84,0.32]
    report['capture_format'] = 'Original 1200 x 800 PNG pairs embedded in the offline packet'
    report['concavity'] = 'Both lower inner edges brighter than upper edges under the same key. See groove luminance.'
    report['control_count'] = len(report['bindings'])
    report['verified_fields'] = report['interaction_fields']
    assert report['verified_fields']>=4*report['control_count']
    mechanism_count = len(report['instrument_sha256'])
    assert report['instrument_sha256'].keys()==report['instrument_seats'].keys()
    assert set(report['instrument_seats'].values())=={0,1}
    panel = json.loads((OUT/'instrument_clearance.json').read_bytes())
    checked = json.loads((OUT/'instruments.json').read_bytes())
    assert panel['sha256']==checked['sha256']==report['sha256']
    assert checked['controls']==report['control_count']
    assert checked['mechanisms']==mechanism_count>=175
    assert not panel['errors'] and sum(panel['poses'].values())==panel['total']>=34941
    assert sum(panel['door_press'].values())>=4028
    assert sum(r['poses'] for r in panel['standby'].values())>=154
    assert len(panel['range_flags'])==2 and len(checked['nav'])==6
    assert len(checked['gains'])>=16 and len(checked['pitch'])==6
    assert checked['lamps']>=110 and len(checked['indexers'])==12
    assert len(checked['oxygen'])==32
    assert checked['selection'].keys()==checked['nestedSurfaces'].keys()
    assert len(checked['selection'])>=23 and min(q['pixels'] for q in checked['selection'].values())>0
    assert len(panel['sightlines'])==10
    assert all(r['rays']>0 and not r['hidden'] for r in panel['sightlines'].values())
    report['instrument_audit'] = dict(
        mappings=mechanism_count,poses=panel['total'],assemblies=len(panel['poses']),
        coupled_chart_cases=sum(panel['door_press'].values()),nested_axes=panel['linked'],
        channels=len(checked['signals']),lights=checked['lamps'],pushlights=checked['presses'],
        stops=checked['stops'],spring_returns=checked['returns'],aliases=checked['aliases'],
        signed_rotaries=checked['clockwise'],coaxial=checked['coaxial'],
        gain_controls=checked['gains'],pitch_trim=checked['pitch'],rails=panel['standby'],
        range_flags=panel['range_flags'],course_windows=checked['nav'],
        oxygen_marks=checked['oxygen'],sightlines=panel['sightlines'],selection=checked['selection'],
        actuations=checked['commands'],legacy_stops=checked['legacy'],indexers=checked['indexers'])
    report['clearance'] = json.loads((OUT/'clearance.json').read_bytes())
    assert not report['clearance']['unintended'] and report['clearance']['total']>=2947
    eyes = json.loads((OUT/'eyes.json').read_bytes())
    geometry = json.loads((OUT/'geometry.json').read_bytes())
    assert eyes['sha256']==geometry['sha256']==report['sha256']
    report['exported_geometry'] = dict(**eyes['quality'],solid_corners_saved=geometry['welded'],
        single_sided_materials=geometry['closed_materials'],closed_primitives=len(geometry['closed']))
    report['binocular_samples'] = {name:eyes[name] for name in ('sight','crown_mm','pad_mm','turn','sweep')}
    report['binocular_samples']['horizon'] = {key:r['horizon'] for key,r in eyes['aperture'].items()}
    report['binocular_samples']['instructor_center'] = eyes['aperture']['1/0/0']['intervals_deg']
    report['binocular_samples']['method'] = (
        'Exported GLB in Blender millimetres. Per-eye samples for IPD 58/64/72 and neck 75/90. '
        '100 degree square near-plane pyramids, closed shell, first hit from datum. '
        'Stress tests include deliberate crossings. No tracked hardware measurements.')
    (HERE/'ue5_import_report.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
    return pairs


MOTION = """
          const id = cid.replace(/^(front|rear)_/, "");
          const local = /^(stick_|trim_|radar_search|weapon_release|pitch_damper_cutoff|nosewheel_steering)/.test(id);
          const ai = (local ? "xyz" : "xzy").indexOf(axis);
          const sign = !local && axis==="y" ? -1 : 1;
          if (nd.extras.ocs_alias_of) {
            // Only the concentric child applies the common shaft's motion.
          } else if (nd.gate) {
            const i=nd.stops.indexOf(nearest(nd.stops,val));
            q=quatMul(q,quatFromAxisAngle("xyz"[ai],nd.gate[i]*radian));
          } else if (nd.degrees) {
            const index=nd.stops.indexOf(nearest(nd.stops,val));
            const delta=nd.degrees[index]-nd.extras.ocs_pointer_deg;
            q=quatMul(q,quatFromAxisAngle("xyz"[ai],-delta*radian));
          } else if (nd.extras.ocs_pull_mm) {
            const frame = mat4FromTRS([0,0,0],q,[1,1,1]);
            for(let j=0;j<3;++j)t[j]+=frame[4+j]*val*nd.extras.ocs_pull_mm*.001;
          } else if (nd.extras.ocs_travel_m) {
            t = t.map((v,i)=>v+val*nd.extras.ocs_travel_m[i]);
          } else if (id==="flap_thumb_switch") {
            t[2] -= (val-1)*.0042;
            t[1] -= (val-1)*.00122;
          } else if (kind==="momentary" && nd.extras.ocs_travel_mm) {
            const frame = mat4FromTRS([0,0,0],q,[1,1,1]);
            for(let j=0;j<3;++j) t[j] += frame[ai*4+j]*sign*val*nd.extras.ocs_travel_mm*.001;
          } else if (kind!=="indicator_lamp") {
            let f = val-(nd.extras.ocs_shape_rest??.5);
            if (kind==="guard" || kind==="momentary" ||
                /^(tandem_canopy|canopy_lever|toe_brake|ejection_handgrip|firing_trigger)/.test(id)) f=val;
            else if (id==="gear_handle") f=-val;
            else if (nd.extras.ocs_direction) f*=nd.extras.ocs_direction;
            else if (/^(throttle_[lr]$|flap_lever|radar_tdc_slew_cap|uhf_function|uhf_freq_mode|tacan_mode|radar_range|radar_mode|ale40_|external_stores)/.test(id)
                    || (kind==="toggle_2pos" && axis==="x")) f*=-1;
            q=quatMul(q,quatFromAxisAngle("xyz"[ai],sign*f*rangeDeg*Math.PI/180));
          }
        }
        if(nd.instrument)q=positionInstrument(nd,t,q);

"""
CHECK_TRAVEL = """
  // Exercise the actual hierarchy before the first frame. Local witnesses
  // are in metres. World X is right, Y is up, and Z points aft.
  function checkStroke(id, tip, axis, minTravel, target=1) {
    const sc = activeScene();
    const node = sc.nodes.find(n => n.extras?.ocs_control_id === id);
    const rest = state.controlValues[id];
    const start = transformPoint(node.worldMat, tip)[axis];
    state.controlValues[id] = target;
    updateSceneWorldMatrices(sc);
    const delta = transformPoint(node.worldMat, tip)[axis] - start;
    state.controlValues[id] = rest;
    updateSceneWorldMatrices(sc);
    if (!(delta / minTravel >= 1)) throw Error("Unexpected stroke for " + id);
  }
  for (const seat of ["front_", "rear_"]) {
    const panel = seat === "front_" ? "" : seat;
    checkStroke(seat+"stick_pitch_roll", [0,.265,0], 2, -.045, 0);
    checkStroke(seat+"stick_roll", [0,.265,0], 0, .05);
    for(const side of ["l","r"]) {
      checkStroke(seat+"throttle_"+side, [0,.09,0], 2, -.04);
      checkStroke(seat+"rudder_pedal_"+side,[0,.078,0],2,-.020);
      checkStroke(seat+"toe_brake_"+side,[0,.148,-.020],2,-.030);
      checkStroke(panel+"fuel_shutoff_"+side+"_guard", [0,.018,.04], 1, .06);
    }
    checkStroke(panel+"drag_chute_handle", [0,0,.04], 2, .011);
    checkStroke(panel+"gear_handle", [0,-.03,.055], 1, .04);
  }
  checkStroke("rear_comm_nav_override_guard", [0,.018,.04], 1, .06);
  checkStroke("tandem_canopy", [0,.4,-2.36], 1, 1.3);
"""
LOOK = """
    const [,a,b] = views[preset];
    const point = ([x,y,z])=>[x*.001,z*.001,-y*.001];
    const eye = point(a);
    state.target = point(b);
    const d = eye.map((v,i)=>v-state.target[i]);
    state.orbitDist = Math.hypot(...d);
    state.orbitPitch = Math.asin(d[1]/state.orbitDist);
    state.orbitYaw = Math.atan2(d[0],d[2]);
"""
STYLE = """
  .app {grid-template-columns:minmax(0,1fr)}
  .app * {scrollbar-color:#3d5367 #0d141c;scrollbar-width:thin}
  .toolbar {max-height:46%;overflow:auto;flex-shrink:0}
  .tool-group {min-width:0;max-width:100%}
  .viewport-hud {max-width:calc(42% - 18px);overflow-wrap:anywhere}
  .viewport-help {max-width:calc(58% - 18px);white-space:normal}
  #grp-camera,#camera-filter {flex-basis:100%;display:flex;gap:4px;flex-wrap:wrap;border:0;
    align-content:start;align-items:center;justify-content:flex-start}
  #grp-camera {max-height:clamp(78px,13vh,133px);overflow:auto;overscroll-behavior:contain}
  #grp-camera .pill,#camera-filter .pill {padding:4px 8px;font-size:11px}
  #grp-camera .pill[hidden] {display:none}
  #camera-filter input {width:170px;min-width:0;border-radius:5px;padding:4px 8px;
    color:inherit;background:#0c131b;border:1px solid #29394c;font:inherit;font-size:11px}
  #camera-filter span {font-size:11px;color:#95a9b9;margin-left:5px}
  .samples {margin-bottom:9px}
  .samples .ctrl-meta {margin-bottom:6px}
  #grp-lod,[data-tab=audio] {display:none}
  .tab-bar {grid-template-columns:1fr 1fr 1fr}
  .ctrl-id {font-size:12px;overflow-wrap:anywhere}
  .ctrl-row {padding:10px}
  .ctrl-head,.toolbar,.tool-group,.large-actions {flex-wrap:wrap}
  .ctrl-slider {accent-color:var(--emerald-bright)}
  .ctrl-meta {font-size:11px}
  .ctrl-id {max-width:100%;min-width:0;white-space:normal}
  .ctrl-meta {overflow-wrap:anywhere;white-space:normal}
  .ctrl-slider {width:100%;min-width:0}
  .ctrl-row, .ctrl-head, .ctrl-pills {min-width:0;max-width:100%}
  #pair img {object-fit:contain}
  @media(max-width:1080px) {
    .header-meta,.viewport-help,.tool-label,#hud-metrics,#ftr-build {display:none}
    #grp-camera {max-height:82px;overflow:auto}
    .toolbar {gap:5px;padding:5px}
    .tool-group {border:0;padding:0}
    .workspace {grid-template-columns:minmax(0,1fr) 320px;grid-template-rows:minmax(0,1fr)}
  }
  @media(max-width:960px) {
    .workspace {grid-template-columns:minmax(0,1fr);grid-template-rows:62% 38%}
    .viewport-hud {display:none}
    #grp-camera {max-height:56px}
    #camera-filter span {display:none}
  }
  @media(max-width:550px) {
    header {padding:0 8px}
    #hdr-class {display:none}
    .brand {gap:6px}
    .toolbar .pill,#grp-camera .pill,#camera-filter .pill {padding:4px 6px}
    #camera-filter input {width:100%}
    .app {grid-template-rows:40px minmax(0,1fr) 25px}
    .tab-body {padding:8px}
    #pair.split {grid-template-columns:1fr;grid-template-rows:1fr 1fr}
  }
"""


def build(pairs, cyan=False):
    subprocess.run([sys.executable,BUILDER,'--manifest',HERE/'asset_manifest.toml',
                    '--out',OUT/'template.html'],check=True)
    page = (OUT/'template.html').read_text('utf8')
    def change(a,b):
        nonlocal page
        assert a in page,a
        page = page.replace(a,b,1)

    def span(start,end,text):
        i = page.index(start)
        change(page[i:page.index(end,i)],text)

    # Keep all eight source PNGs intact. Compress only the GLB in transit.
    mesh = (HERE/'f5f_2seat.glb').read_bytes()
    contract = json.loads((OUT/'geometry.json').read_bytes())
    assert contract['sha256']==hashlib.sha256(mesh).hexdigest()
    change(base64.b64encode(mesh).decode(),base64.b64encode(gzip.compress(mesh,mtime=0)).decode())
    change('(() => {\n  "use strict";','(async () => {\n  "use strict";')
    change('function buildGlSceneFromLod(lodEntry)', 'async function buildGlSceneFromLod(lodEntry)')
    change('const bytes = b64ToBytes(lodEntry.b64);', '''const compressed = new Blob([b64ToBytes(lodEntry.b64)]);
    const stream = compressed.stream().pipeThrough(new DecompressionStream("gzip"));
    const bytes = new Uint8Array(await new Response(stream).arrayBuffer());''')
    change('state.scenes.push(buildGlSceneFromLod(lod))','state.scenes.push(await buildGlSceneFromLod(lod))')
    cameras = VIEWS
    if cyan:
        # Preserve the production clear colour and CSP in the owner packet.
        # The local sweep uses the same mesh, shaders and camera transforms.
        cameras = lean_views()
        # Reuse these exact brow and shoulder eye offsets in the separate
        # full-versus-culled test against the standard packet clear colour.
        (OUT/'enclosure_views.json').write_text(json.dumps(
            dict(sha256=contract['sha256'], poses=enclosure_views()),indent=2))
        page = re.sub(r'gl\.clearColor\([^)]+\);','gl.clearColor(0,1,1,1);',page)
    def category(key):
        if key in INSTRUMENTS:
            return 'Instruments'
        if key in ENCLOSURE or key.startswith('lean_'):
            return 'Enclosure'
        if key in VR_DETAILS:
            return 'VR'
        if key in POLISH:
            return 'Hardware'
        return 'Cockpit'
    buttons = ''.join(
        f'<button class="pill" data-cam="{key}" data-category="{category(key)}">{row[0]}</button>'
        for key,row in cameras.items())
    span('          <span class="tool-label">Cam','        </div>',buttons+'\n')
    change('</style>',STYLE+'</style>')
    change('  function applyCameraPreset', '  const views='+json.dumps(cameras)+';\n  function applyCameraPreset')
    span('    const setEyeLook =','    document.querySelectorAll("#grp-camera',LOOK)
    span('    const fovDeg =','    const proj =',
         '    const fovDeg=options.fov??views[state.camPreset][3], zNear=options.near??.003;\n')
    span('          if (kind === "momentary") {','        if (nd.motion',MOTION)
    span('  function defaultControlValue(ctrl) {','  for (const c of PAYLOAD.controls) {\n    state.controlValues',
         '  function defaultControlValue(ctrl) {return restPosition(ctrl)}\n')
    change('state.controlValues[ctrl.control_id] = val;', '''actuator(activeScene(),ctrl.control_id,val);
          updateWidgets(ctrl.control_id);''')
    change('    if (!tiger) gl.drawArrays(gl.LINES, 0, gridVerts.length / 3);\n','')
    change('1.35, 1.30, 1.20','1.96, 1.89, 1.76')
    change('0.36, 0.48, 0.64','0.48, 0.58, 0.71')
    change('0.14, 0.17, 0.20','0.21, 0.23, 0.26')
    # Use the shared shell, control hierarchy and PBR lighting unchanged.
    # P-11 supplies the indexed geometry path and the optical viewport.
    span('  function readAccessor(', '  function buildWireIndices(', '')
    change('new Uint32Array(idx.length * 2)', 'new idx.constructor(idx.length * 2)')
    span('  function makeDisplayTexture(', '  function createSolidTexture(',
         (HERE/'instruments.js').read_text('utf8')+'\n'+(HERE/'renderer.js').read_text('utf8')+'\n')
    span('    const meshes = (doc.meshes', '    const nodes = (doc.nodes',
         '    const streams = buildStreams(doc,bin,materials,'+json.dumps(contract['closed'])+');\n'
         '    const meshes = streams.meshes;\n')
    change('    return scene;','    scene.batches=makeBatches(scene,streams);\n    return scene;')
    change('  uniform mat4 u_model;', '''  layout(location=4) in mat4 u_model;
  layout(location=8) in vec4 a_response;
  flat out vec4 v_response;
  out vec4 v_instrument;''')
    change('    vec4 wp = u_model * vec4(a_pos, 1.0);','''    v_response=a_response;
    v_instrument=vec4(a_pos.xy*u_model[2].w,u_model[1].w,u_model[2].w);
    vec4 wp=vec4((u_model*vec4(a_pos,1.)).xyz,1.);''')
    change('v_uv = a_uv;','v_uv = a_uv+vec2(0.,u_model[0].w);')
    change('  uniform vec3 u_emissive;\n  uniform float u_highlight;', '''  flat in vec4 v_response;
  #define u_emissive max(vec3(0.),v_response.xyz)
  #define u_highlight v_response.w
  uniform int u_sight_mode;
  uniform vec4 u_glass;
  uniform vec2 u_span;\n'''+(HERE/'instrument_shader.glsl').read_text('utf8'))
    change('    vec3 emis = u_emissive;', '''    vec3 emis = u_emissive;
    if (v_instrument.z > .5) emis+=phosphor(v_instrument.xy,v_instrument.z,baseTexLin.g);
    else if (v_instrument.z < -.5) {
      // Printed lenses transmit more at the engraved legends. The dark
      // lands still pick up a small amount of diffuse internal scatter.
      emis*=.026+1.58*max(baseTexLin.r,max(baseTexLin.g,baseTexLin.b));
    } else if(v_instrument.w>0.) {
      emis+=vec3(.52,.35,.18)*albedo*v_instrument.w;
    }''')
    change('max(u_base_color.rgb, vec3(0.0)) * baseTexLin',
           '(v_response.x < 0. ? -v_response.xyz : max(u_base_color.rgb, vec3(0.0))) * baseTexLin')
    change('    if (u_shade_mode == 3) {','''    if (u_shade_mode >= 4) {
      out_color = vec4(vec3(u_shade_mode == 4 ? 1.0 : 0.),1.);
      return;
    }
    if (u_shade_mode == 3) {''')
    span('    if (u_has_disp_tex > 0.5)', '    if (u_highlight > 0.01)', '''    if (u_has_disp_tex > 0.5 && u_sight_mode != 0) {
      // Re-intersect the current eye ray with the combiner plane at the
      // reference eye. Parallel rays from either eye sample the same texel.
      vec3 ray = v_world_pos - u_cam_pos;
      vec2 st = v_uv;
      float denom = ray.z-u_glass.w*ray.y;
      if (u_sight_mode != 2) {
        float depth = (u_glass.z-u_glass.w*u_glass.y)/min(-0.0001,denom);
        st = vec2(0.5)+(depth*ray.xy-u_glass.xy)*vec2(1.,-1.)/u_span;
      }
      vec4 glyph = texture(u_disp_tex,st);
      if(denom < -0.001 && all(greaterThanEqual(st,vec2(0))) && all(lessThanEqual(st,vec2(1)))) {
        float gain = u_sight_mode == 1 ? u_reticle_gain : 1.;
        emis += glyph.rgb * glyph.a * (2.4*gain);
        alpha = max(alpha,glyph.a*.97*min(1.,gain));
      }
    }
''')
    change('  function drawFrame() {', '  function drawFrame(options={}) {')
    change('    const eye = [\n      state.target[0] + state.orbitDist',
           '    const eye = options.eye || [\n      state.target[0] + state.orbitDist')
    change('const view = mat4LookAt(eye, state.target, [0, 1, 0]);',
           'const view = mat4LookAt(eye, options.target || state.target, options.up || [0, 1, 0]);')
    span('    // Subtle reference floor grid', '    const light = lightingParams();', '')
    span('    const locModel = gl.getUniformLocation', '    gl.bindVertexArray(null);\n    updateHud();',
         '    drawCockpit(sc,view,proj,eye,options);\n')
    for name in ('view','proj','cam_pos','sun_dir','sun_col','sky_col','ground_col','glint_boost'):
        change('gl.getUniformLocation(pbrProg, "u_'+name+'")','uniform("u_'+name+'")')
    change('  const WHITE_TEX =', '''  gl.useProgram(pbrProg);
  for (const [i,slot] of ["base","norm","orm","disp"].entries())
    gl.uniform1i(uniform("u_"+slot+"_tex"),i);
  const WHITE_TEX =''')
    span('  // Build subtle reference floor grid','  const state =','')
    change('        <div class="tool-group" id="grp-lod">','''        <div class="tool-group" id="grp-sight">
          <span class="tool-label">Sight</span>
          <button class="pill active" data-sight="1">Infinity</button>
          <button class="pill" data-sight="2">Glass grid</button>
          <button class="pill" data-sight="0">Off</button>
          <button class="pill" data-optic="-32" title="Sight axis at 64 mm IPD">Left eye</button>
          <button class="pill" data-optic="0" title="Sight axis at the pilot datum">Center</button>
          <button class="pill" data-optic="32" title="Sight axis at 64 mm IPD">Right eye</button>
        </div>
        <div class="tool-group" id="grp-lod">''')
    change('  function defaultControlValue(ctrl)', '''  const sightButtons=document.querySelectorAll("[data-sight]");
  for(const b of sightButtons)b.onclick=()=>{
    state.sight=Number(b.dataset.sight);
    for(const other of sightButtons)other.classList.toggle("active",b===other);
    state.dirty=true;
  };
  for(const button of document.querySelectorAll("[data-optic]"))button.onclick=()=>{
    const x=Number(button.dataset.optic),axis=activeScene().focus;
    views.sight=["Sight",[x,0,0],[x,-1000*axis[2],1000*axis[1]],18];
    applyCameraPreset("sight");
  };
  if(location.hash==="#diagnostic") {
    const sc=activeScene(), b=sc.batches;
    window.ocsProbe={
      frame:options=>{drawFrame(options);return sc.stats},
      camera:key=>applyCameraPreset(key),
      set:values=>{for(const [id,v] of Object.entries(values))actuator(sc,id,v);updateSceneWorldMatrices(sc)},
      lamp:(id,v)=>commandLamp(sc,id,v),
      signalPoses:()=>Object.fromEntries(sc.nodes.filter(n=>n.instrument).map(n=>
        [n.name,{seat:n.station,pose:[...n.worldMat],scroll:n.scroll||0,mapping:n.instrument}])),
      lights:()=>lightingLevels(sc),
      scopeLevels,
      select:id=>{state.selectedControlId=id},
      surfaces:()=>Object.fromEntries([...b.selection].map(([id,ids])=>[id,[...ids]])),
      control:id=>state.controlValues[id],
      upload:(pixels,width,height)=>sc.screen.upload(pixels,width,height),
      indicators:()=>b.indicators.map(item=>({id:item.control,seat:item.node.station,
        box:[...worldBounds(item)],material:item.p.material.name,on:item.on,off:item.off})),
      info:()=>({memory:{...b.memory},batches:b.ordered.length,shapes:b.shapes,buffers:b.buffers,
          materials:b.materials,states:b.states,focus:sc.focus,blockers:b.blockers.length})
    };
  }
  function defaultControlValue(ctrl)''')
    change('Triangles: ${sc.totalTris} | Primitives: ${sc.primCount}',
           '${sc.stats?.triangles??sc.totalTris} triangles · ${sc.stats?.calls??sc.primCount} draws')
    change('    const fk = state.controlFilterKind;', '''    if (state.station!=null && ctrl.seat_id!==state.station) return false;
    const fk = state.controlFilterKind;''')
    change('    bar.appendChild(search);','''    bar.appendChild(search);
    const seats=document.createElement("div");
    seats.className="ctrl-pills";
    for(const [number,title] of [[null,"Both seats"],[0,"Pilot"],[1,"Instructor"]]){
      const button=document.createElement("button");
      button.className="pill"+((state.station??null)===number?" active":"");
      button.dataset.station=String(number);
      button.textContent=title;
      button.onclick=()=>{
        state.station=number;
        for(const b of seats.children)b.classList.toggle("active",b===button);
        renderControlsPanel();
      };
      seats.appendChild(button);
    }
    bar.appendChild(seats);''')
    change('const axisTxt = ctrl.axis ?', 'const axisTxt = ctrl.axis && ctrl.range_deg ?')
    change('? ["OFF", "LIT"]', '? (/oxygen_flow_indicator$/.test(ctrl.control_id) ? ["BLACK","WHITE"] : ["OFF","LIT"])')
    change('    if (q && !String(ctrl.control_id', '    if (q && !String(ctrl.control_id).replaceAll("_"," ").includes(q) && !String(ctrl.control_id')
    change('Seat 1 · WSO / RIO','Seat 1 · Instructor')
    span('        if (ctrl.control_kind === "axis_lever" || ctrl.control_kind === "rotary") {\n          const sl =',
         '        host.appendChild(row);',
         '        controlWidget(ctrl,row,selectControl);\n')
    change('    state.flight = {};\n    updateSceneWorldMatrices(activeScene());',
           '    state.flight = {};\n    resetPanel(activeScene());\n    updateSceneWorldMatrices(activeScene());')
    change('  applyCameraPreset("hero");\n  renderControlsFilter',
           CHECK_TRAVEL+'  applyCameraPreset("pilot");\n  prepareDemos();\n  renderControlsFilter')
    if cyan:
        change('  applyCameraPreset("pilot");','  applyCameraPreset("bow_rail");')
    if pairs:
        change('    <button class="pill" id="close-large">',
               ''.join(f'<button class="pill" data-pair="{k}">{VIEWS[k][0]}</button>' for k in pairs)+
               '    <button class="pill" id="close-large">')
        change('  function expand() {','''  const pairs = '''+json.dumps(pairs)+''';
  function choose(key) {
    [state.slotAImg,state.slotBImg]=pairs[key];
    document.querySelectorAll("[data-pair]").forEach(b=>b.classList.toggle("active",b.dataset.pair===key));
    pair.querySelectorAll("img").forEach((img,i)=>img.src=pairs[key][i]);
  }
  choose("pilot");
  document.querySelectorAll("[data-pair]").forEach(b=>b.onclick=()=>{
    choose(b.dataset.pair);renderCompareStage();
  });
  function expand() {''')
        change('!PAYLOAD.browser_shot;', 'false;')
        change('state.slotAImg = PAYLOAD.browser_shot; renderCompareStage();','choose("pilot"); renderCompareStage();')
    for tag in ('style','script'):
        block = page.split('<'+tag+'>',1)[1].split('</'+tag+'>',1)[0]
        digest = base64.b64encode(hashlib.sha256(block.encode()).digest()).decode()
        page = re.sub(tag+"-src 'sha256-[^']+'",tag+"-src 'sha256-"+digest+"'",page)
    assert len(page.encode())<=20000000 and '<select' not in page.lower()
    target = OUT/'cyan.html' if cyan else TARGET
    target.write_bytes(page.encode())
    print('Packet',target.stat().st_size)


if __name__=='__main__':
    cyan = '--cyan' in sys.argv
    build({} if cyan or '--preview' in sys.argv else evidence(),cyan)
