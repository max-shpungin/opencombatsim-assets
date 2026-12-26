# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Measure the exported D02 surfaces and compare against the original compressed-runtime GLB."""
from data49 import *
sha=digest
frozen=parent
from metric49 import Read,triangles,surface,runtime,elements,np,dump
from surface import Surface
from scan49 import pieces
from delta49 import splitter,joins
from collections import Counter
def ranges(o):
    for name,p,attrs,f in elements(o):
        ranges=p.get('extras',{}).get('rigidRanges')
        if not ranges:
            n=list(o.nodes).index(name)
            ranges=[[n,p['material'],len(f),n]]
        i=0
        for n,k,c,owner in ranges:
            key=(o.d['nodes'][n]['name'],k,p['material'],owner)
            yield key,{a:v[f[i:i+c]] for a,v in attrs.items()}
            i+=c
        assert i==len(f)
def manifold(p):
    edges=[(tuple(a),tuple(b)) for tri in p for a,b in zip(tri,tri[[1,2,0]])]
    es=set(edges)
    assert len(es)==len(edges) and all((b,a) in es for a,b in es)
    assert len(np.unique(p.reshape(-1,3),axis=0))-len(es)//2+len(p)==2
    a,b,c=np.moveaxis(p-p.mean((0,1)),1,0)
    volume=np.sum(np.cross(a,b)*c)/6.
    assert volume>0
    return dict(triangles=len(p),edges=len(es)//2,open_edges=0,volume_mm3=round(float(volume),2))
def mm(a):
    return np.round(np.array([a.min(),a.max()]),4).tolist()
def ends(s,h,sign):
    # Sample both complete caps with barycentric coordinates, including every edge.
    part=surface(s,'Fittings',[52])[0]*1000.
    plate=surface(s,'Diverter_'+h)[0]*1000.
    body=surface(s,'Airframe',[9,77])[0]*1000.
    inner=Surface(body,(1,2),sign)
    outer=Surface(plate,(1,2),-sign)
    far=Surface(plate,(1,2),sign)
    parts=pieces(part[part[:,:,0].mean(1)*sign>0])
    assert len(parts)==2
    caps={}
    for ix in parts:
        p=part[part[:,:,0].mean(1)*sign>0][ix]
        shell=manifold(p)
        a,b,c=np.moveaxis(p,1,0)
        n=np.cross(b-a,c-a)
        n/=np.linalg.norm(n,axis=1,keepdims=True)
        w=np.array([(i,j,32-i-j)for i in range(33)for j in range(33-i)])/32.
        data={}
        for label,side in [('body',-1),('plate',1)]:
            cap=p[n[:,0]*sign*side>.8]
            assert len(cap)==(4 if p[:,:,1].mean()>1400 else 6)
            pts=(w@cap).reshape(-1,3)
            skin=inner.sample(pts[:,1:])[:,0]*sign
            wall=outer.sample(pts[:,1:])[:,0]*sign
            through=far.sample(pts[:,1:])[:,0]*sign
            bury=skin-pts[:,0]*sign if side<0 else pts[:,0]*sign-wall
            assert np.all((bury>1.)&(bury<3.)) and np.all(through-pts[:,0]*sign>8.)
            assert min(wall-skin)>12.
            data[label]=dict(samples=len(pts),seated_mm=mm(bury),slot_mm=mm(wall-skin))
        caps['upper' if p[:,:,1].mean()>1400 else 'lower']=dict(shell=shell,caps=data,
                              height_mm=mm(p[:,:,1]),stations_mm=mm(p[:,:,2]))
    return dict(stays=caps,plate=manifold(plate))
def main():
    ship=Read(runtime)
    s=triangles(ship)
    report=dict(aircraft=digest(runtime),parent=digest(parent/'runtime'/runtime.name))
    for h,sgn in [('L',-1),('R',1)]:
        a=ends(s,h,sgn)
        a['rake']=splitter(s,h)
        a['joins']=joins(s,h)
        report[h]=a
        print(h,{k:v['caps'] for k,v in a['stays'].items()})
    dump(scratch/'stays.json',report)
if __name__=='__main__':main()
