"""Test the rest-position framing of every review address against the exported triangles.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from collections import defaultdict
from hashlib import sha256
import json
from math import cos, radians, sin
from struct import pack
from pathlib import Path
import sys

import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
from verify_eyes import scene
from views import VIEWS


def selector_pose(raw, stop):
    """The exported frame selector sits halfway between its two visible positions."""
    off = 20+int.from_bytes(raw[12:16],'little')
    doc = json.loads(raw[20:off])
    node, = [n for n in doc['nodes'] if n['name']=='sight_camera_fps']
    e = node['extras']
    assert e['ocs_axis']=='y' and e['ocs_rest']==0 and e['ocs_legend']=='24,48'
    assert 'rotation' not in node and stop in (0,1)
    # +Y forward in Blender maps to -Z in glTF. Apply the turn about
    # the actual local pivot before casting, including its self-occlusion.
    half = radians((e.get('ocs_shape_rest',.5)-stop)*e['ocs_range_deg'])/2
    node['rotation'] = [0,0,sin(half),cos(half)]
    header = json.dumps(doc,separators=(',',':')).encode()
    header += b' '*(-len(header)%4)
    tail = raw[off:]
    return (pack('<4sIII4s',b'glTF',2,20+len(header)+len(tail),len(header),b'JSON')+
            header+tail)


def coverage(raw,only=None):
    _,solid,opaque,_,tri,owners,*_ = scene(raw)
    doc = json.loads(raw[20:20+int.from_bytes(raw[12:16],"little")])
    by_node = defaultdict(list)
    for index,name in enumerate(owners):
        by_node[name].append(index)
    controls = {n["extras"]["ocs_control_id"]:n for n in doc["nodes"]
                if "ocs_control_id" in n.get("extras",{})}
    def pieces(node):
        if node["name"] in by_node:
            yield node["name"]
        for k in node.get("children",[]):
            child = doc["nodes"][k]
            # Pivots without meshes operate the physical child.
            if "mesh" not in node or "ocs_control_id" not in child.get("extras",{}):
                yield from pieces(child)
    _,eyes,targets,fovs = zip(*VIEWS.values())
    origin = np.array(eyes,dtype=float)
    def unit(a):
        return a / np.linalg.norm(a,axis=1)[:,None]
    forward = unit(np.array(targets)-origin)
    right = unit(np.cross(forward,[0,0,1]))
    up = np.cross(right,forward)
    scales = np.tan(np.radians(fovs)/2)
    ids = list(VIEWS)
    result = {}
    for key,control in controls.items():
        if only is not None and key!=only:
            continue
        node = controls[control["extras"].get("ocs_alias_of",key)]
        names = set(pieces(node))
        faces = tri[[i for name in sorted(names) for i in by_node[name]]]
        assert len(faces),key
        centre = (faces.min((0,1))+faces.max((0,1)))/2
        radius = np.max(np.linalg.norm(faces-centre,axis=2))
        ray = centre-origin
        depth = (ray*forward).sum(1)
        height = depth*scales
        x = abs((ray*right).sum(1))
        y = abs((ray*up).sum(1))
        # Inset cone for framing. A target at the very edge is excluded.
        zone = (depth>4)&(x<1.38*height)&(y<.93*height)
        area = np.linalg.norm(np.cross(faces[:,1]-faces[:,0],faces[:,2]-faces[:,0]),axis=1)
        rank = np.argsort(-area,kind='stable')
        points = faces[rank].mean(1)
        # Broad faces plus a spread of small faces, including inserts.
        probes = list(dict.fromkeys([*range(min(22,len(points))),
                                   *np.linspace(0,len(points)-1,14,dtype=int)]))
        result[key] = row = {}
        for j in np.flatnonzero(zone):
            eye = Vector(origin[j])
            axis = forward[j]
            width = height[j]
            seen = []
            for q in points[probes]:
                v = q-origin[j]
                d = v@axis
                if d<=3.1:
                    continue
                cx,cy = (v@right[j])/(d*scales[j]),(v@up[j])/(d*scales[j])
                if abs(cx)>1.42 or abs(cy)>.955:
                    continue
                v = Vector(v)
                _,_,i,_ = solid.ray_cast(eye,v,v.length-.009)
                if i is None or opaque[i] in names:
                    seen.append([cx,cy])
                    if len(seen)>=7:
                        break
            if seen:
                # Score a real hit near the centre of the glass before
                # rewarding magnification. Penalise incomplete framing.
                xx,yy = min(seen,key=lambda q:q[0]**2+q[1]**2)
                m = radius/width
                err = max(0,abs(xx)+m-1.18)+max(0,abs(yy)+m-.88)
                frac = len(seen)/min(7,len(probes))
                score = min(1.,m/.17) * (.56+.44*frac)/(1.+xx**2+yy**2+2*err)
                row[ids[j]] = [round(float(u),4) for u in (score,m,xx,yy,frac)]
    return result


def aim(groups, measured, controls):
    index = {id:key for key,(_,_,_,ids) in groups.items() for id in ids.split()}
    rows = {}
    def base(id):
        return id.removeprefix("front_").removeprefix("rear_")
    for key,photos in measured.items():
        target = controls[key].get("ocs_alias_of",key)
        seat = controls[target]["ocs_seat_id"]
        group = index[base(target)]
        preferred = groups[group][1+seat]
        assert preferred in VIEWS,(key,group,seat,preferred)
        # Do not jump to a service view or a different seat to see a
        # protected control. The accompanying group contains the guard.
        eligible = {k:v for k,v in photos.items() if
                    (-560>VIEWS[k][1][1])==bool(seat)
                    and -2090<VIEWS[k][1][1]<950 and abs(VIEWS[k][1][0])<=515}
        nearest = max(eligible,key=lambda k:eligible[k][0],default=None)
        best = nearest or preferred
        if preferred in eligible:
            score,m,x,y,frac = eligible[preferred]
            if m>=.035 and abs(x)<.93 and abs(y)<.84 and frac>=.28:
                best = preferred
        k = base(target)
        # A clamshell moves through much of the cockpit. Use the exterior
        # preset to leave room for the sweep, even on the instructor side.
        if k in ('tandem_canopy','canopy_clamshell'):
            best = 'canopy'
        # Keep the complete throw visible at each stage of a chute test.
        if k.startswith('drag_chute_'):
            best = 'aft_draw' if seat else 'chute_draw'
        if k.startswith('ejection_handgrip_') or k.startswith('firing_trigger_'):
            best = 'aft_seat_load' if seat else 'seat_load'
        detail = {'sight_camera_f_stop':'camera_prism','sight_camera_test':'camera_run',
                  'sight_camera_overrun':'camera_run','sight_camera_fps':'camera_drive',
                  'sight_camera_load_lock':'camera_head'}
        if k in detail and detail[k] in eligible:
            nearest = best = detail[k]
        elif k=='sight_camera_f_stop' and 'camera_top' in eligible:
            nearest = 'camera_top'
        # Keep lettering upright at the instructor's shelf. The closer
        # camera faces the opposite way and crops the end switch on a phone.
        if group=='shelf' and preferred in eligible:
            nearest = best = preferred
        # The F-2 has a stepped instructor cluster. Keep the four
        # advisory lamps and trim in view together. Show both buttons of
        # the installed clock with the same camera even on narrow screens.
        if seat and k in ('mode_lamp','manual_lamp','camera_lamp','fcs_lamp','video_trim'):
            best = 'repeat'
            if k in ('mode_lamp','manual_lamp'):
                nearest = best
        if k in ('clock_set_knob','clock_aux_knob'):
            nearest = best = 'scope_case' if seat else 'hood'
        if k=='accelerometer_reset':
            nearest = best = 'aft_g_meter' if seat else 'fore_g_meter'
        if k in ('stby_adi_cage_knob','stby_adi_pull_btn'):
            best = 'aft_standby' if seat else 'fore_standby'
        if key=='rear_arresting_hook_btn':
            best = 'rear_hook'
        if k in ('clock_set_knob','clock_aux_knob','accelerometer_reset',
                 'stby_adi_cage_knob','stby_adi_pull_btn') or (seat and k in (
                'mode_lamp','manual_lamp','camera_lamp','fcs_lamp','video_trim','arresting_hook_btn')):
            _, radius, x, y, fraction = eligible[best]
            assert fraction>=.7 and abs(x)+radius<.95 and abs(y)+radius<.9, (key,best,eligible[best])
        # A sliver of cam shaft at the edge of a radar shot is a poor
        # detail view. Follow the grip that turns with this nested axis.
        if key=='rear_drag_chute_twist' and 'aft_chute' in measured['rear_drag_chute_handle']:
            nearest = 'aft_chute'
        rows[key] = [best,nearest]
    return rows


def main():
    raw = (HERE/"f5f_2seat.glb").read_bytes()
    doc = json.loads(raw[20:20+int.from_bytes(raw[12:16],"little")])
    controls = {n["extras"]["ocs_control_id"]:n["extras"] for n in doc["nodes"]
                if "ocs_control_id" in n.get("extras",{})}
    out = HERE/"_renders"
    guide = (HERE/"review_areas.json").read_bytes()
    cfg = json.loads(guide)
    for _,_,areas in cfg['navigation']:
        for label,a,b,groups in areas:
            assert {a,b}<=set(VIEWS)|{'-'},(label,a,b)
            assert set(groups.split())<=cfg['groups'].keys(),label
    for group,angles in cfg['angles'].items():
        assert group in cfg['groups']
        for label,a,b in angles:
            assert a in VIEWS and (b in VIEWS or b=='-'),(label,a,b)
    assert len(controls)>=456
    evidence = out/"review_sightlines.json"
    sha = sha256(raw).hexdigest()
    saved = json.loads(evidence.read_bytes()) if '--reuse' in sys.argv and evidence.exists() else {}
    poses = sha256(json.dumps(VIEWS).encode()).hexdigest()
    if (saved.get('sha256'),saved.get('poses'))==(sha,poses) and saved.get('selector48'):
        measured = saved['visible']
    else:
        measured = coverage(selector_pose(raw,0))
        selector = 'sight_camera_fps'
        fast = coverage(selector_pose(raw,1),only=selector)[selector]
        assert all(k['camera_drive'][4]>=.7 for k in (measured[selector],fast))
        evidence.write_text(json.dumps(dict(sha256=sha,poses=poses,
                                            visible=measured,selector48=fast))+'\n','utf8')
    assert measured.keys()==controls.keys()
    # A closed mirror can obscure a plausible-looking camera transform.
    # Check all three lamp meshes in the face and oblique views.
    for key in ('aoa_fast_lamp','aoa_onspeed_lamp','aoa_slow_lamp'):
        for view in ('indexer_profile','camera_lights'):
            _,radius,x,y,fraction = measured[key][view]
            assert fraction>=.7 and abs(x)+radius<.95 and abs(y)+radius<.9,(key,view)
    routes = aim(cfg['groups'],measured,controls)
    hidden = [k for k,v in routes.items() if v[1] is None]
    result = dict(sha256=sha,poses=poses,guide=sha256(guide).hexdigest(),
                  routes=routes,hidden=hidden)
    (out/"review_routes.json").write_text(json.dumps(result,indent=1)+'\n','utf8')
    print('Addresses',len(routes),'presets',len(VIEWS),'clear views',len(routes)-len(hidden))
    print('Behind a cover or no clear camera at rest',hidden)


if __name__=='__main__':
    main()
