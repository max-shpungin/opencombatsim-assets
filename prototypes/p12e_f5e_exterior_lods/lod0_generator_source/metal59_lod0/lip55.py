# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Lower inlet return. Fit one handed section to each existing reduced border.

There are two transverse curvatures. The thin land under the plate first
runs almost aft. The floor then opens rapidly to the original outer roll.
Dimensions are in mm in the aircraft frame. The source corners, grille,
upper roll, side and aft throat remain exactly on their reduced vertices.
"""
from data49 import np,normalize
from collections import Counter
# Each row crosses the bead from painted lower skin to the lining.
# The last two columns are v on each of those existing islands, in texels.
bead=[
 ((538.8,1125.8,6036.8),(545.6,1125.7,6035.3),(549.7,1129.2,6043.7),3988,3494),
 ((534.84,1123.97,6048.31),(546.4,1124.1,6050.),(549.9,1128.8,6052.),3978.5,3497),
 ((518.8,1121.90,6220.62),(539.,1122.6,6219.),(541.3,1128.1,6218.),4008.4,3500),
 ((535.6,1120.7,6275.),(541.2,1122.5,6272.),(539.0,1128.9,6274.),3976,3503),
 ((547.7,1120.6,6310.),(551.9,1123.0,6305.),(549.6,1128.3,6308.),3963,3507),
 ((575.6,1120.8,6329.),(577.4,1123.7,6322.),(576.1,1128.1,6326.),3939,3511),
 ((633.5,1121.4,6338.),(634.2,1124.2,6329.8),(633.1,1128.4,6333.),3907,3519),
 ((727.3,1125.2,6342.),(727.4,1127.4,6332.8),(727.,1131.6,6336.),3840,3542),
 # Round the lower corner through the first intact vertical section.
 # Space transverse sections by the turn in the lip tangent.
 ((791.8,1131.9,6346.1),(791.3,1134.7,6334.4),(790.5,1138.6,6338.2),3783.3,3571.3),
 ((827.4,1141.6,6350.2),(826.3,1144.3,6337.0),(825.0,1148.0,6340.8),3744.4,3591.2),
 ((851.0,1153.3,6354.0),(849.4,1155.7,6340.8),(847.3,1159.0,6344.6),3708.1,3608.1),
 ((867.5,1166.2,6359.0),(865.5,1168.2,6345.8),(862.8,1171.1,6349.6),3674.7,3622.7),
 ((881.5,1182.6,6365.7),(879.2,1184.3,6352.5),(876.0,1186.5,6356.3),3640.8,3638.0),
 ((894.0,1204.5,6373.7),(891.4,1205.7,6360.5),(887.9,1207.3,6364.3),3606.0,3654.1)]
# Interior cove continuing the wall into the raised inner floor.
inside=[(535.9,1156.6,6293.,3498.),(547.3,1141.1,6343.,3506.),
        (591.3,1138.5,6372.,3513.),(727.0,1143.,6376.,3543.),(800.2,1151.8,6378.,3581.)]
origin=np.array([0.,0.,7340.5])

def border(side,t,m):
    scale=np.array([-1. if side=='L' else 1.,1.,1.])
    p=t[:,:,:3]*scale*1000.+origin
    xyz,index=np.unique(p.reshape(-1,3),axis=0,return_inverse=True)
    f=index.reshape(-1,3)
    if side=='L':f=f[:,::-1]
    x,y,d=xyz.T
    lift=(y<1166.)&(x<860.)&(d<6392.)
    lift[np.unique(f[m==11])]=False
    lift[(y>1159.)&(x<550.)&(d<6080.)]=False
    lift|=(x>856.)&(d<6384.)&(y<1235.)
    cut=lift[f].any(1)
    assert cut.sum()==(127 if side=='L' else 126) and set(m[cut])=={9,42,77}
    edges=Counter((a,b) for tri in f[cut] for a,b in zip(tri,np.roll(tri,-1)))
    rim={a:b for a,b in edges if (b,a) not in edges}
    assert len(rim)==(33 if side=='L' else 36)
    corner=min(rim,key=lambda i:d[i])
    loop=[corner]
    while rim[loop[-1]]!=corner:
        assert len(loop)<len(rim)
        loop.append(rim[loop[-1]])
    assert len(loop)==len(rim)
    return scale,xyz,f,cut,loop

def build(side,t,m):
    left=side=='L'
    scale,v,f,cut,loop=border(side,t,m)
    a,b=(1,17) if left else (2,18)
    nose=loop[:a+1]
    plate,wall,*floor,flank=loop[a:b]
    cove,tuck,roll,outer,crest,shoe=loop[b:b+6]
    back=loop[b+5:-2 if left else -1]
    aft,mid,start=back[-3:]
    assert abs(v[start,2]-6048.)<1 and abs(v[plate,2]-6038.)<1
    vertices=list(v)
    chart={}
    faces=[]
    def point(xyz,k=None,uv=None):
        i=len(vertices)
        vertices.append(np.array(xyz))
        if k is not None:chart[k,i]=np.array(uv)
        return i
    def tri(k,i,j,l):faces.append((k,(i,j,l)))
    def panel(k,i,j,l,h):
        tri(k,i,j,l)
        tri(k,i,l,h)
    def skin(p,v):
        return point(p,77,(64.+.93*(p[2]-6000.),v))
    lo=[];centre=[];hi=[]
    for u,r,j,vl,vh in bead:
        lo.append(skin(u,vl))
        centre.append(point(r))
        hi.append(point(j,9,(3603.6,vh)))
    point0=point((544.2,1129.0,6034.2))
    edge,bend=lo[1:3]
    c=[point(r[:3],9,(3633.8 if i else 3666.,r[3])) for i,r in enumerate(inside)]
    # Round the foot of the splitter, following its existing three millimetre bevel.
    t0=loop[0]
    neck=loop[-1]
    if left:
        tri(42,loop[-2],neck,lo[0])
        tri(42,neck,t0,point0)
        tri(42,lo[0],neck,point0)
        tri(42,point0,t0,plate)
    else:
        tri(42,neck,t0,lo[0])
        tri(42,lo[0],t0,point0)
        tri(42,point0,t0,nose[1])
        tri(42,point0,nose[1],plate)
    panel(42,edge,start,loop[-2 if left else -1],lo[0])
    # The first two underside stations double as the bevel outboard edge.
    panel(42,point0,plate,hi[0],centre[0])
    tri(42,lo[0],point0,centre[0])
    for i in range(len(bead)-1):
        j=i+1
        panel(42,hi[i],hi[j],centre[j],centre[i])
        panel(42,centre[i],centre[j],lo[j],lo[i])
    tri(42,hi[-1],roll,centre[-1])
    if left:panel(42,centre[-1],roll,outer,crest)
    else:panel(42,roll,outer,crest,centre[-1])
    panel(42,centre[-1],crest,shoe,lo[-1])
    # Extend the pre-existing underside chart to the border of the new bead.
    panel(77,mid,start,edge,bend)
    tri(77,aft,mid,bend)
    def walk(k,front,rear,steps):
        # First path follows the winding, second runs against it.
        i=j=0
        for step in steps:
            if step=='f':
                tri(k,front[i],front[i+1],rear[j]);i+=1
            elif step=='r':
                tri(k,front[i],rear[j+1],rear[j]);j+=1
        assert (i,j)==(len(front)-1,len(rear)-1),(i,j,len(front),len(rear))
    walk(77,lo[2:],list(reversed(back[1:-2])),
         'fff r ff r ff r ff r f r f' if left else 'fff r f r f r r f r f r r ff r ff')
    tri(77,lo[-1],shoe,back[1])
    # Line the lower wall. The rolled floor is lower at the lip than at
    # the first parallel throat section, with no kink through the hollow.
    tri(9,plate,wall,hi[0])
    tri(9,wall,hi[1],hi[0])
    tri(9,wall,hi[2],hi[1])
    tri(9,wall,c[0],hi[2])
    tri(9,wall,floor[0],c[0])
    walk(9,c,hi[2:9],'r f rr f r f r f r')
    walk(9,floor,c,'f r f r ff r fff r fffff' if left else 'ff r ff r ff r fff r fff')
    tri(9,floor[-1],flank,c[-1])
    walk(9,[c[-1],flank,cove,tuck],hi[8:]+[roll],'r f rr f r f rr' if left else 'r f r f rr f rr')
    kinds=np.array([k for k,_ in faces],m.dtype)
    ids=np.array([q for _,q in faces])
    # Prove equality of the oriented cut and replacement boundaries.
    def boundary(ff):
        directed=Counter((u,w) for q in ff for u,w in zip(q,np.roll(q,-1)))
        assert max(directed.values())==1
        return {(u,w) for u,w in directed if (w,u) not in directed}
    assert boundary(ids)==boundary(f[cut])
    pp=np.array(vertices)[ids]
    areas=np.cross(pp[:,1]-pp[:,0],pp[:,2]-pp[:,0])
    fn=normalize(areas)
    assert np.linalg.norm(areas,axis=1).min()>.01
    p=t[:,::-1] if left else t
    new=np.zeros((len(faces),3,t.shape[2]),dtype=t.dtype)
    new[:,:,:3]=(pp-origin)*scale*.001
    for i in np.unique(ids):
        here=ids==i
        if i<len(v):
            original=p[f==i][0,:3]
            new[here,:3]=original
        for k in np.unique(kinds[here.any(1)]):
            group=here&(kinds[:,None]==k)
            if k==42:continue # this swatch is developed by the exporter
            if i<len(v):
                # A splitter vertex can be shared with the perforation panel
                # in a separate UV island. Read the *floor* side of that seam.
                uv=np.unique(p[(f==i)&((m==k)&cut)[:,None]][:,6:8],axis=0)
                assert len(uv)==1 or (not left and i==aft and k==77)
                new[group,6:8]=uv[0]
                if len(uv)>1:
                    new[group&(ids==mid).any(1)[:,None],6:8]=uv[1]
            else:new[group,6:8]=chart[k,i]/4096.
    # Weight by corner angle so that a long fan triangle does not
    # overpower the much shorter round at either end.
    local=pp-np.roll(pp,1,axis=1)
    unit=local/np.linalg.norm(local,axis=2,keepdims=True)
    theta=np.arccos(np.clip(-(unit*np.roll(unit,-1,axis=1)).sum(2),-1.,1.))
    shade=np.zeros_like(pp)
    for i in np.unique(ids):
        here=ids==i
        normal=normalize(np.sum(theta[here,None]*fn[here.any(1)],axis=0))
        # Corner weighting retains a common highlight on the two
        # swept facets without bias towards the wider outside fillet.
        if i<len(v):
            candidates=np.unique(p[(f==i)&(m[:,None]==(42 if i in (roll,outer,crest,shoe,start,plate) else 77 if i==aft else m[np.flatnonzero((f==i).any(1))[0]]))][:,3:6],axis=0)*scale
            if len(candidates):normal=candidates[np.argmax(candidates@normal)]
        shade[here]=normal
    new[:,:,3:6]=shade*scale
    if left:new=new[:,::-1]
    return cut,new,kinds

def lower(side,t,m):
    cut,patch,materials=build(side,t,m)
    return np.concatenate((t[~cut],patch)),np.concatenate((m[~cut],materials))
