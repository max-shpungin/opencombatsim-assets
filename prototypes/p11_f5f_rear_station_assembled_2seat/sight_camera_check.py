"""Check actual shelf triangle coverage, camera slide, lens and combiner clearances.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
from math import cos, radians, tan
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0,str(HERE))
from instrument_audit import Export


def ledges(model):
    checks = {}
    for seat,(dy,dz) in enumerate(((0.,0.),(-1430.,130.))):
        # Convert glTF mm to the station's X, forward, up convention.
        t = model.tri[:,:,[0,2,1]] * [1,-1,1] - [0,dy,dz]
        on = np.flatnonzero(np.max(abs(t[:,:,2]+511),axis=1)<.001)
        for side in (-1,1):
            faces = t[on,:,:2]*[side,1]
            a,b,c = faces.transpose(1,0,2)
            u,v = b-a,c-a
            def cross(p,q):
                return p[...,0]*q[...,1]-p[...,1]*q[...,0]
            det = cross(u,v)
            assert abs(det).min()>1.e-6
            for y0,y1 in (((105,254) if side<0 else (80,233)),(529,668)):
                # The original opening tapers over the last 53 mm at the
                # far wall. Check the exposed land right into both reveals.
                samples=[]
                for x,lo,hi in ((429.85,.1,.1),(432.57,.1,.1),(434.96,.1,.1),
                                (435.09,.45,.55),(435.39,.91,1.32),(435.8,1.56,2.02),
                                (436.43,1.9,2.4),(436.96,1.93,2.59),(437.1,3.9,48.5),
                                (438.04,4.05,49.1),(438.94,4.06,49.4)):
                    samples.extend((x,y) for y in np.arange(y0+lo,y1-hi,.30987))
                p = np.asarray(samples)[:,None]-a
                ub,vb = cross(p,v)/det,cross(u,p)/det
                weights=np.minimum(np.minimum(ub,vb),1.-ub-vb)
                uncovered=(weights.max(1)<-1.e-6)
                doubled=((weights>1.e-6).sum(1)>1)
                key=f"{seat}_{'L' if side<0 else 'R'}_{y0}"
                checks[key]=dict(count=len(p),holes=int(uncovered.sum()),overlap=int(doubled.sum()))
                for issue,mask in (('gap',uncovered),('double',doubled)):
                    if mask.any():
                        i=int(np.flatnonzero(mask)[0])
                        print(key,issue,samples[i],int(mask.sum()),
                              [model.parts[model.owner[ix]].node for ix in on[weights[i]>1.e-6]])
    return checks


def raised_sills(model):
    """Sample the eight raised lips separately from the long console joint.

    Dimensions are fixed test stations. Follow the two changes of taper in
    each reveal, checking for a single bearing surface almost to both ends.
    Confirm the optically active patch slopes into the bay on each side.
    """
    openings = {
        (0,-1): ((105,256,-492,-365,187),(298,544,-475,-312,452)),
        (1,-1): ((100,245,-494,-368,183),(340,546,-476,-310,448)),
        (0, 1): ((136,300,-493,-367,216),(528,677,-470,-315,618)),
        (1, 1): ((145,304,-492,-376,214),(541,675,-462,-321,612))}
    result = {}
    def cross(a,b):
        return a[...,0]*b[...,1]-a[...,1]*b[...,0]
    for (station,side),pairs in openings.items():
        t = model.tri[:,:,[0,2,1]]*[side,-1,1]-[0,-1430.*station,130.*station]
        for near,far,sill,top,lamp in pairs:
            samples = []
            for x in (435.04,435.75,436.42,436.51,437.11,438.94,440.15,442.5,446.1,448.43):
                trim = np.interp(x,[435,436.5,448.5],[0,1.71,4.56])
                samples.extend((x,y) for y in np.arange(near+trim+.024,far-trim-.02,.2697))
                samples.append((x,far-trim-.015))
            at = (abs(t[:,:,2]-sill).max(1)<.002)&(t[:,:,0].max(1)>435.)
            at &= (t[:,:,1].max(1)>near)&(t[:,:,1].min(1)<far)
            a,b,c = t[at,:,:2].transpose(1,0,2)
            p,u,v = np.asarray(samples)[:,None]-a,b-a,c-a
            det = cross(u,v)
            assert len(det) and abs(det).min()>1.e-6,(station,side,near)
            r,s = cross(p,v)/det,cross(u,p)/det
            w = np.minimum(np.minimum(r,s),1.-r-s)
            holes,doubled = w.max(1)<-1.e-6,(w>1.e-6).sum(1)>1
            # The lens centre and tilt are measured on the export.
            centre = np.array([441.08,lamp,top-17.33])
            dx,dy,dz = (t-centre).transpose(2,0,1)
            lens = (abs(abs(dx)-5.63)<.002)&(abs(abs(dy)-11.)<.002)
            lens &= abs(dx*4.13+dz*5.63)<.016
            pane = t[lens.all(1)]
            assert len(pane)==2,(station,side,lamp,pane)
            a,b,c = pane.transpose(1,0,2)
            area = np.linalg.norm(np.cross(b-a,c-a),axis=1).sum()*.5
            assert abs(area-44.*np.hypot(5.63,4.13))<.01,(station,side,lamp,area)
            key = f"{station}_{'L' if side<0 else 'R'}_{near}"
            result[key] = dict(count=len(samples),holes=int(holes.sum()),overlap=int(doubled.sum()),
                               sill_mm=sill,lens_mm2=float(area))
            assert not holes.any() and not doubled.any(),(key,result[key])
    return result


def bow_joint(model):
    """Rule out a transverse sheet behind the pilot's gear-pull bay.

    The two lofts share an outline below the sill. A nearly edge-on face
    across their internal join can win individual MSAA depth samples even
    though the outward wall is watertight.
    """
    f = np.concatenate([part.xyz[part.faces] for part in model.parts
                        if part.node=='CockpitTub_Front'])
    transverse = (abs(f[:,:,2]+590).max(1)<.002)&(f[:,:,1].min(1)<-260.)
    y,z = np.meshgrid(np.linspace(-591.5,-588.5,25),np.linspace(-510.94,-391.,481))
    samples = np.column_stack((z.ravel(),y.ravel()))
    result = {}
    for key,side in (('L',-1),('R',1)):
        inside = transverse&((side*f[:,:,0]).max(1)>439.)
        wall = (abs(f[:,:,0]*side-448.5).max(1)<.002)&(f[:,:,2].min(1)<-588.)
        wall &= (f[:,:,2].max(1)>-592.)&(f[:,:,1].min(1)<-390.)
        a,b,c = f[wall,:,1:].transpose(1,0,2)
        def det(x,y):
            return x[...,0]*y[...,1]-x[...,1]*y[...,0]
        q,u,v = samples[:,None]-a,b-a,c-a
        area = det(u,v)
        assert len(area) and np.min(abs(area))>1.e-6
        k,l = det(q,v)/area,det(u,q)/area
        side_test = np.minimum(np.minimum(k,l),1.-k-l)
        missing = side_test.max(1)<-1.e-6
        result[key] = dict(internal_faces=int(inside.sum()),checks=len(samples),
                           missing_skin=int(missing.sum()))
    return result


def camera(model):
    by_id={n['extras']['ocs_control_id']:n for n in model.nodes if 'ocs_control_id' in n.get('extras',{})}
    keys=('sight_camera_load_lock','sight_camera_f_stop')
    button,wheel=[by_id[k] for k in keys]
    e=button['extras']
    assert e['ocs_axis']=='z' and e['ocs_spring_rest']==0 and e['ocs_control_kind']=='momentary'
    assert abs(e['ocs_travel_mm']-6.3)<.00001
    assert wheel['extras']['ocs_legend']=='2.8D,5.6,11,22B'
    assert wheel['extras']['ocs_stops_deg']=='-64,-20,20,64'
    def verts(n):
        return np.vstack([p.xyz for p in model.parts if p.node==n['name']])
    xyz=verts(button)
    # The cap has a drilled centre. Read both alignment heights from the
    # blind bore instead of assuming the pivot is on its centreline.
    drill=xyz[abs(xyz[:,2]+555.9)<.003]
    assert len(drill)>=12
    bore=(drill.max(0)+drill.min(0))/2
    lock=bore[1]
    load=lock+e['ocs_travel_mm']
    assert abs(lock+77.75)<.002 and abs(load+71.45)<.002
    # Minimum side gap to the 6.96 mm slot and collar clearance from the
    # actual planar HUD face. All angular positions include the ivory index.
    stem=xyz[xyz[:,2]<-557.7]
    clearance=3.48-abs(stem[:,0]).max()
    assert clearance>.65 and stem[:,2].min()>-566.51
    hud,=[p for p in model.parts if p.material=='OCS_HUD']
    slope=tan(radians(40))
    offset=(hud.xyz[:,2]-slope*hud.xyz[:,1])
    assert np.ptp(offset)<.002
    pivot=model.transforms[wheel['name']][:3,3]*1000
    arc=verts(wheel)-pivot
    r=np.linalg.norm(arc[:,:2],axis=1)
    up=pivot[1]+r
    # Worst case over the entire circle, including intermediate positions.
    glass=(pivot[2]+arc[:,2]-slope*up-offset.max())*cos(radians(40))
    assert glass.min()>1.,glass.min()
    throat=r.min()*cos(radians(9))-10.83
    assert .21<throat<.39,throat
    assert abs(pivot[2]+633.65)<.002
    # The old tube sat below the deck and projected forward through the
    # windscreen side of the camera. Check that the space is clear.
    xyz=model.tri.reshape(-1,3)
    vacant=((abs(xyz[:,0])<16.1)&(abs(xyz[:,1]+79)<16.1)&
            (xyz[:,2]<-707)&(xyz[:,2]>-763))
    assert not vacant.any(),xyz[vacant][:4]
    # Recover both ends, the bevel, the mouth of the axial drilling and
    # the recessed optical face directly from exported vertex positions.
    x,y,d=xyz.T
    d=d+700
    off=y+37.55
    def ring(radius,delta,depth,rate):
        r=np.hypot(x,off-delta)
        at=(abs(r-radius)<.002)&(abs((d+rate*off)-depth)<.003)
        angles=np.arctan2(off[at]-delta,x[at])
        phase=np.rint(angles*20/(2*np.pi)).astype(int)%20
        assert set(phase)==set(range(20)),(radius,delta,depth,phase)
        return d[at]
    tip=ring(10.83,0.,47.28,0.)
    body=ring(14.38,0.,110.42,1.27)
    rim=ring(13.67,0.,111.5,1.27)
    bore=ring(3.77,-4.35,111.5,1.27)
    inner=ring(3.77,-4.35,106.25,0.)
    length=rim.max()-tip.min()
    assert rim.max()>body.max() and abs(length-81.5809)<.003
    assert bore.min()-inner.max()>5.9
    return dict(lock_z=float(lock),load_z=float(load),slide_side_mm=float(clearance),
                casing_length_mm=float(length),min_bore_depth_mm=float(bore.min()-inner.max()),
                wheel_glass_lower_bound_mm=float(glass.min()),
                radial_gap_lower_bound_mm=float(throat),old_forward_tube_points=int(vacant.sum()))


if __name__=='__main__':
    model=Export((HERE/'f5f_2seat.glb').read_bytes(),read_art=False)
    results=dict(sha256=model.hash,ledges=ledges(model),camera=camera(model),
                 raised=raised_sills(model),bow=bow_joint(model))
    (HERE/'_renders'/'sight_camera.json').write_text(json.dumps(results,indent=2)+'\n','utf8')
    print(results)
    assert not any(row['holes'] or row['overlap'] for row in results['ledges'].values())
    assert not any(row['internal_faces'] or row['missing_skin'] for row in results['bow'].values())
