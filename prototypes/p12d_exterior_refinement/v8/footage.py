# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Scan every UE film PNG for discontinuities and compare decoded frames to camera sources."""
from hashlib import sha256
from io import BytesIO
from statistics import median
import sys
import numpy as np
from PIL import Image
from movie_checks import GUIDE,index
from records import FILMS,OUT,OWNER,Job,load,dump,digest


def compact(p,wh,h):
    data=p.read_bytes()
    h.update(len(data).to_bytes(8,'little'))
    h.update(data)
    with Image.open(BytesIO(data)) as im:
        assert list(im.size)==wh and im.format=='PNG',p
        a=np.asarray(im.convert('L').resize((240,135),Image.Resampling.BOX),dtype=np.int16)
        assert a.max()-a.min()>9,p
        return a


def scan(group,r,folder):
    block=sha256()
    shots=[]
    for cut in r['cuts']:
        start=cut['offset']
        steps=[]
        flicker=[]
        a=b=None
        for i in range(start,start+cut['count']):
            c=compact(folder/f'f{i:05d}.png',r['size'],block)
            if b is not None:
                steps.append(float(np.abs(c-b).mean()))
            if a is not None:
                # Detect a one-frame excursion outside both neighbours.
                single=((c-b>32)&(a-b>32))|((b-c>32)&(b-a>32))
                flicker.append(float(single.mean()))
            a,b=b,c
        j=int(np.argmax(steps))
        k=int(np.argmax(flicker))
        shots.append(dict(view=cut['view'],offset=start,frames=cut['count'],median=round(median(steps),6),
          largest=round(steps[j],6),at=start+j+1,double_step=round(flicker[k],7),centre=start+k+1,
          flashes=[start+t+1 for t,v in enumerate(flicker) if v>.004]))
    print(group,r['saved'],'peak',max(a['largest'] for a in shots),'one frame',max(a['double_step'] for a in shots),
          'inspect',sum(len(a['flashes']) for a in shots),flush=True)
    return dict(folder=group,frames=r['saved'],size=r['size'],prefixed_png_sha256=block.hexdigest(),shots=shots)


def compare(raw,decoded,i,quad):
    with Image.open(raw) as src:
        w,h=src.size
        x,y=(i%2*w,i//2*h) if quad else (0,0)
        box=(int(.025*w),int(.14*h),int(.975*w),int(.86*h))
        a=np.array(src.convert('RGB').crop(box),dtype=np.int16)
        b=np.array(decoded.crop((x+box[0],y+box[1],x+box[2],y+box[3])),dtype=np.int16)
        delta=np.abs(a-b)
        assert delta.mean()<6 and np.mean(delta>40)<.01,(raw,delta.mean(),np.mean(delta>40))
        return dict(shard=i,offset=[x,y],error=round(float(delta.mean()),5),over40=round(float((delta>40).mean()),7))


def run(code,name):
    job=Job(code,'taxi' if name==FILMS[3] else 'v8',load(OUT/'audit.json'))
    groups=GUIDE[name]
    quad=name==FILMS[1]
    r={g:index(job,g)[0] for g in groups}
    meta=load(OUT/(name+'.json'))
    openings=[1,*[k['frame']+k['count']//2 for k in meta['markers']],meta['frame_count']]
    if quad:openings=sorted(set(openings+meta['cut_edges']))
    assert meta['engine']=='ue'+code
    decoded=[]
    for frame in openings:
        with Image.open(OUT/(name+'-decoded')/f'play{frame:05d}.png') as video:
            assert video.size==(1920,1080)
            rgb=video.convert('RGB')
        j=frame-1
        row=[]
        for i,g in enumerate(groups):
            if j>=r[g]['saved']:
                assert not quad
                j-=r[g]['saved']
                continue
            src=job.path/g/f'f{j:05d}.png'
            row.append(dict(group=g,raw_frame=j,**compare(src,rgb,i,quad)))
            if not quad:break
        assert len(row)==(4 if quad else 1)
        decoded.append(dict(frame=frame,comparisons=row))
    print(name,'decode checks',len(openings),'peak MAE',max(d['error'] for v in decoded for d in v['comparisons']),flush=True)
    scans=[scan(g,r[g],job.path/g) for g in groups]
    assert sum(item['frames'] for item in scans)==meta['frame_count']*(4 if quad else 1)
    dump(OWNER/'Fixed'/(name+'-scan.json'),dict(job=code,source=job.data['sha256'],motion=job.data['motion'],
           film=digest(OUT/(name+'.mp4')),decodes=decoded,source_frames=scans))


if __name__=='__main__':
    run(*sys.argv[1:])
