"""Check actual 5.9 half-float reflection depths against the GLB.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

The independent WebGL ray test examines the final opaque label seen in
the silver. This one tests an earlier stage, the contents of each Unreal
scene capture used for depth reprojection. It includes sensor margins that
the final optical image never uses. It is deliberately separate from
comparisons of colour, lighting, exposure or translucent transmission.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(HERE))

from surface_optics import geometry,pose_at
from instrument_audit import Export
from mirror_audit import design,unit,reflect


def xyz(v):
    return np.asarray([v[1],v[2],-v[0]])


def evaluate(model,scene,entry,job,pose,depth):
    bvh,_=scene
    station,sign=job['seat'],job['side']
    index=2*station+int(sign>0)
    assert entry['depth']['slot']==index
    lens=entry['mirrors'][str(index)]
    centre,axis=design(station,sign)
    name=('Instructor' if station else 'Pilot')+'Canopy_Frame'
    moving=pose_at(pose,name)@np.linalg.inv(model.transforms[name])
    centre=moving[:3,:3]@centre+moving[:3,3]*1000
    axis=unit(moving[:3,:3]@axis)
    eye=1000*np.asarray(job['eye'])
    assert np.linalg.norm(eye-10*xyz(lens['eye_cm']))<.001
    assert np.linalg.norm(centre-10*xyz(lens['Origin']))<.001
    assert np.linalg.norm(axis-xyz(lens['Axis']))<.00001
    pupil=centre-unit(reflect(centre-eye,axis))/(1./np.linalg.norm(centre-eye)+2./720.)
    error=np.linalg.norm(pupil-10*xyz(lens['Pupil']))
    assert error<.001
    near=10*lens['near_cm']
    assert abs(near-(centre-pupil)@axis-1.15)<.001
    assert depth.shape==(512,512)
    assert not np.isnan(depth).any()
    # One stratified row and column per 4 x 4 cell across the complete
    # asymmetric sensor. Reconstruct each ray from the actual UE uniforms.
    iy,ix=np.mgrid[0:128,0:128]
    x=(4*ix+((iy+index)%4)).ravel()
    y=(4*iy+((ix+2*index+1)%4)).ravel()
    def transverse(key,dim,coords):
        q=xyz(lens[key])
        return np.outer((coords+.5)/512-lens['Bias'][dim],q/(q@q))
    direction=axis+transverse('Across',0,x)+transverse('Vertical',1,y)
    assert np.max(np.abs(direction@axis-1.))<.00001
    measured=depth[y,x].astype(float)*10.
    reference=[]
    for d in direction:
        p,_,label,_=bvh.ray_cast(pupil+near*d,d)
        reference.append((np.asarray(p)-pupil)@axis if label is not None else np.inf)
    true=np.asarray(reference)
    exterior=np.isinf(true)
    sky=(measured<10.)|(measured>=20000.)
    overlap=~exterior & ~sky
    delta=np.abs(measured[overlap]-true[overlap])
    missing=int((exterior!=sky).sum())
    # Half-float stores a 10-bit mantissa. Add a small allowance for raster
    # setup, the UE component transform and the Blender BVH near edges.
    wrong=int((delta>.10+.00105*true[overlap]).sum())
    return dict(samples=len(x),expected_sky=int(exterior.sum()),ue_sky=int(sky.sum()),
                scene_mismatch=missing,depth_error=wrong,expected_hits=int(overlap.sum()),
                pupil_error_mm=float(error),
                residual_mm_p50_p95_p99_max=np.percentile(delta,[50,95,99,100]).tolist() if len(delta) else [])


def measure(base,web,ue):
    raw=json.loads((web/'pupils.json').read_bytes())
    reference=json.loads((ue/'physical.json').read_bytes())
    model=Export((base/'f5f_2seat.glb').read_bytes(),read_art=False)
    assert model.hash==raw['model']==reference['sha256']
    assert reference['input_sha256']==sha256((web/'driver.json').read_bytes()).hexdigest()
    report=dict(model=model.hash,inputs=reference['input_sha256'],views={})
    for i,pose in enumerate(raw['poses']):
        scene=geometry(model,pose)
        for key,job in raw['views'].items():
            if job['pose']!=i:
                continue
            entry=reference['views'][key]
            data=(ue/(key+'_depth.f32')).read_bytes()
            assert sha256(data).hexdigest()==entry['depth']['sha256']
            depth=np.frombuffer(data,'<f4').reshape(512,512)
            row=evaluate(model,scene,entry,job,pose,depth)
            print(key,row['expected_sky'],row['ue_sky'],row['scene_mismatch'],row['depth_error'],
                  np.round(row['residual_mm_p50_p95_p99_max'],3),flush=True)
            report['views'][key]=row
    rows=list(report['views'].values())
    for metric in ('samples','expected_sky','ue_sky','scene_mismatch','depth_error'):
        report[metric]=sum(r[metric] for r in rows)
    assert len(rows)==36 and report['samples']==36*128*128
    (ue/'reflection_depth.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
    print('UE axial depth',report['samples'],'samples, sky disagreements',report['scene_mismatch'],
          'depth disagreements',report['depth_error'])
    assert report['scene_mismatch']<.01*report['samples']
    assert report['depth_error']<.02*report['samples']


if __name__=='__main__':
    scratch=HERE/'_renders'/'p5bench'
    measure(HERE,scratch/'surfaces',scratch/'ue')
