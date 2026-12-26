# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Run, camera, count and identity checks for the isolated single-level review."""
from data49 import *
from collections import Counter
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
import itertools
def shots(tags):
    return {k:load(work/name/'detail/run.json')for k,name in tags.items()}
def differences(d1,d2):
    keys=('eye_rfu_mm','pitch','yaw','hfov','light','t','rig','air','direction','aim_rfu_m','size','range_m','clip','ramp_fill')
    return [k for k in keys if d1.get(k)!=d2.get(k)]
def wrap(path):
    with Image.open(path) as im:
        dims=list(im.size)
    return digest(path),dims,path.stat().st_size
def register(path,spec):
    keys=list(spec['frames'])
    assert {p.stem for p in path.glob('*.png')}==set(keys)
    table={}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for k,(h,s,b) in zip(keys,pool.map(wrap,[path/(n+'.png') for n in keys])):
            assert b>12000 and s==spec['frames'][k]['size'],(k,s,b)
            table[k]=h
    return table
def switching(path,report):
    result=[]
    for j in range(4):
        keys=['switches_%02d_0000'%(j*7+i)for i in range(7)]
        frames=[report['frames'][k] for k in keys]
        assert [a.get('clip',0) for a in frames]==[0,0,1,0,1,2,0]
        assert all(not set(differences(frames[0],a))-{'t','clip'} for a in frames)
        def rgb(key):
            return np.asarray(Image.open(path/(key+'.png')),dtype=np.int16)[:,:,:3]
        initial=rgb(keys[0])
        for i in (5,6):
            delta=np.abs(rgb(keys[i])-initial)
            result.append(dict(keys=[keys[0],keys[i]],mean=round(float(delta.mean()),5),
                               maximum=int(delta.max()),q999=round(float(np.quantile(delta,.999)),3)))
            assert delta.mean()<1.0
    return result
def compile(tags,where):
    where.mkdir(exist_ok=True,parents=True)
    runs=shots(tags)
    asset=load(scratch/'export-check.json')
    ids=asset['identities']
    meta=dict(ids=ids,engine=runs['H']['engine'],captures={},total_frames=0,transform_tests=0,errors=0)
    matched={};unmatched=[]
    for role,spec in runs.items():
        batch=role.startswith('H')
        if batch:
            assert spec['source']==ids['model'] and spec['playback']==ids['inspection']
            assert spec['sha256']==ids['model' if role=='Hstock' else 'conversion']
            assert spec['scene_result'] and not spec['stock']['missing']
            assert spec['stock']['slots']==54
            assert spec['engine']==meta['engine']
            if role!='Hstock':
                reg=spec['assembly']
                assert reg['errors']=={} and reg['native_slots']==54 and reg['joints']==240 and reg['meshes']==23
                assert len(spec['stock']['textures'])==20
                meta['transform_tests']+=reg['tests']
                meta['total_frames']+=len(spec['frames'])
            else:assert not spec['frames']
        else:assert spec['sha256']==hashes[0]
        path=work/tags[role]/'detail'
        if batch:
            obj=load(path/'interchange.json')
            kinds=Counter(x['kind']for x in obj['objects'].values())
            assert kinds['StaticMeshComponent']==19 and kinds['SkeletalMeshComponent']==4
            panel=spec.get('assembly',{})
            meta['captures'][role]=dict(directory=tags[role],case=spec['case'],input=spec['sha256'],
                groups=spec['groups'],textures=len(spec['stock']['textures']),slots=spec['stock']['slots'],
                imported=dict(kinds),shots=len(spec['frames']),assembly=panel.get('tests',0),
                worst=panel.get('maxima',{}),errors=panel.get('errors',None),
                manifest=digest(path/'run.json'),interchange=digest(path/'interchange.json'))
        rec=register(path,spec)
        index=dict(run=tags[role],engine=spec['engine'],groups=spec['groups'],case=spec['case'],sha256=spec['sha256'],png=rec)
        dump(where/(role+'.json'),index)
        if role in ('H','HR','HM'):
            for name,st in spec['frames'].items():
                suitable=[k for k,data in runs.items()if not k.startswith('H') and name in data['frames']and not differences(st,data['frames'][name])]
                if suitable:matched[role+'/'+name]=suitable[0]
                else:unmatched.append(role+'/'+name)
        print(role,tags[role],len(rec),flush=True)
    if 'Hfit' in runs:
        spec=runs['Hfit']
        frames=spec['external_fit_gauges']['reads']
        assert all(len(v)==7 for v in frames.values())
        meta['switches']=switching(work/tags['Hfit']/'detail',spec)
        for k,read in frames.items():
            if k.startswith(('loads_','clean_')):
                assert all(x['visible']==k.startswith('loads_')for x in read.values())
        fit=[r for v in frames.values()for r in v.values()]
        meta['gauge_reads']=dict(count=len(fit),worst_mm=max(r['translation_mm']for r in fit),
           worst_rotation=max(r['rotation']for r in fit),visible=sum(int(r['visible'])for r in fit))
    meta['paired']=len(matched)
    meta['unpaired']=len(unmatched)
    dump(where/'pairs.json',dict(compared=matched,other=unmatched))
    buf=load(work/tags['H']/'detail/render_mesh.json')
    meta['static_buffers']=dict(sections=len(buf),triangles=sum(v['triangles']for v in buf.values()),
        hits=sum(v['hits']for v in buf.values()))
    assert not meta['static_buffers']['hits']
    path=scratch/'checks'/ids['model'][:12]
    meta['clearance']={}
    for key in 'aux brake cabin chute controls exhaust gear mount rotors service taxi'.split():
        v=load(path/(key+'.json'))
        assert v['sha256']==ids['model'] and not v['quick']
        assert not v['contacts'],key
        meta['clearance'][key]=dict(states=v['states'],pairs=v['pairs'],contacts=len(v['contacts']))
    meta['total_pairs']=sum(i['pairs']for i in meta['clearance'].values())
    print('Totals',meta['transform_tests'],meta['total_frames'],meta['paired'],meta['total_pairs'])
    dump(where/'tests.json',meta)
if __name__=='__main__':compile(load(Path(sys.argv[1])),Path(sys.argv[2]))
