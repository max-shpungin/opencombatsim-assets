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

from exact_png import compact_png

sys.dont_write_bytecode = True
from views import VIEWS, PAIRS, PANEL_DETAILS, INSTRUMENTS, ENCLOSURE, POLISH, VR_DETAILS
from views import lean_views, enclosure_views, TANDEM, HATCH_POSES
HERE = Path(__file__).resolve().parent
OUT = HERE/'_renders'
ROOT = HERE.parents[1]
TARGET = HERE/'review_packet.html'
BUILDER = ROOT/'tools/asset_review/build_review_packet.py'


def hatch_evidence(report):
    """Check occupied frames and prove the empty crank macro independently."""
    from PIL import ImageChops
    from hood_audit import crank_projection
    from instrument_audit import Export

    study = report['hatch_study']
    frames = study['captures']
    assert frames.keys()=={k+'_'+label for label,_,_,keys in HATCH_POSES for k in keys.split()}
    assert len(frames)>=29
    model = Export((HERE/'f5f_2seat.glb').read_bytes(),read_art=False)
    checked = json.loads((OUT/'instruments.json').read_bytes())
    proof = study['crank'] = crank_projection(model,checked)
    assert proof['triangles']==len(model.tri)
    path = {p['deg']:p for p in proof['path']}
    proof['changes'] = {}
    for engine in ('web','ue'):
        def gray(name):
            with Image.open(OUT/f'{engine}_{name}.png') as im:
                assert im.size==(1200,800)
                return im.convert('L')

        for name,shot in frames.items():
            file = OUT/f'{engine}_{name}.png'
            pic = gray(name)
            shot[engine+'_sha256'] = hashlib.sha256(file.read_bytes()).hexdigest()
            if name=='crank_head_open' and engine=='web':
                # Negative control. The mechanism has left this fixed lens
                # completely. Every pixel must equal the studio background.
                # Require contrast of the actual motion in this very lens.
                with Image.open(file) as raw:
                    assert raw.convert('RGB').getextrema()==((9,9),(14,14),(20,20))
                pic = ImageChops.difference(pic,gray('crank_head_fore_open'))
            assert ImageStat.Stat(pic).stddev[0]>5,(engine,name)

        # Test the recorded joint in both projections, including the wider
        # image after lift and the stationary pin with only the front open.
        for a,b,angle,view in (
            ('crank_head','crank_head_open',0,'macro'),
            ('crank_head_fore_open','crank_head_open',0,'macro'),
            ('aft_rocker','aft_rocker_open',0,'arm'),
            ('aft_rocker_part','aft_rocker',19,'arm'),
            ('aft_rocker_aft_open','aft_rocker',38,'arm'),
            ('aft_rocker_open','aft_rocker',38,'arm')
        ):
            x,y = map(round,path[angle][view])
            delta = ImageChops.difference(gray(a),gray(b))
            spread = ImageStat.Stat(delta).stddev[0]
            count = sum(delta.crop((x-10,y-10,x+11,y+11)).histogram()[6:])
            assert spread>5 and count>=220,(engine,a,b,spread,count)
            proof['changes'][engine+'_'+a] = dict(pixels=count,contrast=spread)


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
    assert len(report['normal_maps'])==8
    # Each chute cam is both a slider follower and a bound twist axis.
    # Count and verify both roles without duplicating a physical part.
    follower = report['followers']
    driven = follower.keys() & report['bindings'].keys()
    assert driven == {'DragChute_Cam','Rear_DragChute_Cam'}
    assert len(follower.keys()-driven)==13 and len(follower)==15
    for name in driven:
        link = follower[name]
        prefix = 'rear_' if name.startswith('Rear_') else ''
        assert link==report['bindings'][name]
        assert link['ocs_chute_stage']==2
        assert link['ocs_control_id']==prefix+'drag_chute_twist'
        assert link['ocs_slide_driver']==prefix+'drag_chute_handle'
    assert sum('ocs_slide_driver' in follower[k] for k in follower.keys()-driven)==8
    assert sum('ocs_grip_driver' in follower[k] for k in follower.keys()-driven)==2
    assert sum('ocs_canopy_law' in e for e in report['followers'].values())==3
    assert sum('ocs_canopy_law' in e for e in report['bindings'].values())==3
    optics = json.loads((OUT/'mirror_geometry.json').read_bytes())
    assert optics['sha256']==report['sha256']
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
            row[engine] = dict(png_sha256=hashlib.sha256(png).hexdigest())
            if key in PAIRS:
                packed = compact_png(png)
                row[engine].update(embedded_sha256=hashlib.sha256(packed).hexdigest(),
                                   png_bytes=len(png), embedded_bytes=len(packed))
                pairs.setdefault(key,[]).append('data:image/png;base64,'+base64.b64encode(packed).decode())
            if engine=='ue' and key in ('pilot','wso'):
                # Use first-hit GLB pixels, with a two-pixel inset on all
                # edges. Keep the same design eyes and luminance threshold.
                gray = im.convert('L')
                mirrors = []
                rows = optics['projected'][key]
                assert len(rows)==2
                for mask in rows:
                    total,count = 0,0
                    for y,x0,x1 in mask['runs']:
                        total += sum(gray.crop((x0,y,x1,y+1)).tobytes())
                        count += x1-x0
                    assert count==mask['samples'] and count>=32*60
                    mirrors.append(round(total/count,2))
                row[engine]['mirror_luminance'] = mirrors
                assert min(mirrors)>65,(key,mirrors)
            if key=='groove':
                gray = im.convert('L')
                high,low = [round(ImageStat.Stat(gray.crop((586,y,614,y+6))).mean[0],2)
                            for y in (410,425)]
                row[engine].update(upper=high,lower=low)
                assert low-high>10,(engine,high,low)
    report['mirror_sampling'] = {
        key:[dict(visible=s['visible'],samples=s['samples']) for s in rows]
        for key,rows in optics['projected'].items()}
    report['mirror_geometry'] = optics['mirrors']
    hatch_evidence(report)
    report['groove_sampling'] = dict(x=586,width=28,height=6,upper_y=410,lower_y=425)
    report['key_light_direction_gltf'] = [0.46,0.84,0.32]
    report['capture_format'] = 'Losslessly repacked original 1200 x 800 PNG pairs with source and embedded hashes'
    report['concavity'] = 'Both lower inner edges brighter than upper edges under the same key. See groove luminance.'
    report['control_count'] = len(report['bindings'])
    report['verified_fields'] = report['interaction_fields']
    assert report['verified_fields']>=4*report['control_count']
    mechanism_count = len(report['instrument_sha256'])
    assert report['instrument_sha256'].keys()==report['instrument_seats'].keys()
    assert set(report['instrument_seats'].values())=={0,1}
    panel = json.loads((OUT/'instrument_clearance.json').read_bytes())
    checked = json.loads((OUT/'instruments.json').read_bytes())
    motion = json.loads((OUT/'motion_audit.json').read_bytes())
    assert panel['sha256']==checked['sha256']==report['sha256']
    assert motion['sha256']==report['sha256'] and not motion['hits']
    sight = json.loads((OUT/'sight_camera.json').read_bytes())
    assert sight['sha256']==report['sha256']
    assert len(sight['ledges'])==8 and set(sight['bow'])=={'L','R'}
    assert not any(q['holes'] or q['overlap'] for q in sight['ledges'].values())
    assert not any(q['internal_faces'] or q['missing_skin'] for q in sight['bow'].values())
    assert motion['camera_motion']['sight_camera_load_lock']['poses']>=65
    assert motion['camera_motion']['sight_camera_f_stop']['poses']>=129
    assert motion['camera_motion']['sight_camera_test']['poses']>=31
    assert motion['camera_motion']['sight_camera_overrun']['poses']>=271
    assert motion['camera_motion']['sight_camera_fps']['poses']>=33
    assert len(sight['raised'])==8
    assert not any(q['holes'] or q['overlap'] for q in sight['raised'].values())
    assert len(checked['camera']['drive'])==25 and len(checked['camera']['feet'])==13
    assert len(checked['camera']['shutter'])==5
    report['camera_indications'] = checked['camera']
    report['sight_and_wall_sections'] = sight
    drivers = motion['per_control']
    assert set(drivers).isdisjoint(motion['indicators'])
    assert set(drivers)|set(motion['indicators'])==set(checked['shafts'])
    assert set(motion['aliases'])==set(checked['aliases'])
    assert len(drivers)==motion['drivers']>=341
    assert len(motion['hotas'])==56 and len(motion['air'])==8
    assert motion['hood_fit'].keys()==motion['hood_poses'].keys()=={
        'front_canopy_clamshell','rear_canopy_clamshell','tandem_canopy'}
    assert len(motion['switches'])>=81 and len(motion['chute_guides'])==6
    for k,r in drivers.items():
        assert r['measured']==len(checked['shafts'][k]['frames'])>=2,k
        assert r['installed'] and r['pairs'] and not r['hits'],k
    for name in ('pairs','combinations','bvh'):
        assert sum(r[name] for r in drivers.values())==2*motion[name]
    report['physical_controls'] = {k:motion[k] for k in ('per_control','aliases','indicators',
        'drivers','actual','samples','pairs','combinations','bvh','hits','hotas','air','seats',
        'trim','switches','rotaries','chute_guides','stems','close_bearings','deck','hood_poses','hood_fit',
        'camera_motion')}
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
    shared=checked['linkedSelection']
    assert { (q['id'],q['part']) for q in shared }=={
        ('fuel_auto_balance_pull_btn','fuel_auto_balance_sw'),
        ('select_jett_pull_btn','select_jett_sw'),
        ('tandem_canopy','front_canopy_clamshell'),
        ('tandem_canopy','rear_canopy_clamshell'),
        *((p+'drag_chute_'+stage,p+'drag_chute_release')
            for p in ('','rear_') for stage in ('handle','twist'))}
    assert len(shared)==8 and all(0<q['matched']<=q['pixels'] for q in shared)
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
        linked_selection=shared,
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
          const local = nd.extras.ocs_axis_frame==="glTF" ||
            /^(stick_|trim_|radar_search|weapon_release|pitch_damper_cutoff|nosewheel_steering)/.test(id);
          const ai = (local ? "xyz" : "xzy").indexOf(axis);
          const sign = !local && axis==="y" ? -1 : 1;
          if (nd.extras.ocs_alias_of || nd.hinge) {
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
            const y=(val-.5)*nd.extras.ocs_travel_mm*.001;
            t[2]-=y;
            t[1]+=Math.tan(radian*nd.extras.ocs_rail_deg)*y;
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
        if(nd.hinge) {
          const s=nd.extras.ocs_canopy_driver;
          const theta=state.controlValues[s]*nd.limitDeg*radian;
          const angle=hoodAngle(nd.hinge,theta);
          q=quatMul(q,quatFromAxisAngle("x",angle));
        }
        if(nd.extras?.ocs_slide_driver)
          t[2]+=state.controlValues[nd.extras.ocs_slide_driver]*nd.extras.ocs_draw_mm*.001;
        if(nd.extras?.ocs_grip_driver) {
          const e=nd.extras,lock=e.ocs_unlock_deg;
          const degrees=63*state.controlValues[e.ocs_grip_driver];
          const angle=Math.max(0,(degrees-lock)/(63-lock))*e.ocs_rise_deg*radian;
          q=quatMul(q,quatFromAxisAngle("x",angle));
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
    checkStroke(panel+"speed_brake_switch", [.023,0,0], 2, -.0023);
    checkStroke(panel+"flap_thumb_switch", [0,0,0], 2, -.00419);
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
STYLE = (HERE/'review_styles.css').read_text('utf8')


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

    # Capture files stay intact. Store their lossless equivalents and a gzipped GLB.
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
    camera_path = OUT/('cyan_cameras.json' if cyan else 'cameras.json')
    camera_path.write_text(json.dumps(dict(sha256=contract['sha256'],
        fov={k:row[3] for k,row in cameras.items()},openings=HATCH_POSES),indent=1),'utf8')
    def category(key):
        if key in INSTRUMENTS:
            return 'Instruments'
        if key in ENCLOSURE or key in TANDEM or key.startswith('lean_'):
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
         '    const streams = buildStreams(doc,bin,materials,'+json.dumps(contract['closed'] + contract.get('sealed', []))+');\n'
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
    else if (v_instrument.z < -1.5) {
      // Utility lamp, expressed in radii on the installed lens. Vary the
      // spot width without changing cockpit illumination or signaling.
      float rr=dot(v_instrument.xy,v_instrument.xy);
      bool flood=v_instrument.z < -2.5;
      float beam=flood ? 1.+.48*exp(-6.*rr)-.73*rr :
                         .027+1.64*exp(-15.*rr)+.08*exp(-2.4*rr);
      emis*=beam*(.71+1.03*baseTexLin.g);
    }
    else if (v_instrument.z < -.5) {
      // Printed lenses transmit more at the engraved legends. The dark
      // lands still pick up a small amount of diffuse internal scatter.
      emis*=.026+1.58*max(baseTexLin.r,max(baseTexLin.g,baseTexLin.b));
    } else if(v_instrument.w>0.) {
      emis+=vec3(.52,.35,.18)*albedo*v_instrument.w;
    }''')
    change('max(u_base_color.rgb, vec3(0.0)) * baseTexLin',
           '(v_response.x < 0. ? -v_response.xyz : max(u_base_color.rgb, vec3(0.0))) * baseTexLin')
    change('    if (u_shade_mode == 3) {','''    // A clipped, subpixel facet can interpolate an undefined depth on
    // some multisample rasterizers. It cannot win a finite depth test.
    if (isnan(gl_FragCoord.z)) discard;
    if (u_shade_mode >= 4) {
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
      physical:id=>[...sc.panel.nodes.get(id).worldMat],
      component:name=>[...sc.nodes.find(n=>n.name===name).worldMat],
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
    # UI and framing checks are tied to this export. Keep all camera
    # transforms, live controls and comparison pairs in the offline file.
    guide_data = (HERE/'review_areas.json').read_bytes()
    guide = json.loads(guide_data)
    survey = json.loads((OUT/'review_routes.json').read_bytes())
    assert survey['sha256']==contract['sha256']
    assert survey['poses']==hashlib.sha256(json.dumps(VIEWS).encode()).hexdigest()
    assert survey['guide']==hashlib.sha256(guide_data).hexdigest()
    guide.update(routes=survey['routes'],sha=survey['sha256'])
    nav = '  const reviewGuide='+json.dumps(guide,separators=(',',':'))+';\n'
    nav += (HERE/'review_navigation.js').read_text('utf8')+'\n'
    span('  function controlFilterMatches(', '  document.getElementById("btn-reset-controls")', nav)
    change('addEventListener("click", () => applyCameraPreset("hero"));',
           'addEventListener("click", () => applyCameraPreset(state.camPreset));')
    change('    if (dialog && dialog.open) return;', '    if (document.querySelector("dialog[open]")) return;')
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
