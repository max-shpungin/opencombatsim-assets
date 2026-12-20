"""Leg-opening survey of delivered triangles. Run with Blender in background.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
import sys
from pathlib import Path

from mathutils.bvhtree import BVHTree
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
from instrument_audit import Export, EYES


# Engineering probes, not anthropometric scores. Measure hip to knee
# and knee to ankle (mm). Last three dimensions include the clothing.
FITS = {
    'compact': (420., 405., 60., 56., 42.),
    'middle': (447., 428., 63., 61., 45.),
    'long': (476., 460., 68., 66., 49.),
}


def turn(angles, y, z):
    a = np.radians(angles)
    return np.cos(a)*y-np.sin(a)*z, np.sin(a)*y+np.cos(a)*z


def bearing(model, st, side):
    prefix = ('front_', 'rear_')[st]
    suffix = ('l', 'r')[side == 1]
    nodes = {n['extras']['ocs_control_id']: n for n in model.nodes
             if 'ocs_control_id' in n.get('extras', {})}

    def pivot(item, stroke):
        n = nodes[prefix+item+suffix]
        assert n['extras']['ocs_axis']=='x' and n['extras']['ocs_range_deg']==stroke
        q = model.transforms[n['name']][:3,3]*1000-EYES[st]
        return q[[0,2,1]]*[side,-1,1]

    foot = pivot('rudder_pedal_', -32.)
    toe = pivot('toe_brake_', -13.)
    assert np.allclose(foot, [176,840,-819], atol=.02)
    assert np.allclose(toe-foot, [0,0,78], atol=.02)
    rudder, brake = [a.ravel() for a in np.meshgrid(np.arange(-16,17), np.arange(0,-14,-1))]
    # Place a boot at the middle of the rudder tread near h=35.
    # Ankle relative to this contact in the moving shoe's YZ plane.
    dy, dz = turn(brake, -87., 35.-62.)
    y, z = turn(rudder, toe[1]-foot[1]+dy, toe[2]-foot[2]+dz)
    return rudder, brake, foot + np.stack((0*y,y,z), axis=1)


def pose(ankles, fit, x_knee, rise=0.):
    # Pilot hips relative to the actual cushion and design eye. The knee
    # bends toward the underside of the panel. Project the link lengths
    # onto the sagittal plane after allowing for lateral hip/knee offsets.
    hip = np.array([98., -40., -660.+rise])
    femur, tibia, rk, rc, ra = fit
    upper = femur**2 - (x_knee-hip[0])**2
    lower = tibia**2 - (x_knee-ankles[:,0])**2
    v = (ankles-hip)[:,1:]
    d = np.linalg.norm(v,axis=1)
    along = (d*d+upper-lower)/(2*d)
    lift = upper-along*along
    if not (lift>0).all():
        raise ValueError('Unreachable ankle in this test fixture')
    knee = np.full_like(ankles, x_knee)
    knee[:,1:] = hip[1:] + (along/d)[:,None]*v + (np.sqrt(lift)/d)[:,None]*v[:,::-1]*[-1,1]
    assert np.allclose(np.linalg.norm(knee-hip,axis=1),femur,atol=.001)
    assert np.allclose(np.linalg.norm(knee-ankles,axis=1),tibia,atol=.001)

    # Convex swept tube between neighbouring spheres. The enlargement
    # bounds any intermediate sphere (weighted squared endpoint distance
    # exceeds the centre distance squared by t*(1-t)*step**2 at most).
    t = np.linspace(0.,1.,57)
    r = np.interp(t, [0.,.375,1.], [rk,rc,ra])
    radius = np.sqrt(r*r+(.5*tibia/(len(t)-1))**2)
    return knee[:,None,:]+(ankles-knee)[:,None,:]*t[None,:,None], radius


class Surface:
    def __init__(self, model, seat, side):
        xyz = (model.tri-EYES[seat])[:,:,[0,2,1]]*[side,-1,1]
        # The whole instrument-panel, corner and pedestal area. Exclude
        # the intentional contact of the feet with their driven pedals.
        names = np.array([p.node for p in model.parts])
        keep = [p.opaque and not p.node.startswith(('Brake_','Rudder_'))
                for p in model.parts]
        valid = np.asarray(keep)[model.owner]
        low, high = xyz.min(axis=1),xyz.max(axis=1)
        def select(lo,hi):
            return valid & ((low < hi) & (high > lo)).all(axis=1)

        def tree(mask):
            t = xyz[mask].reshape(-1,3)
            return BVHTree.FromPolygons(t.tolist(),np.arange(len(t)).reshape(-1,3).tolist(),
                                        all_triangles=True),names[model.owner[mask]]

        # Follow the old or current intercom station for comparisons.
        key = ('', 'rear_')[seat]+'intercom_volume_knob'
        item = next(n for n in model.nodes if n.get('extras',{}).get('ocs_control_id')==key)
        datum = model.transforms[item['name']][:3,3]*1000-EYES[seat]
        depth, z = -datum[2],datum[1]
        self.trees = {
            'opening': tree(select((0.,465.,-800.), (376.,754.,-350.))),
            'upper_inner': tree(select((76.,depth-37.,z-30.), (146.,depth+31.,z+33.)))
        }

    def throat(self):
        scene, _ = self.trees['opening']
        widths = []
        for z in range(-710, -577, 4):
            for y in range(688, 695):
                # Measure the actual inner and outer skin at the sill.
                lo = scene.ray_cast((176,y,z),(-1,0,0),169)[0]
                hi = scene.ray_cast((176,y,z),(1,0,0),160)[0]
                assert lo is not None and hi is not None, (y,z)
                widths.append(hi.x-lo.x)
        return [round(min(widths),2),round(max(widths),2)]

    def margins(self, probes, radii, rudder, brake):
        poses, count = probes.shape[:2]
        points = probes.reshape(-1,3).tolist()
        results = {}
        for label,(scene, owners) in self.trees.items():
            distances = np.array([scene.find_nearest(p)[-1] for p in points])
            gaps = distances.reshape(poses,count)-radii
            i,j = np.unravel_index(gaps.argmin(),gaps.shape)
            near,_,idx,_ = scene.find_nearest(points[i*count+j])
            results[label] = dict(gap=round(float(gaps[i,j]),3),owner=str(owners[idx]),
                                  nearest=np.round(list(near),2).tolist(),
                                  point=probes[i,j].round(2).tolist(),
                                  pose_deg=[int(rudder[i]),int(brake[i])],
                                  positions_at_risk=int((gaps.min(axis=1)<=0.).sum()))
        return results


def inspect(model):
    trials = {}
    for seat in range(2):
        for side in (-1,1):
            surf = Surface(model,seat,side)
            rudder,brake,ankles = bearing(model,seat,side)
            record = dict(width_mm=surf.throat(),positions=len(rudder),tests={})
            for name,fit in FITS.items():
                for x in (148., 166., 184.):
                    points,radii=pose(ankles,fit,x)
                    margins=surf.margins(points,radii,rudder,brake)
                    record['tests'][name+'_'+str(int(x))]=margins
            record['posture'] = {}
            for x,rise in ((130.,32.),(110.,45.)):
                points,radii=pose(ankles,FITS['long'],x,rise)
                record['posture'][f'long_{int(x)}_rise_{int(rise)}'] = surf.margins(
                    points,radii,rudder,brake)
            trials[str(seat)+'/'+str(side)] = record
    return trials


def report(model, tag):
    trials = inspect(model)
    print(tag,model.hash)
    result = dict(sha256=model.hash,hip_mm=[98,-40,-660],fits_mm=FITS,stations=trials)
    for group in ('tests','posture'):
        checks = [row for t in trials.values() for row in t[group].values()]
        count = sum(t['positions']*len(t[group]) for t in trials.values())
        worst = {k:min(row[k]['gap'] for row in checks) for k in ('opening','upper_inner')}
        at_risk = sum(row['opening']['positions_at_risk'] for row in checks)
        result[group] = dict(positions=count,minimum_mm=worst,positions_at_risk=at_risk)
        print(group,result[group])
    file=ROOT/'_renders'/('leg_openings'+tag+'.json')
    file.write_text(json.dumps(result,indent=2)+'\n', encoding='utf8')
    return result


def main():
    if '--' in sys.argv and '--previous' in sys.argv[sys.argv.index('--'):]:
        import re
        import subprocess
        base=sys.argv[sys.argv.index('--previous')+1]
        assert re.fullmatch('[a-f0-9]{7,40}',base)
        key=base+':'+ROOT.relative_to(ROOT.parents[1]).as_posix()+'/f5f_2seat.glb'
        prior=subprocess.check_output(['git','show',key],cwd=ROOT.parents[1])
        report(Export(prior,read_art=False),'_'+base)
    survey=report(Export((ROOT/'f5f_2seat.glb').read_bytes(),read_art=False),'')
    assert len(survey['stations'])==4
    assert all(s['width_mm'][0]>200 for s in survey['stations'].values())
    assert survey['tests']['positions']==16632 and survey['posture']['positions']==3696
    for group in ('tests','posture'):
        assert not survey[group]['positions_at_risk']
        assert min(survey[group]['minimum_mm'].values())>0


if __name__=='__main__':
    main()
