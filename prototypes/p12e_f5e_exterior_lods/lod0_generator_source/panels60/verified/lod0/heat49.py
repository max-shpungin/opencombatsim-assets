# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Re-derive the ceramic liner, journals and telescoping feather drives.

The two visible eyes carry the pin end. Their outer cheeks have 0.05 mm
clearance to the mounting tabs. Remove only concealed journals inside the
casing. Preserve the exit returns and full circumference of the sliding race.
"""
from lathe49 import *
def ceramic(t):
    # Remap the nine repeated ceramic courses as a generator with the
    # same polar phase, repeat count, axial coordinates and normal chart.
    z=t[:,:,2];front=z.min();back=z.max()
    center=t[:,:,:3].mean((0,1))[:2]
    # Section 0 is at the aft lip, polar seam on the first tile.
    u=normalize(t[0,0,:2]-center)
    v=np.array([-u[1],u[0]])
    phase=np.arange(33)[:,None]*math.tau/32
    ray=u*np.cos(phase)+v*np.sin(phase)
    if (t[0,1,:2]-center)@v<0:ray=ray[::-1]
    ray[-1]=ray[0]
    points=[]
    for a,rad in [(back,.183),(back-.05,.185),(front+.312,.185),(front,.182)]:
        r=np.zeros((33,12));r[:,:2]=center+ray*rad;r[:,2]=a;r[:,3:5]=-ray
        r[:,6]=(2018-1994*(back-a)/(back-front))/2048
        points.append(r)
    out=[]
    for first,last in zip(points,points[1:]):
        for q in range(32):
            lo=(535+80*(q%4))/2048
            hi=lo+80/2048
            a,b=first[q:q+2].copy();c,d=last[q:q+2].copy()
            a[7]=c[7]=lo;b[7]=d[7]=hi
            out.extend([[a,b,d],[d,c,a]])
    r=np.array(out)
    if np.cross(r[0,1,:3]-r[0,0,:3],r[0,2,:3]-r[0,0,:3])@r[0,0,3:6]<0:r=r[:,::-1]
    return r,np.full(len(r),16,np.int32)
def cut(key,t,m,simplify):
    if key in ('PetalJack','PetalRod'):
        z=lathe_fit(t,m)
        if len(t)==216:
            finish=(68,np.array([0.,0.]));face=(69,np.array([0.,0.]))
            p=np.array([[-.00405,z.rmax],[.00405,z.rmax]])
            return z.surface(p,5,[face],False,[finish,finish],.24)
        if key=='PetalJack':
            p=z.p[[0,5,6,7]].copy();p[:2,1]=.00305;p[2:,1]=.00233
            return z.surface(p,5,[z.run[1],z.run[5],z.run[6]],False,bead=.14)
        p=z.p[[0,1,4]].copy()
        return z.surface(p,5,[z.run[0],z.run[-1]],False)
    if key=='J85_Feather':
        if len(t)==12:return t,m
        if len(t)==106:
            # Keep the attachment courses, the two arcs at the turn,
            # and a radial sample across the preceding outside course.
            q=np.unique(t[abs(t[:,:,2]-.267)<1.e-5][:,:2],axis=0)
            u=normalize(q.mean(0))
            def rim(p):
                return (p[:,2]>.264)|((abs(p[:,2]-.250)<1.e-5)&((p[:,:2]@u)>.01201))
            return simplify(t,m,62,rim,seam=.0003)
        if len(t)==76:
            return simplify(t,m,40,lambda p:(p[:,2]>.268)|(p[:,2]<.007),seam=.00026)
        return t[:0],m[:0]
    if len(t)==1792:return ceramic(t)
    if len(t)==1440:
        z=lathe_fit(t,m)
        return z.sample(40,[0,2,3,4,5,6,9,10,11,12,13,14,15],.08)
    if len(t)==600:
        # Keep the colored rings concentric all the way down the spinner.
        def compass(p):
            x,y,_=p.T-(np.mean(p,0)[:,None])
            ang=np.arctan2(y,x)
            return (np.hypot(x,y)<.001)|(np.cos(ang*10)>.995)
        return simplify(t,m,172,compass)
    if len(t)==432:
        z=lathe_fit(t,m)
        return z.surface(z.p[1:6],(20 if z.rmax<.10 else 24 if z.rmax<.15 else 28),z.run[1:5],False)
    if len(t)==20 and 68 in m:
        return simplify(t,m,12)
    if len(t)==2:return t,m
    if len(t)==14:return t,m
    if len(t)==10 and 71 in m:return t,m
    if len(t)==12:return t,m
    return t[:0],m[:0]




