# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Publish the frozen aircraft and prove that both clips share its payload.

Reads the existing freeze. No Blender, fixture generation or geometry processing.
"""
from hashlib import sha256
import sys
from records import *
from reader import unpack

NAME='F-5E-1986-Aircraft-Only-Master-v8.glb'
EXCLUDE={'Gauge_'+str(i) for i in range(1,8)}|{'GroundSafety_Hook','ServiceGauge_Air'}
STATIONS={'Station_'+str(i) for i in range(1,8)}


def fingerprint(doc,blob):
    """Resolve numeric references to their actual bytes, including morph targets."""
    def key(obj):
        return sha256(json.dumps(obj,sort_keys=True,allow_nan=False).encode()).hexdigest()
    def storage(v):
        row=dict(v)
        base=row.pop('byteOffset',0)
        assert row.get('buffer',0)==0
        data=blob[base:base+row['byteLength']]
        assert len(data)==row['byteLength']
        return key((row,sha256(data).hexdigest()))
    views=[storage(v) for v in doc['bufferViews']]
    def resolve(item):
        if isinstance(item,list):return [resolve(i) for i in item]
        if not isinstance(item,dict):return item
        return {k:(views[v] if k=='bufferView' else resolve(v)) for k,v in item.items()}
    accessors=[key(resolve(row)) for row in doc['accessors']]
    materials=[key(row) for row in doc['materials']]
    def attributes(row):
        return {k:accessors[v] for k,v in row.items()}
    def primitive(p):
        q=dict(p,indices=accessors[p['indices']],material=materials[p['material']],attributes=attributes(p['attributes']))
        if 'targets' in p:q['targets']=[attributes(t) for t in p['targets']]
        return key(q)
    meshes=[key(dict(m,primitives=[primitive(p) for p in m['primitives']])) for m in doc['meshes']]
    def nodes(ids):
        return [doc['nodes'][i]['name'] for i in ids if doc['nodes'][i]['name'] not in EXCLUDE]
    model={}
    for n in doc['nodes']:
        if n['name'] in EXCLUDE:continue
        record=dict(n,children=nodes(n.get('children',[])))
        if 'mesh' in n:record['mesh']=meshes[n['mesh']]
        assert n['name'] not in model
        model[n['name']]=key(record)
    rest={k:doc[k] for k in ('asset','textures','samplers','scene')}
    rest['roots']=[dict(s,nodes=nodes(s['nodes'])) for s in doc['scenes']]
    rest['images']=resolve(doc['images'])
    return model,key(rest)


def export():
    audit=load(OUT/'audit.json')
    src=FREEZE/'F5E.glb'
    assert digest(src)==audit['sha256']==audit['repeat']
    clean=OUT/PARK
    assert digest(clean)==audit['parked']
    s,a=unpack(src)
    d,b=unpack(clean)
    before={n['name'] for n in s['nodes']}
    after={n['name'] for n in d['nodes']}
    assert before-after==EXCLUDE and after<=before
    assert len(after)==len(d['nodes'])==379 and len(d['meshes'])==365
    assert {n['mesh'] for n in d['nodes'] if 'mesh' in n}==set(range(len(d['meshes'])))
    assert STATIONS<=after and not after&EXCLUDE
    sockets={}
    for n in d['nodes']:
        if n['name'] in STATIONS:
            assert 'mesh' not in n and not n.get('children')
            sockets[n['name']]=n['extras']['attachment']
    assert len(set(sockets.values()))==7
    assert not any('uri' in i for i in d['images']+d['buffers'])
    assert len(d['images'])==18 and 'CC BY-SA 4.0' in d['asset']['copyright']
    model,common=fingerprint(d,b)
    assert (model,common)==fingerprint(s,a)
    result={}
    for name,wanted in [(MOVE,audit['motion']),(TURN,audit['taxi']['sha256'])]:
        assert digest(OUT/name)==wanted
        e,anim=unpack(OUT/name)
        assert set(e)==set(d)|{'animations'} and len(e['animations'])==1
        for k in d:
            if k=='buffers':continue
            x=e[k][:len(d[k])] if k in ('bufferViews','accessors') else e[k]
            assert x==d[k],(name,k)
        assert anim[:len(b)]==b
        result[name]=dict(sha256=wanted,motion_channels=len(e['animations'][0]['channels']),
                          static_payload_prefix_bytes=len(b))
    place(clean,SET/NAME)
    assert digest(SET/NAME)==audit['parked']
    receipt=dict(aircraft=NAME,sha256=digest(clean),inspection=audit['sha256'],bytes=(SET/NAME).stat().st_size,
              removed=sorted(EXCLUDE),empty_points=sockets,matching_aircraft_nodes=len(model),scene_images=common,
              meshes=len(d['meshes']),images=len(d['images']),clips=result)
    dump(OWNER/'Technical'/'aircraft.json',receipt)
    print(NAME,receipt['sha256'],len(model),'nodes',len(sockets),'empty points')
    return receipt


def movement():
    """Export one full, sequenced animation. Test the actual values after copying."""
    import numpy as np
    from reader import Clip
    dest=SET/'F-5E-1986-Aircraft-Only-All-Motion-v8.glb'
    src=OUT/MOVE
    assert digest(src)==load(OUT/'reimport.json')['sha256']
    place(src,dest)
    assert digest(dest)==digest(src)
    doc,b=unpack(dest)
    d,a=unpack(SET/NAME)
    assert a==b[:len(a)] and all(doc[k]==d[k] for k in ('nodes','meshes','materials','images','textures'))
    clip=Clip(dest)
    laws={n['name']:json.loads(n['extras']['ocs_motion']) for n in doc['nodes'] if 'ocs_motion' in n.get('extras',{})}
    fixed={k for k,v in laws.items() if v.get('travel')==[0,0]}
    motion=set()
    tracks={}
    for (key,path),(ts,vs) in clip.channels.items():
        x=np.array(vs)
        diff=np.linalg.norm(x-x[:1],axis=1)
        if path=='rotation':diff=np.minimum(diff,np.linalg.norm(x+x[:1],axis=1))
        val=diff.max()
        assert val>1e-6,(key,path)
        tracks.setdefault(key,{})[path]=float(val)
        motion.add(key)
    assert len(clip.channels)==329 and clip.end==118.
    assert len(motion)==252 and len(fixed)==7 and len(laws)==129
    assert set(laws)-fixed<=motion and not fixed&motion
    print(dest.name,dest.stat().st_size,digest(dest))
    dump(OWNER/'Technical'/'all-motion.json',dict(sha256=digest(dest),file=dest.name,length=clip.end,
          driven=sorted(set(laws)-fixed),zero_travel=sorted(fixed),tracks=len(clip.channels),
          nodes=len(motion),peak_difference_from_first_key=tracks))


def rendered(code,stills):
    import numpy as np
    from PIL import Image
    audit=load(OUT/'audit.json')
    bare=Job(code,'v8',audit)
    earlier=Job(stills,'v8',audit)
    assert bare.data.get('aircraft_only') and earlier.data['sha256']==audit['sha256']
    assert bare.data['lamp_slots']==earlier.data['lamp_slots']
    assert len(bare.data['checks']['slots'])==365
    report={}
    for key in ('ramp_stance','ramp_side','ramp_front','at_open','at_nosegear','at_transit',
                 'at_underside','aerial_belly','e3_shut'):
        assert matches(bare.frames[key],earlier.frames[key],MATCH+('t',))
        src=earlier.png(key)
        dst=bare.png(key)
        with Image.open(src) as a,Image.open(dst) as b:
            delta=np.abs(np.asarray(a.convert('RGB'),dtype=np.int16)-np.asarray(b.convert('RGB'),dtype=np.int16))
        report[key]=dict(prior=digest(src),aircraft=digest(dst),mean=float(delta.mean()),maximum=int(delta.max()),
                         pixels_over8=int((delta.max(axis=2)>8).sum()))
        print(key,report[key]['mean'],report[key]['pixels_over8'])
        place(dst,OWNER/'Aircraft'/(key+'.png'))
    place(bare.path/'check.json',OWNER/'Aircraft'/'check.json')
    place(bare.path/'readback.json',OWNER/'Aircraft'/'readback.json')
    dump(OWNER/'Aircraft'/'views.json',dict(inspection=earlier.data['sha256'],clean=bare.data['sha256'],
           editor=bare.data['engine'],jobs=[stills,code],shots=report,
           cameras={k:bare.frames[k] for k in report}))


if __name__=='__main__':
    export()
    movement()
    if len(sys.argv)>1:rendered(*sys.argv[1:])
