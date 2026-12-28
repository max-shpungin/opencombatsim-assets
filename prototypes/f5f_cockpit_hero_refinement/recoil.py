# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""R6. Rubber lamp cable and common regulator face.

Owner 32 shows a tightly wound black spring with a narrow highlight.
Use a continuous outer envelope where neighboring turns touch. Carry the
full round return on each free end into the two actual strain reliefs.
The lay, compression and coil count are estimates. All lengths in mm.
"""
import numpy as np
from PIL import Image
from structure import Form, unit, X, Y, Z
from patina import vacant
from cord import BEND

LEAD=38.5
RADIUS=4.36

TURNS=24
PITCH=(2*LEAD+np.pi*BEND)/TURNS


def regulator(a,sheet):
    # Remove isolated scuffs from the common engraved plate, preserving
    # every sample connected to the markings, fittings and shaded edges.
    im=sheet(a,5)
    rect=(0,0,337,197)
    src=np.array(im.crop(rect))
    out=src.copy()
    seen=set()
    h,w=src.shape
    pal=np.array(im.getpalette()).reshape(-1,3)
    assert (pal[[0,41,232]]==[[28,30,33],[34,36,39],[38,42,46]]).all()
    for j,i in np.argwhere(src!=0):
        if (j,i) in seen:
            continue
        group=[(j,i)]
        seen.add((j,i))
        for y,x in group:
            for v in range(max(0,y-1),min(h,y+2)):
                for u in range(max(0,x-1),min(w,x+2)):
                    if src[v,u] and (v,u) not in seen:
                        seen.add((v,u))
                        group.append((v,u))
        y,x=np.array(group).T
        if len(group)>4 and np.isin(src[y,x],[41,232]).all() and min(y)>10 and max(y)<191:
            out[y,x]=0
    # The continuous projection of the regulator already clears both
    # central streaks. Verify those samples in both directions and trace
    # the isolated rubs beside the supply track and emergency lever.
    assert (src[123,72],src[101,95])==(0,0)
    assert src[148,283]==src[174,45]==41
    assert not (out[123,72] or out[101,95] or out[148,283] or out[174,45])
    assert not (pal[src[out!=src],0]>=45).any()
    im.paste(Image.frombytes('P',(w,h),out.tobytes()),rect)
    print('Regulator common face cleared',np.count_nonzero(src!=out),'background pixels')


def jacket_paint(a,sheet):
    vacant(a,'E3_shell_Paint_PBR',771,1729,58,311)
    for i in (21,22,23):
        im=sheet(a,i)
        pal=np.array(im.getpalette()).reshape(-1,3)
        data=np.array(im)
        # Only the outside of the black vinyl has the polished highlight.
        # A narrow attenuated zone below the turns hides the inner return.
        table={21:[[128,128,255]]*4,
               22:[[93,183,0],[151,156,0],[226,117,0],[255,95,0]],
               23:[[10,12,14],[12,14,16],[15,17,19],[17,19,21]]}[i]
        free=list(sorted(set(range(256))-set(np.unique(data))))
        def index(colour):
            err=np.linalg.norm(pal-colour,axis=1)
            if err.min()<=2 or not free:
                return np.argmin(err)
            k=free.pop()
            pal[k]=colour
            return k
        inks=np.array([index(c) for c in table])
        u=np.arange(771,829)
        level=np.digitize(abs(u-800),[8,14,19])
        value=inks[3-level]
        block=np.broadcast_to(value,(311,len(u))).astype('uint8')
        im.putpalette(pal.astype('uint8').tobytes())
        im.paste(Image.frombytes('P',(58,311),block.tobytes()),(771,1729,829,2040))


def sweep(s):
    L=PITCH*TURNS
    a=np.clip((s-LEAD)/BEND,0,np.pi)
    c,t=np.cos(a),np.sin(a)
    z=-375.5-np.minimum(np.minimum(s,L-s),LEAD)-BEND*t
    way=np.stack((np.full_like(s,415),-109+BEND*(c-1),z),axis=-1)
    axis=np.stack((c*0,-t,-c),axis=-1)
    across=np.stack((c*0,c,-t),axis=-1)
    return way,axis,across


def profile(j,t):
    # The first half-turn has 5.65 mm pitch by the socket. The turns
    # come into contact and open out into the U. Run the same curve from
    # the opposite socket, with the shared troughs at identical positions.
    height=(-.5,-.15,.15,.5,.248,-.248)
    swell=(1.37,2.16,2.16,1.37,-2.26,-2.26)
    tilt=(-62,-16,16,62,148,212)
    a=t+height[j]
    length=PITCH*TURNS
    v=TURNS*.5-np.abs(a-TURNS*.5)
    s=v*5.65+np.maximum(v-.5,0)*(length-5.65*TURNS)/(TURNS-1)
    s=np.where(a>TURNS/2,length-s,s)
    way,axis,across=sweep(s)
    bend=np.clip(a-1.5,0,TURNS-3)*2*np.pi/(TURNS-3)
    phase=np.remainder(t+.25/11*np.sin(bend),1)*2*np.pi
    si,co=np.sin(phase)[:,None],np.cos(phase)[:,None]
    radial=-co*X-si*across
    # Reduce the exposed diameter into the inside of the U. Allow
    # the two legs to settle slightly out of line at the bottom.
    load=np.sin(np.pi*np.clip((s-13.)/(length-26.),0.,1.))**2
    way[:,0]-=load*(.83+.52*np.sin(.046*s))
    way[:,1]+=.67*load*np.sin(.054*s+.76)
    # Let the ribs compress against each other. The free ends keep
    # the uncompressed round profile where they leave the winding.
    scale=np.clip(np.minimum(a+.5,TURNS+.5-a),0,1)[:,None]
    thick=swell[j] if j not in (0,3) else .18+(swell[j]-.18)*scale
    r=RADIUS+thick+load[:,None]*(.16*np.cos(.34*s[:,None])-.18*si)
    position=way+r*radial
    lead=np.where(v<=.5,5.65,(length-5.65)/(TURNS-1))
    # Local pitch contracts on the inside of the return and opens on
    # the outside. Follow the tilted helix when calculating both normals.
    lead*=1-np.where((s>LEAD)&(s<length-LEAD),si[:,0],0.)*r[:,0]/BEND
    tangent=unit(r*(si*X-co*across)+lead[:,None]/(2*np.pi)*axis)
    theta=np.deg2rad(tilt[j])
    normal=unit(np.cos(theta)*radial+np.sin(theta)*np.cross(tangent,radial))
    return position,normal


def termination(back):
    # Ease both legs into the helix at the actual final pitch. The aft
    # gland sits across the run and turns down before this common lead.
    y=-172 if back else -109
    a=np.array([415,y,-362.66])
    b=a-4.25*Z
    d=np.array([415-RADIUS,y,-375.5])
    c=d+8.1*unit(RADIUS*Y+5.65/(2*np.pi)*Z)
    t=np.array([0,.18,.35,.52,.66,.79,.90,1])[:,None]
    s=1-t
    p=s**3*a+3*s*s*t*b+3*s*t*t*c+t**3*d
    v=unit(s*s*(b-a)+2*t*s*(c-b)+t*t*(d-c))
    if back:
        angle=np.linspace(np.pi/2,0,6)
        elbow=np.c_[420-5*np.cos(angle),np.full(len(angle),y),-361+5*np.sin(angle)]
        dirs=np.c_[np.sin(angle),angle*0,np.cos(angle)]
        p=np.vstack((elbow,p))
        v=np.vstack((-dirs,v))
    else:
        p=np.vstack(([415,y,-361],p))
        v=np.vstack((-Z,v))
    radial=[-X]
    for prev,nxt in zip(v[:0:-1],v[-2::-1]):
        r=radial[-1]
        radial.append(unit(r-(prev+nxt)*(r@nxt)/(1+prev@nxt)))
    radial=np.array(radial[::-1])
    if back:
        return p[-2::-1],-v[-2::-1],radial[-2::-1]
    return p[:-1],v[:-1],radial[:-1]


def jacket(body):
    # Use a staggered pair of shoulders round each crown. One helix
    # closes exactly against the next down the receding groove. Match
    # the original angular datum where each free end meets the helix.
    k=10
    u=(780,794,806,820,824,825)
    t=np.arange(TURNS*k+1,dtype=float)/k
    blend=np.clip(np.minimum(t,TURNS-t)*k,0.,1)
    pieces=[profile(j,t+shift*blend/k) for j,shift in
            enumerate((0.,0.25,-0.25,0.,0.,0.))]
    def curve(j,turn):
        i=turn*k
        pos,n=pieces[j]
        return pos[i:i+k+1],n[i:i+k+1]
    for t in range(TURNS):
        for j in range(3):
            p,n=curve(j,t)
            q,r=curve(j+1,t)
            uv=np.vstack([np.c_[np.full(k+1,u[d]),np.linspace(1746,2022,k+1)] for d in (j,j+1)])
            order=slice(None,None,-1 if j==1 else 1)
            body.grid(np.stack((p,q))[:,order],np.stack((n,r))[:,order],
                      uv.reshape(2,k+1,2)[:,order])
    for aft in (False,True):
        # The inner wall only turns in at the mouth. Meet the two edges
        # of the incoming lead and close its short inside run in shadow.
        pi=-1 if aft else 0
        t=TURNS-1 if aft else 0
        e=3 if aft else 0
        a,b=(4,5) if aft else (5,4)
        ring=[];vectors=[]
        for j in (e,a,b):
            p,n=curve(j,t)
            ring.append(p)
            vectors.append(n)
        p=np.asarray(ring)
        n=np.asarray(vectors)
        tex=np.stack(np.meshgrid([817,822,825],np.linspace(1748,2016,k+1)),axis=-1).transpose(1,0,2)
        body.grid(p,n,tex)
        # Inner bore and free end are bounded by one ring. The last
        # boundary line meets the start of the attached turn.
        end=0 if aft else -1
        hole=np.vstack((p[2],p[1,end]))
        if aft:
            hole=np.vstack((p[2][::-1],p[1,end]))
        center=np.array([415,-172 if aft else -109,-381.4])
        for j in range(len(hole)):
            tri=np.array([center,hole[j],hole[(j+1)%len(hole)]])
            norm=unit(np.cross(tri[1]-tri[0],tri[2]-tri[0]))
            if norm[2]<0:norm=-norm
            body.piece(tri,norm,[[822,1800],[826,1900],[824,1970]],[[0,1,2]])
        tri=np.array([p[0,end],p[1,end],hole[0]])
        nrm=unit(np.cross(tri[2]-tri[0],tri[1]-tri[0]))
        body.piece(tri,nrm,[[822,1800],[826,1900],[824,1970]],[[0,1,2]])
        pts,vec,rad=termination(aft)
        b=np.cross(vec,rad)
        ang=np.deg2rad([-90,-30,30,90,150,210,270])[None,:,None]
        normal=np.cos(ang)*rad[:,None]+np.sin(ang)*b[:,None]
        r=np.linspace(2.15,2.59,len(pts))
        if aft:
            pts,normal=pts[::-1],normal[::-1]
        fp=pts[:,None]+normal*r[:,None,None]
        fp[:,-1]=fp[:,0]
        last=[pieces[j][0][pi] for j in (0,1,2,3,4,5,0)]
        edge=[pieces[j][1][pi] for j in (0,1,2,3,4,5,0)]
        v=np.concatenate((fp,[last]))
        norm=np.concatenate((normal,[edge]))
        uv=np.stack(np.meshgrid(np.linspace(785,815,7),np.linspace(1772,1840,len(v))),axis=-1)
        body.grid(v,norm,uv)


def apply(a,sheet,repack):
    regulator(a,sheet)
    jacket_paint(a,sheet)
    for station in ('Front','Rear'):
        body=Form(a,'CockpitTub_'+station)
        sel=(np.abs(body.uv[:,0]-640)<4)&(body.uv[:,1]<250)&(body.p[:,0]>406)&(body.p[:,0]<424)
        body.drop(sel,1066)
        jacket(body)
        tri=np.vstack(body.fresh)-len(body.p)
        p=np.vstack(body.pieces)[:,:3]
        remap=np.unique(p.round(4),axis=0,return_inverse=True)[1].ravel()
        welded=remap[tri]
        edges=np.vstack([np.roll(welded,j,axis=1)[:,:2] for j in range(3)])
        assert len(np.unique(edges,axis=0))==len(edges)
        _,degree=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
        assert degree.max()==2 and (degree==1).sum()==12
        body.finish(a,repack)
