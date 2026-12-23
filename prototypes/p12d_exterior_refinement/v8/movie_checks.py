# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Validate engine clocks, fixed-rate shot records, and delivery film indices."""
import sys, math
from statistics import median
from collections import defaultdict
from PIL import Image
from records import *
from cinema import sequence,SURFACE

CLOCKED={'run':118,'slow':472,'run_angles':472,'slow_angles':1888,
         'turn_run':32,'turn_slow':128}
FIXED={'film':3540,'walk':570,'details':2927,'surface':1125,'turn':960,
       **{'quad'+str(k):3540 for k in range(4)}}
GUIDE=dict(zip(FILMS,[['walk','film','details'],['quad'+str(k) for k in range(4)],['surface'],['turn']]))


def index(job,group):
    path=job.path/group
    r=load(path/'index.json')
    fixed=group in FIXED
    assert r['source']==job.data['sha256'] and r['motion']==job.data['motion']
    assert r['mode']==('fixed' if fixed else 'elapsed')
    assert r['rate']==(30 if fixed else None)
    assert r['size']==([960,540] if group.startswith('quad') else [1920,1080] if fixed else [1280,720])
    assert len([f for f in path.glob('f*.png')])==r['saved']
    n=0
    footage=[]
    for i,(item,src) in enumerate(zip(r['cuts'],sequence(group),strict=True)):
        assert tuple(item[k] for k in ('start','end','view','label','speed'))==src
        a,b,cam,label,speed=src
        assert item['offset']==n and item['elapsed_s']>0
        assert item['key'] in job.frames
        if fixed:
            assert item['count']==round((b-a)*30/speed)
            if group in ('walk','turn','surface'):assert len(item['path'])==item['count']
            n+=item['count']
        else:
            ts=item['clock']
            assert a<=ts[0]<b==ts[-1]
            assert all(u<v for u,v in zip(ts,ts[1:]))
            assert item['witness']==[[n,b]]
            assert item['until_out_s']>=(b-a)/speed-1.e-6
            with Image.open(path/f'f{n:05d}.png') as im:
                assert list(im.size)==r['size']
                im.verify()
            n+=1
            footage.append(dict(camera=cam,start_s=a,end_s=b,speed=speed,
                  expected_s=(b-a)/speed,measured_s=item['until_out_s'],samples=len(ts),
                  max_source_step_ms=round(max(v-u for u,v in zip([a]+ts,ts))*1000,4)))
    assert n==r['saved']
    if fixed:
        assert n==FIXED[group],(group,n)
    else:
        assert abs(sum(v['expected_s'] for v in footage)-CLOCKED[group])<1.e-5
        # Each pass covers the entire source time, with camera changes on cuts.
        t=0.
        for j in footage:
            assert j['start_s']==t
            t=j['end_s']
            if t==(16 if group.startswith('turn') else 118):t=0.
        assert t==0.
    return r,footage


def clocked(job,group):
    r,footage=index(job,group)
    dirs=OWNER/'Clock'/group
    place(job.path/group/'index.json',dirs/'index.json')
    for j,c in enumerate(footage):
        place(job.path/group/f'f{j:05d}.png',dirs/f'end-{j:02d}.png')
    row=dict(engine=job.data['engine'],job=job.id,motion=r['motion'],source=r['source'],frames=r['size'],
        passes=4 if group.endswith('_angles') else 2 if group.startswith('turn') else 1,
        shots=len(footage),renders=sum(c['samples'] for c in footage),target_s=CLOCKED[group],
        measured_to_last_s=sum(c['measured_s'] for c in footage),total_wall_s=r['elapsed_s'],
        max_source_step_ms=max(c['max_source_step_ms'] for c in footage))
    dump(dirs/'timing.json',dict(summary=row,cuts=footage))
    print(group,row['renders'],row['measured_to_last_s'],row['max_source_step_ms'])
    return row


def clock_report(mapping):
    rows={group:clocked(job,group) for group,job in mapping.items()}
    assert set(rows)==set(CLOCKED)
    dump(OWNER/'Clock'/'summary.json',rows)
    lines=['# UE 5.9 · Elapsed-time playback','',
       'The editor advanced through each shot on a monotonic clock. It sampled the GLB, applied transforms and carcass weights, updated lights and captured a 1280 × 720 render target. Reading a pixel forced the render to complete. Warm-up and the export of each last frame sit outside that shot’s timed interval. Render times vary. The clock can skip source keys.','',
       'The last column measures gaps in source time between successive render requests within a shot. Wall time includes camera changes and PNG writes. The silent 30 fps review films come from separate fixed-step captures. These measurements do not predict runtime performance.','',
       '| Run | Passes | Shots | Rendered samples | Nominal s | Timed s | Wall s | Largest step, ms |',
       '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for group,v in rows.items():
        lines.append(f"| [{group}]({group}/timing.json) | {v['passes']} | {v['shots']} | {v['renders']:,} | {v['target_s']} | {v['measured_to_last_s']:.3f} | {v['total_wall_s']:.3f} | {v['max_source_step_ms']:.1f} |")
    lines+=['','The two angle runs cover port, starboard, underside and aft or overhead in that order. The two turn runs use a fixed tower position and a wheel-height tracking camera. Each run folder contains the source-time array in its index and the final still of every shot in zero-based order.']
    lines+=['','Compare the [selected end frames](Playback.png) with the [shot ledger](replay.json). The centre and right columns are the actual end of the same cut at full and quarter speed. The left column is the last fixed-rate source frame in that shot, one thirtieth of a second earlier. The comparison uses original render targets, before titles or compression.']
    write(OWNER/'Clock'/'README.md','\n'.join(lines))
    return rows


def stream(path,count):
    """Check timing in the actual silent Blender AVC export, separately from the cut list."""
    from struct import unpack_from
    def boxes(data):
        start=0
        while start<len(data):
            size,kind=unpack_from('>I4s',data,start)
            assert 8<=size<=len(data)-start,(path,kind,start,size)
            yield kind,data[start+8:start+size]
            start+=size
    def find(data,name):
        only,=[body for kind,body in boxes(data) if kind==name]
        return only
    video=memoryview(path.read_bytes())
    moov=find(video,b'moov')
    track=find(moov,b'trak')  # exactly one track
    media=find(track,b'mdia')
    assert find(media,b'hdlr')[8:12]==b'vide'
    timing=find(media,b'mdhd')
    assert timing[0]==0
    scale,duration=unpack_from('>II',timing,12)
    assert scale>0 and duration*30==count*scale
    edit=find(find(track,b'edts'),b'elst')
    assert edit[0]==0 and unpack_from('>I',edit,4)==(1,) and unpack_from('>iHH',edit,12)==(0,1,0)
    table=find(find(media,b'minf'),b'stbl')
    assert all(k!=b'ctts' for k,b in boxes(table))
    samples=find(table,b'stsd')
    assert samples[12:16]==b'avc1' and unpack_from('>HH',samples,40)==(1920,1080)
    step=scale//30
    assert unpack_from('>III',find(table,b'stts'),4)==(1,count,step)
    sizes=find(table,b'stsz')
    assert unpack_from('>II',sizes,4)==(0,count)
    lengths=unpack_from(f'>{count}I',sizes,12)
    assert min(lengths)>0 and sum(lengths)==len(find(video,b'mdat'))
    keys=find(table,b'stss')
    n,=unpack_from('>I',keys,4)
    sync=unpack_from(f'>{n}I',keys,8)
    assert sync[0]==1 and sync[-1]<=count
    gaps=[b-a for a,b in zip(sync,(*sync[1:],count+1))]
    assert min(gaps)>0 and max(gaps)<=30
    return dict(codec='avc1',size=[1920,1080],track_count=1,frames=count,media_timescale=scale,
                ticks_per_frame=step,duration_ticks=duration,sync_frames=n,longest_group=max(gaps))


def film(job,name):
    src=OUT/(name+'.mp4')
    meta=load(OUT/(name+'.json'))
    assert meta['engine']=='ue'+job.id
    assert src.stat().st_size>1000000
    assert meta['rate']==30 and math.isclose(meta['duration'],meta['frame_count']/30)
    assert b'ftyp' in src.open('rb').read(32)
    groups=GUIDE[name]
    n=0
    frames=[]
    for g in groups:
        r,_=index(job,g)
        place(job.path/g/'index.json',OWNER/'Fixed'/(g+'.json'))
        if g.startswith('quad') and g!='quad0':continue
        for c in r['cuts']:
            item=meta['markers'][len(frames)]
            assert item['frame']==n+1 and item['seconds']==n/30
            assert all(item[k]==v for k,v in c.items())
            frames.append(n+1+c['count']//2)
            n+=c['count']
    assert n==meta['frame_count']
    checks={1,*frames,n}
    if name==FILMS[1]:
        assert meta['cut_edges']==sorted({i for m in meta['markers'] for i in (m['frame'],m['frame']+m['count']-1)})
        checks.update(meta['cut_edges'])
    for i in sorted(checks):
        file=OUT/(name+'-decoded')/f'play{i:05d}.png'
        with Image.open(file) as im:
            assert im.size==(1920,1080)
            x=im.convert('L').getextrema()
            assert x[1]-x[0]>32
    media=stream(src,n)
    place(src,PUBLIC/src.name)
    place(OUT/(name+'.json'),OWNER/'Fixed'/(name+'.json'))
    return dict(file=src.name,frames=n,seconds=n/30,cuts=len(frames),stream=media,source=job.data['sha256'],
                animation=job.data['motion'],sha256=digest(src),decoded=len(checks))


def main(primary,quad,clock,turn):
    audit=load(OUT/'audit.json')
    main,angles,live,taxi=[Job(code,case,audit) for code,case in
                           zip([primary,quad,clock,turn],['v8','v8','v8','taxi'])]
    clock_report({k:taxi if k.startswith('turn') else live for k in CLOCKED})
    result=[film(job,name) for job,name in zip((main,angles,main,taxi),FILMS)]
    dump(OWNER/'Fixed'/'films.json',result)
    print(result)


if __name__=='__main__':
    main(*sys.argv[1:])
