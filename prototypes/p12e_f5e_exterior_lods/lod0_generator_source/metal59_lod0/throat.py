# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Splitter in elevation and formed return into the lower IHQ barrel."""
from scan49 import *
from lip49 import ramp
from scipy.interpolate import PchipInterpolator

def rake(t):
    # I02/03, measured against the local fuselage reference and the
    # transverse seams. Nearly upright in profile. Rake the whole mouth
    # and perforated plate together. Hold the toe and aft ring fixed.
    x,y,d=t[:,:,:3].transpose(2,0,1)
    def warp(a,b,c):
        return (.141*np.clip(b-1.391,-.274,.274)*ramp((6.540-c)/.204)
                *ramp((abs(a)-.280)/.202))
    d=d+7.3405
    v=t[:,:,3:6]
    step=.00001
    for i in (2,0,1):
        q=[x,y,d];p=q.copy()
        q[i]=q[i]+step;p[i]=p[i]-step
        rate=(warp(*q)-warp(*p))/(step*2)
        if i==2:v[:,:,2]/=1.+rate
        else:v[:,:,i]-=rate*v[:,:,2]
    v[:]=normalize(v)
    t[:,:,2]+=warp(x,y,d)
    return t

def shoe(t):
    # Split off the fan which formerly crossed the recess from its
    # leading edge to the passage at half height. Replace it with an
    # eased rolled return. Reuse all free upper and aft interfaces.
    from shape49 import plain
    from lip49 import lower_return
    from shape49 import return_plate
    s=int(np.sign(t[0,0,0]))
    right=np.load(scratch/'milled/Diverter_R.npz')['r']
    t=return_plate(lower_return(right))
    p=t[:,:,:3]
    a=np.stack([p[j*26:j*26+26:2,0] for j in range(8)]+[p[7*26:8*26:2,2]])
    # Last point in each even triangle belongs to the following course.
    a[-1]=np.roll(a[-1],1,axis=0)
    assert len(np.unique(a.reshape(-1,3),axis=0))==117
    # Avoid a hidden twist of the inner return as the wall sweeps aft.
    # The two points threaded behind the centre body remain buried.
    surf=a[:,:5].copy()
    # Distribute support points over the new arc. The forward skin rolls
    # into the splitter wall instead of showing a diagonal cut edge.
    u=np.array([158,245,265,279,295,317,354,391,423,451,475,492,505,515])
    lead=np.array([6369.37,6588,6544,6526,6511,6501,6488,6471,6445,6411,6363,6297,6211,6154.7])
    z=np.array([1148,1105,1102.8,1105.2,1110.2,1115.3,1117.8,1118.4,1120,1122,1124,1125,1126.1,1128])
    rows=[]
    for j,row in enumerate(surf):
        vals=row*1000+[0,0,7340.5]
        pos=u+(vals[-1,0]-515)*((u-158)/357)**2
        r=PchipInterpolator(vals[:,0],vals[:,1])(pos.clip(*vals[[0,-1],0]))
        w=j/8
        # Ease the leading edge tangentially into the curved belly,
        # with an inboard return beneath the overlapping shell.
        if j==0:r=z.copy()
        else:
            r[1:6]+=(np.array([1108.,1105.1,1106.5,1110.2,1114.])-r[1:6])*max(0.,(4-j)/3)
        # Register the inboard lower land to the actual underside of
        # the duct. Leave a sub-millimetre sheet edge under raking light.
        r-=np.interp(u,[158,391,451,492,515],[0,0,1.4,3.74,4.1])*ramp((lead+(7198-lead)*w-6200)/136)
        d=(1-w)*lead+w*7198
        q=np.c_[pos,r,d]*.001-[0,0,7.3405]
        q[0]=row[0];q[-1]=row[-1]
        rows.append(q)
    # Carry the last shared knot into the sidewall at every station.
    # Every copy of a topological point gets the same displacement.
    for j,pts in enumerate(rows):
        old=pts[-1].copy()
        dz=.0041*ramp((7340.5+old[2]*1000-6200)/136)
        pts[-1,1]-=dz
        pick=np.all(t[:,:,:3]==old,axis=-1)
        t[pick,1]-=dz
    # The narrow exposed bead has a second wall. At the rear return
    # the apex lands on the original inside elbow of the diverter.
    root=rows[0]
    rolled=[]
    for rise,depth,inset in [(54,73,11),(16,23,4.2),(5.6,3.5,1.5),(1.56,.38,.42)]:
        q=root[1:-1].copy()
        attenuation=np.clip((515-u[1:-1])/54,0,1)
        q[:,1]+=rise*.001*attenuation
        q[:,2]+=depth*.001*attenuation
        q[:,0]+=inset*.001*np.sqrt(1-attenuation)*.1
        rolled.append(np.vstack([root[0],q,root[-1]]))
    faces=[];classes=[]
    def put(r,g):
        if len(set(map(tuple,r)))==3:faces.append(r);classes.append(g)
    grid=rolled+rows
    for i,(l,r) in enumerate(zip(grid,grid[1:])):
        for h in range(len(l)-1):
            put([l[h],l[h+1],r[h+1]],int(i<3))
            put([r[h+1],r[h],l[h]],int(i<3))
    # Close the buried walls to the original vertices at both ends.
    for j in range(len(root)-1):
        apex=a[0,12 if j<6 else 11]
        put([apex,grid[0][j+1],grid[0][j]],2)
        put([a[-1,11],grid[-1][j],grid[-1][j+1]],2)
    put([a[0,12],a[0,11],grid[0][6]],2)
    put([a[-1,12],a[-1,0],a[-1,11]],2)
    keep=np.ones(len(t),bool)
    keep[:208]=np.arange(208)%26>=8
    keep[[208,209,210,211,212,218,220,221,222,223]]=False
    out=plain(np.array(faces))
    # Preserve the lower chart. The inner wall has its own vertex normals
    # and transverse projection. It receives no spurious fuselage line.
    band=np.asarray(classes)
    x,y,d=out[:,:,:3].transpose(2,0,1)
    out[:,:,6]=(1525+(d+1.3405)*802)/4096
    out[:,:,7]=(2850+x*843)/4096
    for k in (1,2):
        sel=band==k
        out[sel,:,6]=(2640+900*(x[sel]-.158))/4096
        out[sel,:,7]=(3380+785*(y[sel]-1.08))/4096
    for k in (0,1):
        sel=band==k
        v,ix=uniquep(out[sel,:,:3]);n=np.zeros_like(v)
        np.add.at(n,ix,out[sel,:,3:6])
        out[sel,:,3:6]=normalize(n[ix])
    t=np.vstack([t[keep],out])
    v,f=uniquep(t[:,:,:3])
    e=np.stack([f,f[:,[1,2,0]]],axis=2).reshape(-1,2)
    assert len(np.unique(e,axis=0))==len(e)
    assert set(map(tuple,e))==set(map(tuple,e[:,::-1]))
    if s<0:
        t=t[:,::-1].copy()
        t[:,:,[0,3]]*=-1
    t=rake(t)
    # The adjacent duct is developed after the rake. Cut the shoulder
    # and underside at the same physical stations, including the shear's
    # falloff, so the joint cannot jump at the splitter edge.
    outside=(t[:,:,6].max(1)*4096<2540.)
    t[outside,:,6]=(1525.+(t[outside,:,2]+1.3405)*802.)/4096.
    return t
