# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Sections in plan through the rolled crown. Uniform-area principal
axes of the actual reduced silvered faces, per the cockpit comparison."""
from sections50 import *
from scan49 import pieces

def widths(p):
    area=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)*.5
    f=area/area.sum()
    c=f@p.mean(1)
    r=p-c;s=r.sum(1)
    q=(r.transpose(0,2,1)@r+s[:,:,None]*s[:,None])/12.
    z,v=np.linalg.eigh(np.einsum('i,ijk->jk',f,q))
    axis=v[:,::-1].copy()
    axis[:,0]*=np.sign(axis[1,0])
    axis[:,2]*=np.sign(axis[2,2])
    x=r@axis
    proj=Stations(x,0)
    a,b=x[:,:,0].min(),x[:,:,0].max()
    sections=[a+5.,.5*(a+b),b-5.]
    w=np.array([np.ptp(proj(t)[:,:,0]) for t in sections])
    n=normalize(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))
    return dict(face_triangles=len(p),length_mm=round(float(b-a),4),area_mm2=round(float(area.sum()),4),
              widths_mm=w.round(4).tolist(),fraction_midwidth=(w[[0,2]]/w[1]).round(5).tolist(),
              principal_normal=axis[:,2].round(6).tolist(),mean_normal=normalize(f@n).round(6).tolist())

def common(s):
    a,b=[surface(s,'Canopy',[m])[0].reshape(-1,3) for m in (7,22)]
    q=np.array(sorted(set(map(tuple,a))&set(map(tuple,b))))*1000
    p=q[(q[:,2]>5750)&(q[:,2]<5980)&(q[:,1]>2118)]
    assert len(p)==51,(p.shape,p[:3])
    v=p[:,[0,2]]
    c=np.linalg.lstsq(np.c_[2*v,np.ones(len(p))],(v*v).sum(1),rcond=None)[0][:2]
    radii=np.linalg.norm(v-c,axis=1)
    step=np.diff(v,axis=0)
    a=np.arctan2(step[:,1],step[:,0])
    turns=np.rad2deg(np.diff(a))
    return dict(points_mm=p.round(5).tolist(),station_change_at_first_knot_mm=float(p[26,2]-p[25,2]),
        centre_turn_deg=float(turns[24]),max_turn_deg=float(abs(turns).max()),
        circle_radius_mm=float(radii.mean()),circle_centre_mm=c.tolist(),max_residual_mm=float(max(abs(radii-radii.mean()))))

def checkset(s):
    c=common(s)
    print('Crown',[(k,round(v,5)) for k,v in c.items() if type(v)==float])
    out=dict(crown=c)
    for hand in 'LR':
        n='Mirror_'+hand
        r=out[n]=widths(surface(s,n,[20])[0]*1000.)
        print(n,r)
    return out

def main():
    before=checkset(triangles(Read(previous)))
    after=checkset(triangles(Read(runtime)))
    assert abs(before['crown']['centre_turn_deg']-45.28)<.05
    assert abs(after['crown']['centre_turn_deg'])<1.5 and after['crown']['max_residual_mm']<.002
    ref=load(report/'C02-section.json')
    for name in ('Mirror_L','Mirror_R'):
        assert np.max(abs(np.sort(before[name]['widths_mm'])-np.sort(ref['exterior']['silver'][name]['widths_mm'])))<.015
        goal=np.sort(ref['cockpit']['silver'][name]['fraction_midwidth'])
        assert max(abs(goal-np.sort(after[name]['fraction_midwidth'])))<.04
    dump(scratch/'sight-sections.json',dict(parent=digest(previous),revision=digest(runtime),before=before,after=after,
        pilot_reference=ref['cockpit']['silver']))
if __name__=='__main__':main()

