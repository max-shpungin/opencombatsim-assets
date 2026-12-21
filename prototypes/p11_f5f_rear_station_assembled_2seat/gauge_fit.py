"""Read the clamp-mounted cases and exposed fasteners directly from the packed P-11 GLB.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from collections import Counter
import json
import sys

import numpy as np

from instrument_audit import EYES, Export, HERE, OFFSETS, clip, motion, radial_extent
sys.path.insert(0, str(HERE.parents[1]/'tools'/'blender'))
from f5e_cockpit.f2_gauges import PROFILES, cases, mounts, pressure_plate


# Express every point relative to the main casting, mm, right, up, aft.
EYE_SAMPLES = np.array([(x,0,700) for x in OFFSETS]+[
    (-110,0,700),(110,0,700),(0,70,595),(0,-50,635),
    (-110,0,590),(110,0,590),(0,145,700),(0,-65,590)])
EPS = .001
RIM = 'SATIN_BLACK_PHENOLIC'
GLASS = 'Domed instrument crystal'
SHAFT = 'Blue black anodized edges'
ENAMEL = 'FS_36231 panel enamel'
CARRIER = 'FS_36231_DARK_GULL_GRAY'
PLATE = 'FS_37038_INSIGNIA_FLAT_BLACK'
SCREW = 'F-2 mechanical inscriptions'


def ring(vertices, center, depth, radius, sectors):
    """Match every expected perimeter vertex in a referenced triangle."""
    pts = vertices[abs(vertices[:,2]-depth)<EPS,:2]-center
    pts = pts[abs(np.linalg.norm(pts,axis=1)-radius)<EPS]
    assert len(pts)>=sectors, (center,depth,radius,len(pts))
    phase = 2*np.pi*np.arange(sectors)/sectors
    expected = radius*np.column_stack((np.cos(phase),np.sin(phase)))
    error = np.linalg.norm(pts[None,:,:]-expected[:,None,:],axis=2)
    best = error.argmin(1)
    assert error.min(1).max()<EPS, (center,depth,radius)
    return pts[best]+center


def aperture(chart, lip, face, depth):
    """Project the entire chart onto the open lip. Test each flat of its polygon."""
    edge = np.roll(lip,-1,axis=0)-lip
    normal = np.column_stack((-edge[:,1],edge[:,0]))/np.linalg.norm(edge,axis=1)[:,None]
    t = (depth-face)/(EYE_SAMPLES[:,2]-face)
    xy = chart[None,:,:]+t[:,None,None]*(EYE_SAMPLES[:,None,:2]-chart[None,:,:])
    gaps = (xy @ normal.T - (normal*lip).sum(1)).min(axis=(1,2))
    assert gaps.min()>.1, gaps
    return [float(gaps[:len(OFFSETS)].min()),float(gaps.min())]


def bearing(tri):
    """Require the full disk to land on one continuous seated surface."""
    surface = tri[:,:,:2]
    counts = Counter(tuple(sorted((tuple(a),tuple(b)))) for t in surface
                     for a,b in zip(t,t[[1,2,0]]))
    boundary = np.array([edge for edge,n in counts.items() if n==1])
    v = boundary[:,0]
    edge = boundary[:,1]-v

    def distance(center, radius):
        q = surface-center
        s = np.roll(q,-1,axis=1)
        cross = q[:,:,0]*s[:,:,1]-q[:,:,1]*s[:,:,0]
        assert ((cross.min(1)>=-EPS)|(cross.max(1)<=EPS)).any(), center
        u = v-center
        t = np.clip(-(edge*u).sum(1)/(edge*edge).sum(1),0,1)
        margin = np.linalg.norm(u+t[:,None]*edge,axis=1).min()-radius
        assert margin>0, (center,margin)
        return float(margin)
    return distance


def station(model, seat):
    prefix, stem = ('Rear_','Instructor') if seat else ('','Pilot')
    base = EYES[seat]-[0,0,700]
    fixed = {p.material:p.xyz[p.faces]-base for p in model.parts
             if p.node==stem+'_Fittings'}
    decorated = {p.material:p.xyz[p.faces]-base for p in model.parts
                 if p.node==stem+'_Panels'}
    plate_x,plate_z,step,outline = pressure_plate(seat)
    seats = {}
    for depth,tri in [(0.,fixed[ENAMEL]),(step+4.6,fixed[PLATE])]+(
            [(13.,decorated[CARRIER])] if seat else []):
        flat = tri[(abs(tri[:,:,2]-depth)<EPS).all(1)]
        seats[depth] = bearing(flat)
    for dx,dz in outline:
        p = np.array([plate_x+dx,plate_z+dz])
        for plane in (step,step+4.6):
            assert np.linalg.norm(fixed[PLATE]-[*p,plane],axis=2).min()<EPS
        seats[step](p,0)
    letters = decorated['F5E engraved instrument artwork']
    patch = letters[(abs(letters-[plate_x,plate_z,step+4.7])<[13,18,EPS]).all((1,2))]
    assert len(patch)==28
    backing = np.unique(patch.reshape(-1,3),axis=0)
    assert len(backing)==56
    label_gap = min(seats[step+4.6](v[:2],0) for v in backing)

    # Broad phase against all indexed triangles, including adjacent hardware.
    tri = model.tri-base
    lo,hi = tri.min(1),tri.max(1)
    near = ((hi>[-180,-505,-.1])&(lo<[395,-105,22])).all(1)
    tri,lo,hi = tri[near],lo[near],hi[near]
    names = np.array([p.material for p in model.parts])[model.owner[near]]
    drives = np.array([p.drive for p in model.parts])[model.owner[near]]

    def cylinder(center, depth, radius, rise, needle=None):
        # The fitted cylinder overestimates the polygonal silhouette.
        # Skip its own triangles and the contact plane only.
        origin = np.array([*center,depth])
        box = ((hi-origin>[-radius-9,-radius-9,EPS]) &
               (lo-origin<[radius+9,radius+9,rise])).all(1)
        gap = 9.
        for i in np.flatnonzero(box):
            p = tri[i]-origin
            if needle:
                own = (names[i] in (RIM,GLASS,SHAFT,'F-2 engine backlit artwork',
                                    'F-2 flight backlit artwork') or drives[i].startswith(needle))
            else:
                own = names[i]==SCREW
            if own and np.linalg.norm(p[:,:2],axis=1).max()<radius+EPS:
                continue
            poly = clip(clip(p,EPS,1),rise,-1)
            if len(poly):
                gap = min(gap,radial_extent(poly)[0]-radius)
                assert gap>0, (center,names[i],p,gap)
        return float(gap)

    rows, heads = {}, []
    walls = fixed[RIM].reshape(-1,3)
    crowns = fixed[SHAFT].reshape(-1,3)
    crystals = fixed[GLASS].reshape(-1,3)
    for kind,side,x,z,d,od in cases(seat):
        assert od=={'Trim':26.5,'Hydraulic':28.5}.get(kind,50.8)
        center = np.array([x,z])
        name = (kind+side).replace('-','_')
        needle = prefix+'Needle_'+name+'_'
        opening,width,rise,cap = PROFILES[kind]
        n = 32 if od>50 else 24
        face = d+(3.86 if kind=='Trim' else 5.08)
        lip = face+rise
        spindle = model.spindles[needle+'0']-base
        assert np.linalg.norm(spindle-[x,z,face+(.90 if kind=='RPM' else .30)])<EPS
        art = 'F-2 '+('flight' if kind=='Trim' else 'engine')+' backlit artwork'
        chart = ring(decorated[art].reshape(-1,3),center,face,opening,n)
        lower = ring(walls,center,face,opening,n)
        assert np.max(abs(chart-lower))<EPS
        foot = ring(walls,center,d,od/2,n)
        rim = ring(walls,center,lip,od/2-width,n)
        # The glass must meet the conical seat at every sector.
        radius = od/2-width-(od/2-width-opening)*.31/rise
        glass = ring(crystals,center,lip-.31,radius,n)
        assert np.max(abs(glass-(rim+(lower-rim)*.31/rise)))<EPS
        assert np.linalg.norm(crystals-[x,z,lip-.14],axis=1).min()<EPS
        assert np.linalg.norm(crowns-[x,z,face+cap+.02],axis=1).min()<EPS
        assert lip-.31-(face+cap+.02)>.15
        rows[name] = dict(center_mm=[x,z,d],diameter_mm=round(float(np.ptp(foot[:,0])),3),
                          bearing_mm=seats[d](center,od/2),aperture_mm=aperture(chart,rim,face,lip),
                          clearance_mm=cylinder(center,d,od/2,lip-d,needle))

    screws = decorated[SCREW].reshape(-1,3)
    screw_art, = [p for p in model.parts if p.node==stem+'_Panels' and p.material==SCREW]
    assert screw_art.atlas=='E3_Legends' and not screw_art.drive
    uv = screw_art.uv[screw_art.faces].reshape(-1,2)
    for x,z,d,r,h in mounts(seat):
        center = np.array([x,z])
        ring(screws,center,d,r,10 if r>2.8 else 8)
        if h>2:
            ring(screws,center,d+.70*h,.84*r,10)
        assert np.linalg.norm(screws-[x,z,d+h],axis=1).min()<EPS
        # Recover the recessed drive's angle from the measured +X vertex
        # and the vertex on the axis. glTF V increases down the chart.
        start,end = (uv[np.linalg.norm(screws-p,axis=1).argmin()] for p in
                     ([x,z,d+h],[x+r,z,d]))
        a,b = end-start
        phase = float(np.degrees(np.arctan2(-b,a)))
        assert abs(phase-(4+round(37*x+47*z+23*d)%82))<.002
        heads.append(dict(center_mm=[x,z,d],radius_mm=r,height_mm=h,
                          uv_turn_deg=round(phase,2),bearing_mm=seats[d](center,r),
                          clearance_mm=cylinder(center,d,r,h)))
    assert len(rows)==(13,12)[seat] and len(heads)==(25,23)[seat]
    return dict(cases=rows,heads=heads,pressure_text_land_mm=label_gap)


def main():
    model = Export((HERE/'f5f_2seat.glb').read_bytes(),read_art=False)
    report = dict(sha256=model.hash)
    for seat,key in enumerate(('pilot','instructor')):
        entry = report[key] = station(model,seat)
        rows,heads = list(entry['cases'].values()),entry['heads']
        print(key,len(rows),'cases and',len(heads),'heads')
        print('Minimum bearing and external clearance (mm)',
              *(round(min(x[k] for x in rows+heads),4) for k in ('bearing_mm','clearance_mm')))
        print('Complete chart visibility, seated and moved (mm)',
              np.min([r['aperture_mm'] for r in rows],axis=0).round(4))
    sweeps = motion(model)
    assert not sweeps['conflicts'], sweeps['conflicts']
    report['motion'] = dict(rotors=len(sweeps['rotors']),margin_mm=sweeps['margin_mm'])
    print(report['motion'])
    (HERE/'_renders'/'gauge_fit.json').write_text(json.dumps(report,indent=2)+'\n','utf8')


if __name__ == '__main__':
    main()
