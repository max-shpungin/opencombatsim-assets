"""Measure proximity of the moving stick to independent leg-posture proxies.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

A sensitivity study for a seated evaluation. No occupant mesh, compressible
clothing, hand thickness or individual flight-gear measurements are implied.
The canonical mechanical and leg-opening checks run separately.
"""
import json
from pathlib import Path
import re
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
from hotas_checks import Flight, bvh
from leg_audit import FITS, pose, bearing, Export, EYES


def occupant(ankles, side, fit, x, hip_radius):
    """Station axes to glTF. Complete the knee-to-ankle tube with a
    straight tapered thigh. Use the leg survey's conservative sampling
    increment on both links. Keep the shared knee on both paths.
    """
    shin, r = pose(ankles, fit, x)
    hip = np.array([98., -40., -660.])
    u = np.linspace(0., 1., len(r))
    thigh = hip + (shin[:, :1]-hip)*u[:, None]
    top = np.sqrt((hip_radius+(fit[2]-hip_radius)*u)**2 + (.5*fit[0]/(len(r)-1))**2)
    for xyz, radii in ((thigh, top), (shin, r)):
        yield xyz[:, :, [0,2,1]]*[side, 1, -1], radii


class Stick:
    def __init__(self, model, seat):
        rig = Flight(model, None)
        prefix = ('front_', 'rear_')[seat]
        self.parts = [prefix + k for k in ('stick_roll', 'trim_roll', 'nosewheel_steering',
                      'stick_trigger', 'radar_search', 'pitch_damper_cutoff', 'weapon_release')]
        self.eye = EYES[seat]
        pieces = [rig.xyz(k) for k in self.parts]
        self.end = np.cumsum([len(t) for t in pieces])
        tri = np.concatenate(pieces)-self.eye
        self.tree = bvh(tri)
        self.lo, self.hi = tri.min((0,1)), tri.max((0,1))
        # Instead of rebuilding a tree at every angle, transform the
        # leg centres with the inverse rigid transform of the grip.
        up = rig.sweep(prefix+'stick_pitch_roll', 23, 0, 22., -11.)
        side = rig.sweep(prefix+'stick_roll', 25, 2, -24., 12.)
        self.path = np.array([p@q for p in up for q in side])
        self.angles = [(i,j) for i in range(-11,12) for j in range(12,-13,-1)]
        assert len(self.path)==len(self.angles)==575
        inverse = np.linalg.inv(self.path)
        self.rot = inverse[:,:3,:3].transpose(0,2,1)
        self.shift = self.eye@self.rot + inverse[:,:3,3]-self.eye
        assert abs(self.rot@self.rot.transpose(0,2,1)-np.eye(3)).max()<1.e-6
        assert abs(self.path[287]-np.eye(4)).max()<1.e-6

    def worst(self, probes, radius, rudder, brake, axes):
        """Find the minimum over all 462 foot postures at every requested
        stick angle. Rigid motion preserves the radius of a covering sphere.
        Prune an entire group only if even its nearest point cannot win.
        """
        n, levels = probes.shape[:2]
        assert n==462 and levels==len(radius)
        total, best, sample = 0, np.inf, None

        def points(a, k, b):
            nonlocal total, best, sample
            q = np.einsum('ni,nij->nj', probes[b,k], self.rot[a]) + self.shift[a]
            distances = np.array([self.tree.find_nearest(o)[-1] for o in q.tolist()])
            gaps = distances-radius[k]
            t = gaps.argmin()
            total += len(q)
            if gaps[t]<best:
                best = float(gaps[t])
                sample = int(a[t]), int(k[t]), int(b[t]), q[t]

        # Start with both end stops and the central posture for an upper
        # bound. All omitted combinations still enter the search below.
        first = [a for a in axes if a in (0,24,287,550,574)] or [axes[0]]
        ends = np.flatnonzero(np.isin(rudder,[-16,0,16]) & np.isin(brake,[0,-13]))
        points(*(v.ravel() for v in np.meshgrid(first, np.arange(levels), ends)))
        def bounds(data):
            mid = (data.max(axis=0)+data.min(axis=0))*.5
            span = np.linalg.norm(data-mid,axis=-1).max(axis=0)
            return mid, span
        def possible(q, limit):
            delta = np.maximum(0., np.maximum(q-self.hi,self.lo-q))
            ids = np.flatnonzero(np.linalg.norm(delta,axis=-1)<=limit)
            dist = np.array([self.tree.find_nearest(t)[-1] for t in q[ids].tolist()])
            return ids[dist<=limit[ids]]

        # First bound each of 57 link stations across the whole pedal
        # grid. Then use a tighter bound per rudder position and station.
        mid, span = bounds(probes)
        q = mid@self.rot[axes] + self.shift[axes,None,:]
        limit = best+radius+span+.002
        passed = possible(q.reshape(-1,3), np.tile(limit,len(axes)))
        if len(passed):
            ia, k = np.divmod(passed, levels)
            turns = axes[ia]
            per_angle = np.stack([np.flatnonzero(rudder==v) for v in np.unique(rudder)])
            assert per_angle.shape==(33,14)
            centre, extent = bounds(probes[per_angle].transpose(1,0,2,3))
            # Process bounded batches to avoid retaining all expanded points.
            for i in range(0,len(k),384):
                s = slice(i,i+384)
                a, g = turns[s], k[s]
                q = centre[:,g].transpose(1,0,2)@self.rot[a] + self.shift[a,None,:]
                limit = best + radius[g,None]+extent[:,g].T+.002
                ready = possible(q.reshape(-1,3),limit.ravel())
                if len(ready):
                    ia, loc = np.divmod(ready,len(per_angle))
                    points(a[ia].repeat(14), g[ia].repeat(14), per_angle[loc].ravel())
        a,k,b,q = sample
        hit, _, which, dist = self.tree.find_nearest(q)
        part = self.parts[np.searchsorted(self.end,which,side='right')]
        fixed = np.array(hit)+self.eye
        actual = self.path[a,:3,:3]@fixed+self.path[a,:3,3]-self.eye
        assert abs(np.linalg.norm(actual-probes[b,k])-radius[k]-best)<.002
        return dict(mm=round(best,3), stick_deg=self.angles[a], part=part,
                    pedal_deg=[int(rudder[b]),int(brake[b])], link_step=k,
                    radius_mm=round(float(radius[k]),4), direct_samples=total,
                    surface_mm=actual.round(3).tolist(), centre_mm=probes[b,k].round(3).tolist())


def measure(model):
    result = dict(sha256=model.hash, fits=FITS, hip_radius_mm=76., grid=[23,25,33,14], cases={})
    for seat in (0,1):
        stick = Stick(model, seat)
        for side in (-1,1):
            rudder, brake, ankles = bearing(model,seat,side)
            for name, fit in FITS.items():
                for x in (148,166,184):
                    label = f'{seat}/{side}/{name}/{x}'
                    parts = occupant(ankles,side,fit,x,76.)
                    row = result['cases'][label] = {}
                    for item, (probe, rad) in zip(('thigh','shin'),parts,strict=True):
                        row[item] = stick.worst(probe,rad,rudder,brake,np.arange(575))
                        if item=='thigh':
                            row['centred'] = stick.worst(probe,rad,rudder,brake,np.array([287]))
                    if name=='long':
                        for r in (66,86):
                            p, t = next(occupant(ankles,side,fit,x,r))
                            row[f'hip_{r}'] = stick.worst(p,t,rudder,brake,np.arange(575))
    assert len(result['cases'])==36
    result['minima_mm'] = {
        key: min(c[key]['mm'] for c in result['cases'].values() if key in c)
        for key in ('thigh','shin','centred','hip_66','hip_86')}
    result['possible_contact'] = [k for k,c in result['cases'].items() if c['thigh']['mm']<=0.]
    print(result['sha256'],result['minima_mm'],flush=True)
    print('Thigh contact candidates',result['possible_contact'],flush=True)
    return result


def crosscheck(model):
    """Exhaustively measure sample groups in the opposite direction.
    Move the triangles in world space and keep all the leg centres fixed.
    """
    rig = Flight(model,None)
    count = 0
    for seat,side,name,x,angles in ((0,-1,'long',148,[0,287,550]),
                                    (1,1,'middle',166,[34,321,574]),
                                    (0,-1,'compact',184,[187,20])):
        rudder,brake,legs = bearing(model,seat,side)
        stick = Stick(model,seat)
        for probes,r in occupant(legs,side,FITS[name],x,76.):
            value = stick.worst(probes,r,rudder,brake,np.array(angles))['mm']
            least = np.inf
            for a in angles:
                q = stick.path[a]
                triangles = np.concatenate([rig.move(rig.xyz(k),q) for k in stick.parts])
                surface = bvh(triangles-EYES[seat])
                raw = [surface.find_nearest(p)[-1] for p in probes.reshape(-1,3).tolist()]
                gaps = np.array(raw).reshape(probes.shape[:2])-r
                least = min(least,float(gaps.min()))
                count += len(raw)
            assert abs(least-value)<.0015,(least,value)
    return count


def main(args):
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous',action='append',default=[])
    opt = parser.parse_args(args)
    file = ROOT/'f5f_2seat.glb'
    for rev in [*opt.previous, None]:
        source = file.read_bytes()
        if rev:
            assert re.fullmatch(r'[a-f0-9]{7,40}',rev)
            key = rev+':'+file.relative_to(ROOT.parents[1]).as_posix()
            source = subprocess.check_output(['git','show',key],cwd=ROOT.parents[1])
        model = Export(source,read_art=False)
        data = measure(model)
        data['direct_crosscheck_points'] = crosscheck(model)
        data['frame'] = 'Per eye in mm. +X right, +Y up, -Z forward.'
        data['limits'] = ('Posture sensitivity only. Assumed radii and hip location. '
                          'No hand, gloves, flight suit deformation or seat adjustment. '
                          'The individual switches are in their exported positions.')
        target = ROOT/'_renders'/('stick_fit_'+rev+'.json' if rev else 'stick_fit.json')
        target.write_text(json.dumps(data,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    main(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
