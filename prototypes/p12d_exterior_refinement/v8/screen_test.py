# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Compare motion on screen with separate UE imports and light commands."""
from pathlib import Path
import sys
from PIL import Image,ImageStat
import numpy as np
from records import *
from events import power
from movie_checks import index


def patch(path,x,y):
    with Image.open(path) as pic:
        assert pic.size==(1920,1080)
        return ImageStat.Stat(pic.crop((x-10,y-10,x+11,y+11)).convert('RGB')).median


def distance(a,b,box):
    def read(f):
        with Image.open(f) as image:
            return np.asarray(image.crop(box).convert('RGB'),dtype=np.int16)
    delta=np.abs(read(a)-read(b))
    return dict(mean=round(float(delta.mean()),5),maximum=int(delta.max()),
                fraction_above_8=round(float((delta.max(axis=2)>8).mean()),6))


def preflight(code,stills):
    audit=load(OUT/'audit.json')
    bare=Job(code,'v8',audit)
    assembly=Job(stills,'v8',audit)
    assert bare.data['aircraft_only'] and assembly.data['sha256']==audit['sha256']
    assert bare.data['checks']['nodes']==379 and len(bare.data['checks']['slots'])==365
    assert assembly.data['lamp_slots']==bare.data['lamp_slots']
    rows={}
    for k,v in bare.frames.items():
        assert matches(v,assembly.frames[k],MATCH+('t',))
        assert v.get('lamps')==assembly.frames[k].get('lamps')
        row=distance(bare.png(k),assembly.png(k),(0,0,1920,1080))
        row.update(aircraft=digest(bare.png(k)),assembly=digest(assembly.png(k)))
        rows[k]=row
    report=dict(jobs=[code,stills],aircraft=bare.data['sha256'],assembly=assembly.data['sha256'],
        maximum_mean_channel_error=max(r['mean'] for r in rows.values()),
        largest_fraction_with_any_channel_over_8=max(r['fraction_above_8'] for r in rows.values()),
        frame_count=len(rows),comparisons=rows)
    print('Registered imports',len(rows),report['maximum_mean_channel_error'],report['largest_fraction_with_any_channel_over_8'])
    dump(OWNER/'Aircraft'/'preflight.json',report)


def projector(view):
    # During nose hike the intake light moves by >150 px. Project the
    # geometric centre from the exported glTF root at the sample time.
    from reader import unpack,Clip
    from inventory import array
    from indexing import imagespace
    doc,data=unpack(OUT/PARK)
    fittings=next(n for n in doc['nodes'] if n['name']=='Fittings')
    assert 'translation' not in fittings and 'rotation' not in fittings
    p=next(item for item in doc['meshes'][fittings['mesh']]['primitives']
           if doc['materials'][item['material']]['name']=='Ruby')
    centre=array(doc,data,p['attributes']['POSITION']).astype(float).mean(0)
    clip=Clip(OUT/MOVE)
    clip.channels={k:v for k,v in clip.channels.items() if k[0]=='F5E_1986'}
    def pixel(t):
        pose=clip.pose(t)
        q=np.array(pose['F5E_1986','rotation'])
        delta=np.cross(q[:3],centre)*2.
        x,y,z=centre+q[3]*delta+np.cross(q[:3],delta)+pose['F5E_1986','translation']
        uv=imagespace(view,np.array([x,-z,y]))
        assert np.all(uv>[11,11]) and np.all(uv<[1909,1069])
        return [int(k) for k in uv]
    return pixel


def detail(code,stills):
    audit=load(OUT/'audit.json')
    moving=Job(code,'v8',audit)
    parked=Job(stills,'v8',audit)
    assert moving.data['sha256']==audit['parked'] and parked.data['sha256']==audit['sha256']
    data,_=index(moving,'details')
    shots={c['view']:c for c in data['cuts']}
    def file(i):return moving.path/'details'/f'f{i:05d}.png'
    def times(key):
        c=shots[key]
        return [(c['offset']+i,c['start']+i*c['speed']/30.) for i in range(c['count'])]
    logs={}
    for name,light,xy in [('rail_L_bright','formation',(960,707)),
                          ('rail_R_bright','formation',(960,707)),
                          ('signal_nav_crest','primary',None)]:
        centre=projector(moving.frames[shots[name]['key']]) if xy is None else lambda t:xy
        readings=[]
        for i,t in times(name):
            pos=centre(t)
            rgb=patch(file(i),*pos)
            value=power(t)[light]
            readings.append(dict(frame=i,t=round(t,6),level=value,median_rgb=rgb,centre_xy_px=pos))
            if value<=.01:assert max(rgb)<115,(name,t,rgb)
            if value>=.99:
                strong=1 if name=='rail_R_bright' else 0
                assert rgb[strong]>170 and rgb[strong]-max(rgb[j] for j in range(3) if j!=strong)>35,(name,t,rgb)
        transitions=[b['t'] for a,b in zip(readings,readings[1:]) if (max(a['median_rgb'])>145)!=(max(b['median_rgb'])>145)]
        assert len(transitions)==(1 if light=='formation' else 5),(name,transitions)
        logs[name]=dict(tracking='projected' if xy is None else 'fixed',width=21,transitions=transitions,samples=readings)
        print(name,'edges',transitions)
    comparisons=[]
    for angle,states,roi in [('keeper_home','return passing home',(786,412,998,620)),
            ('air_swivel_open','rise open relatch',(0,0,1920,1080)),
            ('head_beam','down half beam load taxi',(0,0,1920,1080)),
            ('hook_side_ground','high drop ground',(0,0,1920,1080))]:
        for state in states.split():
            label=angle.rsplit('_',1)[0]+'_'+state
            src=parked.frames[label]
            assert matches(moving.frames[shots[angle]['key']],src)
            i,t=min(times(angle),key=lambda it:abs(it[1]-src['t']))
            assert abs(t-src['t'])<=1/60+.00001
            measurement=distance(file(i),parked.png(label),roi)
            print(label,round(t,5),measurement['mean'],measurement['fraction_above_8'])
            comparisons.append(dict(still=label,still_s=src['t'],frame=i,time_s=t,
                                    region_ltrb=list(roi),difference=measurement))
    # The nine surface moves follow the same paths as the stills. Use
    # only exact coincidences, without accepting a nearby frame as a pair.
    surface,_=index(moving,'surface')
    common=[]
    for shot in surface['cuts']:
        for j in range(5):
            u=(shot['count']-1)*j
            if u%4:continue
            k=shot['view']+'_'+str(j)
            v=moving.frames[shot['key']].copy()
            v['eye_rfu_mm'],v['pitch'],v['yaw']=shot['path'][u//4]
            assert matches(parked.frames[k],v,MATCH+('t',)),k
            n=shot['offset']+u//4
            path=moving.path/'surface'/('f%05d.png'%n)
            delta=distance(path,parked.png(k),(0,0,1920,1080))
            assert delta['mean']<1.,(k,delta)
            common.append(dict(still=k,frame=n+1,source_s=v['t'],still_sha256=digest(parked.png(k)),
                              ue_sha256=digest(path),difference=delta))
    assert len(common)==21
    print('Surface coincidences',len(common),max(c['difference']['mean'] for c in common))
    report=dict(inspection=parked.data['sha256'],aircraft=moving.data['sha256'],moving_job=code,
                still_job=stills,clip=moving.data['motion'],numbering='Zero-based in details. Add 4111 to find the one-based movie frame.',
                surface_numbering='One-based in the separate surface study.',surface_pairs=common,
                lamp_samples=logs,matching_angles=comparisons)
    dump(OWNER/'Fixed'/'screen-check.json',report)


if __name__=='__main__':
    if sys.argv[1]=='--preflight':preflight(*sys.argv[2:])
    else:detail(*sys.argv[1:])
