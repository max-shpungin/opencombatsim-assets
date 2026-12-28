# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Inside surface of the F-2 wet magnetic compass.

Work after the general casting pass. Rejoin the two existing octagons in
the same order as bowl_lining() in f5e_cockpit/tub_canopy_pedals.py. A
one-sided bowl needs inward faces from every angle, including across the
two broad facets beside the card. The outside shell and card stay fixed.
"""
import numpy as np

BOW='WindscreenBow_Front','E3_shell_Paint_PBR'
CARD='Dial_MagneticCompass',BOW[1]
CENTER=np.array([124.,65.,-575.5])
ANGLES=np.array([-1,0,1,4,7,8,9,12,15])*np.pi/8
UNIT=np.c_[np.cos(ANGLES),np.sin(ANGLES)]


def surfaces(a):
    v,n,t,f=a.unpack(BOW)
    p=v-CENTER
    r=np.linalg.norm(p[:,:2],axis=1)
    front=(abs(r-28.34)<.001)&(abs(p[:,2]-5.3)<.001)
    back=(abs(r-27.875)<.001)&(abs(p[:,2]+56.5)<.001)
    walls=(front|back)[f].all(1)&(np.ptp(p[f,2],axis=1)>61.)
    cap=back[f].all(1)
    return (v,n,t,f),front,back,walls,cap


def apply(a,sheet,repack):
    (v,n,t,f),near,far,walls,cap=surfaces(a)
    assert cap.sum()==6 and 12<=walls.sum()<=16
    # Reuse the exported corners, including the rear seat shared with the
    # six triangles of the closing disk. The duplicated seam is UV only.
    def profile(selection,r):
        ring=v[selection]
        d=np.linalg.norm((ring-CENTER)[None,:,:2]-UNIT[:,None,:]*r,axis=2)
        assert d.min(1).max()<.0002
        return ring[d.argmin(1)]
    p=np.vstack([profile(near,28.34),profile(far,27.875)])
    shade=np.c_[-UNIT,np.full(9,(28.34-27.875)/61.8)]
    shade/=np.linalg.norm(shade,axis=1)[:,None]
    uv=np.array([[1545.+29.75*j,y] for y in (247.,9.) for j in range(9)])
    i=np.arange(8)
    g=np.vstack([np.c_[i,i+1,i+9],np.c_[i+1,i+10,i+9]])
    row,=a.parts[BOW]['extras']['source_runs']
    repack(a,BOW,np.vstack([v,p]),np.vstack([n,shade,shade]),np.vstack([t,uv]),
           f,~walls,(row[0],g+len(v)))


def verify(a):
    (v,n,_,f),front,back,walls,cap=surfaces(a)
    assert (walls.sum(),cap.sum())==(16,6)
    faces=f[walls|cap]
    p=v[faces]-CENTER
    # Weld the chart boundary only for this incidence check. Every
    # internal edge must occur once in each direction. The opening is
    # confined to the original forward ring at z = 5.3 mm.
    pts,ids=np.unique(p.reshape(-1,3),axis=0,return_inverse=True)
    assert len(pts)==16
    ids=ids.reshape(-1,3)
    from collections import Counter
    edge=Counter(zip(ids.ravel(),np.roll(ids,-1,axis=1).ravel()))
    assert all(count==1 for count in edge.values())
    rim=[(i,j) for (i,j) in edge if (j,i) not in edge]
    assert len(rim)==8 and len(set(i for i,j in rim))==8
    assert np.all(abs(pts[np.array(rim),2]-5.3)<.001)
    u=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
    u/=np.linalg.norm(u,axis=1)[:,None]
    dot=np.einsum('ij,ikj->ik',u,n[faces]).min()
    assert dot>.82
    # Card rotates about local Y. Maximize the outward projection of
    # each card vertex over all angles, then take the support of the
    # entire rotating card against each inward-facing plane.
    q=a.unpack(CARD)[0]
    radius=np.hypot(q[:,0],q[:,2])
    support=np.max(np.hypot(u[:,0],u[:,2])[:,None]*radius[None,:]
                   -u[:,1,None]*q[None,:,1],axis=1)
    gap=np.einsum('ij,ij->i',u,-p[:,0])-support
    assert gap.min()>2.88
    return dict(wall_triangles=int(walls.sum()),back_triangles=int(cap.sum()),
                aperture_edges=len(rim),least_normal_cosine=round(float(dot),6),
                card_radius_mm=round(float(max(radius)),5),
                clearance_full_turn_mm=round(float(min(gap)),5))
