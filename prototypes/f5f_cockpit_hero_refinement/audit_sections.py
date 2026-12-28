# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Inspection of staged Pass 3 sections. This report cannot approve artwork."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
OUT=HERE/'_renders'/'pass2'
sys.path.insert(0,str(HERE))
sys.dont_write_bytecode=True
RAW=(OUT/'study.glb').read_bytes()


def targets(model,build,sheet):
    # Map the actual ink through the triangle carrying each bit of paint.
    # This detects an intact but uninstalled piece of artwork, independently
    # of occlusion by levers from any particular view.
    result={}
    for name,node,mat,layer,rect in [
        ('MAN HOT','Pilot_Panels','Console_Color_PBR',5,(1048,490,1079,519)),
        ('MAN COLD','Pilot_Panels','Console_Color_PBR',5,(1000,490,1034,519)),
        ('ALL PYLONS','Pilot_Panels','Console_Color_PBR',5,(1727,304,1776,333)),
        ('MIC','ThrottleLever_R','Quadrant_Color_PBR',17,(1446,450,1598,512)),
        ('Rear_MIC','Rear_ThrottleLever_R','Quadrant_Color_PBR',17,(1446,450,1598,512))]:
        part,=[p for p in model.parts if p.node==node and p.material==mat]
        ink=np.asarray(sheet(build,layer).crop(rect).convert('RGB'))[:,:,0]>=115
        y,x=np.where(ink)
        points=np.c_[x+rect[0]+.5,y+rect[1]+.5,np.ones(len(x))]
        samples=np.full((len(x),3),np.nan)
        for f in part.faces:
            uv=part.uv[f]*2048
            if (uv.max(0)<rect[:2]).any() or (uv.min(0)>rect[2:]).any():
                continue
            w=points@np.linalg.inv(np.c_[uv,np.ones(3)])
            inside=w.min(1)>=-1.e-6
            samples[inside]=w[inside]@part.xyz[f]
        assert len(x)>90 and np.isfinite(samples).all(),name
        result[name]=(samples[:,[0,2,1]]*[1,-1,1]).tolist()
    for prefix in ('','Rear_'):
        part,=[p for p in model.parts if p.node==prefix+'Dial_AuxDoors']
        lum=np.asarray(sheet(build,14).convert('RGB'))[:,:,0]
        for tag,shift in [('CLOSE',0),('OPEN',176)]:
            points=[]
            for face in part.faces:
                uv=part.uv[face]*2048
                left,top=np.ceil(uv.min(0)-.5).astype(int)
                right,bottom=np.ceil(uv.max(0)-.5).astype(int)
                j,i=np.where(lum[top+shift:bottom+shift,left:right]>128)
                w=np.c_[i+left+.5,j+top+.5,np.ones(len(i))]@np.linalg.inv(np.c_[uv,np.ones(3)])
                points.extend(w[w.min(1)>=-1.e-6]@part.xyz[face])
            assert len(points)>400
            result[prefix+tag]=(np.array(points)[:,[0,2,1]]*[1,-1,1]).tolist()
    return result


def trace():
    from mathutils import Vector
    import rays
    rays.check(OUT/'study.glb')
    result=json.loads((OUT/'geometry.json').read_bytes())
    _,solid,owners,*_=rays.scene(RAW)
    checks={}
    for word,points in json.loads((OUT/'study_ink.json').read_bytes()).items():
        rear=word.startswith('Rear_')
        base=np.array((0,-1430,130) if rear else (0,0,0))
        row=checks[word]={'samples':len(points)}
        hits={}
        for view,offset in [('design',(0,0,0)),('monitor',(0,0,50 if rear else 18)),
                            ('L',(-32,0,0)),('R',(32,0,0)),('leanL',(-95,102,-45)),
                            ('leanR',(95,102,-45))]:
            eye=Vector(base+offset)
            blocked={}
            for index,q in enumerate(points):
                ray=Vector(q)-eye
                _,_,face,_=solid.ray_cast(eye,ray.normalized(),ray.length-.05)
                if face is not None:
                    blocked[index]=owners[face]
            row[view]=Counter(blocked.values())
            hits[view]=set(blocked)
        row['both_eyes']=len(hits['L']&hits['R'])
        glance={'MIC':'micLook','Rear_MIC':'micLook','MAN HOT':'tempLook',
                'MAN COLD':'tempLook','ALL PYLONS':'jetLook'}.get(word)
        if glance:
            frames=json.loads((OUT/'study_run.json').read_bytes())['frames']
            visible=[]
            for side in 'LR':
                pose=frames[f'study_day_{glance}{side}{int(rear)}']
                eye=Vector(pose['eye_rfu_mm'])
                missing=set()
                for index,q in enumerate(points):
                    ray=Vector(q)-eye
                    _,_,face,_=solid.ray_cast(eye,ray.normalized(),ray.length-.05)
                    if face is not None:
                        missing.add(index)
                row[glance+side]=len(missing)
                visible.append(missing)
            row['glance_both']=len(visible[0]&visible[1])
            hits[glance]=set.intersection(*visible)
        row['all_views']=len(set.intersection(*hits.values()))
        print(word,len(points),row['L'],row['R'],row['both_eyes'],row['all_views'])
    result['stencil_occlusion']=checks
    (OUT/'study_geometry.json').write_text(json.dumps(result,indent=2))


def check():
    import check_pass2, check_pass3, finish, layout, rebalance
    model=check_pass3.Export(RAW,read_art=False)
    build=layout.decode(RAW)
    layout.verify(finish.approved(),RAW,finish.sheet)
    # The foreground inlays are thin enough that removing even one corner
    # can expose the carrier through the white. Test every ordered corner.
    ref=finish.approved()
    for name in ('Pilot_Fittings','Instructor_Fittings'):
        key=name,'F2_Finishes'
        def inlay(a):
            v,n,t,f=a.unpack(key)
            start=0
            result={}
            for run,length in a.parts[key]['extras']['source_runs']:
                if run in ('F-2 flight miniature','FS_37875_INSIGNIA_WHITE'):
                    result[run]=np.c_[v,n,t][f[start:start+length]].tobytes()
                start+=length
            return result
        assert len(inlay(ref))==2 and inlay(ref)==inlay(build)
    check_pass2.atlas(model,build.doc,build.blob)
    ink=targets(model,build,finish.sheet)
    (OUT/'study_ink.json').write_text(json.dumps(ink))
    subprocess.run(['blender','-b','--factory-startup','--python-exit-code','1','-P',__file__],check=True)
    geom=json.loads((OUT/'study_geometry.json').read_bytes())
    assert geom['sha256']==model.hash
    q=geom['quality']
    assert all(q[k]==0 for k in ('collapsed','collapsed_uv_on_live','coincident_tub_walls',
                                'opposed_normals','uv_half_invalid'))
    assert not any(entry['blocked']['50'] for entry in geom['lamp_ink'].values())
    assert q['min_normal_length']>.999 and q['triangles']==rebalance.count(build)<=250000
    sweeps=check_pass3.sweeps(model,build.doc)
    assert not sweeps['conflicts'],sweeps['conflicts']
    report=json.loads((OUT/'study_import.json').read_bytes())
    data=json.loads((OUT/'study_run.json').read_bytes())
    assert not report['errors'] and report['sha256']==model.hash
    assert not report['interchange_sides']['mismatches'] and len(report['bindings'])==456
    assert len(report['instrument_seats'])==178
    assert sum('Needle_' in n for n in report['instrument_seats'])==59
    assert data['materials']['lamps']==110 and data['index_lights']==10
    for tag,step in [('day',0),('stripe',1),('open',2),('night',0)]:
        for prefix in ('','Rear_'):
            assert data['states'][tag]['motion'][prefix+'Dial_AuxDoors']==[0,step*88/2048,0,0]
    frames=data['frames']
    assert len(frames)==209
    for seat in (0,1):
        for focus in (('micLook',) if seat else ('micLook','tempLook','jetLook')):
            left,right=[frames[f'study_day_{focus}{side}{seat}'] for side in 'LR']
            origins=np.array([p['offset_rfu_mm'] for p in (left,right)])
            assert np.allclose(origins.mean(0),[0,0,0] if focus=='jetLook' else [105,60,-110])
            assert abs(np.linalg.norm(origins[1]-origins[0])-64)<.001
            assert left['yaw']==right['yaw'] and left['pitch']==right['pitch']
    from PIL import Image
    for name,row in frames.items():
        with Image.open(OUT/(name+'.png')) as im:
            assert list(im.size)==row['size']
            im.verify()
    for seat in (0,1):
        for tag in ('day','night'):
            for pose,offset,hood in [('monitor',[0,0,50 if seat else 18],False),
                                     ('eyeL',[-32,0,0],True),('eyeR',[32,0,0],True)]:
                view=frames[f'study_{tag}_{pose}{seat}']
                assert view['offset_rfu_mm']==offset and view['hood']==hood
                assert view['occupied']==bool(seat)
        for pose,hood in [('eye',False),('hood',True),('leanL',True),('leanR',True)]:
            assert frames[f'study_day_{pose}{seat}']['hood']==hood
    # Compare each unchanged camera and state against the previous native
    # view at the same light level. Changes to the rig invalidate the pair.
    old=json.loads((OUT/'p3_run.json').read_bytes()) if (OUT/'p3_run.json').exists() else None
    if old is not None:
        for k in ('index_lights','states','engine','materials','front_envelope_rfu_mm','exposure','sun'):
            assert old[k]==data[k],k
        matched=0
        for key,row in old['frames'].items():
            nxt=frames.get(key.replace('p3_','study_',1))
            if nxt:
                assert row==nxt,key
                matched+=1
        assert matched==len(old['frames'])
        print('Matched native poses against previous recording',matched)
    hashes={name:sha256((OUT/(name+'.png')).read_bytes()).hexdigest() for name in frames}
    index=dict(candidate_sha256=model.hash,engine=data['engine'],geometry=geom,travel=sweeps,
               bindings=len(report['bindings']),frames=hashes)
    (OUT/'study_index.json').write_text(json.dumps(index,indent=2))
    print('Section checks',model.hash,len(hashes),'images,',len(report['bindings']),'bindings')


if __name__=='__main__':
    if 'bpy' in sys.modules:
        trace()
    else:
        check()
