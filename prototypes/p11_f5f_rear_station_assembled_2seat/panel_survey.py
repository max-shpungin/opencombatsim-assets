"""Check case spacing and the visible panel casting from both P-11 stations.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from instrument_audit import EYES, Export

GRAY = 'FS_36231_DARK_GULL_GRAY'
CAST = 'CAST_GRIP_WRINKLE_BLACK'
RIM = 'SATIN_BLACK_PHENOLIC'
FRAME = 'Blue black anodized edges'


def station(model, seat):
    eye = EYES[seat]
    prefix, batch, panel = (('Rear_', 'Instructor_Fittings', 'F2_RearMainPanel') if seat
                            else ('', 'Pilot_Fittings', 'F5E_FrontMainPanel'))
    plane = model.transforms[panel][:3, 3]*1000-eye
    assert np.allclose(plane, (0, 0, -700), atol=.001)
    fixed = {p.material: p.xyz[np.unique(p.faces)]-eye for p in model.parts if p.node == batch}

    def origin(name):
        return model.transforms[prefix+name][:3, 3]*1000-eye

    def case(center, material, radius):
        pts = fixed[material]
        # Read the outer casing from indexed vertices. The crop excludes
        # adjoining cases and knobs while retaining the four extremities.
        offset = abs(pts[:, :2]-center[:2])
        q = pts[(offset.max(1) <= radius+.2) & (abs(pts[:, 2]-plane[2]-5) < 5.1)]
        low, high = q.min(0), q.max(0)
        assert np.allclose((low+high)[:2]/2, center[:2], atol=.03), (center,low,high)
        assert np.allclose((high-low)[:2], 2*radius, atol=.03), (center,low,high)
        return {'center': center[:2].round(2).tolist(), 'size': (high-low)[:2].round(2).tolist()}

    asi = origin('Needle_Airspeed_0')
    adi = origin('Dial_Attitude_Ball')
    alt = origin('Needle_Altimeter_0')
    left = case(asi, CAST, 42.07)
    right = case(adi, CAST, 42.07)
    low = case(alt, CAST, 42.07)
    radar = origin('RadarScope_APQ159')
    surround = next(p for p in model.parts if p.node == prefix+'RadarScope_APQ159'
                    and p.material == FRAME)
    size = np.ptp(surround.xyz[np.unique(surround.faces)], axis=0)
    gauges = {'ASI': left, 'ADI': right, 'ALT': low, 'radar': {
        'center': radar[:2].round(2).tolist(), 'size': size[:2].round(2).tolist()}}
    if not seat:
        gauges['ALR'] = case(origin('rwr_int_knob')+(30,-31,0), CAST, 41.25)
        egt = origin('Needle_EGT_L_0')
        # Earlier revisions have the 57 mm rim. Distinguish it by the
        # indexed ring on the mounting plane before measuring the full case.
        base = fixed[RIM][abs(fixed[RIM][:,2]-plane[2])<.001]
        radii = np.linalg.norm(base[:,:2]-egt[:2],axis=1)
        radius = 25.4 if (abs(radii-25.4)<.001).sum()>=24 else 28.5
        gauges['EGT'] = case(egt, RIM, radius)
    # The lower cases use the narrower 2-ATI flange. Measure its
    # installed edges separately from the primary cluster. The standby
    # pull and turn control can never extend beyond its swept cylinder.
    centres = [origin(k) for k in ('Needle_AOA_0', 'Dial_Standby_Ball', 'Needle_VSI_0')]
    if seat:
        centres.append(origin('Needle_Accel_0'))
    lower = [case(c, CAST, 30.165) for c in centres]
    pitch = np.diff([c[0] for c in centres])
    knob = prefix+'stby_adi_cage_knob'
    axis = model.transforms[knob][:3,3]*1000-eye
    knob_points = np.concatenate([p.xyz[np.unique(p.faces)]-eye for p in model.parts
                                  if p.node == knob])
    radius = float(np.linalg.norm(knob_points[:,:2]-axis[:2],axis=1).max())
    lower_gap = centres[2][0] - 30.165 - axis[0] - radius
    gauges['lower'] = dict(centres=[item['center'] for item in lower],
                           horizontal_gap_mm=(pitch-60.33).round(3).tolist(),
                           vertical_gap_mm=round(float(alt[1]-42.07-centres[0][1]-30.165),3),
                           swept_standby_clearance_mm=round(float(lower_gap),3),
                           hook_x_mm=round(float(origin('ArrestingHook_Plunger')[0]),3))
    metal = fixed.get('FS_36231 panel enamel', fixed[GRAY])
    end = np.abs(metal[(metal[:,1] < -397.95) & (abs(metal[:,2]-plane[2]) < .05), 0])
    assert end.size and abs(end.min()-end.max()) < .05
    width = left['size'][0]
    gauges['flat_span'] = round(float(end.max()*2), 2)
    gauges['ASI_pitch_widths'] = round(float((adi[0]-asi[0])/width), 3)
    gauges['lateral_gap'] = round(float(adi[0]-asi[0]-width), 2)
    gauges['vertical_gap'] = round(float(asi[1]-alt[1]-width), 2)
    gauges['ALR_to_engine'] = None if seat else round(
        gauges['EGT']['center'][0]-gauges['ALR']['center'][0] -
        (gauges['EGT']['size'][0]+gauges['ALR']['size'][0])/2, 2)
    return gauges, batch, plane[2]


def survey(model, seat, bvh, owners, offset):
    gauges, batch, plane = station(model, seat)
    viewer = Vector(EYES[seat]+offset)
    mask = np.array([p.node == batch and p.material in (GRAY, 'FS_36231 panel enamel')
                     for p in model.parts])
    centre = Vector(EYES[seat])

    def shoot(x, y):
        point = centre + Vector((x,y,plane))
        position, _, face, _ = bvh.ray_cast(viewer, point-viewer, (point-viewer).length+22)
        if face is None:
            return -1, None
        return owners[face], position[2]-centre.z-plane

    # Equal area in panel-plane projection, and identical camera and grid
    # for every revision. Include returns so a new crease cannot by itself
    # count as less backing. Report the full field and the central zone.
    counts = {'field': [0,0], 'centre': [0,0]}
    for x in range(-434,435,2):
        for y in range(-397,-86,2):
            i, z = shoot(x, y)
            hit = bool(i >= 0 and mask[i] and abs(z) < 7.1)
            for key in (('field','centre') if abs(x) <= 365 else ('field',)):
                counts[key][0] += hit
                counts[key][1] += 1
    result = {key:{'bare_samples': n, 'all_samples': total,
                   'bare_pct': round(n*100/total,2)} for key,(n,total) in counts.items()}
    # Cast clear of the top of each case to the first visible brow.
    # This distance includes all trim, warning lamps and radio plates
    # in that interval. It is distinct from the bare areas above.
    hood = np.array([p.node == batch.replace('_Fittings', '_Panels') and
                     p.material == 'F5E | Gull gray - castings and trim' for p in model.parts])
    for key in ('ASI', 'ADI'):
        x, y = gauges[key]['center']
        w = gauges[key]['size'][0]
        top = y + w/2
        for j in range(480):
            ordinate = top + j/4
            i, _ = shoot(x, ordinate)
            if i >= 0 and hood[i]:
                result[key+'_to_brow_mm'] = round(ordinate-top, 2)
                result[key+'_to_brow_widths'] = round((ordinate-top)/w, 3)
                break
        else:
            result[key+'_to_brow_mm'] = None  # obscured sightline
    return gauges, result


def lower_views(model, seat, bvh):
    """Check the complete lower group and g-meter even in a square viewport."""
    from views import VIEWS
    prefix, shot = ('Rear_', 'aft_') if seat else ('', 'fore_')
    keys = ['Needle_AOA_0','Dial_Standby_Ball','Needle_VSI_0']
    if seat:
        keys.append('Needle_Accel_0')
    result = {}
    for suffix, members in [('standby',keys),('g_meter',['Needle_Accel_0'])]:
        name = shot + suffix
        _,eye,target,fov = VIEWS[name]
        origin,aim = (np.array([x,z,-y],dtype=float) for x,y,z in (eye,target))
        forward = (aim-origin)/np.linalg.norm(aim-origin)
        right = np.cross(forward, (0.,1.,0.))
        right /= np.linalg.norm(right)
        up = np.cross(right,forward)
        tangent = np.tan(np.deg2rad(fov/2))
        def project(point):
            ray = point-origin
            z = ray@forward
            assert z>3.
            return np.max(np.abs([ray@right,ray@up]))/(z*tangent)
        margin = 1.
        points = 0
        for key in members:
            x,y,_ = model.transforms[prefix+key][:3,3]*1000
            # Enclose even the two outer corners and the knobs at full depth.
            for u in (-30.165,30.165):
                for v in (-30.165,30.165):
                    for z in (-700.,-679.):
                        margin = min(margin,1-project((x+u,y+v,z+EYES[seat,2])))
            for u in (-22.,0.,22.):
                for v in (-22.,0.,22.):
                    probe = Vector((x+u,y+v,EYES[seat,2]-700))
                    start = Vector(origin)
                    hit,_,_,_ = bvh.ray_cast(start,probe-start,(probe-start).length+1)
                    # Only the case, face, controls and casting near this plane
                    # are allowed. Any foreground obstruction fails the view.
                    assert hit is not None and abs(hit.z-probe.z)<22., (name,key,u,v,hit)
                    points += 1
        assert margin>.015, (name,margin)
        result[name] = dict(samples=points, square_margin=round(float(margin),4))
    return result


def measure(raw, verify_views=False):
    model = Export(raw, False)
    subset = np.asarray([p.opaque for p in model.parts])[model.owner]
    tris = model.tri[subset]
    vertices = tris.reshape(-1,3)
    bvh = BVHTree.FromPolygons(vertices.tolist(), np.arange(len(vertices)).reshape(-1,3).tolist(),
                               all_triangles=True)
    result = dict(sha256=model.hash)
    for seat, station_name in enumerate(('front','rear')):
        item = result[station_name] = {}
        for name, offset in [('eye',(0,0,0)),('main',(0,-235,-66))]:
            item['gauges'], item[name] = survey(model, seat, bvh, model.owner[subset], offset)
        if verify_views:
            item['inspection'] = lower_views(model,seat,bvh)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous', default='1581063')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    here = HERE.relative_to(HERE.parents[1]).as_posix()
    prior = subprocess.check_output(['git', 'show', args.previous+':'+here+'/f5f_2seat.glb'],
                                    cwd=HERE.parents[1])
    report = {
        'description': 'Seat-relative dimensions in mm, +X right, +Y up. First opaque hit on '
                       'the grey casting including folded ends. Fixed 2 mm grid, x ±435 '
                       '(centre region ±365), y -398 to -86 on the panel plane. Both views '
                       'are perspective. The main camera is 235 mm lower and 66 mm forward.',
        'previous': measure(prior), 'current': measure((HERE/'f5f_2seat.glb').read_bytes(),verify_views=True)}
    (HERE/'_renders'/'panel_fit.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf8')
    for name in ('front','rear'):
        for which in ('previous','current'):
            station_data = report[which][name]
            geom = station_data['gauges']
            print(name, which, 'flat width',geom['flat_span'],'radar',geom['radar'],
                  'gaps',geom['lateral_gap'],geom['vertical_gap'],geom['ALR_to_engine'])
            print([(k, station_data[k]['field']['bare_pct'], station_data[k]['ASI_to_brow_mm'],
                    station_data[k]['ADI_to_brow_mm']) for k in ('eye','main')])
        g = report['current'][name]['gauges']
        assert (g['lateral_gap'],g['vertical_gap']) == (2.86,3.86)
        assert g['radar']['size'] == ([152.,150.] if name == 'front' else [156.,154.])
        bottom = g['lower']
        print(name,'lower cases',bottom)
        expected = [2.17, 2.17] if name == 'front' else [5.67, 5.67, 5.67]
        assert np.allclose(bottom['horizontal_gap_mm'], expected, atol=.015)
        assert bottom['swept_standby_clearance_mm'] > 3.2
        assert bottom['hook_x_mm'] == (-278. if name == 'front' else -244.)
    front = report['current']['front']['gauges']
    assert front['EGT']['size']==[50.8,50.8] and front['ALR_to_engine']==16.35


if __name__ == '__main__':
    main()
