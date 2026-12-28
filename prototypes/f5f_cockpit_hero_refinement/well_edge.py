# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Pilot LG DOWN pressing. Inferred draw and rolled lip in local mm.
Owner 26 locates the cutout. Its two jambs and screw seat stay registered.
"""
import numpy as np
from quadrants import Batch,F
from structure import gltf,rfu,unit
from sill_fit import Station,surface,ears


def pan(st):
    b=st.b
    p=st.v*[-1,1,1]
    region=st.match(-1,435,448.5,565,685,-477,-307)
    floor=region & (abs(p[b.f,2]+477)<.001).all(1)
    assert floor.sum()==6
    # Each group is the aft half, from the liner around the jamb to the
    # back wall, followed by the tangent at the foot of the rolled face.
    def contour(q):
        a=np.array(q,float)
        b=a[[3,2,1,0,4]].copy()
        b[:,1]=1252-b[:,1]
        return np.vstack((a[:4],b,a[-1:]))
    seam=contour([(435,569,-477),(437.1,573.8,-474.5),(446.6,581.8,-473.6),
                  (448.5,586.8,-473.6),(435,575,-479.35)])
    seam[4:7,1]=[664.05,669.05,677.54]
    control=contour([(435,575,-477),(437.1,574.5,-477),(446.6,583,-477),
                     (448.5,588,-477),(435,581,-477)])
    land=contour([(437.7,582.75,-477),(440.35,583.75,-477),(444.15,588.15,-477),
                  (445.1,593,-477),(437.35,589,-477)])
    # Lift the lower edge of the existing draw for a tangent return.
    # Its outermost two vertices still meet the original liner opening.
    ends=np.unique(b.f[region&~floor])
    n=np.tile([-1.,0,0],(10,1))
    for i in range(8):
        j,=ends[(abs(p[ends,2]+477)<.001)&(abs(p[ends,0]-seam[i,0])<.001)&
                ((p[ends,1]<626)==(i<4))]
        n[i]=rfu(b.n[j:j+1])[0]*[-1,1,1]
        b.t[j]+=(seam[i,1:]-p[j,1:])*[1.06,-1]
        b.v[j]=gltf((seam[i]*[-1,1,1])[None])[0]
    # Unfold each end on the well enamel. The flat itself stays affine.
    flat=land[:,[1,0]]
    outside=contour([(434,569,0),(439,573,0),(447,581,0),
                     (450,586,0),(432,575,0)])[:,[1,0]]
    points=[]
    normals=[]
    uv=[]
    faces=[]
    i=np.arange(10)
    j=(i+1)%10
    for k in range(4):
        s=k/3.
        points.append((1-s)**2*seam+2*s*(1-s)*control+s*s*land)
        normals.append(unit((1-s)*n+s*np.array([0,0,1.])))
        uv.append([1416,121]+((1-s)*outside+s*flat-[569,435])*[.84,3.])
        if k:
            faces.extend((np.c_[i,j,i+10],np.c_[i+10,j,j+10]))
            i+=10
            j+=10
    faces.append(30+ears(flat))
    patch=surface(np.vstack(points),np.vstack(normals),np.vstack(uv),np.vstack(faces))
    st.fit(floor,patch,-1)
    return seam[[0,9,8,7]]


def apply(a,sheet,repack):
    st=Station(a,'CockpitTub_Front')
    edge=pan(st)
    # Continue the original planar projection up to the two runouts.
    b=Batch(a,('Pilot_Panels',F))
    p=rfu(b.v)
    x,y,z=p.T
    face=((abs(x+435)<.001)&(y>568.99)&(y<683.01)&(z>-511.01)&(z<-476.99))[b.f].all(1)
    assert face.sum()==2
    v=np.vstack((edge,[[435,683,-511],[435,569,-511]]))
    t=[171.77,1149.37]-(v[:,1:]-[683,-477])*.81
    n=np.tile([1.,0,0],(6,1))
    b.replace(face,surface(gltf(v*[-1,1,1]),n,t,ears(t)),'FS_36231_DARK_GULL_GRAY')
    b.end()
    # Develop the two long seam folds by actual bend length, avoiding
    # vertical streaks from stretching a square over the narrow return.
    for bounds,path in [((435,432.3,-214,689,-509.6,-504.7),
                         [(435,-509.6),(432.3,-509.6),(432.8,-506.6),(435,-504.7)]),
                        ((448.5,429.1,-358,695,-516.3,-511),
                         [(448.5,-511),(429.48,-511),(429.11,-511.6),(429.1,-514.1),(434,-516.3)])]:
        ids=np.unique(st.b.f[st.match(-1,*bounds)])
        v=st.v[ids]*[-1,1,1]
        d=np.linalg.norm(v[:,None,[0,2]]-np.array(path)[None],axis=2)
        assert d.min(1).max()<.001
        arc=np.r_[0,np.linalg.norm(np.diff(path,axis=0),axis=1).cumsum()]
        st.b.t[ids]=np.c_[1920+.2*(v[:,1]-170),94+.28*arc[d.argmin(1)]]
    st.b.end()
