# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""IHQ exterior conversion on the authenticated P-12d loft and installation.

Distances here are metres aft of the v10 reference plane. Work with lengths
in inches for the configuration delta. The aircraft origin stays in place.
"""
import math
from scan49 import *
from scipy.interpolate import PchipInterpolator
from lathe49 import Turn
import rim49
inch=.0254
apex=.590
flange=1.800
origin=7.3405
delta=9*inch
ferrule=.0154
exit_plane=(48*12+2)*inch
length=(47*12+5)*inch

def probe(ob,x,m):
    # Retain the head, bore and plain shaft. Match the two rings at
    # the rear of the sleeve to the thinner tip cross section. Take
    # the full 9 inches out of the one plain span between the shoulders.
    rows,k=get(ob,'Fittings')
    arm=rows[rows[:,:,2].max(1)+origin<.63,:,:3].reshape(-1,3)
    section=np.unique(np.round(np.column_stack((arm[:,2]+origin,np.hypot(arm[:,0],arm[:,1]-1.2))),5),axis=0)
    assert len(section)==12
    p=section[[2,3,0,1,4,5,6,7,8,9,10]].copy()
    assert np.allclose(p[5:7,0],[.104,.465]) and np.allclose(p[-1],[apex,.021])
    p[:6,0]+=delta
    p[-2:,1]=[.0148,ferrule]
    z=Turn(np.array([0.,1.2,-origin]),np.array([0.,0.,1.]),np.array([1.,0.,0.]),p,None,None,False,16)
    bands=[(i,np.array([.5,.5])) for i in [13,13,6,6,6,6,6,12,6,43]]
    part,mat=z.surface(p[1:],16,bands[1:],False,(bands[0],None))
    use=x[:,:,2].min(1)+origin>.63
    return np.vstack([x[use],part]),np.r_[m[use],mat]

# B29 family. Dimensionless station ordinates follow NASA CR-158936 Fig 91.
# Match the forebody join and probe boss of this E. AFFDL-TR-78-94 Fig 56
# gives the plan fillet and initial shoulder sweep. The ellipse flattens
# toward its thin lateral edge, fairing out completely at the aft interface.
stations=np.array([0,.00085,.002,.005,.009,.015,.023,.035,.050,.072,.098,.13,.17,
                   .23,.31,.405,.532,.672,.823,.928,1.])
counts=[16,16,16,16,16,20,20,20,24,24,24,28,28,32,36,40,44,48,56,64,96]
def forward_width(t):
    # A round plan-view cap, faired continuously into the B29 shoulder.
    # The seat of the ferrule trims the radius before it meets the axis.
    def cap(q):
        return np.sqrt(.021**2-(.021**2-ferrule**2)*max(0.,1.-q/.012)**2+.148**2*(-np.expm1(-q/.061)))+.045*(-np.expm1(-q/.31))
    return cap(t)+(.295-cap(1.))*t
shoulder=.3127
join_slope=(.364-shoulder)/.4
breakpoint=.098
def width(t):
    # Retain Max's broad forward end. Approach one common straight
    # generator on both sides of the gray-to-gray interface.
    if t<=breakpoint:return forward_width(t)
    w0=forward_width(breakpoint)
    m0=(forward_width(breakpoint+.00001)-forward_width(breakpoint-.00001))/.00002
    m1=join_slope*(flange-apex)
    extra=shoulder-w0-m1*(1-breakpoint)
    scale=extra/(m0-m1)
    return w0+m1*(t-breakpoint)+extra*(-np.expm1(-(t-breakpoint)/scale))
def blend_collar(x,m):
    # Offset the skin laterally, all axial and vertical stations unchanged.
    # Fade fully out before the gun installation and the moving surround.
    # Transform the master normals with the inverse transpose of the warp.
    s=PchipInterpolator([1.8,1.85,1.86,1.885,2.0425,2.2,2.385333],
               [.295,.30517516,.30716658,.31207794,.34055728,.364,.38702])
    d=x[:,:,2]+origin
    mask=(d>1.79999)&(d<2.199999)&np.isin(m[:,None],[9,77])
    v=x[mask].copy()
    t=np.clip(d[mask],1.8,2.2)
    g=(shoulder+join_slope*(t-1.8))/s(t)
    dg=(join_slope-g*s(t,1))/s(t)
    v[:,3]/=g
    v[:,5]-=dg*v[:,0]*v[:,3]
    v[:,3:6]=normalize(v[:,3:6])
    v[:,0]*=g
    x[mask]=v
    return x
def surface(t,a):
    # Use corresponding tangent planes instead of polar angles for the
    # transition from the flat leading cap to the aft ellipse. Each convex
    # section is a weighted sum of the two supporting ellipses. This keeps
    # the shoulder from dipping inward under an oblique moving highlight.
    c=np.cos(a);s=np.sin(a)
    w=width(t)
    major=max(w-shoulder*t,0.)
    minor=.021*(1.-t)-(.021-ferrule)*max(0.,1.-t/.147)**2.28
    main=shoulder*t
    # The v10 gun deck rises 1:5, with a 0.0569 slope under the seat.
    # Land on both tangents. Over the cap, hold the crown further out
    # than a chord from the probe boss to the flange. The chin rolls off
    # more gradually and flattens toward the underside of the gun bay.
    crown=.027*((1.-t)-(1.-t)**3)
    chin=.036*t*(1.-t)+.00803*t*(1.-t**8)
    depth=.24*t+(crown+chin)*.5
    # Solve for the common support angle. Redistribute actual vertices by
    # quarter phase so a tight radius cannot absorb all the tessellation.
    goal=w*abs(c)
    start=np.zeros_like(a)
    stop=np.full_like(a,math.pi/2)
    def offset(u,v,x,y):
        d=np.maximum(np.hypot(u*x,v*y),1.e-14)
        return u*u*x/d,v*v*y/d
    for _ in range(40):
        phase=(start+stop)*.5
        u,v=np.cos(phase),np.sin(phase)
        x,y=offset(main,depth,u,v)
        X,Y=offset(major,minor,u,v)
        ok=(x+X)>goal
        start=np.where(ok,phase,start)
        stop=np.where(ok,stop,phase)
    h=(y+Y)*np.sign(s)
    h=np.where(abs(s)<1e-10,0.,h)
    h=rim49.edge_turn(t,w,c,h)
    edge=.05*t+(crown-chin)*.5
    return np.column_stack((w*c,1.2+edge+h,np.broadcast_to(apex-origin+(flange-apex)*t,a.shape)))
def tangent(t,a):
    da=.00002;dt=.000001
    left=max(0.,t-dt);right=min(1.,t+dt)
    along=surface(right,a)-surface(left,a)
    around=surface(t,a+da)-surface(t,a-da)
    return normalize(np.cross(around,along))
def join(a,b,u,v):
    # Zip corresponding arcs without T junctions, including the nonuniform
    # final ring. Follow the closest available angular edge at each step.
    i=j=0
    while i<len(a)-1 or j<len(b)-1:
        if j+1==len(b) or (i+1<len(a) and u[i]+u[i+1]<=v[j]+v[j+1]):
            yield [a[i],a[i+1],b[j]]
            i+=1
        else:
            yield [a[i],b[j+1],b[j]]
            j+=1

def radome(x,m):
    x=blend_collar(x,m)
    old=x[m==14]
    sel=old[:,:,2]+origin>flange-.00001
    rim=np.unique(old[sel][:,:3],axis=0)
    assert len(rim)==96
    rim[:,0]*=shoulder/.295
    angle=np.arctan2((rim[:,1]-1.25)/.24,rim[:,0]/shoulder)%(2*np.pi)
    indices=np.argsort(angle)
    if angle[indices[-1]]>math.tau-.01:indices=np.roll(indices,1)
    rim=rim[indices]; angle=angle[indices]
    split=np.argmin(abs(angle-np.pi))
    assert split>35 and split<61
    angle[0]=0;angle[split]=np.pi
    rings=[]
    for k,(f,n) in enumerate(zip(stations,counts)):
        a=np.arange(n)*(math.tau/n) if k<len(stations)-1 else angle
        a=rim49.phase(f,width(f),a)
        r=np.zeros((len(a),12))
        r[:,:3]=surface(f,a) if f<1 else rim
        r[:,3:6]=tangent(f,a)
        r[:,6]=(2112+1920*f)/4096
        if f==0:r[:,:3]=np.column_stack((ferrule*np.cos(a),1.2+ferrule*np.sin(a),np.full(n,apex-origin)))
        rings.append((np.r_[a,math.tau],np.vstack([r,r[0]]),n//2 if f<1 else split))
    tri=[]
    for side in [0,1]:
        prev=None
        for a,r,i in rings:
            s=slice(i,None) if side else slice(None,i+1)
            row=r[s].copy();phase=a[s]
            row[:,7]=(60+side*1024+904*(phase/np.pi-side))/4096
            if prev is not None:tri.extend(join(prev,row,theta,phase))
            prev,theta=row,phase
    tri=np.array(tri)
    norm=normalize(np.cross(tri[:,1,:3]-tri[:,0,:3],tri[:,2,:3]-tri[:,0,:3]))
    dots=(tri[:,:,3:6]*norm[:,None]).sum(2)
    assert dots.min()>.65,dots.min()
    return np.vstack([x[m!=14],tri]),np.r_[m[m!=14],np.full(len(tri),14,dtype=np.int32)]

def laminate(im,k):
    # The cold console has no mapped faces in this exterior. The empty
    # quadrant carries the matte dielectric and a pair of thin diverter strips.
    # The rest of the 4K page stays on the original seat and cockpit charts.
    from coat49 import noise,ramp,byte
    from PIL import Image
    from scipy.ndimage import gaussian_filter
    y,x=np.mgrid[:2048,:2048].astype('f')+.5
    t=(x-64)/1920
    a=(y-60)/904
    tip=ramp(t,.18,.00)
    trail=noise(960,19,58,(2048,2048))
    streak=noise(617,27,204,(2048,2048))
    sub=noise(833,810,980,(2048,2048))
    cloud=noise(214,8,14,(2048,2048))
    arc=np.minimum(abs(a-.246),abs(a-.754))
    # Cap and reduce the conductor as it approaches the forward end.
    width=3.55+1.65*(1.-t)
    dist=np.hypot(arc*904,np.maximum(0,(.476-t)*1920))
    strip=ramp(dist,width+.82,width-1.)
    line=ramp(dist,width+2.85,width-1.8)
    lip=np.exp(-((x-1979.2)/1.68)**2)
    step=ramp(x,1979,1983)
    edge=np.exp(-((x-1974.5)/2.5)**2)
    cut=((y%1024)-60)/904
    seam_dist=np.minimum(abs(cut-1.),abs(cut))
    seam=ramp(seam_dist,.036,.003)
    # Reduce directional grain toward the very small forward circumference.
    # Hold the average lift but avoid converging UV streaks at the boss.
    fade=.09+.91*ramp(t,.018,.215)
    cloud*=fade
    trail*=fade
    streak*=fade
    cloud*=1-seam
    trail*=1-seam
    streak*=1-seam
    join=ramp(seam_dist,.023,.001)
    if k=='C':
        v=3.1*cloud+1.29*trail+.62*streak+.56*sub+tip*(9+3*trail)
        v+=join*(2.5+.55*sub)+3*edge-16*lip-(line-strip)*18
        c=np.array([82.,89.,98.])[None,None,:]+v[:,:,None]
        c+=strip[:,:,None]*np.array([58.,53.,44.])
        c=c*(1-step[:,:,None])+[38,41,43]*step[:,:,None]
    elif k=='M':
        c=np.stack([251-81*lip-29*step-19*(line-strip),
                    115+6.7*cloud+2*trail+3*sub+1.5*streak+tip*16+21*step-30*strip-4*join,
                    6+strip*121+tip*6],axis=2)
    else:
        z=.17*strip+.33*line-1.38*lip+.17*edge+.002*sub
        dy,dx=np.gradient(gaussian_filter(z,.92))
        c=(normalize(np.stack([-dx,dy,np.ones_like(dx)],axis=2))+1)*127.5
    span=im.width//2
    im.paste(Image.fromarray(byte(c)).resize((span,span),Image.Resampling.LANCZOS),(span,0))
    return im






def fold(ob,n,t,m):
    # P-12d v8/hot_section.py defines the outer leaf end by -6 mm*k^4.
    # Its 5 angular samples jump straight from k=-.84 to .43. Include
    # the missing apex of that existing curve at the nominal exit plane
    # (48 ft 2 in in the unshortened datum). No offsets to the pivot,
    # hinge, overlap, existing stations or nozzle actuation.
    i=int(n.rsplit('_',1)[1])
    if i%2:return t,m
    a=math.tau*i/32.
    u=np.array([math.cos(a),math.sin(a)])
    z=exit_plane-origin-ob.tr(n)[2]
    left=np.abs(t[:,:,2]-.270013)<.00001
    right=np.abs(t[:,:,2]-.272795)<.00001
    spans=left.any(1)&right.any(1)
    fold=spans&(left|right).all(1)
    assert spans.sum()==4 and fold.sum()==2 and np.all(m[spans]==16)
    def midpoint(a,b,end=False):
        if a[2]>b[2]:a,b=b,a
        v=a+(b-a)*(.84/1.27)
        outer=(a[:2]@u)>.011
        assert ((b[:2]@u)>.011)==outer
        v[:2]=u*(.016 if outer else .008)
        v[2]=z
        v[3:6]=[0,0,1.] if end else normalize(v[3:6])
        return v
    result=[]
    for f,pick in zip(t[spans&~fold],(left|right)[spans&~fold]):
        k=np.flatnonzero(~pick)[0]
        c,a,b=np.roll(f,-k,axis=0)
        half=midpoint(a,b)
        result.extend([[c,a,half],[c,half,b]])
    def pair(which):
        pts=t[fold[:,None]&which]
        return pts[np.argmax(pts[:,:2]@u)],pts[np.argmin(pts[:,:2]@u)]
    l0,l1=pair(left)
    r0,r1=pair(right)
    m0,m1=midpoint(l0,r0,True),midpoint(l1,r1,True)
    for a,b,c,d in [(l0,m0,m1,l1),(m0,r0,r1,m1)]:
        result.extend([[a,b,c],[a,c,d]])
    f=np.array(result)
    normals=normalize(np.cross(f[:,1,:3]-f[:,0,:3],f[:,2,:3]-f[:,0,:3]))
    assert ((normals[:,None]*f[:,:,3:6]).sum(2)>.48).all(),n
    return np.vstack([t[~spans],f]),np.r_[m[~spans],np.full(8,16,np.int32)]





