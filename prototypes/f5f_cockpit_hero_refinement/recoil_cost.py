# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Keep the two original R6 lamp leads, including mouths and full 24 turns.

Interleave a single high crown with the adjacent grooves. The visible
half of each winding has the denser arc. Each groove is shared between
turns, with split normals and the polished centre chart from recoil.
"""
import numpy as np
from recoil import TURNS,profile
from structure import Form,unit


def winding(body):
    crest=np.array([0,.105,.21,.32,.44,.56,.68,.79,.895,1])
    groove=np.array([0,.13,.26,.38,.5,.62,.74,.87,1])

    def crown(turn):
        end=turn in (0,TURNS-1)
        t=np.arange(11)/10 if end else crest
        p,n=profile(1,t+turn)
        q,m=profile(2,t+turn)
        norm=unit(n+m)
        # Compensate the lost high points between angular samples.
        # This is a sub-millimetre chord correction, not a pitch change.
        pos=(p+q)*.5+.18*norm
        rails=[np.c_[t,pos,norm,np.full(len(t),800.)] for _ in range(2)]
        if end:
            # Retain both staggered shoulders out of each free lead,
            # then join their ribbon to the first common high point.
            j=np.arange(4) if turn==0 else np.arange(10,6,-1)
            k=4 if turn==0 else 6
            for d,(course,u) in enumerate(((1,794),(2,806))):
                s=t[j].copy()
                s[1:]+=.025*(1-2*d)
                p,n=profile(course,s+turn)
                rails[d][j]=np.c_[s,p,n,np.full(len(j),u)]
            c=np.stack([r[j] for r in rails])
            if turn==0:
                c=c[:,::-1]
            tex=np.stack((c[:,:,7],1746+276*c[:,:,0]),axis=2)
            body.grid(c[:,:,1:4],c[:,:,4:7],tex)
            v=np.vstack((c[:,0 if turn==0 else -1],rails[0][k]))
            body.piece(v[:,1:4],v[:,4:7],np.c_[v[:,7],1746+276*v[:,0]],[[0,1,2]])
        return [(r[:,0],r[:,1:4],r[:,4:7],r[:,7]) for r in rails]

    def trough(turn,end):
        mouth=turn==(TURNS-1 if end else 0)
        t=np.arange(11)/10 if mouth else groove
        p,n=profile(3 if end else 0,turn+t)
        if not mouth:
            # Use the adjacent turn to keep the groove watertight.
            nn=profile(0 if end else 3,turn+t+(1 if end else -1))[1]
            p[1:-1]+=.18*unit(nn+n)[1:-1]
        u=np.full(len(t),820 if end else 780)
        return t,p,n,u

    def span(left,right):
        ta,pa,na,ua=left
        tb,pb,nb,ub=right
        x,y=0,0
        start=len(ta)
        faces=[]
        # Connect the nearest half-steps of these unequal sample counts.
        while x<len(ta)-1 or y<len(tb)-1:
            if y==len(tb)-1 or (x<len(ta)-1 and ta[x]+ta[x+1]<=tb[y]+tb[y+1]):
                faces.append((x,start+y,x+1))
                x+=1
            else:
                faces.append((x,start+y,start+y+1))
                y+=1
        tex=np.c_[np.r_[ua,ub],1746+276*np.r_[ta,tb]]
        body.piece(np.vstack([pa,pb]),np.vstack([na,nb]),tex,faces)

    for turn in range(TURNS):
        tip=crown(turn)
        span(trough(turn,False),tip[0])
        span(tip[1],trough(turn,True))

    # The ten mouth spans and three short edges at each attached end
    # are the only boundaries. Check on the actual exported coordinates.
    f=np.vstack(body.fresh)-len(body.p)
    p=(np.vstack(body.pieces)[:,:3]*.001).astype('f')
    welded=np.unique(p,axis=0,return_inverse=True)[1].ravel()[f]
    edges=np.vstack([np.roll(welded,j,axis=1)[:,:2] for j in range(3)])
    assert len(np.unique(edges,axis=0))==len(edges)
    degree=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)[1]
    assert degree.max()==2 and (degree==1).sum()==26


def apply(a,sheet,repack):
    for location in ('Front','Rear'):
        body=Form(a,'CockpitTub_'+location)
        u,v=body.uv.T
        # Recover only the three old shoulder bands. Prior trimming
        # of concealed faces changes their count between stations.
        x,y,z=body.p.T
        sel=np.isin(u,[780,794,806,820])&(v>1745)&(v<2023)
        sel&=(x>406)&(x<423)&(y>-180)&(y<-101)&(z>-453)&(z<-372)
        body.drop(sel,1250,1440)
        winding(body)
        body.finish(a,repack)
