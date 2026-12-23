# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Verification on the as-imported, frozen aircraft and its dependent film runs."""
from paths9 import *
from corners import check
from PIL import Image
from io import BytesIO
import numpy as np
import math,statistics
sys.path.insert(0,str(HERE))
from replay import route,RATE,SURFACE,move
from movie_checks import stream

MATCH=('eye_rfu_mm','aim_rfu_m','range_m','yaw','pitch','hfov','air','light','rig','direction',
       'apron','ramp_fill','shadow_range_m','key_shadow_bias','size','t')

def map_image(path,name):
    d,b=unpack(path)
    it=next(i for i in d['images'] if i['name']==name)
    v=d['bufferViews'][it['bufferView']]
    off=v['byteOffset']
    return np.asarray(Image.open(BytesIO(b[off:off+v['byteLength']])))
def ue(job):
    assert len(job)==9 and job.isalnum()
    return work('ue'+job)/'detail'
def test_run(job,root,model='v9',track=1):
    p=ue(job)
    r=load(p/'run.json')
    files=[PUBLIC/n for n in OLD] if model=='v8' else [root/n for n in NEW]
    assert r['sha256']==digest(files[0]) and r['motion']==digest(files[track])
    assert r['engine'].startswith('5.9.') and r['aircraft_only']
    a=r['checks']
    assert a['max_error_cm']<.001 and not a['differences'] and not a['missing']
    assert len(r['lamp_slots'])==17 and len(r['carcasses'])==3
    assert b'Failed to compile Material' not in (p/'editor.log').read_bytes()
    return r
def verify_import(root,job,track=1):
    parked=root/NEW[0]
    d,b=unpack(parked)
    p=ue(job)
    run=test_run(job,root,track=track)
    c=run['checks']
    assert c['nodes']==len(d['nodes'])
    slots=0
    for n in d['nodes']:
        if 'mesh' not in n:continue
        ns=c['slots'][n['name']]
        for m,name in zip(d['meshes'][n['mesh']]['primitives'],ns,strict=True):
            mat=d['materials'][m['material']]['name']
            assert name.startswith(mat.replace(' ','_').replace('|','_')),(name,mat)
            slots+=1
    rb=load(p/'readback.json')
    assert max(q['distance'] for q in rb['maxima'].values())<1.e-5
    res=dict(source=run['sha256'],motion=run['motion'],engine=run['engine'],job=job,
            slots=slots,nodes=c['nodes'],part=c['keys'],motion_bindings=c['motion'],max_error_cm=c['max_error_cm'],
            carcasses=run['carcasses'],lamps=run['lamp_slots'],readback=rb)
    if track==1:
        corner=check(p/'uv_corners.bin',parked)
        assert not corner['unmatched']
        v=load(p/'uv_precision.json')
        assert not v['unmatched'] and not v['totals']['flat']
        s=load(p/'render_mesh.json')
        assert not any(x['hits'] for x in s.values())
        res.update(uv=v['totals'],per_corner=corner['summary'],render_buffers=len(s),
                   tangent_corners=sum(x['corners'] for x in s.values()))
        dump(root/'corners.json',corner)
        res['stencil']={}
        for name in ('Numbers','Transfers'):
            a=map_image(PUBLIC/OLD[0],name)
            b=map_image(parked,name)
            assert np.array_equal(a[:,:,3],b[:,:,3])
            res['stencil'][name]=dict(alpha_equal=True,pixels=int(a.shape[0]*a.shape[1]),ink_change=int((a[:,:,:3]!=b[:,:,:3]).any(axis=-1).sum()))
    dump(root/f'ue-{track}.json',res)
    return res

def projection_check(root,job,control):
    a=test_run(job,root)['frames']
    b=test_run(control,root,'v8')['frames']
    def read(id,key):
        with Image.open(ue(id)/(key+'.png')) as im:
            return np.asarray(im.convert('RGB'),dtype=np.int16)
    series={}
    for v in ['L','R','floor']:
        samples=[]
        for i in range(15):
            prefix=f'beam_{v}_{i:02}'
            on,off=prefix+'_on',prefix+'_off'
            x,y,z=a[on],a[off],b[on]
            assert all(x.get(k)==y.get(k)==z.get(k) for k in MATCH)
            assert x['project'] and not y['project']
            lamps=x['lamps']
            assert lamps['world_axes']==z['lamps']['world_axes']==y['lamps']['world_axes']
            assert y['lamps']['cd']==0
            for k,state in z['lamps'].items():assert lamps[k]==state
            enabled,disabled=read(job,on),read(job,off)
            # Same camera and state. v8 comparison to the OFF plate includes
            # a changed navigation lens, so restrict comparison to the belly.
            region=(slice(0,410),slice(0,710) if v=='L' else slice(1210,1920)) if v!='floor' else (slice(720,1080),slice(0,1200))
            base=read(control,on)[region]
            dark=disabled[region]
            def delta(im):
                rise=np.max(im-dark,axis=2)
                return dict(peak=int(rise.max()),mean=round(float(rise.mean()),4),pixels_gt_8=int(np.sum(rise>8)))
            samples.append(dict(t=x['t'],angle=lamps['angle_deg'],axis=lamps['world_axes'][0],
                   outer=lamps['outer'],inner=lamps['inner'],cd=lamps['cd'],v9=delta(enabled[region]),old_vs_off=delta(base)))
        series[v]=samples
    dump(root/'photometry.json',series)
    return series

def paired(a,b):
    keys=sorted(set(a)&set(b))
    assert keys
    for name in keys:
        assert all(a[name].get(k)==b[name].get(k) for k in MATCH),name
    return dict(count=len(keys),matched=list(MATCH),keys=keys)

def validate_clock(job,root):
    run=test_run(job,root)
    checks=[]
    for g in ('clock9','slow9'):
        folder=ue(job)/g
        m=load(folder/'index.json')
        assert m['mode']=='elapsed' and m['source']==run['sha256'] and m['motion']==run['motion']
        cuts=[]
        assert m['saved']==len(m['cuts'])
        for i,(item,row) in enumerate(zip(m['cuts'],route(g),strict=True)):
            a,b,k,title,s=row
            assert (item['start'],item['end'],item['view'],item['label'],item['speed'])==row
            times=item['clock']
            assert a<=times[0]<b==times[-1] and min(np.diff(times))>0
            assert item['until_out_s']>=(b-a)/s-1e-6 and item['samples']==[[i,b]]
            with Image.open(folder/f'f{i:05d}.png') as im:
                assert im.size==(1280,720)
                im.verify()
            cuts.append(dict(view=k,requested=(b-a)/s,actual=item['until_out_s'],steps=len(times),
                  max_step_ms=round(float(max(np.diff([a]+times))*1000),3)))
        checks.append(dict(rate=s,group=g,elapsed_s=sum(c['actual'] for c in cuts),steps=sum(c['steps'] for c in cuts),
                      max_source_step_ms=max(c['max_step_ms'] for c in cuts),cuts=cuts))
    dump(root/'clocks.json',checks)
    return checks

def film_check(job,root,g,name):
    run=test_run(job,root)
    p=ue(job)/g
    r=load(p/'index.json')
    assert r['mode']=='fixed' and r['source']==run['sha256'] and r['motion']==run['motion']
    assert r['saved']==len(list(p.glob('f*.png'))) and r['size']==[1920,1080] and r['rate']==RATE
    archive=BASE/'_renders/ued5edf1cc6/detail'
    old=load(archive/'surface/index.json')
    old_frames=load(archive/'run.json')['frames']
    timings=[]
    index=0
    for item,row in zip(r['cuts'],route(g),strict=True):
        a,b,k,title,s=row
        assert (item['start'],item['end'],item['view'],item['label'],item['speed'])==row
        assert item['count']==math.ceil((b-a)*RATE/s-1e-6) and item['offset']==index
        for j,pt in enumerate(item['projection']):
            f,t=item['samples'][j]
            assert f==index+j and abs(t-(a+j*s/RATE))<1.e-7
            v=move(k,j/(item['count']-1),t)
            assert pt==[v['eye_rfu_mm'],v['pitch'],v['yaw'],v['t'],v.get('direction')]
        assert len(item['projection'])==item['count']
        if k in SURFACE:
            q=next(x for x in old['cuts'] if x['view']==k)
            assert item['path']==q['path']
            first=old_frames[q['key']]
            other=run['frames'][item['key']]
            assert all(first.get(n)==other.get(n) for n in MATCH),(k,[n for n in MATCH if first.get(n)!=other.get(n)])
            timings.append(dict(camera=k,frames=item['count'],first_v8=q['offset'],first_v9=index,
                        parameters=list(MATCH),path_bytes_equal=True))
        index+=item['count']
    assert index==r['saved']
    enc=load(OUT/(name+'.json'))
    assert enc['frame_count']==index and enc['rate']==RATE
    clip=OUT/(name+'.mp4')
    decoded=OUT/(name+'-decoded')
    sheet=[]
    for i in sorted({1,index,*[m['frame']+m['count']//2 for m in enc['markers']]}):
        path=decoded/f'play{i:05d}.png'
        original=p/f'f{i-1:05d}.png'
        with Image.open(path) as im, Image.open(original) as im0:
            assert im.size==im0.size==(1920,1080)
            def num(z):
                return np.asarray(z.crop((16,110,1904,964)).convert('RGB'),dtype=np.float32)
            x=num(im)
            assert x.std()>2
            sheet.append(dict(frame=i,mean_abs_rgb8=float(np.mean(abs(x-num(im0))))))
    result=dict(name=name,group=g,sha256=digest(clip),job=job,duration=index/RATE,
               timing=stream(clip,index),matching=timings,decoded=sheet)
    dump(root/(g+'-decode.json'),result)
    return result

def seams(root):
    from inventory import array
    from collections import Counter
    def triangles(path):
        d,b=unpack(path)
        result={}
        for n in d['nodes']:
            key=n['name']
            if key not in ('Duct_L','Duct_R'):continue
            for q in d['meshes'][n['mesh']]['primitives']:
                material=d['materials'][q['material']]['name']
                pos=array(d,b,q['attributes']['POSITION'])
                xyz=pos[array(d,b,q['indices']).reshape(-1,3)]
                # Outboard lip, grille and receiving loft to 7.2 m.
                forward=xyz[xyz[:,:,2].max(axis=1)+7.3405<=7.20001]
                result[key+' / '+material]=Counter(tuple(sorted(v.tobytes() for v in tri)) for tri in forward)
        return result
    before=triangles(PUBLIC/OLD[0])
    after=triangles(root/NEW[0])
    output={k:[sum(before[k].values()),sum(after[k].values()),sum((before[k]-after[k]).values())] for k in before}
    a=load(root/'streams-digest.json')
    from integrity import fingerprint
    old=fingerprint(PUBLIC/OLD[0])
    changes={n:[p['material'] for p,q in zip(old['meshes'][n],a['meshes'][n],strict=True) if p!=q] for n in ['Duct_L','Duct_R','Fittings']}
    data=dict(through_station_7_2=output,primitive_deltas=changes)
    dump(root/'seams.json',data)
    return data
