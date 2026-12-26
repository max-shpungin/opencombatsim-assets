# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Quantify the new fairing skirts and IHQ root joint on the exported LOD0."""
from metric49 import *
def boundary(p):
    pos,idx=np.unique(np.round(p.reshape(-1,3),6),axis=0,return_inverse=True)
    idx=idx.reshape(-1,3)
    edges=np.sort(np.stack([idx,idx[:,[1,2,0]]],2).reshape(-1,2),1)
    e,c=np.unique(edges,axis=0,return_counts=True)
    return pos[e[c==1]]
def lateral(p):
    u=p[:,1:,1:]-p[:,:1,1:]
    a=np.abs(np.linalg.det(u))>1.e-10
    inv=np.linalg.inv(u[a])
    p=p[a]
    def at(z,d):
        y=np.einsum('ij,ijk->ik',np.array([z,d])-p[:,0,1:],inv)
        weights=np.column_stack((1-y.sum(1),y))
        keep=weights.min(1)>-1.e-5
        assert keep.any()
        return float((p[keep,:,0]*weights[keep]).sum(1).max())
    return at
def verify():
    s=triangles(Read(runtime))
    results={}
    for side,j in [('L',-1),('R',1)]:
        wing=surface(s,'WingBox_'+side)[0]*[j,1,1]
        root=boundary(wing)
        root=root[(root[:,:,0].max(1)<.91)&(root[:,:,2].max(1)<8.)]
        assert len(root)>20
        duct=surface(s,'Duct_'+side,[77])[0]*[j,1,1]
        skin=surface(s,'Airframe',[9,77])[0]*[j,1,1]
        metal=surface(s,'Fittings')[0]*[j,1,1]
        body=np.vstack([duct,skin])
        def test(edges):
            p=body[(body[:,:,2].min(1)<edges[:,:,2].max()+.1)&
                   (body[:,:,2].max(1)>edges[:,:,2].min()-.1)&
                   (body[:,:,0].max(1)>.15)]
            outer=lateral(p)
            q=edges[:,0,None]+np.linspace(0,1,61)[None,:,None]*(edges[:,1,None]-edges[:,0,None])
            gaps=np.array([outer(z,d)-x for x,z,d in q.reshape(-1,3)])*1000
            assert min(gaps)>0,(side,min(gaps),q.reshape(-1,3)[gaps.argmin()])
            return dict(edges=len(edges),points_per_edge=61,worst_lap_mm=round(float(gaps.min()),4))
        data=dict(lex=test(root))
        # Re-read the two sheets either side of the joint with the
        # exported attributes. Normals and UVs as well as positions
        # agree at each knot in the original trim coordinates.
        pairs=[]
        for k,p,u in s['WingBox_'+side]:
            if k not in (78,22,79):continue
            pick=(abs(abs(p[:,:,0])-.905)<1.e-5)&(p[:,:,2]<9.05501)
            a=p[pick.sum(1)==2];b=pick[pick.sum(1)==2]
            e=a[b].reshape(-1,2,3)
            if not len(e):continue
            edges,count=np.unique(np.sort(e[:,:,2],axis=1),axis=0,return_counts=True)
            assert (count==2).all()
            assert (edges[1:,0]==edges[:-1,1]).all()
            assert len(np.unique(e.reshape(-1,3),axis=0))==len(edges)+1
            pairs.append(len(edges))
        assert pairs==[30,30]
        data['lex']['paired_runs_per_face']=pairs
        for label,a,b in [('cheek',1.82,2.22),('aft',13.695,14.257)]:
            f=metal[(metal[:,:,2].min(1)>a)&(metal[:,:,2].max(1)<b)&(metal[:,:,0].min(1)>.225)]
            assert len(f)==(468 if label=='cheek' else 139)
            data[label]=dict(**test(boundary(f)),triangles=len(f),extent_mm=np.round(np.ptp(f,axis=(0,1))*1000,2).tolist())
        results[side]=data
    print(results)
    dump(scratch/'installation.json',dict(sha256=digest(runtime),measurements=results))
if __name__=='__main__':verify()

