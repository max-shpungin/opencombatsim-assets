# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Source custody and cross-import invariants of the local v8 package."""
from pathlib import Path
import sys
import json
import re
from collections import Counter
import numpy as np
from reader import OUT,V7,OLD,PARK,MOVE,Clip,digest,unpack
from inventory import collect,array
from events import DOORS

MASTER=OUT/'F5E.glb'
COPY=OUT/'reproduce'/'F5E.glb'
V7SOURCE=OLD/'F5E.glb'
STATIC=OUT/PARK
ANIM=OUT/MOVE


def load(path):
    return json.loads(path.read_bytes())


def old_packet():
    m=load(V7/'manifest.json')
    assert m['source']==digest(V7SOURCE)
    for k,h in m['sha256'].items():
        assert digest(V7/k)==h,k
    return dict(sha256=m['source'],file_count=len(m['sha256']),manifest=digest(V7/'manifest.json'),
                archive=digest(V7.with_suffix('.zip')) if V7.with_suffix('.zip').exists() else None)


def cloud(d,raw,key,shader):
    n=next(n for n in d['nodes'] if n['name']==key)
    p=next(t for t in d['meshes'][n['mesh']]['primitives'] if d['materials'][t['material']]['name']==shader)
    return np.unique(array(d,raw,p['attributes']['POSITION']),axis=0)


def datums():
    d,b=unpack(MASTER)
    v,f=unpack(V7SOURCE)
    old={n['name']:n for n in v['nodes']}
    new={n['name']:n for n in d['nodes']}
    assert old.keys()<=new.keys()
    def parent(doc):
        return {doc['nodes'][i]['name']:n['name'] for n in doc['nodes'] for i in n.get('children',[])}
    assert parent(v).items()<=parent(d).items()
    def fields(nodes,k):
        return {n:a['extras'][k] for n,a in nodes.items() if k in a.get('extras',{})}
    ids=fields(new,'ocs_part')
    assert fields(old,'ocs_part')==ids and len(ids)==16
    prior=fields(old,'ocs_motion')
    current=fields(new,'ocs_motion')
    assert prior.keys()<=current.keys()
    unchanged=[n for n in prior if prior[n]==current[n]]
    shifts=[k for k in old if new[k].get('translation')!=old[k].get('translation')]
    assert set(shifts)==set(DOORS)
    for n in old:
        if n.startswith(('Station_','PilotSocket','DesignEye','LandingGear_','TailplanePivot','Gauge_')):
            for k in ('translation','rotation','scale','extras'):
                assert old[n].get(k)==new[n].get(k),(n,k)
    for m in d['materials']:
        if m.get('doubleSided'):assert m['alphaMode']=='BLEND'
    assert d['asset']['copyright']==v['asset']['copyright']
    assert d['samplers']==v['samplers']==[dict(magFilter=9729,minFilter=9987)]
    for t in d['textures']:
        assert t.get('sampler',0)==0
    surfaces={}
    for k in ('Glazing','Canopy'):
        x=cloud(v,f,k,'Optical')
        y=cloud(d,b,k,'OCS_CANOPY_GLASS')
        assert np.array_equal(x,y)
        surfaces[k]=len(x)
    stations={k:n.get('translation') for k,n in new.items() if k.startswith(('Station_','DesignEye','PilotSocket'))}
    return dict(prior_nodes=len(old),nodes=len(new),unchanged_parent_links=len(parent(v)),
                protected=stations,repositioned_leaves=sorted(shifts),ocs_part=ids,
                unchanged_laws=len(unchanged),revised_laws=sorted(prior.keys()-set(unchanged)),
                added_laws=sorted(current.keys()-prior.keys()),old_laws=len(prior),new_laws=len(current),
                same_glazing_positions=surfaces,samplers=d['samplers'])


def import_result(folder,doc,sha,anim):
    rig=load(folder/'run.json')
    assert rig['case']=='v8' and rig['sha256']==sha and rig['motion']==anim
    assert not rig['unavailable']
    assert len(rig['initial_morphs'])==3 and not any(rig['initial_morphs'].values())
    state=rig['checks']
    assert state['nodes']==len(doc['nodes']) and not state['missing'] and not state['differences']
    assert state['motion']==129 and state['keys']==16
    built=load(folder/'render_mesh.json')
    assert not any(c['hits'] for c in built.values())
    total=0
    skin=[]
    for n in doc['nodes']:
        if 'mesh' not in n:continue
        key=n['name']
        prim=doc['meshes'][n['mesh']]['primitives']
        expected=[re.sub('[^a-zA-Z0-9_]','_',doc['materials'][x['material']]['name']) for x in prim]
        assert expected==state['slots'][key],key
        total+=len(expected)
        if key in built:
            assert sum(doc['accessors'][x['indices']]['count']//3 for x in prim)==built[key]['triangles'],key
        else:skin.append(key)
    assert sorted(skin)==['Carcass_Main_L','Carcass_Main_R','Carcass_Nose']
    bindings=rig['carcasses']
    assert sorted(bindings)==sorted(skin)
    assert all(v['index']==0 and v['gltf']=='Airborne' and 0 in v['lods'] and v['updates']>0
               for v in bindings.values())
    assert all(v['mesh']==next(n['mesh'] for n in doc['nodes'] if n['name']==k)
               for k,v in bindings.items())
    data=load(folder/'readback.json')
    for category,entry in data['maxima'].items():
        assert entry['distance']<.00001,(category,entry)
    text=(folder/'editor.log').read_text(errors='replace')
    assert not any(k in text for k in ['has some nearly zero','has degenerate tangent','Failed to compile Material'])
    return dict(folder=folder.parent.name,nav=rig['lamp_slots'],components=state['nodes'],
        max_translation_error_cm=state['max_error_cm'],slots=total,static_meshes=len(built),
        static_vertices=sum(c['corners'] for c in built.values()),
        static_triangles=sum(c['triangles'] for c in built.values()),
        tyre_morphs=skin,tyre_bindings=bindings,readback=data)


def rest_shape(path):
    # Inspect the native glTF without evaluating an animation first.
    d,buf=unpack(path)
    nodes=d['nodes']
    parent={i:n for n,k in enumerate(nodes) for i in k.get('children',[])}
    result={}
    for i,n in enumerate(nodes):
        if not n['name'].startswith('Carcass_'):continue
        m=d['meshes'][n['mesh']]
        assert m['extras']['targetNames']==['Airborne'] and m['weights']==[0.]
        assert 'weights' not in n or n['weights']==[0.]
        y=0.
        while True:
            p=nodes[i]
            assert 'matrix' not in p and p.get('rotation',[0,0,0,1])==[0,0,0,1]
            assert p.get('scale',[1,1,1])==[1,1,1]
            y+=p.get('translation',[0.,0.,0.])[1]
            if i not in parent:break
            i=parent[i]
        floor=y+min(float(array(d,buf,q['attributes']['POSITION'])[:,1].min()) for q in m['primitives'])
        assert abs(floor)<.000001,(path,n['name'],floor)
        result[n['name']]=dict(weight=m['weights'][0],min_tread_m=floor)
    assert len(result)==3
    return result


def check(folder):
    sha=digest(MASTER)
    anim=digest(ANIM)
    assert digest(COPY)==sha
    report=dict(v7=old_packet(),datums=datums(),sha256=sha,repeat=digest(COPY),parked=digest(STATIC),motion=anim)
    from taxi import TURN
    paths=[MASTER,STATIC,ANIM,OUT/TURN]
    report['unanimated_contact']={p.name:rest_shape(p) for p in paths}
    for key,value in Clip(ANIM).pose(0.).items():
        if key[1]=='weights':assert value==(0.,)
    assert not any(k=='weights' for n,k in Clip(OUT/TURN).channels)
    report['taxi']=load(OUT/'taxi.json')
    assert report['taxi']['sha256']==digest(OUT/TURN) and report['taxi']['source']==sha
    d,_=unpack(MASTER)
    counts={}
    for tag,source in [('baseline',V7SOURCE),('source',MASTER),('parked',STATIC),('motion',ANIM),('taxi',OUT/TURN)]:
        doc,_=unpack(source)
        assert doc['asset']['copyright']==d['asset']['copyright']
        data=collect(source)
        (OUT/('counts_'+tag+'.json')).write_text(json.dumps(data,indent=2))
        if tag!='baseline':
            totals=data['totals']
            for prop in ('inward_corners','opposed_normals','geometry_zero','small','bad_normal','bad_unit_length','bad_handedness',
                         'bad_basis','null_bitangent','uv_zero','mapped_zero','normal_uv_zero','normal_uv_tiny'):
                assert not totals[prop],(tag,prop)
        counts[tag]={k:v for k,v in data.items() if k not in ('split','primitives')}
    report['inventory']=counts
    report['engine']=import_result(folder,d,sha,anim)
    runs={}
    for name in ('fit','access','lights','chute','flight','intake','exhaust','rolling','restraint','turn_clearance'):
        row=load(OUT/(name+'.json'))
        assert row['sha256']==sha and not row['contacts'] and not row.get('quick'),name
        if name=='lights':
            shield=row['rear_shielding']
            assert set(shield)=={'L','R'}
            assert all(v['rays']==v['blocked']>0 and v['angles']==113 for v in shield.values())
        if name=='rolling':
            assert row['animated']==anim and len(row['frames'])>=118*60+1 and min(row['antenna_separation_m'].values())>.098
        if name=='turn_clearance':
            assert row['animated']==digest(OUT/TURN) and len(row['frames'])==1921
        if name=='restraint':
            assert row['positive_retention'] and row['pin_inhibits'] and row['min_gap_m']>=0.
        if name=='fit':assert row['seals']=={'L':[0],'R':[0]} and row['min_stay_m']>.04
        runs[name]=row.get('pairs',row.get('comparisons',row.get('checks')))
    report['narrow_tests']=runs
    verify=load(OUT/'reimport.json')
    assert verify['sha256']==anim and verify['source']==sha and verify['parked']==digest(STATIC)
    assert not verify['quick'] and verify['frames']==7081 and not verify['unreached'] and not verify['static']
    assert verify['reset']<1e-5 and max(v for k,v in verify['max_delta'].items() if k.endswith('_m'))<.0001
    assert verify['min_z_m']['hook_all']>=0. and verify['max_z_m']['hook_contact']<.00025
    (OUT/'audit.json').write_text(json.dumps(report,indent=2))
    print('SOURCE',sha,'MOTION',anim,'UE',report['engine']['components'],'SWEPT',runs)


if __name__=='__main__':
    check(OUT/('ue'+sys.argv[1])/'detail')
