# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Account for every material range, source face and pivot of this revision."""
from proof57 import *
from collections import Counter
from metric49 import surface,triangles

def take(d,n):
    with np.load(d/'formed'/(n+'.npz'))as f:return f['r'],f['m']

def visibility():
    names={p.stem for p in (earlier57/'formed').glob('*.npz')}
    assert names=={p.stem for p in (scratch/'formed').glob('*.npz')} and len(names)==368
    changed={};restored={};same=[]
    masks=[load(d/'blind.json')['faces'] for d in (earlier57,scratch)]
    with np.load(scratch/'stamp57.npz')as stamp:
        ids=stamp['source'];depth=stamp['depths']
    assert min(depth)>.6 and len(depth)==4
    for n in sorted(names):
        a,k=take(earlier57,n);b,m=take(scratch,n)
        old,new=[set(mask.get(n,())) for mask in masks]
        if n=='Fittings':
            new=set(ids[list(new)].tolist())
            gone=sorted(set(range(len(a)))-set(ids))
            assert len(gone)==4 and set(k[gone])=={7}
            assert min(gone)>=6012 and max(gone)<6132
            a,k=a[ids],k[ids]
        assert not (new-old),n
        if old-new:restored[n]=sorted(old-new)
        if np.array_equal(a,b) and np.array_equal(k,m):
            same.append(n);continue
        assert np.array_equal(k,m)
        move=(a!=b).any(2)
        changed[n]=dict(moved=int(move.any(1).sum()),materials=sorted(set(k[move.any(1)].tolist())))
        pos=(a[:,:,:3]!=b[:,:,:3]).any(2)
        world=a[:,:,:3]*1000.+[0.,0.,7340.5]
        x,y,d=np.moveaxis(world,-1,0)
        if n=='Airframe':
            assert set(k[move.any(1)])<=set([3,4,9,12,13,77])
            assert np.array_equal(a[:,:,2],b[:,:,2])
            raised=a[:,:,1]!=b[:,:,1]
            assert np.unique(world[raised],axis=0).shape==(2,3)
            assert np.max(abs(d[raised]-7200.))<.01 and np.max(abs(abs(x[raised])-640.22))<.02
            assert np.max(abs(b[raised,1]-a[raised,1]-.0027))<1.e-12
            assert d[pos].min()>=7199.99 and d[pos].max()<=12020.01
            assert min(abs(x[pos]))>584.
            trim=pos&np.isin(k,[3,4,12,13])[:,None]
            assert abs(np.abs(b[:,:,0]-a[:,:,0])[trim]-.048828125).max()<1e-12
            assert d[trim].min()>10680 and d[trim].max()<11110.
        elif n.startswith('Duct_'):
            assert set(k[move.any(1)])=={11,42,77}
            assert np.array_equal(a[k==42,:,:3],b[k==42,:,:3])
            assert np.array_equal(a[k==9],b[k==9])
            assert d[pos].min()>6200. and d[pos].max()<7200.01
            assert np.all(y[np.isin(k,[11])[:,None]&pos]>1662.)
        elif n.startswith('AuxBearing_'):
            sign=1 if n.endswith('_R')else -1
            assert np.array_equal(a[:,:,1:],b[:,:,1:])
            assert np.allclose(b[:,:,0]-a[:,:,0],sign*.048828125,atol=1e-14,rtol=0.)
        elif n=='Fittings':
            assert min(abs(x[move]))>850 and min(y[move])>1400. and max(y[move])<1550.
            assert d[move].min()>6740 and d[move].max()<7080
            assert set(k[move.any(1)])=={7,44,45,46,47}
        else:raise AssertionError(n)
    assert set(changed)=={'Airframe','Duct_L','Duct_R','Fittings','AuxBearing_L','AuxBearing_R'}
    return dict(changes=changed,identical=same,restored=restored,backing_collapsed=gone,
        min_backing_cover_mm=min(depth),same_count=len(same))

def boundaries(a,b):
    out={}
    def edges(p):
        count=Counter((tuple(x),tuple(y)) for t in p for x,y in zip(t,t[[1,2,0]]))
        assert max(count.values())==1
        return {(x,y) for x,y in count if (y,x)not in count}
    for h in 'LR':
        name='Duct_'+h
        u,v=[surface(o,name)[0]for o in (a,b)]
        f,g=edges(u),edges(v)
        assert len(f)==len(g)
        # The duct and central shell meet along the same boundary,
        # regardless of the longitudinal deformation of that seam.
        records=[]
        for part,E in ((a,f),(b,g)):
            hull=set(map(tuple,surface(part,'Airframe')[0].reshape(-1,3)))
            joined=[p for p,q in E if p in hull and q in hull]
            records.append((len(joined),len(E)))
        assert records[0]==records[1]
        assert all(abs(x[2]-7.200)<.0001 and abs(y[2]-7.200)<.0001 for x,y in g-f)
        out[h]=dict(previous=records[0],revised=records[1],new_front_edges=0)
    return out

def run():
    before=origin57();a,b=Read(before),Read(runtime)
    info=dict(previous=digest(before),revision=digest(runtime),source=visibility())
    info['seam']=boundaries(triangles(a),triangles(b))
    l,r=[dict(ranges(t))for t in (a,b)]
    assert l.keys()==r.keys() and len(r)==len(list(ranges(a)))==len(list(ranges(b)))==1121
    da,db=shaped(a),shaped(b)
    assert da.keys()==db.keys() and all(np.array_equal(v,db[k])for k,v in da.items())
    info['morph_arrays']=len(da)
    info['station_nodes']=[n for n in b.nodes if n.startswith(('Station_','PilotSocket_','StoreSocket_'))]
    assert all(a.nodes[n]==b.nodes[n]for n in info['station_nodes'])
    diff=[];identical=[];max_pivot=0.;counts=Counter()
    for k,x in l.items():
        n,part,g,owner=k
        y=r[k]
        assert x.keys()==y.keys()
        change=[f for f in x if x[f].tobytes()!=y[f].tobytes()]
        if not change:
            identical.append(list(k));continue
        assert n in set(info['source']['changes'])|set(info['source']['restored'])|set(bank()),k
        p,q=x['POSITION'],y['POSITION']
        if n in bank()or n.startswith('AuxBearing_'):
            assert change==['POSITION'],(k,change)
            dx=bank()[n]if n in bank()else (-1 if n.endswith('_L')else 1)*.048828125
            e=np.max(abs(q.astype(float)-p.astype(float)-[dx,0.,0.]))*1000
            assert e<.0001,(k,e)
            max_pivot=max(max_pivot,float(e))
            counts[n]+=len(p)
        if 'TEXCOORD_0' in change:
            assert (n,part)in [('Fittings',7),('MainWell_R',16),('Duct_L',77),('Duct_R',77)],k
            if n.startswith('Duct_'):
                # Chart corners, signed area, perimeter and winding must
                # agree across the re-triangulated cheek and shoulder.
                u,v=(w['TEXCOORD_0'].astype('d') for w in (x,y))
                assert set(map(tuple,u.reshape(-1,2)))==set(map(tuple,v.reshape(-1,2)))
                def outline(t):
                    c=Counter((tuple(a),tuple(b)) for row in t for a,b in zip(row,row[[1,2,0]]))
                    return c-Counter({(b,a):n for (a,b),n in c.items()})
                assert outline(u)==outline(v)
                area=lambda t:np.abs(np.linalg.det(t[:,1:]-t[:,:1])).sum()
                assert abs(area(u)-area(v))<1e-13
                indices=np.flatnonzero((u!=v).any(2).any(1))
                assert len(indices)==(10 if n.endswith('_L')else 9),len(indices)
            if n=='MainWell_R':
                i,j=cross(p,q)
                assert len(i)==len(p) and len(q)==len(p)+2
                for field in x:
                    if field!='TANGENT':assert np.array_equal(x[field][i],y[field][j]),field
        if n in ('Duct_L','Duct_R')and part==42:assert set(change)<={'NORMAL','TANGENT'}
        diff.append(dict(key=list(k),fields=change,triangles=[len(p),len(q)]))
    assert set(counts)==set(bank())|{'AuxBearing_L','AuxBearing_R'}
    info.update(exact=len(identical),ranges=len(l),identical=identical,differences=diff,door_faces=counts,
        max_translation_error_mm=max_pivot,maps_equal=[p.name for p in (scratch/'runtime/maps').glob('*.ktx2')
         if digest(p)==digest(prior57/'runtime/maps'/p.name)])
    print('exact ranges',len(identical),'of',len(l),'master shapes held',info['source']['same_count'],
       'restored',info['source']['restored'],'max pivot error mm',max_pivot,'maps identical',len(info['maps_equal']))
    dump(scratch/'retention57.json',info)
if __name__=='__main__':run()
