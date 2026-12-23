# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Compare rendered contact silhouettes to projected glTF triangles at actual capture times."""
import sys

import numpy as np
from PIL import Image,ImageChops
from deformation import WHEELS,WEIGHTS,views
from reader import Clip,unpack
from inventory import array,COMP
from records import *
from indexing import imagespace
from plates import Sheet,ACCENT,LABEL,WARM


def delta(doc,blob,index):
    acc=doc['accessors'][index]
    assert 'bufferView' not in acc and acc['componentType']==5126 and acc['type']=='VEC3'
    s=acc['sparse']
    def values(key,width):
        item=s[key]
        view=doc['bufferViews'][item['bufferView']]
        offset=view.get('byteOffset',0)+item.get('byteOffset',0)
        return np.frombuffer(blob,dtype=COMP[item.get('componentType',5126)],offset=offset,
                             count=s['count']*width)
    indices=values('indices',1)
    assert (indices[1:]>indices[:-1]).all()
    out=np.zeros((acc['count'],3))
    out[indices]=values('values',3).reshape(-1,3)
    return out


def section(doc,blob,clip,name):
    nodes=doc['nodes']
    parent={i:n for n,o in enumerate(nodes) for i in o.get('children',[])}
    chain=[]
    j=next(i for i,n in enumerate(nodes) if n['name']==name)
    while j is not None:
        chain.append(nodes[j])
        j=parent.get(j)
    positions=[]
    targets=[]
    faces=[]
    for p in doc['meshes'][chain[0]['mesh']]['primitives']:
        faces.append(array(doc,blob,p['indices']).astype(int).reshape(-1,3)+sum(map(len,positions)))
        positions.append(array(doc,blob,p['attributes']['POSITION']).astype(float))
        targets.append(delta(doc,blob,p['targets'][0]['POSITION']))
    base=np.vstack(positions)
    change=np.vstack(targets)
    triangles=np.vstack(faces)
    edges=np.unique(np.sort(triangles[:,[0,1,1,2,2,0]].reshape(-1,2),axis=1),axis=0)
    columns=np.arange(825,1096,9)

    def lower(view,t,override=None):
        state=clip.pose(t)
        v=state[name,'weights'][0] if override is None else override
        xyz=base+change*v
        for o in chain:
            n=o['name']
            assert 'matrix' not in o and 'scale' not in o and (n,'scale') not in state
            translation=state.get((n,'translation'),o.get('translation',(0.,0.,0.)))
            rotation=state.get((n,'rotation'),o.get('rotation'))
            if rotation is not None:
                q=np.asarray(rotation)
                a=2*np.cross(q[:3],xyz)
                xyz+=q[3]*a+np.cross(q[:3],a)
            xyz+=translation
        pixels=imagespace(view,xyz[:,[0,2,1]]*[1,-1,1])
        # Project all three edges per triangle. A vertical line through each
        # pixel centre meets the lower contour at the largest y intersection.
        seg=pixels[edges]
        seg=seg[(seg[:,:,1]>715).any(axis=1)]
        first,last=seg[:,0],seg[:,1]
        length=last-first
        with np.errstate(divide='ignore',invalid='ignore'):
            f=(columns+.5-first[:,0,None])/length[:,0,None]
        valid=(f>=0.)&(f<=1.)
        assert valid.any(0).all()
        bottom=np.where(valid,first[:,1,None]+np.where(valid,f,0.)*length[:,1,None],0.).max(axis=0)
        return v,bottom

    def measure(view,t,path,override=None):
        v,expected=lower(view,t,override)
        with Image.open(path) as image:
            assert image.size==(1920,1080)
            strip=np.asarray(image.crop((0,708,1920,973)).convert('L'))[:,columns]
        low=strip<63
        assert low.any(0).all() and not low[-1].any()
        observed=973-np.argmax(low[::-1,:],axis=0)
        residual=observed-expected
        return dict(t=t,weight=v,centre_px=int(observed[len(columns)//2]),
            lowest_px=int(observed.max()),predicted_px=round(float(expected.max()),3),
            absolute_error_px=round(float(abs(residual).mean()),3),peak_error_px=round(float(abs(residual).max()),3),
            projected=np.round(expected,2).tolist(),observed=observed.tolist(),sha256=digest(path))
    return measure


def measure_set(job):
    d,b=unpack(OUT/PARK)
    clip=Clip(OUT/MOVE)
    settings=views()
    wheels={}
    for k,n in WHEELS.items():
        read=section(d,b,clip,n)
        rows={}
        for key,v in settings.items():
            if key.split('_')[1]!=k:continue
            view=job.frames[key]
            assert matches(view,dict(v,size=[1920,1080]),MATCH+('t','override'))
            weight=v.get('override',[None,None])[-1]
            row=read(view,view['t'],job.png(key),weight)
            rows[key]=row
        wheels[k]=rows
    return wheels


def sample_cut(job,group):
    assert job.data['aircraft_only']
    book=load(job.path/group/'index.json')
    cut,=[s for s in book['cuts'] if s['view']=='patch_N_impact']
    view=job.frames[cut['key']]
    assert book['rate']==30 and cut['speed']==.25 and cut['count']==143
    assert matches(view,dict(views()['land_N_03'],size=[1920,1080]))
    read=section(*unpack(OUT/PARK),Clip(OUT/MOVE),WHEELS['N'])
    samples=[]
    for i in range(cut['count']):
        t=cut['start']+i*cut['speed']/book['rate']
        number=cut['offset']+i
        path=job.path/group/f'f{number:05d}.png'
        samples.append(dict(frame=number,**read(view,t,path)))
    return dict(camera=view,samples=samples,job=job.id,group=group,
                worst_average_px=max(r['absolute_error_px'] for r in samples),
                worst_column_px=max(r['peak_error_px'] for r in samples))


def sheet(job,root):
    names=dict(N='NOSE',L='PORT MAIN',R='STARBOARD MAIN')
    s=Sheet(1920,1256,'Tyre contact and loading','GROUND RESPONSE','Independent strut timing')
    for j,label in enumerate(('Approach','First contact','Taking load','Settled footprint')):
        s.text(36+464*j,164,label.upper(),21,ACCENT,True)
    for i,k in enumerate(WHEELS):
        for j,step in enumerate((0,3,6,10)):
            key=f'land_{k}_{step:02d}'
            x,y=36+j*464,190+i*332
            with Image.open(job.png(key)) as image:
                bottom=946 if k=='N' else 1014
                s.im.paste(image.convert('RGB').crop((733,bottom-268,1187,bottom)),(x,y))
            s.text(x,y+291,names[k],19,LABEL,True)
            s.text(x+451,y+291,f"{job.frames[key]['t']:.2f} s",20,ACCENT,True,'rm')
    s.im.save(root/'Tyre-contact.png')


def comparison(before,after,root):
    s=Sheet(1920,1010,'Nose tyre through touchdown','EDITOR REPLAY','Same GLB, lens, source time and light')
    samples=[0,33,45,74]
    for j,i in enumerate(samples):
        s.text(36+j*464,167,f"{before['samples'][i]['t']:.3f} s",23,ACCENT,True)
    for r,(book,title,c) in enumerate([(before,'Initial editor playback',WARM),(after,'Imported shape bound and evaluated',ACCENT)]):
        y=203+363*r
        for j,i in enumerate(samples):
            row=book['samples'][i]
            file=folder(book['job'])/book['group']/f"f{row['frame']:05d}.png"
            with Image.open(file) as image:
                s.im.paste(image.convert('RGB').crop((733,634,1187,934)),(36+j*464,y))
        s.text(36,y+326,title,21,c,True)
        s.text(1880,y+326,'UE 5.9     /     CONTACT CAMERA     /     1.5 m',17,LABEL,True,'rm')
    s.im.save(root/'Tyre-retest.png')


def valid(rows):
    # Per-column precision is bounded by raster sampling, oblique tread cuts
    # and contrast with the pavement. The loaded/unloaded separation is much
    # larger than this allowance, even halfway through the change.
    assert max(r['absolute_error_px'] for r in rows)<1.
    assert max(r['peak_error_px'] for r in rows)<3.


def tags(job):
    targets=job.data['carcasses']
    assert set(targets)==set(WHEELS.values())
    assert all(r['index']==0 and r['gltf']=='Airborne' and r['lods']==[0] for r in targets.values())
    return targets


def test(witness,original,movie=None):
    audit=load(OUT/'audit.json')
    job=Job(witness,'v8',audit)
    old=Job(original,'v8',audit)
    assert job.data['aircraft_only'] and old.data['aircraft_only']
    assert job.data['sha256']==old.data['sha256']
    assert job.data['motion']==old.data['motion']
    data=dict(source=job.data['sha256'],clip=job.data['motion'],probe=job.id,
         engine=job.data['engine'],targets=tags(job),columns=list(range(825,1096,9)),luma_limit=63)
    root=OWNER/'Technical'
    root.mkdir(parents=True,exist_ok=True)
    samples=data['poses']=measure_set(job)
    for k,rows in samples.items():
        heights=[rows[f'fixed_{k}_{i}']['centre_px'] for i in range(len(WEIGHTS))]
        assert all(heights[i+1]>heights[i] for i in range(4))
        assert heights[0]==heights[6] and abs(heights[2]-heights[5])<=1
        valid(rows.values())
        print(k,'centreline',heights)
        for key in rows:place(job.png(key),root/'Contact'/(key+'.png'))
    place(job.path/'readback.json',root/'Contact'/'readback.json')
    dump(root/'Contact'/'views.json',{k:job.frames[k] for k in views()})
    sheet(job,root)
    before=data['prior_render']=sample_cut(old,'details')
    trial=data['test_render']=sample_cut(job,'trial')
    assert matches(before['camera'],trial['camera'],MATCH+('t',))
    assert before['worst_average_px']>5.
    valid(trial['samples'])
    for item in (before,trial):
        print(item['job'],item['worst_average_px'],item['worst_column_px'])
    comparison(before,trial,root)
    dump(root/'footprint.json',data)
    if movie:
        current=Job(movie,'v8',audit)
        now=sample_cut(current,'details')
        assert tags(current).keys()==tags(job).keys()
        assert matches(now['camera'],trial['camera'],MATCH+('t',))
        assert [r['t'] for r in now['samples']]==[r['t'] for r in trial['samples']]
        valid(now['samples'])
        print(now['job'],now['worst_average_px'],now['worst_column_px'])
        comparison(before,now,root)
        dump(root/'touchdown.json',dict(aircraft=current.data['sha256'],motion=current.data['motion'],
             editor=current.data['engine'],targets=tags(current),**now))


def compare_replays(a,b):
    """Group otherwise identical reimports by whether shape changes are possible."""
    audit=load(OUT/'audit.json')
    before,after=(Job(c,'v8',audit) for c in (a,b))
    assert before.data['sha256']==after.data['sha256']==audit['sha256']
    assert before.data['motion']==after.data['motion']==audit['motion']
    assert set(before.frames)==set(after.frames)
    clip=Clip(OUT/MOVE)
    clip.channels={k:v for k,v in clip.channels.items() if k[1]=='weights'}
    assert set(k[0] for k in clip.channels)==set(WHEELS.values())
    samples={'loaded':{},'changing_or_unloaded':{}}
    for k,v in after.frames.items():
        if k=='pass_0':continue
        assert matches(before.frames[k],v,MATCH+('t','lamps'))
        pose=clip.pose(v['t'])
        weights=[pose[n,'weights'][0] for n in WHEELS.values()]
        group='changing_or_unloaded' if any(weights) else 'loaded'
        with Image.open(before.png(k)) as one,Image.open(after.png(k)) as two:
            diff=ImageChops.difference(one.convert('RGB'),two.convert('RGB'))
            maximum=ImageChops.lighter(ImageChops.lighter(diff.getchannel(0),diff.getchannel(1)),diff.getchannel(2))
            mae=sum(i*c for i,c in enumerate(maximum.histogram()))/(1920*1080)
            hits=sum(maximum.histogram()[9:])
        samples[group][k]=dict(time=v['t'],weights=weights,mean_peak_channel=round(mae,5),over8=hits)
    result=dict(jobs=[a,b],source=audit['sha256'],motion=audit['motion'],order=list(WHEELS),samples=samples)
    for g,rows in samples.items():
        print(g,len(rows),sorted(((r['over8'],r['mean_peak_channel'],k) for k,r in rows.items()),reverse=True)[:4])
    assert sum(len(x) for x in samples.values())==1074
    dump(OWNER/'Technical'/'replay.json',result)


if __name__=='__main__':
    if sys.argv[1]=='--compare':compare_replays(*sys.argv[2:])
    else:test(*sys.argv[1:])
