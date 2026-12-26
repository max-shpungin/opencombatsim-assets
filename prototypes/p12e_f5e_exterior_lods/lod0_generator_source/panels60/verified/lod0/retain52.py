# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Proof of retained geometry at both culling boundaries, against ed0a8a648e65.
Adapted from the D-series retain51. Include actual expanded morph attributes
and diagnose tangent changes of triangles sharing an edited corner.
"""
from slotcheck51 import ranges,elements
from data49 import *
from build49 import globals_at
from collections import Counter
body='runtime/f5e_exterior_lod0.glb'
movie='F-5E-1986-IHQ-LOD0-Inspection.glb'
sha=digest
def pack(x):
    return np.ascontiguousarray(x).reshape(len(x),-1).view('V'+str(x[0].nbytes)).reshape(-1)
def cross(p,q):
    x,y=map(pack,(p,q))
    common,i,j=np.intersect1d(x,y,return_indices=True)
    if len(np.unique(x))==len(x) and len(np.unique(y))==len(y):return i,j
    from collections import defaultdict
    pool=defaultdict(list)
    for v,k in enumerate(x):pool[k.tobytes()].append(v)
    match=[]
    for v,k in enumerate(y):
        slot=pool[k.tobytes()]
        if slot:match.append((slot.pop(0),v))
    return np.array(match,dtype=int).reshape(-1,2).T
def shaped(ob):
    return {(n,i,k):ob.arr(z)[f] for n,p,a,f in elements(ob)
            for i,v in enumerate(p.get('targets',[])) for k,z in v.items()}
def raw(earlier):
    names={p.stem for p in (earlier/'formed').glob('*.npz')}
    assert names=={p.stem for p in (scratch/'formed').glob('*.npz')}
    masks=[load(d/'blind.json')['faces'] for d in (earlier,scratch)]
    same=[];others={};visibility={}
    for n in sorted(names):
        def take(d):
            with np.load(d/'formed'/(n+'.npz')) as f:return f['r'],f['m']
        (a,k),(b,l)=map(take,(earlier,scratch))
        held=a.tobytes()==b.tobytes() and k.tobytes()==l.tobytes()
        old,new=(set(m.get(n,[])) for m in masks)
        changed=old!=new
        if held:same.append(n)
        else:
            diff=dict(original=len(a),current=len(b))
            if np.array_equal(k,l):
                sel=np.any(a!=b,axis=2)
                oldxyz,xyz=[v[sel,:3]*1000.+(Read().tr(n)*1000.+[0.,0.,7340.5]) for v in (a,b)]
                diff.update(changed_corners=int(sel.sum()),materials=np.unique(k[sel.any(1)]).tolist(),
                      original_mm=[oldxyz.min(0).round(4).tolist(),oldxyz.max(0).round(4).tolist()],
                      current_mm=[xyz.min(0).round(4).tolist(),xyz.max(0).round(4).tolist()])
            others[n]=diff
        if changed:
            visibility[n]=dict(source_identical=held,excluded_now=sorted(new-old),restored=sorted(old-new))
            if held:assert not new-old
    allowed=set('Canopy Fittings Airframe PressureBay'.split())
    allowed.update(n+'_'+s for s in 'LR' for n in 'Stabilator Diverter Duct WingBox LeadingEdgeFlap Light_Form SillSeal Station_Tip'.split())
    print('raw',len(same),len(others),sorted(others),flush=True)
    assert set(others)==allowed
    return dict(same=same,changes=others,visibility=visibility)
def run():
    a,b=[Read(f/body) for f in (control,scratch)]
    assert sha(control/body)=='ed0a8a648e65280ef6f92c64bb5d111e025c1612b088960ef26cc9192990055f'
    q=dict(parent=sha(control/body),examined=sha(scratch/body))
    assert a.d.keys()==b.d.keys()
    assert set(k for k in a.d if a.d[k]!=b.d[k])=={'accessors','bufferViews','meshes','buffers'}
    q['identical_metadata']=[k for k in a.d if a.d[k]==b.d[k]]
    assert len(a.d['nodes'])==len(b.d['nodes'])==384
    assert all(np.array_equal(a.arr(s['inverseBindMatrices']),b.arr(v['inverseBindMatrices'])) for s,v in zip(a.d['skins'],b.d['skins']))
    ca,cb=[Read(f/movie) for f in (control,scratch)]
    assert len(ca.d['animations'])==len(cb.d['animations'])==3
    q['same_clips']=[]
    for c,d in zip(ca.d['animations'],cb.d['animations']):
        assert c['channels']==d['channels'] and c['name']==d['name']
        assert len(c['samplers'])==len(d['samplers'])==329
        for s,t in zip(c['samplers'],d['samplers']):
            assert s['interpolation']==t['interpolation']
            for k in ('input','output'):
                assert ca.arr(s[k]).tobytes()==cb.arr(t[k]).tobytes()
        q['same_clips'].append(dict(name=c['name'],tracks=len(c['channels']), keys=sum(len(ca.arr(s['input'])) for s in c['samplers'])))
    for r in (control,scratch):
        runtime,bound,animated=[Read(r/k) for k in (body,'Bound.glb',movie)]
        assert runtime.b==bound.b[:len(runtime.b)] and bound.b==animated.b[:len(bound.b)]
        assert all(runtime.d[k]==bound.d[k]==animated.d[k] for k in ('materials','samplers','textures','skins','nodes','meshes'))
    q['retained_counts']=dict(nodes=len(b.nodes),materials=len(b.d['materials']),
            joints=sum(len(k['joints'])for k in b.d['skins']),skin_sets=len(b.d['skins']))
    l,r=[dict(ranges(o)) for o in (a,b)]
    assert len(l)==len(list(ranges(a))) and len(r)==len(list(ranges(b))) and len(r)==1121
    assert l.keys()==r.keys()
    aa,bb=map(shaped,(a,b))
    assert aa.keys()==bb.keys() and all(aa[k].tobytes()==bb[k].tobytes() for k in aa)
    q['morphs']=[dict(node=k[0],target=k[1],field=k[2],sha256=hashlib.sha256(v.tobytes()).hexdigest())
        for k,v in aa.items()]
    q['interfaces']=[n for n,x in b.nodes.items() if x.get('extras',{}).get('ocs_part')]
    q['station_nodes']=[n for n in b.nodes if n.startswith(('Station_','PilotSocket_','StoreSocket_'))]
    assert len(q['interfaces'])==16
    q['source']=raw(work/'control/lod0/temp')
    mods=[];unmoved=ident=0;neighbours=set();check=[];counts=Counter()
    for k in sorted(r):
        x,y=l[k],r[k]
        assert x.keys()==y.keys()
        fields=[f for f in x if x[f].tobytes()!=y[f].tobytes()]
        g,h=x['POSITION'],y['POSITION']
        if not fields:
            unmoved+=len(g)
            ident+=len(g)
            continue
        i,j=cross(g,h)
        unmoved+=len(i)
        changed={}
        full=np.ones(len(i),bool)
        for f in x:
            if x[f][i].tobytes()==y[f][j].tobytes():continue
            mask=np.any(x[f][i]!=y[f][j],2)
            assert f in ('TANGENT','NORMAL'),(k,f,mask.sum())
            full[mask.any(1)]=False
            changed[f]=int(mask.sum())
            counts[f]+=int(mask.sum())
            for p in g[i][mask]:
                check.append((k,f,p.tobytes()))
            if f=='NORMAL':neighbours.update(p.tobytes() for p in g[i][mask])
        ident+=int(full.sum())
        for p,idx in ((g,i),(h,j)):
            for point in np.delete(p,idx,0).reshape(-1,3):neighbours.add(point.tobytes())
        if k[0] in q['source']['same']:assert len(i)==len(g),(k,len(i),len(g))
        mods.append(dict(node=k[0],source_material=k[1],material=k[2],owner=k[3],
             attributes=fields,original=len(g),current=len(h),common_position=len(i),common_exact=int(full.sum()),
             changes_on_retained_corners=changed))
    # Flat materials share a tangent with an adjacent edited triangle only
    # at a common vertex. An untouched disjoint piece must remain exact.
    stray=[(k,f,np.frombuffer(p,'<f').tolist()) for k,f,p in check if p not in neighbours]
    print('retained',unmoved,ident,len(mods),dict(counts),'nonadjacent',len(stray),stray[:3],flush=True)
    assert not stray
    nodes={x['node'] for x in mods}
    keep={k[0] for k in r}-nodes
    assert {'Mirror_L','Mirror_R','Glazing','Markings','VerticalFin','Light_Wing_L','Light_Wing_R'}<=keep
    assert nodes<=set(q['source']['changes'])|set(q['source']['visibility'])
    q['expanded']=dict(original=sum(len(x['POSITION']) for x in l.values()),
            current=sum(len(x['POSITION']) for x in r.values()),total_ranges=len(r),
            identical_ranges=len(r)-len(mods),common_triangles=unmoved,bit_identical_triangles=ident,
            common_with_uv_change=0,changed_corner_counts=dict(counts),unrelated_tangents_changed=0,
            same_all_attributes=sorted(keep),differences=mods)
    q['maps_unchanged']=[f.name for f in sorted((scratch/'runtime/maps').glob('*.ktx2')) if
            digest(f)==digest(control/'runtime/maps'/f.name)]
    assert len(q['maps_unchanged'])==5
    dump(scratch/'retention.json',q)
if __name__=='__main__':run()
