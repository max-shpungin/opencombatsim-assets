# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""E04. Sweep the exposed noses and restore tail chord. SI mm.
Anchor each end to the measured tip section. The hinge, shafts, stop
surfaces and aft edges remain on the released assembly.
"""
from hood52 import transfer
from cabin50 import *
import math

wing_tan=math.tan(math.radians(31.90))
tail_tan=(math.tan(math.radians(25.))+.0711744*.25)/.75

def insert(t,m,o,cut,d,margin):
    # Some long collapsed leads run directly to the end cap. Introduce
    # an explicit stop at the final original section, before the measured
    # cut. Retain the original rim, both faces and the terminal chord.
    p=t[:,:,:3]*1000+o
    marks=[]
    for ix in range(3):
        a,b=p[:,ix],p[:,(ix+1)%3]
        x,y=abs(a[:,0]),abs(b[:,0])
        f=(cut-x)/np.where(abs(y-x)>1.e-4,y-x,1.)
        ds=a[:,2]+f*(b[:,2]-a[:,2])
        ok=(f>.0001)&(f<.9999)&(abs(x-y)>200)&(ds<d+margin)&(ds>d-1.5)
        for r in np.flatnonzero(ok):marks.append((int(r),ix))
    if not marks:return t,m
    table={}
    for i,j in marks:table.setdefault(i,[]).append(j)
    out=[];ids=[]
    for i,r in enumerate(t):
        if i not in table:
            out.append(r);ids.append(m[i])
            continue
        def mid(i,j):
            a,b=r[i],r[j]
            x,y=abs(a[0]*1000+o[0]),abs(b[0]*1000+o[0])
            if x>y:a,b,x,y=b,a,y,x
            q=a+(b-a)*((cut-x)/(y-x))
            q[3:6]=normalize(q[None,3:6])[0]
            return q
        if len(table[i])==1:
            a=table[i][0];b=(a+1)%3;c=(b+1)%3
            q=mid(a,b)
            out.extend([[r[a],q,r[c]],[q,r[b],r[c]]]);ids.extend([m[i]]*2)
        else:
            assert len(table[i])==2
            c=next(j for j in range(3) if j not in table[i])
            a,b=(c+1)%3,(c+2)%3
            q,u=mid(a,b),mid(b,c)
            out.extend([[q,r[b],u],[r[a],q,r[c]],[q,u,r[c]]]);ids.extend([m[i]]*3)
    print('tip supports',len(out)-len(t))
    return np.array(out),np.array(ids,m.dtype)

def wing(x,y,d):
    # Both the fixed return and the moving inner end use the same
    # station transform across their lap. Preserve the hinge land.
    a=abs(x)
    w=np.clip(a,1441.,3857.)
    lead=np.interp(w,[1400.,2500.,3865.],[8160.,8760.,9511.7391])
    shift=9508.98551+(w-3860.)*wing_tan-lead
    gap=np.clip((a-1104.916)/295.084,0.,1.)
    start=np.interp(a,[1104.916,1400.,1427.7,1441.],[6551.792,8160.,8171.4,8182.3636])
    lead=np.where(a<1426.,start,lead)
    axis=8407.156+(w-1441.)*.516
    stop=axis-19.
    depth=ease((stop-d)/(stop-lead-17.5))
    return shift*gap*depth*(a<3856.99)

def tail(x,y,d):
    # Spread the extra chord forward of the unaltered torque tube.
    # The inboard half-section ends square at 750 mm.
    a=abs(x)
    w=np.clip(a,750.,2146.57)
    front=12240.+(w-750.)*(720./1405.)
    shift=12957.95035+(w-2151.)*tail_tan-front
    stop=np.minimum(12953.+(w-750.)*.419,13383.)
    return shift*ease((stop-d)/(stop-front-24.))*(a<2146.56)

def body(folder,h):
    # Match the inboard edge to the unchanged longitudinal body section,
    # retaining clearance to the aircraft along the entire growing chord.
    from surface import Surface
    t,m=read(folder,'Airframe')
    p=t[:,:,:3]
    s=-1 if h=='L' else 1
    ix=np.isin(m,[9,77])&(p[:,:,0].mean(1)*s>350)&(p[:,:,1].min(1)<1500)&(p[:,:,1].max(1)>1400)&(p[:,:,2].max(1)>11600)
    patch=Surface(p[ix],(1,2),s)
    axis=np.arange(11900.,13102.,2.)
    skin=patch.sample(np.c_[axis*0+1450.,axis])[:,0]
    assert np.isfinite(skin).all()
    return lambda d:np.interp(d,axis,skin)

def apply(folder):
    ob=Read()
    for h in 'LR':
        for n in ('WingBox_'+h,'LeadingEdgeFlap_'+h,'Stabilator_'+h):
            path=folder/(n+'.npz')
            with np.load(path) as a:t,m=a['r'],a['m']
            o=base+ob.tr(n)*1000.
            if n.startswith('LeadingEdgeFlap'):
                t,m=insert(t,m,o,3857.,9507.33,.52)
            if n.startswith('Stabilator'):
                t,m=insert(t,m,o,2146.57,12955.68,.82)
                p,k,d=transfer(t,m,tail,o,np.isin(m,[9,11])[:,None])
                # The pilot's pivot, horn and two bearing barrels stay put.
                # Use the local x clearance of the previous root section.
                side=body(folder,h)
                def edge(x,y,w):
                    a=w.copy()
                    for j in range(18):
                        u=tail(x,y,a)
                        a-=((a+u)-w)*.47
                    return (side(w)-side(a))*ease((750.-abs(x))/23.)
                _,move,step=transfer(t,m,edge,o,k,axis=0)
                mask=k&(m[:,None]==9)
                t[mask,6]+=.90*d[mask]/4096.
                t[mask,7]-=(1. if h=='R' else -1.)*.39*step[mask]/4096.
            else:
                if n.startswith('WingBox'):
                    from root52 import fit
                    t=fit(t,m,o)
                p,k,d=transfer(t,m,wing,o)
                mask=k&np.isin(m,[22,78,79])[:,None]
                # Hold the metric chart and route only the affected
                # lower returns around the fixed hardware and skirt.
                from under53 import develop
                t[mask,6]+=.85*d[mask]/4096.
                t[m==78,:,6:8]=develop(h,t[m==78,:,6:8],n.startswith('WingBox'))
                if n.startswith('WingBox'):
                    from intake54 import extend
                    t=extend(t,m,o)
            print(n,len(t),'travel',round(d.min(),2),round(d.max(),2))
            np.savez(path,r=t,m=m)
