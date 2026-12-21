"""Check the F-2 mechanism against a single fixed diffuse daylight series.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from hashlib import sha256
import json
import math

import numpy as np
from PIL import Image, ImageChops, ImageStat

from views import VIEWS, HATCH_POSES


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def camera(web,ue,key):
    """Check both measured lenses against the same cockpit-space camera."""
    _,eye,aim,fov=VIEWS[key]
    def gl(x,y,z):
        return np.array([x,z,-y])*.001
    def unit(v):
        return v/np.linalg.norm(v)
    origin=gl(*eye)
    look=unit(gl(*aim)-origin)
    right=unit(np.cross(look,[0.,1.,0.]))
    view=np.asarray(web['view']).reshape(4,4).T
    proj=np.asarray(web['projection']).reshape(4,4).T
    assert np.max(np.abs(view[:3,:3]-[right,np.cross(right,look),-look]))<.00001
    assert np.linalg.norm(view[:3,:3]@origin+view[:3,3])<.00001
    assert abs(math.degrees(2.*math.atan(1./proj[1,1]))-fov)<.00002
    assert abs(proj[1,1]/proj[0,0]-1.5)<.00001
    assert abs(proj[2,3]/(proj[2,2]-1)-.003)<.00001
    assert math.dist(ue['eye_cm'],[eye[1]/10,eye[0]/10,eye[2]/10])<.0001
    assert math.dist(ue['forward'],[-look[2],look[0],look[1]])<.00001
    assert abs(ue['vertical_deg']-fov)<.00002 and ue['near']=='project'


def views():
    result={}
    for suffix,front,rear,keys in HATCH_POSES:
        for key in keys.split():
            result.setdefault(key,(key,0,0))
            result[key+'_'+suffix]=(key,front,rear)
    return result


def sources(out,model,checked):
    bench=out/'p5bench'
    root=bench/'hatch'
    native=bench/'hatch_ue'
    def read(path):
        return json.loads(path.read_bytes())
    driver=read(root/'driver.json')
    preview=read(root/'summary.json')
    editor=read(native/'editor.json')
    physical=read(native/'physical.json')
    original=read(bench/'surfaces'/'driver.json')
    sample=read(bench/'surfaces'/'summary.json')
    assert not editor['errors'] and editor['engine'].startswith('5.9')
    assert driver['model']==model==physical['sha256']==editor['sha256']==original['model']
    assert physical['input_sha256']==digest(root/'driver.json')
    assert preview['packet']==sample['packet'] and preview['renderer']==sample['renderer']
    assert all(driver[k]==original[k] for k in ('coatings','mounts','datum'))
    cloud=original['views']['pilot_cloud']['signature']
    assert driver['views']['pilot']['signature']==cloud
    assert sample['views']['pilot_cloud']['sha256']==preview['views']['pilot']['sha256']
    expected=views()
    assert expected.keys()==driver['views'].keys()==preview['views'].keys()==physical['views'].keys()
    assert len(driver['states'])==5
    poses={(v['input'],v['value']):v['matrices'] for v in checked['hoods']}
    evidence=dict(sha256=model,lighting='overcast',renderer=preview['renderer'],
                  engine=editor['engine'],preview=preview['packet'],captures={},
                  files={str(p.relative_to(out).as_posix()):digest(p) for p in (
                      root/'driver.json',root/'summary.json',native/'editor.json',
                      native/'physical.json',native/'ue.log')})
    for name,(key,f,r) in expected.items():
        web=preview['views'][name]
        ue=physical['views'][name]
        label=driver['views'][name]
        sig=ue['signature']
        assert label==dict(web['input'],signature=sig)
        assert web['input']==dict(name=name,key=key,demo='trim',dc=False,light='overcast',
                                  set=dict(front_canopy_clamshell=f/38,rear_canopy_clamshell=r/38))
        assert web['model']==model and web['minAlpha']==255
        state=driver['states'][sig]
        assert state['source']==original['states'][cloud]['source']
        live=driver['datum']|state['moved']
        control='tandem_canopy' if f==r else ('rear_canopy_clamshell' if r else 'front_canopy_clamshell')
        joints=poses[control,max(f,r)/38]
        assert len(joints)==6 and all(live[k]==v for k,v in joints.items())
        g=ue['geometry']
        assert g['nodes']==len(live) and g['max_origin_uu']<.001 and g['max_axis_delta']<.00002
        camera(web['camera'],ue['camera'],key)
        row=dict(camera=key,front_deg=f,rear_deg=r,signature=sig)
        for renderer,directory,shot in (('web',root,web),('ue',native,ue)):
            file=directory/(name+'.png')
            assert shot['sha256']==digest(file)
            row[renderer+'_sha256']=shot['sha256']
        evidence['captures'][name]=row
    for engine,directory,log in (('web',root,preview),('ue',native,physical)):
        sky=directory/'crank_head_sky.png'
        empty=directory/'crank_head_open.png'
        assert digest(sky)==log['empty_sha256']==digest(empty)
        with Image.open(empty) as raw, Image.open(sky) as bg:
            assert raw.size==bg.size==(1200,800)
            assert raw.mode==bg.mode=='RGBA' and raw.tobytes()==bg.tobytes()
        evidence[engine+'_empty_sha256']=log['empty_sha256']
    return evidence


def mechanical_test(out,proof):
    """Keep every noon observation. Test the same pixels independently
    in RGB at noon and in ordinary grayscale under diffuse daylight.
    """
    path={p['deg']:p for p in proof['path']}
    proof['changes_source']='Overcast. Gray differences at the measured joint.'
    proof['changes']={}
    proof['noon_changes']={}
    proof['noon_gray_failures']=[]
    for engine in ('web','ue'):
        folder=out/'p5bench'/('hatch' if engine=='web' else 'hatch_ue')
        def image(name):
            with Image.open(folder/(name+'.png')) as im:
                assert im.size==(1200,800)
                return im.convert('L')
        for name in views():
            pic=image(name)
            if name=='crank_head_open':
                pic=ImageChops.difference(pic,image('crank_head_fore_open'))
            assert ImageStat.Stat(pic).stddev[0]>5,(engine,name)
        for a,b,angle,view in (
            ('crank_head','crank_head_open',0,'macro'),
            ('crank_head_fore_open','crank_head_open',0,'macro'),
            ('aft_rocker','aft_rocker_open',0,'arm'),
            ('aft_rocker_part','aft_rocker',19,'arm'),
            ('aft_rocker_aft_open','aft_rocker',38,'arm'),
            ('aft_rocker_open','aft_rocker',38,'arm')
        ):
            x,y=map(round,path[angle][view])
            box=(x-10,y-10,x+11,y+11)
            key=engine+'_'+a
            with Image.open(out/f'{engine}_{a}.png') as pa, Image.open(out/f'{engine}_{b}.png') as pb:
                assert pa.size==pb.size==(1200,800)
                delta=ImageChops.difference(pa.convert('L'),pb.convert('L'))
                spread=ImageStat.Stat(delta).stddev[0]
                count=sum(delta.crop(box).histogram()[6:])
                aa,bb=[np.asarray(im.crop(box).convert('RGB'),dtype=np.float64) for im in (pa,pb)]
                assert aa.shape==bb.shape==(21,21,3)
                rms=np.sqrt(np.mean(np.square(aa-bb),axis=2))
                rgb=int((rms>=6).sum())
                assert spread>5 and rgb>=220,(engine,a,b,spread,rgb)
                proof['noon_changes'][key]=dict(pixels=count,contrast=spread,rgb_rms_pixels=rgb,
                                                gray_pass=count>=220,other=b,x=x,y=y)
                if count<220:
                    proof['noon_gray_failures'].append(key)
            delta=ImageChops.difference(image(a),image(b))
            spread=ImageStat.Stat(delta).stddev[0]
            count=sum(delta.crop(box).histogram()[6:])
            assert spread>5 and count>=220,(engine,a,b,spread,count)
            proof['changes'][key]=dict(pixels=count,contrast=spread,other=b,x=x,y=y)
    assert len(proof['changes'])==len(proof['noon_changes'])==12
    print('Noon gray-only misses',proof['noon_gray_failures'],
          'minimum noon RGB',min(v['rgb_rms_pixels'] for v in proof['noon_changes'].values()),
          'minimum overcast gray',min(v['pixels'] for v in proof['changes'].values()))
