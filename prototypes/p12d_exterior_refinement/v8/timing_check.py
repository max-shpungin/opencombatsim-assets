# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Use continuous clocks and slow, fixed captures to examine four long editor steps."""
import math
import sys
import numpy as np
from PIL import Image
from records import OWNER,OUT,MOVE,Job,MATCH,matches,load,dump,place,digest,folder
from cinema import sequence
from reader import Clip
from plates import Sheet,ACCENT,WARM,PAPER,FOIL
from endpoints import compare

ROOT=OWNER/'Clock'/'Intervals'
GROUPS=('run','slow','slow_angles','run_angles')
COMPARE=('film','quad0','quad2','quad2')


def steps(cut):
    return [(v-u,u,v) for u,v in zip([cut['start']]+cut['clock'],cut['clock'])]


def blade(sample):
    q=sample['TrunnionDoor_L','rotation']
    assert q[0]==q[1]==0.
    return -2*math.degrees(math.atan2(q[2],q[3]))


def displacement(clip,a,b):
    first,last=clip.pose(a),clip.pose(b)
    return dict(left_trunnion_deg=abs(blade(last)-blade(first)),
        root_mm=1000*math.dist(first['F5E_1986','translation'],last['F5E_1986','translation']),
        hike_slider_mm=1000*math.dist(first['NoseSlider','translation'],last['NoseSlider','translation']),
        nose_compression_mm=1000*math.dist(first['Stroke_Nose','translation'],last['Stroke_Nose','translation']),
        nose_carcass_fraction=math.dist(first['Carcass_Nose','weights'],last['Carcass_Nose','weights']))


def door_edge(doc,b,view,sample,path):
    from edges import parts
    from indexing import imagespace
    # RFU positions projected as triangles into the unscaled source view.
    columns=np.arange(475,496)
    tri=np.concatenate([xyz.transpose(1,0,2) for _,_,xyz in parts(doc,b,sample,['TrunnionDoor_L'])])
    p=imagespace(view,tri.reshape(-1,3)).reshape(-1,3,2)
    a,c=p.reshape(-1,2),p[:,[1,2,0],:].reshape(-1,2)
    d=c-a
    with np.errstate(divide='ignore',invalid='ignore'):
        fraction=(columns+.5-a[:,0,None])/d[:,0,None]
    mask=(fraction>=0.) & (fraction<=1.)
    assert mask.any(axis=0).all()
    top=np.where(mask,a[:,1,None]+np.where(mask,fraction,0.)*d[:,1,None],np.inf).min(axis=0)
    with Image.open(path) as im:
        patch=np.asarray(im.convert('L'))[844:859,columns]
    y=844.5+patch.mean(axis=1).argmin()
    return {'predicted':float(top.mean()),'lowest_luma_row_centre':float(y),'luma':patch.mean(axis=1).round(2).tolist()}


def check_rim(r,test,clip):
    from reader import unpack
    from records import PARK
    doc,blob=unpack(OUT/PARK)
    key=load(test.path/'timing_detail'/'index.json')['cuts'][2]['key']
    view=test.frames[key]
    result=dict(method='Projected top edge of TrunnionDoor_L at pixel centres 475 through 495. '
                       'The observed row is the darkest mean luma over the same 21 columns in '
                       'rows 844 through 858. This tracks a dark rim just inside the outline, '
                       'not the exact silhouette. Origin at upper left. Rows start at zero.',
                samples=[])
    for a in r['fixed']:
        n=a['frame']
        if 211<=n<=218:
            path=test.path/'timing_detail'/('f%05d.png'%n)
            assert digest(path)==a['sha256']
            data=door_edge(doc,blob,view,clip.pose(a['source_s']),path)
            result['samples'].append(dict(frame=n,**data))
    return result


def create(study,clock,primary,quad):
    audit=load(OUT/'audit.json')
    test,live,main,angles=[Job(j,'v8',audit) for j in (study,clock,primary,quad)]
    clip=Clip(OUT/MOVE)
    assert test.data['groups']==['aircraft','timing','timing_detail']
    assert all(k.data['aircraft_only'] for k in (test,live,main,angles))
    timing,fixed=[load(test.path/g/'index.json') for g in ('timing','timing_detail')]
    assert len(timing['cuts'])==timing['saved']==8 and timing['mode']=='elapsed'
    assert fixed['mode']=='fixed' and fixed['rate']==30 and fixed['saved']==408
    assert timing['size']==[1280,720] and fixed['size']==[1920,1080]
    for group,rec in [('timing',timing),('timing_detail',fixed)]:
        assert rec['source']==audit['parked'] and rec['motion']==audit['motion']
        place(test.path/group/'index.json',ROOT/(group+'.json'))
        for shot,key in zip(rec['cuts'],sequence(group),strict=True):
            assert tuple(shot[n] for n in ('start','end','view','label','speed'))==key
    report=dict(original=clock,study=study,primary=primary,quad=quad,source=audit['parked'],
                motion=audit['motion'],method='Largest source-time interval in each original single-seat '
                'airframe group. Compare the same period on two new clocks. The slow fixed retest is '
                'sampled at 1/120 s in source time. Every fourth frame matches an existing film camera '
                'before titling. Both captures are reduced to 480 by 270 for the picture comparison.',
                intervals=[])
    fields=tuple(k for k in MATCH if k!='size')+('ramp_fill',)
    for i,cut in enumerate(fixed['cuts']):
        name=GROUPS[i]
        original=load(live.path/name/'index.json')['cuts']
        longest,prior=max((max(steps(row)),row) for row in original)
        dt,a,b=longest
        view=test.frames[cut['key']]
        assert cut['view']==prior['view'] and cut['start']<a<b<cut['end']
        assert matches(live.frames[prior['key']],view,fields)
        r=dict(group=name,camera=cut['view'],primary_interval_s=[a,b],source_gap_ms=dt*1000,
               wall_gap_ms=dt*1000/prior['speed'],primary_delta=displacement(clip,a,b),
               timed=[],fixed=[],matches=[])
        for j in (i,i+4):
            row=timing['cuts'][j]
            assert (row['start'],row['end'],row['view'])==(cut['start'],cut['end'],cut['view'])
            assert matches(test.frames[row['key']],view,fields)
            assert row['clock'][-1]==row['end'] and row['witness']==[[j,row['end']]]
            assert row['until_out_s']>=(row['end']-row['start'])/row['speed']-1.e-6
            assert all(h>0 for h,_,_ in steps(row)[1:])
            user_time=[row['start']]+row['clock']
            turns=np.array([blade(clip.pose(v)) for v in user_time])
            gap=max(steps(row))[0]
            last=test.path/'timing'/f'f{j:05d}.png'
            place(last,ROOT/last.name)
            r['timed'].append(dict(rate=row['speed'],renders=len(row['clock']),until_s=row['until_out_s'],
                peak_source_gap_ms=1000*gap,peak_wall_gap_ms=1000*gap/row['speed'],
                max_trunnion_step_deg=float(abs(np.diff(turns)).max()),end_sha256=digest(last)))
        other=main if not i else angles
        tag=COMPARE[i]
        peer,=[s for s in load(other.path/tag/'index.json')['cuts'] if s['view']==cut['view']
                and s['start']<=cut['start'] and s['end']>=cut['end']]
        assert matches(view,other.frames[peer['key']],fields)
        assert cut['count']==round((cut['end']-cut['start'])*120)
        d=test.path/'timing_detail'
        previous=None
        for k in range(cut['count']):
            t=cut['start']+k/120
            j=k+cut['offset']
            f=d/f'f{j:05d}.png'
            with Image.open(f) as im:
                assert im.size==(1920,1080)
                grey=np.asarray(im.convert('L').resize((480,270),Image.Resampling.BOX),dtype=np.int16)
            delta=None if k==0 else float(abs(grey-previous).mean())
            previous=grey
            r['fixed'].append(dict(source_s=t,frame=j,trunnion_deg=blade(clip.pose(t)),change=delta,sha256=digest(f)))
            if k%4:continue
            n=round((t-peer['start'])*30)
            assert abs(peer['start']+n/30-t)<1.e-7
            src=other.path/tag/('f%05d.png'%(peer['offset']+n))
            r['matches'].append(dict(frame=j,peer=tag,index=peer['offset']+n,sha256=digest(src),
                                difference=compare(f,src,(480,270))))
        report['intervals'].append(r)
        print(name,cut['view'],round(1000*dt,3),[round(v['peak_source_gap_ms'],3) for v in r['timed']],
            'paired',len(r['matches']),max(m['difference']['mean'] for m in r['matches']),flush=True)
    report['rim']=check_rim(report['intervals'][2],test,clip)
    dump(ROOT/'retest.json',report)
    return report


def show(report):
    from plates import board
    study=folder(report['study'])/'timing_detail'
    rows=[]
    for i,r in enumerate(report['intervals']):
        lo,hi=r['primary_interval_s']
        for t in (lo,hi):
            a=min(r['fixed'],key=lambda q:abs(q['source_s']-t))
            name=('Unloading','Hike slider','Door travel','Hook and dehike')[i]
            rows.append((study/('f%05d.png'%a['frame']),name,'%.4f s'%a['source_s']))
    board(ROOT/'Passages.png','Editor playback   /   Four intervals','FIXED STEPS     /     01',
          rows,2,'NEAREST SAMPLE TO EACH END     /     120 Hz',734)
    r=report['intervals'][2]
    assert r['camera']=='keel5'
    data={a['frame']:a for a in r['fixed']}
    keys=[145,165,188,205,211,212,213,214,215,216,217,218,222,235,248,276]
    box=(330,745,642,917)
    s=Sheet(1362,1140,'Hiked retraction   /   Port trunnion','FIXED STEPS     /     02',
            'NATIVE CROP     /     312 x 172')
    s.text(36,146,'The centre two rows show eight successive renders, 1/120 s apart. Angles come from the GLB.',21)
    for i,n in enumerate(keys):
        a=data[n]
        x,y=36+326*(i%4),174+227*(i//4)
        path=study/('f%05d.png'%n)
        assert a['sha256']==digest(path)
        with Image.open(path) as im:
            s.im.paste(im.convert('RGB').crop(box),(x,y))
        s.p.rectangle((x,y+172,x+311,y+212),FOIL)
        s.text(x+12,y+192,'%.4f s'%a['source_s'],18,PAPER,True)
        s.text(x+300,y+192,'%.2f\N{DEGREE SIGN}'%abs(a['trunnion_deg']),19,
               ACCENT if 4<=i<12 else WARM,True,'rm')
    s.save(ROOT/'Trunnion.png')


if __name__=='__main__':
    show(create(*sys.argv[1:]))
