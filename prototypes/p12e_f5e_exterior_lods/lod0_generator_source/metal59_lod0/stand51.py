# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""D02. Recessed splitter stays follow the installed skin on both ends.
The existing lip, outer face, throat, shoulders and skin remain the boundary.
Coordinates for the fitting are in mm, positive right, up and aft.
"""
from data49 import np,scratch,normalize
from shape49 import plain
from surface import Surface
from cabin50 import smooth
datum=np.array([0.,0.,7340.5])
ids=np.r_[[14,15,16,17,32,33,34,35,50,51,52,53],460:487:2]
def mirror(t,sign):
    u=t[:,::sign].copy()
    u[:,:,[0,3]]*=sign
    return u

def directed(tris):
    edges=[(tuple(a),tuple(b)) for tri in tris for a,b in zip(tri,tri[[1,2,0]])]
    assert len(edges)==len(set(edges))
    return set(edges)

def curve(t,sign):
    # Leave the entire rolled-in edge and the inner upper skin in place.
    right=mirror(t,sign)
    q=right[:,:,:3]
    # Carry the inside of the upper web aft before closing to the
    # barrel. Only one welded inner-wall control station moves. The
    # mouth side and the rim keep the original dimensions.
    chosen=np.linalg.norm(q*1000+datum-[475.6,1390.,6382.1],axis=2)<.2
    assert chosen.sum()>=4
    q[chosen,0]+=.0168
    edges=directed(q[ids])
    nxt={a:b for a,b in edges if (b,a) not in edges}
    a=tuple(q[12,1])
    rim=[]
    for i in range(len(nxt)):
        rim.append(a)
        a=nxt[a]
    assert a==rim[0] and len(rim)==22 and len(set(rim))==22
    # Follow the lengthened underside cut without a shelf or plug.
    # One change of curvature from plate to cove. The last two points
    # run into the body, behind the visible root.
    guide=np.array([[500.,1201.,6193.],[497.,1237.,6274.],
        [493.,1256.,6341.],[483.,1268.,6396.],[459.,1274.,6446.],
        [422.,1273.,6490.],[377.,1264.,6521.],[333.,1252.,6547.]])
    from intake54 import front,lower
    guide[:,0]+=front(*guide.T)
    guide[:,2]+=lower(*guide.T)
    v=np.vstack((rim,(guide-datum)*.001))
    faces=[
        [0,1,22],[0,22,21],[1,2,22],[2,3,22],
        [3,23,22],[3,4,23],[4,24,23],[4,5,24],[5,25,24],
        [5,6,25],[6,26,25],[6,7,26],[7,27,26],[7,8,27],[8,28,27],
        [8,9,28],[9,29,28],[21,22,23],[21,23,24],[21,24,20],
        [20,24,25],[20,25,26],[20,26,19],[19,26,27],[19,27,28],
        [19,28,18],[18,28,29],*[[k,k+1,29] for k in range(9,18)]]
    f=np.asarray(faces)
    # Split the two concealed, opposed sides of the deep lower return.
    r=plain(v[f])
    for section in (slice(0,31),slice(32,36)):
        smooth(r[section])
    # Inherit the normal and local sheet coordinates at the original upper joint.
    for i,h,w in [(0,12,1),(21,12,2),(20,30,2),(19,48,2)]:
        assert np.array_equal(v[i],q[h,w])
        r[f==i,3:6]=right[h,w,3:6]
    for i in range(1,10):
        matched=np.nonzero(np.all(q[157:180]==v[i],axis=2))
        m=right[157:180][matched][:,3:6]
        if len(m):
            r[f==i,3:6]=normalize(m.mean(0))
    # Use the existing paired inlet's wall falloff where the narrow
    # opening hides the sky. Keep the exposed perimeter light. Both
    # plates sample the same patch. No new texture or material.
    inside=np.r_[[12,13,30,31,48,49,66,67],163:180]
    untouched=np.delete(right,np.r_[ids,inside],axis=0)
    lining=np.vstack([right[inside],r])
    x,y,d=np.moveaxis(lining[:,:,:3]*1000+datum,2,0)
    def ease(a):
        a=np.clip(a,0.,1.)
        return a*a*(3.-2.*a)
    # For both lips the height of the mouth and the local depth
    # limit how far the dark inner surface extends.
    depth=d-6110.
    h=.19+.81*ease((y-1132.)/107.)*(1.-.81*ease((y-1530.)/125.))
    u=3654.+depth*(.017+.84*h)/(1.+.00085*depth)
    w=3498.+(y-1127.)*.88+(x-480.)*.047
    lining[:,:,6:8]=np.stack([u,w],axis=2)/4096.
    answer=np.vstack([untouched,lining])
    # Reconstruct the shared inner-web normal on both sides of its crown.
    centre=np.linalg.norm(answer[:,:,:3]*1000+datum-[492.4,1390.,6382.1],axis=2)<.2
    nf=plain(answer[:,:,:3])[:,:,3:6][centre]
    assert len(nf)>=4 and np.all(nf[:,0]<0)
    answer[centre,3:6]=normalize(nf.mean(0,keepdims=True))[0]
    edges=directed(answer[:,:,:3])
    assert all((b,a) in edges for a,b in edges)
    return mirror(answer,sign)

def bridge(inner,outer,y,d):
    # Blunt leading radius and a tapered trailing return, with both ends
    # seated inside the actual two curved shells. No exposed end caps.
    # Two chord sections. A short ash-grey airfoil at the top, a swept
    # and tapered lower foot that turns back into the recess below it.
    # Fit each of the four cheeks independently to its wall.
    loop=np.array([[-.42,0.],[.42,0.],[1.,.18],[.84,.76],
                   [.41,1.],[-.41,1.],[-.84,.76],[-1.,.18]])
    if y<1400:
        body=loop*[6.75,21.]+[y+3.,d+42.]
        plate=loop*[8.45,38.]+[y-2.,d]
    else:
        loop=np.array([[-.48,0.],[.48,0.],[1.,.25],[.59,1.],[-.59,1.],[-1.,.25]])
        body=loop*[6.55,18.]+[y+1.,d+6.]
        plate=loop*[7.2,23.]+[y,d]
    foot=inner.sample(body)[:,0]
    tip=outer.sample(plate)[:,0]
    assert np.isfinite(foot+tip).all() and min(tip-foot)>12
    pts=np.vstack([np.c_[foot-1.85,body],np.c_[tip+1.85,plate]])
    face=[]
    m=len(loop)
    for i in range(m):
        j=(i+1)%m
        face.extend([[i,j,j+m],[j+m,i+m,i]])
    for i in range(1,m-1):
        face.extend([[0,i+1,i],[m,m+i,m+i+1]])
    f=np.array(face)
    r=plain((pts[f]-datum)*.001)
    # Continuous normals around the load-bearing edges, flat caps inside the wall.
    smooth(r[:2*m])
    assert r[-2,0,3]<0<r[-1,0,3]
    assert np.all(np.sum(plain(r[:2*m,:,:3])[:,:,3:6]*r[:2*m,:,3:6],axis=2)>.04)
    return r

def oldmask(t,m):
    x=abs(t[:,:,0])
    y=t[:,:,1]
    d=t[:,:,2]+7.3405
    return ((x.min(1)>.414)&(x.max(1)<.512)&(y.min(1)>1.285)&(y.max(1)<1.54)&
            (d.min(1)>6.12)&(d.max(1)<6.39)&np.isin(m,[4,6]))

def alter(n,t,m):
    if n!='Fittings':
        assert np.all(m==77) and len(t)==488
        r=curve(t,1 if n.endswith('_R') else -1)
        zones=np.full(len(r),77,m.dtype)
        zones[-(36+8+17):]=9
        return r,zones
    mask=oldmask(t,m)
    # Identify and retire the full original kit, including its buried
    # triangles. Some were removed in the current hidden-face pass.
    from data49 import load
    with np.load(scratch/'formed/Fittings.npz') as inp:
        original=oldmask(inp['r'],inp['m'])
    assert original.sum()==140
    kept=np.delete(original,load(scratch/'blind.json')['faces']['Fittings'])
    assert np.array_equal(mask,kept)
    with np.load(scratch/'formed/Airframe.npz') as a:
        skin=a['r'][np.isin(a['m'],[9,77]),:,:3]*1000+datum
    with np.load(scratch/'formed/Diverter_R.npz') as a:
        plate=curve(a['r'],1)[:,:,:3]*1000+datum
    inner=Surface(skin,(1,2),1)
    outer=Surface(plate,(1,2),-1)
    both=np.vstack([bridge(inner,outer,1450.,6356.),bridge(inner,outer,1315.,6392.)])
    added=np.vstack([both,mirror(both,-1)])
    # Retain the two metal projection bounds until after flat_uv in prep.
    return np.vstack([t,added]),np.r_[m,np.full(len(added),52,m.dtype)]
