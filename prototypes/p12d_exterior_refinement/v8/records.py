# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Capture provenance, validation, and file handling for the two v8 records."""
from pathlib import Path
import json
from shutil import copy2
from reader import OUT,V7,PARK,MOVE,digest
from taxi import TURN

CAPTURE=digest(OUT/'F5E.glb')[:10]+'-glazing'
SET=OUT/('acceptance-'+CAPTURE)
FREEZE=OUT/('review-'+CAPTURE)
PUBLIC=SET/'F5E-Director-v8'
OWNER=SET/'F5E-v8-verification'
FILMS=('F5E-49-v8','F5E-49-four-views-v8','F5E-49-Surfaces-v8','F5E-49-Ground-Turn-v8')
KEYS=('eye_rfu_mm','pitch','yaw','hfov','light','size')
MATCH=(*KEYS,'air','rig','shadow_range_m','key_shadow_bias')
FIXED={'shadow_range_m':50.,'key_shadow_bias':.5}


def load(f):
    return json.loads(f.read_bytes())


def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(data.rstrip()+'\n',encoding='utf8',newline='\n')


def dump(path,obj):
    write(path,json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False))


def place(src,dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():
        if src.samefile(dest):return
        if dest.stat().st_size==src.stat().st_size and digest(src)==digest(dest):return
        raise ValueError('File revision requires its own folder '+str(dest))
    copy2(src,dest)
    assert src.stat().st_size==dest.stat().st_size


def time(t):
    return f'{t:.2f} s'


def caption(v):
    return f"{v['range_m']:g} m   /   {time(v['t'])}"


def matches(a,b,fields=MATCH):
    return all(a.get(k,FIXED.get(k))==b.get(k,FIXED.get(k)) for k in fields)


def folder(job):
    assert len(job)==9 and int(job,16)
    return OUT/('ue'+job)/'detail'


class Job:
    def __init__(self,job,case,hashes):
        job,*supplements=job.split('+')
        self.id=job
        self.supplements={}
        self.path=folder(job)
        self.data=run=load(self.path/'run.json')
        self.frames=run['frames']
        v7=load(V7/'manifest.json')
        assert run['case']==case and run['engine']==v7['engine']
        if case in ('previous','optics','baseline'):
            assert run['motion']==v7['motion']
            if case=='previous':
                assert run['sha256']==digest(self.path/'F5E.glb')
            else:assert run['sha256']==v7['source']
        else:
            if run.get('aircraft_only'):
                assert case in ('v8','taxi') and run['checks']['nodes']==379
                assert run['sha256']==hashes['parked']==digest(OUT/PARK)
                assert not any(k.startswith(('Gauge_','GroundSafety_','ServiceGauge_')) for k in run['checks']['slots'])
            else:
                assert run['sha256']==hashes['sha256']
            assert run['motion']==(hashes['taxi']['sha256'] if case=='taxi' else hashes['motion'])
        assert case in ('optics','baseline') or not run['unavailable']
        assert (self.path/'check.json').is_file()
        assert not run['checks']['missing'] and not run['checks']['differences']
        assert b'Failed to compile Material' not in (self.path/'editor.log').read_bytes()

        for extra in supplements:
            j=Job(extra,case,hashes)
            assert all(j.data[k]==run[k] for k in ('engine','sha256','motion'))
            assert not self.frames.keys()&j.frames.keys()
            self.supplements.update(dict.fromkeys(j.frames,j))
            self.frames.update(j.frames)

    def png(self,k):
        if k in self.supplements:return self.supplements[k].png(k)
        assert self.frames[k]['size']==[1920,1080]
        src=self.path/(k+'.png')
        assert src.stat().st_size>10000
        return src


def earlier(ids,audit,current):
    jobs=[Job(i,'previous',audit) for i in ids]
    assert len({job.data['sha256'] for job in jobs})==1
    out={}
    for j in jobs:
        for k,v in j.frames.items():
            if k in current.frames and k!='pass_0':
                out[k]=j
    for k,j in out.items():assert matches(j.frames[k],current.frames[k]),(k,j.id)
    return out


def register(current,jobs):
    rows=[]
    original=load(V7/'manifest.json')
    for k,v in original['cameras'].items():
        name='at_'+k
        current_view=current.frames[name]
        assert matches(v,current_view,KEYS),name
        old=V7/'UE'/(k+'.png')
        assert digest(old)==original['sha256']['UE/'+k+'.png']
        rows.append(dict(name=k,v7='Archive/'+k+'.png',v8='After/'+name+'.png',
                         state=v['state'],camera=v,v8_view=name))
        place(old,OWNER/rows[-1]['v7'])
    assert len(rows)==41
    dump(OWNER/'Original-cameras.json',rows)
    pairs={}
    for k,b in sorted(current.frames.items()):
        if k=='pass_0':continue
        place(current.png(k),OWNER/'After'/(k+'.png'))
        if k not in jobs:continue
        job=jobs[k]
        a=job.frames[k]
        assert matches(a,b),k
        if a['t']!=b['t']:
            assert k in ('ns_clean','ms_clean','seam_shut','cut_shut') and (a['t'],b['t'])==(20.5,21)
        place(job.png(k),OWNER/'Before'/(k+'.png'))
        pairs[k]=dict(v7_job=job.id,v8_job=current.supplements.get(k,current).id,v7='Before/'+k+'.png',v8='After/'+k+'.png',
                      v7_time_s=a['t'],v8_time_s=b['t'],**{i:b[i] for i in MATCH})
    assert not [k for k,b in current.frames.items() if k!='pass_0' and b['t']<=46. and k not in pairs]
    dump(OWNER/'Matched-cameras.json',dict(engine=current.data['engine'],
        before_motion=original['motion'],before_pose_import=next(iter(jobs.values())).data['sha256'],
        after_source=current.data['sha256'],after_motion=current.data['motion'],views=pairs))
    dump(OWNER/'All-views.json',{k:v for k,v in current.frames.items() if k!='pass_0'})
    return rows,pairs
