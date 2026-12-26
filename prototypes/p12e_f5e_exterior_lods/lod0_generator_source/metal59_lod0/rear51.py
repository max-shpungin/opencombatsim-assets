# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""D03, D04. Closed parts in installed coordinates, using exported accessors only."""
from register50 import *
from sight50 import common
from scipy.spatial import cKDTree
from surface import Surface
from course51 import distance

def shared(s,n,k):
    a,b=[surface(s,n,[i])[0].reshape(-1,3) for i in (7,k)]
    return np.array(sorted(set(map(tuple,a))&set(map(tuple,b))))*1000.

def extent(p):
    return [round(float(f(p)),5) for f in (np.min,np.max)]

def signed(edge):
    result={}
    assert edge.shape==(51,3)
    assert np.all(np.diff(edge[:,0])>0)
    for h,sgn in [('L',1),('R',-1)]:
        p=edge[::sgn][:26]
        steps=np.diff(p[:,2])
        result[h]=dict(centre_minus_start_mm=float(p[-1,2]-p[0,2]),
            signed_increments_mm=steps.round(6).tolist(),forward_segments=int(np.sum(steps<-.0005)))
    for label,axis in [('plan',2),('section',1)]:
        delta=np.diff(edge[:,[0,axis]],axis=0)
        angle=np.degrees(np.arctan2(delta[:,1],delta[:,0]))
        changes=np.diff(angle)
        result[label]=dict(centre_turn_deg=float(changes[24]),peak_turn_deg=float(abs(changes).max()),
                           neighbour_turn_deg=changes[[23,25]].tolist())
    result['coordinates_mm']=edge.round(5).tolist()
    return result

def crown(s):
    c=common(s)
    p=np.array(c['points_mm'])
    rec=dict(exposed=signed(p),radial_error_mm=c['max_residual_mm'])
    for name,k in [('paint_land',22),('roll',7),('liner',2)]:
        v=np.unique(surface(s,'Canopy',[k])[0].reshape(-1,3),axis=0)*1000
        d,i=cKDTree(v).query(p,k=2)
        near=v[i[:,int(k!=2)]]
        rec[name]=signed(near)
        rec[name]['distance_from_exposed_mm']=extent(np.linalg.norm(p-near,axis=1))
    for key in ['exposed','paint_land','roll','liner']:
        for hand in ('L','R'):
            a=rec[key][hand]
            assert a['centre_minus_start_mm']>=0 and a['forward_segments']==0
        assert abs(rec[key]['plan']['centre_turn_deg'])<1.
    return rec

def heel(s,hand,sign,k):
    outer=shared(s,'Canopy',22);body=shared(s,'Airframe',k)
    q=outer[(sign*outer[:,0]>432)&(outer[:,1]>2078)&(outer[:,1]<2132)&(outer[:,2]>5850)&(outer[:,2]<5933)]
    q=q[q[:,1].argsort()]
    assert len(q)>=8 and np.diff(q[:,2]).min()>0
    rec={'rise_from_window_radius_mm':q.round(5).tolist()}
    curves=[]
    for name,p in [('fixed',body),('moving',outer)]:
        p=p[(p[:,2]>5860)&(p[:,2]<6180)&(p[:,0]*sign>370)&(p[:,1]>2015)&(p[:,1]<2252)]
        p=p[(p[:,1]<2052)|(p[:,2]>5970)]
        # At the heel a narrow inboard wall of the turned lip shares
        # the same station. Read only the outermost sheet at each cut.
        arr=[]
        for a in p[p[:,2].argsort()]:
            if arr and abs(arr[-1][2]-a[2])<.004:
                if abs(a[0])>abs(arr[-1][0]):arr[-1]=a
            else:arr.append(a)
        p=np.array(arr)
        assert len(p)==17,(name,p)
        delta=np.diff(p[:,[2,1]],axis=0)
        angle=np.degrees(np.arctan2(delta[:,1],delta[:,0]))
        turns=np.diff(angle)
        assert angle.min()>0 and angle.max()<54 and np.max(abs(turns))<10
        assert np.min(turns[1:8])>0,(name,turns)
        rec[name]=dict(points_mm=p.round(5).tolist(),slope_deg=angle.round(5).tolist(),
                     peak_slope_deg=float(max(angle)),peak_turn_deg=float(max(abs(turns))))
        curves.append(p)
    a,b=curves
    # Side elevation across the actual painted-to-liner boundaries.
    # Test the closed break and backing along every segment, both hands.
    w=np.linspace(0.,1.,40,endpoint=False)[None,:,None]
    ray=(a[:-1,None,:]*(1.-w)+a[1:,None,:]*w).reshape(-1,3)
    q=ray[:,[1,2]]
    gap=distance(q,b[:,[1,2]])
    rec['apparent_break_mm']=extent(gap)
    assert gap.min()>1.8 and gap.max()<6.
    parts=[]
    for n,m in [('Airframe',[k,7,2]),('Canopy',[22,7,2]),('SillSeal_'+hand,[7])]:
        tri=surface(s,n,m)[0]*1000.
        parts.append(tri[(tri[:,:,0].max(1)*sign>300.)&(tri[:,:,2].max(1)>5800.)&
                         (tri[:,:,2].min(1)<6300)&(tri[:,:,1].max(1)>1970)&(tri[:,:,1].min(1)<2320)])
    full=np.vstack(parts)
    dirs=[]
    tang=np.diff(a[:,[1,2]],axis=0)
    orient=normalize(tang)[:,::-1]*[1.,-1.]
    test=(q[:,None,:]+np.repeat(orient,40,axis=0)[:,None,:]*np.linspace(-1.5,7.5,24)[None,:,None]).reshape(-1,2)
    # Project at each actual position, instead of at a plane inboard
    # of the entire aircraft. Include both grazing directions as well as
    # a normal ray. Only the rolled, painted and pressure surfaces count.
    for u,v in [(0.,0.),(.17,-.32),(-.11,.28),(.085,-.94),(.114,.104),(.205,-1.26)]:
        proj=full.copy()
        proj[:,:,1:]+=(sign*proj[:,:,:1]-425.)*[u,v]
        look=test+(np.repeat(ray[:,:1]*sign-425.,24,axis=0))*[u,v]
        r=Surface(proj,(1,2),sign).sample(look)[:,0]*sign
        lost=np.sum(~np.isfinite(r)|(r<321.))
        dirs.append(dict(vertical_shear=u,longitudinal_shear=v,rays=len(r),missed=int(lost),
                         depth_mm=extent(r[np.isfinite(r)])))
    rec['backing']=dirs
    return rec
def sealcheck(s,hand,sign,curve):
    # Compare sections of closed rubber and the inside of the metal
    # in planes normal to the installed edge. Use the actual subdivided
    # edges of the blades for the width of contact, not a nominal plane.
    def blade(n,ms):
        t=surface(s,n,ms)[0]*[1000*sign,1000.,1000.]
        return t[(t[:,:,0].max(1)>320)&(t[:,:,2].max(1)>5790.)&(t[:,:,2].min(1)<6320.)&
            (t[:,:,1].max(1)>1980.)&(t[:,:,1].min(1)<2320.)]
    lip=blade('Canopy',[7,2])
    wall=blade('Airframe',[7,9,77])
    seal=blade('SillSeal_'+hand,[7])
    a=curve*[sign,1,1]
    t=normalize(np.diff(a[:,[1,2]],axis=0))
    t=normalize(np.vstack([t[0],t[:-1]+t[1:],t[-1]]))
    def cut(p,b,o):
        v=(p-o)@b
        return Stations(v)(0.)
    data=[]
    for i in range(len(a)-1):
        for f in np.arange(.025,1.,.05):
            centre=a[i]*(1.-f)+a[i+1]*f
            v=normalize(t[i]*(1.-f)+t[i+1]*f)
            b=np.array([[1.,0,0],[0.,v[1],-v[0]],[0.,v[0],v[1]]]).T
            rubber,hood,stock=[cut(g,b,centre) for g in (seal,lip,wall)]
            lead=rubber.reshape(-1,2)
            lead=lead[abs(lead[:,1])<32.]
            # Contact can occur on either flank of the rubber. Both
            # chip corners and the crown must be considered.
            def intersection(seat,face):
                corners=face.reshape(-1,2)
                x0,x1=lead[:,0].min(),lead[:,0].max()
                edges=np.unique(np.r_[lead[:,0],corners[(corners[:,0]>=x0)&(corners[:,0]<=x1)&(abs(corners[:,1])<25.),0]])
                span=[]
                for x in edges:
                    l=at(rubber,x);r=at(face,x)
                    l=l[abs(l)<25.];r=r[abs(r)<25.]
                    if len(l) and len(r):span.append(float(r.max()-l.min() if seat else l.max()-r.min()))
                return max(span) if span else -100.
            comp=intersection(False,hood)
            bond=intersection(True,stock)
            data.append([i,centre[2],comp,bond])
    return np.array(data)

def main():
    s=triangles(Read(runtime))
    old=triangles(Read(parent/'runtime'/runtime.name))
    rec=dict(parent=digest(parent/'runtime'/runtime.name),asset=digest(runtime),
        prior_exposed=signed(np.array(common(old)['points_mm'])),current=crown(s))
    for hand,sign,k in [('L',-1,9),('R',1,77)]:
        rec[hand]=r=heel(s,hand,sign,k)
        x=sealcheck(s,hand,sign,np.array(r['fixed']['points_mm']))
        r['rubber']=dict(sections=len(x),compression_mm=extent(x[:,2]),foot_overlap_mm=extent(x[:,3]))
        print(hand,r['apparent_break_mm'],r['rubber'],[e['missed'] for e in r['backing']])
        assert x[:,2].min()>.20 and x[:,2].max()<2. and x[:,3].min()>.1
        assert not any(z['missed'] for z in r['backing'])
    dump(scratch/'rear-profile.json',rec)
if __name__=='__main__':main()
