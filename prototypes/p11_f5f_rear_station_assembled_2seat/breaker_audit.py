"""Test breaker legend clearance on installed F-2 equipment in the exported GLB.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Fit the local plate frame from its actual four corners. Read the ink at
texel centres. Project all cap and retainer triangles into the same frame
from each eye. Only test the caps against their own engraved plate. Other
obstructions, hand access and optical resolution are separate questions.
"""
import json
from pathlib import Path

import numpy as np

from instrument_audit import Export, EYES, OFFSETS, clip, islands, pixels
from views import VIEWS

HERE = Path(__file__).resolve().parent
INK = 'F2_hardware_Paint'
# Camera, installed centre (+X right, +Y up, +Z aft), number of fitted
# thermal buttons, minimum bright samples, station. The service shelf
# faces away from the instructor and is inspected from its access side.
FACES = (
    ('left_bank',       (-355, -510.4, 215.125), 22, 16400, 0),
    ('right_bank',      (355, -476.91, 223.765), 9, 13900, 0),
    ('aft_left_bank',   (-355, -380.4, 1600.79), 28, 18500, 1),
    ('aft_right_bank',  (355, -351.395, 1623.74), 22, 23600, 1),
    ('armament_bank',   (0, -699.996, -608.89), 12, 7200, 0),
    ('shelf_bus',       (284, -82, 1669), 17, 9100, 1),
)


def assembly(raw):
    model = Export(raw,extra_art=(INK,))
    assert model.atlases[INK].shape==(2048,2048,3)
    return model


def surface(model,view,point,station):
    node = ('Pilot_Panels','Instructor_Panels')[station]
    ink = 'Console_Color' if view=='armament_bank' else INK
    layers = [p for p in model.parts if p.node==node]
    candidates = [(p,ids) for p in layers if p.atlas==ink for ids in islands(p.faces)
                  if len(ids)==4 and np.linalg.norm(p.xyz[ids].mean(0)-point)<.05]
    (p,ids), = candidates
    _,xyz,(r,g,b) = pixels(p,ids,model.atlases[ink])
    corners = p.xyz[ids]
    centre = corners.mean(0)
    # Atlas V increases down. Fitting independently of the placement code
    # also covers the pod slope and the opposed starboard read direction.
    st = p.uv[ids]-p.uv[ids].mean(0)
    u,v = np.linalg.lstsq(st,corners-centre,rcond=None)[0]
    right,up = u/np.linalg.norm(u),-v/np.linalg.norm(v)
    Q = np.stack((right,up,np.cross(right,up)),axis=1)
    assert np.max(abs(Q.T @ Q-np.eye(3)))<.0001
    half = abs((corners-centre) @ Q).max(0)[:2]
    assert np.allclose(abs((corners-centre) @ Q)[:,:2],half,atol=.001)
    assert half.min()>40
    # Match the engraved console threshold for the pedestal. The hard
    # white screen print on the hardware atlas has a brighter edge cutoff.
    printed = (r>145)&(g>120)&(b>100) if ink=='Console_Color' else (g>=172)
    art = (xyz[printed]-centre) @ Q
    assert abs(art[:,2]).max()<.001
    # The cap and retainer use the same hardware atlas even on the
    # separately engraved 28 V pedestal. Include every face above the plate.
    group = []
    for part in layers:
        if part.atlas!=INK:
            continue
        t = ((part.xyz-centre) @ Q)[part.faces]
        inside = (abs(t[:,:,:2])<=half).all(axis=(1,2))
        take = inside & (t[:,:,2].min(1)>-.1) & (t[:,:,2].max(1)>2) & (t[:,:,2].max(1)<7.6)
        group.append(t[take])
    return centre,Q,art[:,:2],np.concatenate(group)


def buttons(triangles,count):
    # The cap tops have their own markings. Recover each separate face
    # from the shared batch by grouping its ten rim coordinates in the plane.
    assert len(triangles)==44*count
    tops = triangles[triangles[:,:,2].min(axis=1)>7.54]
    assert len(tops)==count*8
    assert np.max(abs(tops[:,:,2]-7.55))<.001
    verts,idx = np.unique(tops.reshape(-1,3),axis=0,return_inverse=True)
    grouped = islands(idx.reshape(-1,3))
    assert len(grouped)==count
    assigned = np.zeros(len(triangles),int)
    for ids in grouped:
        assert len(ids)==10
        edge = verts[ids,:2]
        centre = edge.mean(axis=0)
        assert np.max(abs(np.linalg.norm(edge-centre,axis=1)-4.65))<.001
        r = np.linalg.norm(triangles[:,:,:2]-centre,axis=2)
        take = r.max(1)<7.73
        assert take.sum()==44 and abs(r[take].max()-7.72)<.001
        assigned[take] += 1
        # Remove the tiny hidden overlap at the foot before projection.
        polygon = []
        for tri in triangles[take]:
            face = clip(tri,0,1)
            polygon.extend(face[[0,j,j+1]] for j in range(1,len(face)-1))
        yield np.array(polygon)
    assert np.all(assigned==1)


def covered(pos,groups,eye):
    """Point-in-triangle test after exact perspective division."""
    assert eye[2]>100
    hidden = np.zeros(len(pos),bool)
    for t in groups:
        poly = eye[:2]+eye[2]*(t[...,:2]-eye[:2])/(eye[2]-t[...,2:])
        lo,hi = poly.min((0,1)),poly.max((0,1))
        ids = np.nonzero(((pos>=lo)&(pos<=hi)).all(1))[0]
        if not len(ids):
            continue
        edge = np.roll(poly,-1,axis=1)-poly
        normal = np.stack([-edge[:,:,1],edge[:,:,0]],axis=2)
        side = (pos[ids] @ normal.reshape(-1,2).T).reshape(len(ids),-1,3)
        side -= (poly*normal).sum(2)
        hidden[ids] |= ((side.min(2)>=-1.e-8)|(side.max(2)<=1.e-8)).any(1)
    return int(hidden.sum())


def camera(name):
    x,y,z = VIEWS[name][1]
    return np.array([x,z,-y])


def audit(model):
    rows = {}
    for key,point,n,minimum,station in FACES:
        centre,frame,art,triangles = surface(model,key,point,station)
        assert len(art)>=minimum,(key,len(art))
        groups = list(buttons(triangles,n))
        eyes = {'detail':camera(key)}
        if key=='shelf_bus':
            eyes['access'] = camera('bus_access')
        else:
            eyes.update({str(x):EYES[station]+[x,0,0] for x in (*OFFSETS,-110,110)})
            for x in (-36,0,36):
                eyes['up_'+str(x)] = EYES[station]+[x,70,-105]
            eyes['low'] = EYES[station]+[0,-50,-65]
        assert len(eyes)==(2 if key=='shelf_bus' else 14)
        result = {name:covered(art,groups,(eye-centre) @ frame) for name,eye in eyes.items()}
        rows[key] = dict(caps=len(groups),faces=len(triangles),bright=len(art),
                         cases=len(result),hidden=result)
    return dict(sha256=model.hash,plates=rows)


def verify():
    report = audit(assembly((HERE/'f5f_2seat.glb').read_bytes()))
    rows = report['plates']
    assert sum(r['caps'] for r in rows.values())==110
    failures = {key:row['hidden'] for key,row in rows.items() if any(row['hidden'].values())}
    assert not failures,failures
    report['samples'] = sum(r['bright']*r['cases'] for r in rows.values())
    (HERE/'_renders').mkdir(exist_ok=True)
    (HERE/'_renders/breaker_clearance.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
    print('Six breaker plates, 110 thermal buttons,',report['samples'],'clear print samples')


if __name__=='__main__':
    verify()
