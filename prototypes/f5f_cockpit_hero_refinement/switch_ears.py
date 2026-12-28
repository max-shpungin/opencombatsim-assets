# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""F-2 throttle group. Finish the stationary ears of the sight-cage key.

Use the existing inner seat and lever sweep. The six landmarks, hidden
root depth and 2.20 mm die stay fixed. Round only the exposed paint edges.
View 05 shows the key, the cross section of the ears is an inference.
All distances in local glTF millimetres.
"""
import numpy as np
from generate import unit
from quadrants import Batch,F


def profile(low,sign,rear):
    # Two tangential transitions. The top return inclines by 9 degrees.
    q=np.array([(61.7,-18.2),(61.7,-26.8),(62.27,-28.27),(63.7,-28.9),
                (74.50,-28.9),(75.66,-28.56),(76.30,-27.60),(77.8,-18.2)])
    d=unit(np.diff(q,axis=0))
    lines=d[:,[1,0]]*[1,-1]
    side=np.vstack((lines[0],unit(lines[:-1]+lines[1:]),lines[-1]))
    # Keep an unbroken inside land. Take 0.32 mm off the outside cheek.
    inner=low if sign>0 else low+2.2
    width=2.2
    stop=np.c_[np.full(len(q),inner),q]
    lip=stop+[sign*(width-.32),0,0]
    cap=stop+[sign*width,0,0]
    cap[:,1:]-=side*.32
    cap[[0,-1],2]=-18.2
    side3=np.c_[np.zeros(len(q)),side]
    along=np.r_[0,np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))]
    x=np.array([1.,0.,0.])*sign
    # Preserve a fine glint across the outer roll without a bright band
    # in the dark channel. A separate planar chart covers each cheek.
    pos=np.vstack((stop,lip,cap,stop,cap))
    normals=np.vstack((unit(side3-.18*x),unit(side3+.27*x),
                       unit(side3*.28+x),np.tile(-x,(8,1)),unit(side3*.15+x)))
    # Give each casting its own outer cheek. The inner flat and narrow
    # running edge have the same nominal paint but a softer relief.
    origin=np.array([768+96*rear,576])
    u=0 if sign<0 else 48
    coords=np.vstack([np.c_[np.full(len(q),s),8+along*2.2]
                      for s in (4.,9.,11.)])
    coord=origin+np.vstack((coords,[u+18,54]+(q-[61.7,-29])*[1.53,1.93],
                            [u+18,9]+(cap[:,1:]-[61.7,-29])*[1.53,2.26]))
    faces=[]
    for j in range(2):
        for i in range(7):
            k=j*8+i
            faces.extend(((k,k+1,k+8),(k+1,k+9,k+8)))
    # Keep the complete buried root open. Close both cheeks with a fan
    # aimed from the edge of the casting, including the new shoulders.
    for k in range(1,7):
        faces.extend(((24,24+k+1,24+k),(32,32+k,32+k+1)))
    f=np.array(faces)[:,::sign]
    p=pos[f]
    normal=unit(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))
    assert np.min((normal[:,None]*normals[f]).sum(2))>.21
    uv=coord[f].astype('float16').astype(float)
    det=np.linalg.det(np.diff(uv,axis=1))
    full=np.linalg.det(np.diff(coord[f],axis=1))
    assert np.min(abs(det))>.15 and (det*full>0).all(),det[28:]
    return pos,normals,coord,f


def paint(a,sheet):
    from consolework import coat
    from tread import field,bell
    from patina import vacant
    vacant(a,F,768,576,192,84)
    y,x=np.indices((84,192))
    grain=field(x,y,5.5,1557)
    touch=bell((y-14)/10.)*bell(((x%48)-31)/9.)
    edge=bell(((x%96)-10)/2.)*bell((y-36)/17.)
    root=np.clip((y-24)*.081,0,1)*np.clip((47-y)/5.,0,1)*(x%48>15)
    rub=touch+.72*edge
    shade=np.rint(.7*grain+rub-1.8*root)*3
    coat(a,sheet,(768,576),np.array([152,151,140])+shade[:,:,None],
         135-21*rub+5*grain,34+9*rub,255-17*root,.018*grain)


def apply(a,sheet,repack):
    paint(a,sheet)
    for prefix in ('','Rear_'):
        part=Batch(a,(prefix+'ThrottleLever_R',F))
        for low,sign in ((9.7,-1),(18.7,1)):
            x,y,z=part.v.T
            region=(x>=low-.005)&(x<=low+2.205)&(y>=61.69)&(y<=77.81)&(z>=-28.91)&(z<=-18.19)
            cut=region[part.f].all(1)
            assert cut.sum()==18
            mesh=profile(low,sign,bool(prefix))
            for bound in (np.min,np.max):
                assert np.allclose(bound(part.v[part.f[cut]],axis=(0,1)),bound(mesh[0],axis=0),atol=.001)
            part.replace(cut,mesh,0)
        part.end()
