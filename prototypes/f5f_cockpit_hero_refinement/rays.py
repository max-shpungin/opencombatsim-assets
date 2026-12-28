# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Blender checks on the exported file. Mask data are decoded from the embedded lamp atlas."""
from collections import Counter
import json
from math import sin,cos,tau,tan
from pathlib import Path
import sys

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE=Path(__file__).resolve().parent
OUT=HERE/'_renders'/'pass2'
sys.dont_write_bytecode=True
sys.path.insert(0,str(next(HERE.parent.glob('p11_*'))))
from verify_eyes import scene,calibration
from instrument_audit import Export
from sight_camera_check import camera


def check(path=HERE/'f5f_2seat.glb'):
    raw=path.read_bytes()
    model=Export(raw,read_art=False)
    _,solid,owners,glass,_,_,quality=scene(raw)
    hud=BVHTree.FromPolygons(glass['xyz'].tolist(),glass['idx'].tolist(),all_triangles=True)
    result=dict(sha256=model.hash,quality=quality,glass=calibration(glass),camera=camera(model))
    print(quality,result['camera'])
    # World axes right / forward / up. A ring point must reach the combiner
    # first. Keep the B06 hood in this higher angular test, above both radars.
    def obstruction(origin,slope):
        aim=Vector(slope).normalized()
        _,_,index,depth=hud.ray_cast(origin,aim)
        if index is None:
            return 'off glass'
        _,_,index,_=solid.ray_cast(origin,aim,depth)
        return owners[index] if index is not None else 'clear'
    ring={}
    for mm in (0,18):
        for mil in (0,25):
            for dx in (-32,0,32):
                eye=Vector((dx,0,mm))
                def test(a,r):
                    return obstruction(eye,(sin(a)*r,1,-cos(a)*r-mil*.001))
                perimeter=Counter(test(i*tau/720,tan(.025)) for i in range(720))
                ticks=Counter(test(i*tau/12,.029) for i in range(7))
                ring[f'{mm}/{mil}/{dx}']=dict(rim=perimeter,ticks=ticks,pip=test(0,0))
    result['ring_rise_mils_lateral_mm']=ring
    print('MAN 025 rim',ring['0/25/0'],ring['18/25/0'])
    # Return every lit source texel to the actual warning quad using its UVs.
    masks=json.loads((OUT/'atlas.json').read_bytes())
    assert masks['sha256']==model.hash
    warnings={}
    for name,data in masks['points'].items():
        part,=[p for p in model.parts if p.node==name]
        mat=np.column_stack([part.uv,np.ones(len(part.uv))])
        affine=np.linalg.lstsq(mat,part.xyz,rcond=None)[0]
        assert np.allclose(mat@affine,part.xyz)
        for word,points in data.items():
            xyz=np.column_stack([points,np.ones(len(points))])@affine
            targets=xyz[:,[0,2,1]]*[1,-1,1]
            entry=warnings[word]=dict(samples=len(points),blocked={})
            for mm in (0,50,65,70,75,80,85):
                eye=Vector((0,-1430,130+mm))
                losses=Counter()
                for q in targets:
                    ray=Vector(q)-eye
                    _,_,idx,_=solid.ray_cast(eye,ray.normalized(),ray.length-.01)
                    if idx is not None:
                        losses[owners[idx]]+=1
                entry['blocked'][mm]=losses
    result['lamp_ink']=warnings
    print(warnings)
    # Physical screen sample inset 1 mm from the nominal circular boundary.
    # Report both hood states without visibility changes in the shipped file.
    keep=np.array([p.opaque and p.node!='E3_RubberHood' for p in model.parts])[model.owner]
    triangles=model.tri[keep][:,:,[0,2,1]]*[1,-1,1]
    hoodless=BVHTree.FromPolygons(triangles.reshape(-1,3).tolist(),
        np.arange(triangles.size//3).reshape(-1,3).tolist(),all_triangles=True)
    circles={}
    for name,rises in [('OCS_RADAR_SCOPE',(0,18)),('OCS_RADAR_REPEATER',(50,70,85))]:
        part,=[p for p in model.parts if p.material==name]
        mid=(part.xyz.min(0)+part.xyz.max(0))/2
        # The 48-sided physical disc cuts off the shader's extreme corners.
        # Compute coverage by the real indexed faces in the display plane.
        coords=part.xyz[part.faces,:2]-mid[:2]
        xx,yy=np.meshgrid(np.arange(-41,42),np.arange(-41,42))
        grid=np.column_stack((xx.ravel(),yy.ravel()))
        screen=np.zeros(len(grid),bool)
        for triangle in coords:
            edges=np.roll(triangle,-1,axis=0)-triangle
            rel=grid[:,None,:]-triangle
            det=edges[:,0]*rel[:,:,1]-edges[:,1]*rel[:,:,0]
            screen|=(det>=-1.e-6).all(1)|(det<=1.e-6).all(1)
        physical={tuple(pt) for pt in grid[screen]}
        ids=model.owner[keep]
        for rise in rises:
            eye=Vector((0,-1430,130+rise)) if name.endswith('REPEATER') else Vector((0,0,rise))
            hits=Counter()
            for dx in range(-50,51,2):
                for dz in range(-50,51,2):
                    if dx**2+dz**2>2500:
                        continue
                    ray=Vector((mid[0]+dx,-mid[2],mid[1]+dz))-eye
                    _,_,idx,_=hoodless.ray_cast(eye,ray.normalized(),ray.length-.015)
                    hits['tested']+=1
                    if idx is not None:
                        hits[model.parts[ids[idx]].node]+=1
                    _,_,idx,_=solid.ray_cast(eye,ray.normalized(),ray.length-.015)
                    if idx is not None and owners[idx]=='E3_RubberHood':
                        hits['optional_hood']+=1
            circles[f'{name}/{rise}']=hits
            # Rounded-square extent of inspection_displays.tube, including
            # all five B06 witness ticks. Do not equate the glass with video.
            active=Counter()
            nearest=100.
            marks={}
            for dx in range(-41,42):
                for dz in range(-41,42):
                    if max(abs(dx)-32,0)**2+max(abs(dz)-32,0)**2>81:
                        continue
                    ray=Vector((mid[0]+dx,-mid[2],mid[1]+dz))-eye
                    _,_,idx,_=hoodless.ray_cast(eye,ray.normalized(),ray.length-.015)
                    if (dx,dz) not in physical:
                        active['outside_face']+=1
                        continue
                    active['tested']+=1
                    if idx is not None:
                        active[model.parts[ids[idx]].node]+=1
                        nearest=min(nearest,(dx*dx+dz*dz)**.5)
                    if (dx,dz) in [(0,0),(40,0),(-40,0),(0,40),(0,-40)]:
                        marks[f'{dx},{dz}']=idx is None
            assert len(marks)==5 and all(marks.values())
            circles[f'{name}/{rise}/video']=dict(active,witnesses=marks,
                nearest_loss_mm=nearest if nearest<100 else None)
    result['screens']=circles
    # Survey the same world-fixed runway as the UE rig. Test the threshold,
    # far end, centreline, edge lights and the horizon above each point.
    # Extra diagnostic rays on the aircraft axis expose the tandem blind area.
    run='study_run.json' if path.name=='study.glb' else 'run.json'
    envelope=json.loads((OUT/run).read_bytes())['front_envelope_rfu_mm']
    surveys={}
    for rise in (50,70,85):
        eye=Vector((0,-1430,130+rise))
        def trace(ray):
            ray.normalize()
            _,_,idx,_=solid.ray_cast(eye,ray,5000.)
            if idx is not None:
                return owners[idx]
            for _,center,diameter in envelope:
                offset=(np.array(eye)-center)*2/diameter
                d=np.array(ray)*2/diameter
                if np.linalg.norm(offset-d*max(0,-offset@d/(d@d)))<=1:
                    return 'occupant'
            return 'clear'
        survey={}
        for label,angle in [('offset',.25),('axis',0.)]:
            lines=Counter()
            for distance in range(785,3186,20):
                for x in (-29.,0.,29.):
                    target=Vector((distance*sin(angle)+x*cos(angle),distance*cos(angle)-x*sin(angle),-60.))
                    lines[trace(target*1000.-eye)]+=1
            survey[label]=lines
        survey['offset_horizon']=Counter(trace(Vector((sin(a),cos(a),0)))
                                         for a in np.linspace(.21,.29,81))
        surveys[rise]=survey
    result['outside']=surveys
    print(surveys)
    print(circles)
    (OUT/'geometry.json').write_text(json.dumps(result,indent=2))


if __name__=='__main__':
    check()
