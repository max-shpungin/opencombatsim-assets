# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Test the four faces meeting the inner two-millimetre roll of each intake.
The UE render-buffer readback is a separate check on the imported section.
"""
from verify49 import *
def run():
    b=Read(runtime)
    p=b.mesh['Shell_fixed']['primitives']
    k=next(x for x in p if b.d['materials'][x['material']]['name']=='IHQ_Starboard')
    f=b.arr(k['indices']).reshape(-1,3)
    def get(n):return b.arr(k['attributes'][n])[f].astype(float)
    x,n,uv,t=get('POSITION'),get('NORMAL'),get('TEXCOORD_0'),get('TANGENT')
    u=x.copy()*1000.
    u[:,:,2]+=7340.5
    fn=normalize(np.cross(x[:,1]-x[:,0],x[:,2]-x[:,0]))
    out={'sha256':digest(runtime)}
    for tag,sign in [('L',-1.),('R',1.)]:
        touch=(abs(u[:,:,0]*sign-506.4914)<.002)&(abs(u[:,:,2]-6393.336)<.002)
        fan=touch.any(1)&((u[:,:,2]<6227).sum(1)==2)
        assert fan.sum()==4
        sel=fan[:,None]&touch
        align=np.sum(n[sel]*fn[fan],axis=1)
        worst=float(align.min())
        ortho=float(np.abs((n[sel]*t[sel,:3]).sum(1)).max())
        lengths=np.linalg.norm(t[sel,:3],axis=1)
        out[tag]=dict(uv=uv[sel].tolist(),normals=n[sel].tolist(),face_alignment=align.tolist(),
                        tangent_lengths=lengths.tolist(),max_abs_normal_dot_tangent=ortho)
        assert worst>.95 and ortho<1.e-5 and np.max(abs(lengths-1.))<1.e-5
        print(tag,'short rolled edges',len(align),'minimum normal agreement',worst)
    dump(scratch/'lip-tangent.json',out)
if __name__=='__main__':run()
