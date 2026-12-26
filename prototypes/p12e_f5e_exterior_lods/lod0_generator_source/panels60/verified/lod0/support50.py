# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Rigid mirror sockets, bow mount contact, glass, seat and motion checks."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit49 import *

def clusters(f):
    sets={}
    for i,row in enumerate(f):
        for a in row:sets.setdefault(a,[]).append(i)
    visited=set()
    out=[]
    for i in range(len(f)):
        if i in visited:continue
        todo=[i];selected=[]
        while todo:
            k=todo.pop()
            if k in visited:continue
            selected.append(k)
            visited.add(k)
            todo.extend(j for u in f[k] for j in sets[u] if j not in visited)
        out.append(np.array(selected))
    return sorted(out,key=lambda v:-len(v))
def audit():
    a=Ship()
    out={'revision':a.sha}
    def world(n):
        t,pts=a.tree(n)
        f=np.array(a.geo[n][2],int)
        return pts,f,clusters(f)
    def group(points,ids):return tree(points,ids.tolist())
    p,f,c=world('Canopy')
    metal=group(p,f[c[0]])
    glazing=group(p,f[a.mat['Canopy']==21])
    for side in 'LR':
        n='Mirror_'+side
        v,t,comp=world(n)
        lens=group(v,t[a.mat[n]==20])
        hull=group(v,t[comp[0]])
        data=[]
        for k in comp:
            b=group(v,t[k])
            def gap(obj):
                if b.overlap(obj):return 0.
                return round(min(obj.find_nearest(Vector(v[i]))[3] for i in np.unique(t[k]))*1000,4)
            data.append(dict(count=len(k),tri_indices=k.tolist(),centre_mm=(v[t[k]].mean((0,1))*1000).round(2).tolist(),
                    glass=len(b.overlap(glazing)),frame=len(b.overlap(metal)),shell=len(b.overlap(hull)) if k is not comp[0] else 0,
                    silver=len(b.overlap(lens)) if k is not comp[0] else 0,frame_mm=gap(metal),glass_mm=gap(glazing),shell_mm=gap(hull)))
        print(n,[{k:x[k] for k in ('count','frame','shell','silver','glass','frame_mm','shell_mm')}for x in data])
        graph=[group(v,t[ix]) for ix in comp]
        for k,B in enumerate(graph):
            data[k]['touch']=[i for i,H in enumerate(graph)if i!=k and B.overlap(H)]
        attached={i for i,row in enumerate(data)if row['frame']>0}
        for _ in range(len(comp)):
            attached.update(j for i in tuple(attached) for j in data[i]['touch'])
        print(n, 'sockets', [x['touch'] for x in data], 'disconnected', sorted(set(range(len(data)))-attached))
        out[side]=data
        out[side+'_free']=sorted(set(range(len(data)))-attached)
    shade,unused=a.tree('Glareshield_Front')
    pts,faces,ids=world('Glazing')
    light=group(pts,faces[a.mat['Glazing']==21])
    out['shield']=len(shade.overlap(light))
    print('Shield vs glass',out['shield'])
    # Test both fastening ends on the surviving reduced draw and
    # exclude interference with either pane and the two moving mirrors.
    plate,ft,cc=world('StandbyCompass')
    pick=[]
    for k in cc:
        xyz=plate[ft[k]].reshape(-1,3)
        if xyz[:,0].max()>.383 and xyz[:,1].min()>2.095:pick.append(k)
    assert len(pick)==1,[len(k) for k in pick]
    mount=group(plate,ft[pick[0]])
    fast=group(plate,np.vstack([ft[k] for k in cc if k is not pick[0]]))
    cap=group(p,f)
    out['compass']={'rolled_return_triangles':len(pick[0]),'display_hits':len(mount.overlap(fast)),
        'fixed_channel_hits':len(mount.overlap(a.tree('Fittings')[0])),
        'windshield_hits':len(mount.overlap(light)),'hood_hits':len(mount.overlap(cap)),
        'mirrors_hits':sum(len(mount.overlap(a.tree('Mirror_'+s)[0]))for s in 'LR')}
    print('Compass',out['compass'])
    k=out['compass']
    assert k['display_hits'] and k['fixed_channel_hits'] and not (k['windshield_hits'] or k['hood_hits'] or k['mirrors_hits'])
    dump(scratch/'supports.json',out)
    assert not out['shield']
    for h in 'LR':
        d=out[h]
        assert not out[h+'_free'] and not any(v['glass'] or v['silver'] for v in d)
        assert [v['count'] for v in d if v['frame']]==[18,18]
        assert all(d[j]['shell'] for j in [3,4])
if __name__=='__main__':audit()
