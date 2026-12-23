# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Register the final UE render of each clocked shot to other runs of the same view."""
import sys
import numpy as np
from PIL import Image
from records import OUT,OWNER,Job,load,dump,digest,matches,MATCH
from movie_checks import index
from plates import Sheet,ACCENT,WARM


def read(path,size):
    with Image.open(path) as im:
        img=im.convert('RGB')
        if size!=img.size:img=img.resize(size,Image.Resampling.LANCZOS)
        return np.asarray(img,dtype=np.int16)


def compare(first,last,size):
    d=np.abs(read(first,size)-read(last,size))
    return dict(size=list(size),mean=float(d.mean()),max=int(d.max()),
                fraction_over_8=float((d.max(axis=2)>8).mean()))


def register(clock,primary,quad,ground):
    root=OWNER/'Clock'
    audit=load(OUT/'audit.json')
    timed,main,angles,turn=[Job(code,case,audit) for code,case in [
                  (clock,'v8'),(primary,'v8'),(quad,'v8'),(ground,'taxi')]]
    groups={}
    for job,sets in ((timed,['run','slow','run_angles','slow_angles']),(main,['film']),
                     (angles,['quad'+str(i) for i in range(4)]),(turn,['turn_run','turn_slow'])):
        for group in sets:
            groups[group]=(job,index(job,group)[0]['cuts'])

    def get(g,i):
        job,cuts=groups[g]
        shot=cuts[i]
        camera=job.frames[shot['key']]
        n=shot['offset']
        if 'witness' in shot:
            t=shot['clock'][-1]
            assert shot['witness']==[[n,t]]
        else:
            n+=shot['count']-1
            t=shot['start']+(shot['count']-1)*shot['speed']/30.
        path=job.path/g/f'f{n:05d}.png'
        sha=digest(path)
        if 'witness' in shot:
            assert sha==digest(root/g/f'end-{i:02d}.png')
        info=dict(job=job.id,group=g,cut=i,source_s=t,frame=n,sha256=sha)
        return path,camera,shot,info

    def pair(g,i,h,j,same):
        a,v,c,start=get(g,i)
        b,w,d,end=get(h,j)
        assert all(c[f]==d[f] for f in ('start','end','view'))
        fields=tuple(k for k in MATCH if k!='size')+('t','ramp_fill')
        assert matches(v,w,fields),(g,i,h,j)
        assert v['size']==[1280,720]
        if same:
            assert c['speed']==1 and d['speed']==.25 and w['size']==v['size']
            assert start['source_s']==end['source_s']
        else:
            assert abs(start['source_s']-end['source_s']-1/30)<.000001
        delta=compare(a,b,(1280,720) if same else (480,270))
        return dict(first=start,second=end,view=c['view'],subject=c['label'],difference=delta)

    exact=[pair('run_angles',i,'slow_angles',i,True) for i in range(84)]
    exact.extend(pair('turn_run',i,'turn_slow',i,True) for i in range(2))
    exact.extend(pair('run',i,'slow',j,True) for i,c in enumerate(groups['run'][1])
        for j,d in enumerate(groups['slow'][1]) if all(c[k]==d[k] for k in ('start','end','view')))
    assert len(exact)==87
    preceding=[pair('run',i,'film',i,False) for i in range(34)]
    preceding.extend(pair('run_angles',i,'quad'+str(i//21),i%21,False) for i in range(84))
    result=dict(clock=clock,primary=primary,quad=quad,turn=ground,aircraft=audit['parked'],
         clip=audit['motion'],taxi=audit['taxi']['sha256'],indices='All cuts and raw frames start at zero.',
         method='Same endpoint uses the last rendered image at 1x and quarter speed at native resolution. '
                'Earlier frame uses the 1x endpoint and the final frame of its fixed cut, one thirtieth '
                'of a second earlier. Both are reduced to 480 by 270 using Lanczos for this comparison. '
                'Differences are absolute RGB differences in code levels out of 255. No alignment or warp.',
         same_endpoint=exact,earlier_frame=preceding)
    for label,rows in [('Paired clock passes',exact),('Preceding fixed frame',preceding)]:
        worst=max(rows,key=lambda r:r['difference']['mean'])
        print(label,len(rows),worst['view'],worst['first']['source_s'],worst['difference'],
              max(r['difference']['fraction_over_8'] for r in rows))
    dump(root/'replay.json',result)
    sheet=Sheet(1650,192+6*(288+60),'End of cut  /  two playback rates','IN-EDITOR PLAYBACK','480 × 270 SAMPLES   /   UNEDITED',WARM)
    for row,i in enumerate((0,7,37,58,71,82)):
        pair1=exact[i]
        pair2=preceding[i+34]
        assert pair1['first']==pair2['first']
        for col,(data,label) in enumerate([(pair2['second'],'Fixed, previous frame'),
                (pair1['first'],'1×, end of cut'),(pair1['second'],'0.25×, end of cut')]):
            path=get(data['group'],data['cut'])[0]
            x=36+col*530
            y=126+row*(288+60)
            with Image.open(path) as im:
                assert im.size in [(960,540),(1280,720)]
                sheet.im.paste(im.convert('RGB').resize((480,270),Image.Resampling.LANCZOS),(x,y))
            sheet.text(x,y+294,label,20,ACCENT,True)
            sheet.text(x+480,y+294,f"{pair1['view']}   /   {data['source_s']:.3f} s",18,WARM,False,'rm')
    sheet.p.rectangle((0,sheet.h-51,sheet.w-1,sheet.h-1),'#111c25')
    sheet.text(36,sheet.h-29,'49     /     01549',17,WARM,True)
    sheet.text(sheet.w-36,sheet.h-29,'UE 5.9    /    FIXED  960 × 540    /    ELAPSED  1280 × 720',16,ACCENT,False,'rm')
    sheet.save(root/'Playback.png')


if __name__=='__main__':
    register(*sys.argv[1:])
