# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Pass 3. Pressed reinforcement skins, sill angle irons, tool mounts.
All designs built on the measured F-2 lands in local station RFU (mm).
Small fillets, dress rings and the cross section of the pressings are inferred.
"""
import numpy as np
from structure import SHELL,unit
from sill_fit import Station,surface,strip,ears,bodies
from quadrants import join

# Small paint charts, same shell material and the stock screw die.
GRAY,BLACK,PAINT,METAL,RUBBER=1544,1666,1768,1841,1920


def radii(points,amount,steps=4):
    p=np.array(points,float)
    a,b=np.roll(p,1,0)-p,np.roll(p,-1,0)-p
    length=np.minimum(np.linalg.norm(a,axis=1),np.linalg.norm(b,axis=1))
    width=np.minimum(np.broadcast_to(amount,len(p)),.43*length)
    t=np.linspace(0.,1.,steps)[:,None]
    return np.vstack([v+w*((1-t)**2*i+t**2*j) for v,i,j,w in zip(p,unit(a),unit(b),width)])


def chart(p,paint):
    if paint==RUBBER:origin,width=[1992.,1944.],[64,100]
    else:origin,width=[1936.,paint],[164,min(92,{PAINT:66,METAL:46}.get(paint,92))]
    return np.round(origin+(p-(p.max(0)+p.min(0))/2)*width/np.ptp(p,axis=0))


def edge(q):
    tangent=unit(np.roll(q,-1,0)-q)
    sign=np.sign(np.sum(q[:,0]*np.roll(q[:,1],-1)-q[:,1]*np.roll(q[:,0],-1)))
    prev=sign*tangent[:,::-1]*[1,-1]
    d=unit(prev+np.roll(prev,1,0))
    return d,d/(d*prev).sum(1,keepdims=True)


def panel(q,x,depth,r=.7,paint=PAINT,raised=False,cap=False):
    """q is the perimeter of the front face. Sweep the stamped edge profile
    around it, terminating in a dark compression joint on the backing."""
    normal,d=edge(q)
    def section(k,dx,theta):
        v=np.c_[np.full(len(q),x+dx),q+k*d]
        a=np.radians(theta)
        n=np.c_[np.full(len(q),-np.cos(a)),np.sin(a)*normal]
        return v,n
    v,n=section(0,0,0)
    t=chart(q,paint)
    pieces=[surface(v,n,t,ears(t))]
    def wrap(p):return np.vstack((p,p[0]))
    def line(h):
        if h>1872:return np.c_[np.linspace(1962,2026,len(q)+1),np.full(len(q)+1,h)]
        return np.c_[np.linspace(1850,2020,len(q)+1),np.full(len(q)+1,h)]
    def sweep(k,dx,theta,color):
        nonlocal v,n
        w,m=section(k,dx,theta)
        pieces.append(strip(wrap(v),wrap(w),wrap(n),wrap(m),line(color-6),line(color+6)))
        v,n=w,m
    if raised:
        # Pressed rib returns to the planar fastener field. The paint stays
        # on the vertical flange. A soft bedding strip tucks beneath it.
        sweep(.42,-.19,-38,paint)
        sweep(1.02,-.59,-14,paint)
        sweep(1.56,-.61,8,paint)
        sweep(1.99,-.47,36,paint)
        sweep(2.31,.04,72,paint)
        sweep(2.38,.44,90,GRAY if paint!=BLACK else BLACK)
        sweep(2.38,depth-1.31,90,GRAY if paint!=BLACK else BLACK)
        sweep(2.21,depth-1,147,BLACK)
        sweep(1.8,depth-.88,180,BLACK)
        v,n=section(1.8,depth-.88,90)
        sweep(1.8,depth,90,RUBBER)
    else:
        for a in (26,55,78,90):
            theta=np.radians(a)
            sweep(r*np.sin(theta),r*(1-np.cos(theta)),a,paint)
        if cap:
            sweep(r,depth-r,90,paint)
            for a in (115,146,180):
                theta=np.radians(a)
                sweep(r*np.sin(theta),depth-r*(1+np.cos(theta)),a,paint)
            pieces.append(surface(v,n,t,ears(t)))
        else:sweep(r,depth,90,paint)
    return join(*pieces)


def ring(x,y,z,r,width=.92,paint=METAL,count=24):
    # Annular recess around an existing drive. The dome stays exposed.
    theta=np.arange(count+1)*(2*np.pi/count)
    radial=np.c_[np.cos(theta),np.sin(theta)]
    radial[-1]=radial[0]
    parts=[]
    for k,(out,rise,angle,tone) in enumerate([
            (0,.01,-76,BLACK),(.22,.22,-34,BLACK),(.54,.26,12,paint),
            (.83,.16,44,paint),(1,0.,69,GRAY)]):
        a=np.radians(angle)
        v=np.c_[np.full(count+1,x-rise*width),[y,z]+(r+out*width)*radial]
        n=np.c_[np.full(count+1,-np.cos(a)),np.sin(a)*radial]
        u=np.linspace(1851,2025,count+1)
        if k:
            parts.append(strip(p,v,m,n,np.c_[u,u*0+tone-5],np.c_[u,u*0+tone+5]))
        p,m=v,n
    return join(*parts)


def change_axes(mesh,order,sign=(1,1,1)):
    v,n,t,f=mesh
    basis=np.eye(3)[list(order)]*sign
    return v@basis,n@basis,t,f[:,::int(np.linalg.det(basis))]


def flank(a):
    for rear,name in enumerate(('Pilot_Panels','Instructor_Panels')):
        st=Station(a,name)
        for side in (-1,1):
            nose=591.2 if rear else 580.2
            mask=st.match(side,418.2,426.12,588.56 if rear else 577.09,701.79,-267.91,-237.01)
            outline=[(nose,-239.5),(698.7,-239.5),(698.7,-265.1),(672,-265.1),
                     (659,-261.5),(643,-256.4),(nose+14,-255.8),(nose+5,-252.3)]
            q=radii(outline,[5,3.8,5,8,6,7,7,6],5)
            skin=panel(q,418.2,7.92,raised=True,paint=GRAY)
            rings=[ring(418.2,y,-248,3.51,1.08) for y in (604,639,678)]
            st.fit(mask,join(skin,*rings),side)
        st.b.end()
    for name in ('CockpitTub_Front','CockpitTub_Rear'):
        st=Station(a,name)
        for side in (-1,1):
            for y0,y1,h,h0,h1 in [(-223,7,-321,-223.79,7.56),
                    (165,326,-310,164.38,326.56),(513,681,-297,515.41,681.38)]:
                pick=st.match(side,428.55,434.94,h0,h1,h+1.05,-269.7)
                u=y0+(5.1 if y0==513 else 2.55)
                # One press tool for three differently sized reinforcement ribs.
                q=radii([(u+8,-272.25),(y1-9,-272.25),(y1-12,-278),
                         (y1-20,h+3.6),(y0+34,h+3.6),(u+14,-279)],
                         [6,6,5,11,12,5],4)
                plates=[panel(q,428.55,6.39,raised=True)]
                for y in (y0+43,y1-34):
                    plates.append(ring(428.55,y,h+11,3.41,1.03))
                st.fit(pick,join(*plates),side)
        st.b.end()

def tool(st):
    def sub(box,part):
        st.fit(st.match(1,*box),part,1)
    # Replace both squared foot blocks with a proper pair of saddles.
    for start,end in [(296,340),(430,472)]:
        q=radii([(start+.62,-3.6),(end-.62,-3.6),(end-.62,3.6),(start+.62,3.6)],3.4,6)
        pad=panel(q,405,8.04,.58,GRAY)
        escutcheons=[ring(405,y,0,3.215,.36,METAL,20) for y in (start+5,end-5)]
        sub([405,413,start,end,-4,4],join(pad,*escutcheons))
    # A tapered tab in the plane normal to the pin, with a broad fillet at the base.
    q=radii([(389.67,-4.12),(395.2,-4.3),(402.2,-6.6),(404.6,-6.6),
             (404.6,6.6),(402.2,6.6),(395.2,4.3),(389.67,4.12)],1.25,4)
    tab=change_axes(panel(q,305,4,.76,GRAY,cap=True),(1,0,2))
    sub([388.35,405.65,305,309,-6,6],tab)
    # Captive point guard, bent in plan. Return lips are integral to the
    # inboard cheek cutout, with a swept throat around the stowed point.
    cover=radii([(364.91,462.1),(369,469.25),(376,473.05),(390.6,473.05),
                 (397.3,470.74),(401.1,464.1),(401.1,447.9),(399.84,447.9),
                 (399.84,463.7),(396.4,469.55),(390.29,471.62),(376.25,471.62),
                 (369.98,468.27),(366.24,461.82)], [1,3,3,4,4,5,.4,.4,4,3,3,3,3,1],3)
    guard=change_axes(panel(cover,-11,22,.82,GRAY,cap=True),(2,0,1))
    q=radii([(461.91,-10.1),(451,-10.1),(446.55,-8.8),(445.94,-5.85),
              (448.5,-4.95),(454.85,-4.95),(458.5,-3.68),(460.01,0),
              (458.5,3.68),(454.85,4.95),(448.5,4.95),(445.94,5.85),
              (446.55,8.8),(451,10.1),(461.91,10.1)],
             [1.15,3.6,2.25,1.9,1.6,2.1,2.8,2.6,2.8,2.1,1.6,1.9,2.25,3.6,1.15],4)
    fork=panel(q,363.92,3.34,.87,PAINT,cap=True)
    mask=st.match(1,364,402,447,474,-11,11)
    for z0,z1 in [(-10.76,-.13),(.13,10.76)]:
        mask|=st.match(1,364.18,366.82,445,460.1,z0,z1)
    st.fit(mask,join(guard,fork),1)
    # Fit the front saddle to the cover along the original aft tapered tongue.
    q=radii([(441.4,-4.15),(449,-6.58),(459,-6.58),(461,-3.55),
              (461,3.55),(459,6.58),(449,6.58),(441.4,4.15)],2.4)
    mask=(abs(st.lo[:,1]-440.)<.1)&(abs(st.hi[:,1]-462.)<.1)&(abs(st.hi[:,0]-405.25)<.1)
    assert mask.sum()==1
    st.fit(mask[st.ids],panel(q,401.35,3.8,.78,GRAY,cap=True),1)

def haunch(st,side,y):
    # A common bearing plane follows the inward rake of the hoop. Form a
    # continuous flange right around the foot and top of each rising leg.
    q=radii([(-8,-4.55),(6.2,-4.55),(8.4,12.8),(6.8,24.6),(3.15,51.1),
             (-3.18,51.1),(-5.15,29.2),(-8.81,17.1),(-8.74,7.1)],
             [3.6,3.9,6,5,3.6,3.6,5,5,4],4)
    # Swage the bracket to the hoop and retain the previous axis at its centre.
    web=panel(q,402.15,12.34,paint=BLACK,raised=True)
    crown=ring(402.15,0,14,6.69,1.54,METAL,32)
    # Raised wear collar and the original cross die.
    pieces=[web,crown]
    t=np.linspace(0,2*np.pi,33)
    radial=np.c_[np.cos(t),np.sin(t)]
    radial[-1]=radial[0]
    for i,(r,x,angle,color) in enumerate([(6.67,402.22,90,BLACK),
            (6.67,400.46,90,BLACK),(6.61,400.18,64,GRAY),
            (6.29,399.87,30,METAL),(5.93,399.73,0,METAL)]):
        v=np.c_[np.full(33,x),[0,14]+r*radial]
        z=np.radians(angle)
        n=np.c_[np.full(33,-np.cos(z)),np.sin(z)*radial]
        u=np.linspace(1850,2024,len(v))
        if i:pieces.append(strip(p,v,m,n,np.c_[u,u*0+color-6],np.c_[u,u*0+color+6]))
        p,m=v,n
    j=np.arange(32)
    pieces.append(surface(np.vstack((v,[399.42,0,14])),
        np.vstack((unit(n+np.c_[u*0,radial*.17]),[-1,0,0])),
        np.vstack(([1928,696]+113*radial,[1928,696])),np.c_[j,j+1,j*0+33]))
    v,n,t,f=join(*pieces)
    v[:,0]-=.198*(v[:,2]-14)
    v[:,1]+=y
    n[:,2]+=.198*n[:,0]
    cover=st.match(side,393.7,417,y-9.7,y+9.7,-7,54)
    boss=st.match(side,398.46,405,y-7,y+7,7,21)
    st.fit(cover|boss,(v,unit(n),t,f),side)
    # A deepening horizontal lug blends into the bottom of the upright.
    q=radii([(-54.6,-1.1),(-52,-5.85),(-48.1,-6.58),(3.55,-6.58),
              (4.15,14.7),(-4,16.4),(-12,12.4),(-19,6.51),
              (-27,3.8),(-49.85,2.99)], [2.1,2,2,4,3,3,4,4,4,3],4)
    tab=panel(q+[y,0],406.8,6.6,1.17)
    bolts=[ring(406.8,y-k,-1.5,3.66,.63,METAL,20) for k in (22,46)]
    st.fit(st.match(side,406.8,413.4,y-55.47,y+6.41,-7.93,17.73),join(tab,*bolts),side)


def frame(a):
    for i,seat in enumerate(('Pilot','Instructor')):
        st=Station(a,seat+'Canopy_Frame',[0,-776+92*i,168-170*i])
        tool(st)
        for s in (-1,1):
            haunch(st,s,540+25*i)
        st.b.end()

def lower_rail(y0,y1):
    # Stationary sill extrusion underneath the moving seal. A protective
    # return under the crown and a recessed, dark abraded lower edge.
    path=np.array([(427,-236),(422.2,-236),(421.54,-235.82),(421.09,-235.36),
        (421,-234.88),(421.08,-234.4),(421.52,-234.03),(421.95,-233.84),
        (422.14,-233.5),(422.14,-232.33),(421.95,-231.95),(421.4,-231.58),
        (421.05,-231.1),(421,-230.49),(421.01,-229.76),(421.2,-228.57),
        (421.71,-227.55),(422.6,-226.69),(423.75,-226.18),(425,-226),
        (454,-226),(457,-229),(457,-236)])
    n=edge(path)[0]
    pieces=[]
    def row(k,tone):
        # Material breaks are at physical steps. V follows the extrusion.
        p=np.c_[path[k,0],path[k,0]*0,path[k,1]]
        normal=np.c_[n[k,0],n[k,0]*0,n[k,1]]
        low,high=(1965,2024) if tone==RUBBER else (1850,2019)
        u=np.linspace(low,high,len(p))
        return p,normal,u
    for start,end,tone in [(0,4,GRAY),(4,7,PAINT),(7,11,RUBBER),
                           (11,14,GRAY),(14,19,PAINT),(19,22,GRAY)]:
        p,norm,u=row(slice(start,end+1),tone)
        pieces.append(strip(p+[0,y0,0],p+[0,y1,0],norm,norm,
                      np.c_[u,u*0+tone-20],np.c_[u,u*0+tone+20]))
    for y,direction in ((y0,-1),(y1,1)):
        v=np.c_[path[:,0],np.full(len(path),y),path[:,1]]
        t=chart(path,GRAY)
        pieces.append(surface(v,np.tile([0.,direction,0.],(len(v),1)),t,ears(t)))
    return join(*pieces)


def sills(a):
    for i,name in enumerate(('CockpitTub_Front','CockpitTub_Rear')):
        st=Station(a,name)
        for side in (-1,1):
            y0,y1=(-370,1040) if i else (0,590)
            mask=st.match(side,421,457,y0,y1,-236,-226)
            st.fit(mask,lower_rail(y0,y1),side)
        st.b.end()

def lugs(a):
    # The two ears are fixed to the tub. Preserve the 32 mm gap, exposed
    # shaft, moving latch and fastening centres. Round both sides of each ear.
    from quadrants import Batch,H
    from roller_fit import EAR,mid,EYE
    from structure import gltf,rfu
    for seat in ('Front','Rear'):
        b=Batch(a,('CockpitTub_'+seat,H))
        ids,c,l,h=bodies(rfu(b.v),b.f)
        for s in (-1,1):
            for y in (226.,264.):
                hit=(abs(l[:,1]-y)<.01)&(abs(h[:,1]-y-6.)<.01)&(abs(l[:,2]+260)<.01)&(s*l[:,0]>390)
                assert hit.sum()==1
                path=radii(EAR,1.83,4)
                rim,offset=edge(path)
                parts=[]
                j=np.arange(len(path))
                loop=np.r_[j,0]
                U=np.linspace(1761,1839,len(loop))
                for i,(w,d,ang,row) in enumerate([
                    (.86,0,-90,220),(.52,.07,-66,222),(.18,.32,-39,225),
                    (.025,.62,-13,228),(0,1.,0,231),(0,5.,0,237),
                    (.025,5.38,13,240),(.18,5.68,39,243),(.52,5.93,66,246),(.86,6.,90,248)]):
                    xz=path-offset*w
                    v=np.c_[xz[:,0]*s,np.full(len(path),y+d),xz[:,1]]
                    axis=np.radians(ang)
                    n=np.c_[s*rim[:,0]*np.cos(axis),np.full(len(path),np.sin(axis)),rim[:,1]*np.cos(axis)]
                    t=np.c_[U,U*0+row]
                    if i in (0,9):
                        p=np.vstack((v,[407*s,y+d,-247]))
                        tex=mid(EYE)+(np.vstack((xz,[407,-247]))-[409,-247])*[1.95,-1.95]
                        parts.append(surface(p,np.tile([0.,np.sign(ang),0.],(len(p),1)),tex,
                            np.c_[j,(j+1)%len(path),0*j+len(path)]))
                    if i:parts.append(strip(prev[loop],v[loop],pn[loop],n[loop],pt,t))
                    prev,pn,pt=v,n,t
                v,n,t,f=join(*parts)
                b.replace(hit[ids],(gltf(v),gltf(n),t,f),0)
        b.end()

def eyes(a):
    from quadrants import Batch
    # The original 32-course wire shows flats in the close pin camera.
    # Keep its smooth elliptic section, upgrading only that exposed loop.
    for key in ('BreakerPin_Front','BreakerPin_Rear'):
        b=Batch(a,(key,SHELL))
        idx,c,l,h=bodies(b.v,b.f)
        selected=(c==512)&(h[:,2]>25)
        assert selected.sum()==1
        angle=np.linspace(0.,2*np.pi,49)
        u,w=np.round(np.sin(angle),12),np.round(np.cos(angle),12)
        pieces=[]
        for j,beta in enumerate(np.linspace(0.,2*np.pi,13)):
            x=1.36*np.sin(beta) if 0<j<12 else 0.
            r=8.395-1.285*np.cos(beta)
            p=np.c_[u*0+x,r*u,15.5-r*w]
            n=unit(np.c_[u*0+x/1.36**2,-u*np.cos(beta)/1.285,w*np.cos(beta)/1.285])
            t=np.c_[880+32*j/12+u*0,232-208*angle/(2*np.pi)]
            if j:pieces.append(strip(v,p,m,n,uv,t))
            v,m,uv=p,n,t
        b.replace(selected[idx],join(*pieces),0)
        b.end()
