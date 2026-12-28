# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Retain the F-2 print on the sloping land and finish the compass bowl."""
import numpy as np


def land(a,repack):
    # The two existing triangles of the .41 mm chamfer beside CABIN PRESS
    # originally had a solid finish. Continue the panel UV projection over
    # that narrow surface, including the left edge of the C of MAN COLD.
    src='Pilot_Panels','F2_Finishes'
    dst='Pilot_Panels','Console_Color_PBR'
    v,n,t,f=a.unpack(src)
    x,y,z=v.T
    bevel=(x>130.43)&(x<130.90)&(y<-419)&(y>-462)&(z<-681.8)&(z>-683)
    pick=bevel[f].all(1)
    assert pick.sum()==2
    ids,indices=np.unique(f[pick],return_inverse=True)
    repack(a,src,v,n,t,f,~pick)
    p,h,u,q=a.unpack(dst)
    seam=np.linalg.norm(v[ids,None,:]-p[None,:,:],axis=-1).argmin(1)
    assert np.allclose(p[seam,:2],v[ids,:2],atol=.001)
    # Append to the same engraved surface, without touching original samples.
    a.parts[dst]['extras']['source_runs'].append(['Console engraved faces',2])
    a.put(dst,np.vstack([p,v[ids]]),np.vstack([h,n[ids]]),np.vstack([u,u[seam]]),
          np.vstack([q,len(p)+indices.reshape(-1,3)]))


def join(run,p,h,u,q,v,n,t,f):
    run[1]+=len(f)
    return np.vstack([p,v]),np.vstack([h,n]),np.vstack([u,t]),np.vstack([q,len(p)+f])


def bowl(a):
    # Seat the cap at the eight existing vertices of the interior sleeve.
    # Its nearest point is >31 mm beyond the aft edge of the magnetic card.
    key='WindscreenBow_Front','E3_shell_Paint_PBR'
    v,n,t,f=a.unpack(key)
    m=(abs(v[:,2]+632)<.001)&(abs(np.linalg.norm(v[:,:2]-[124,65],axis=1)-27.875)<.01)
    rim=np.unique(v[m],axis=0)
    assert len(rim)==8,len(rim)
    x,y=(rim[:,:2]-[124,65]).T
    rim=rim[np.argsort(np.arctan2(y,x))]
    uv=[630,115]+(rim[:,:2]-[124,65])*[3,-3]
    faces=np.array([[0,j,j+1] for j in range(1,7)])
    run,=a.parts[key]['extras']['source_runs']
    a.put(key,*join(run,v,n,t,f,rim,np.tile([0.,0.,1.],(8,1)),uv,faces))


def apply(a,sheet,repack):
    land(a,repack)
    bowl(a)
