# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Exterior inlet roof. Keep the recessed connector and the lip separate.
Coordinates are millimetres in the reduced cage, positive d aft.
"""
from data49 import np,normalize
from cowl50 import ease
datum=np.array([0.,0.,7340.5])
# The upper skin has different retained diagonals on the two sides.
# Use the same profile stations on common cross sections. Stations not
# present in one reduced cage have no weight on the other. The aft seam
# and the joint against the central body are fixed at both ends.
levels=[
    # lateral, station, installed top height
    (652.5,6313.5,1675.6), (729.8,6362.2,1672.3), (792.1,6395.1,1664.3),
    (842.6,6413.3,1644.6), (564.1,6422.7,1694.1), (863.9,6422.7,1629.7),
    (882.6,6433.0,1613.7), (891.1,6438.2,1604.4),
    (701.3,6476.9,1686.6), (811.7,6511.2,1668.8), (838.9,6519.9,1658.0),
    (884.7,6535.2,1629.0), (555.9,6546.3,1704.9), (585.1,6560.7,1706.2),
    (704.4,6599.6,1698.5), (825.5,6631.9,1676.3), (864.6,6643.9,1658.6),
    (572.4,6706.4,1718.9), (597.9,6712.1,1719.4), (694.1,6727.2,1712.3),
    (827.,6752.,1689.0),(678.8,6875.2,1733.5),(824.1,6893.9,1704.3),
    (664.8,7037.6,1747.7)]
# These diagonals cross the transition from the rolled inlet to the
# long cheek. With the new curvature the old ones can reverse the local
# face slope. Each new diagonal lies inside the original UV quadrilateral.
diagonals={'L':[(1521,1522),(1529,1546),(1544,1545),(1549,1551)],
           'R':[(1555,1556),(1568,1569),(1570,1572),(1573,1574),(1570,1571)]}
def rejoin(t,m,hand):
    def error(x):
        s=x[:,:,:3]
        f=normalize(np.cross(s[:,1]-s[:,0],s[:,2]-s[:,0]))
        avg=normalize(x[:,:,3:6].mean(1))
        det=np.linalg.det(x[:,1:,6:8]-x[:,:1,6:8])
        return np.max(np.arccos(np.clip((f*avg).sum(1),-1,1))),det
    for i,j in diagonals[hand]:
        assert m[i]==m[j]==77
        orig=t[[i,j]]
        def common():
            for k in range(3):
                p,q,r=np.roll(orig[0],-k,axis=0)
                for l in range(3):
                    a,b,c=np.roll(orig[1],-l,axis=0)
                    if np.array_equal(p[:8],b[:8]) and np.array_equal(q[:8],a[:8]):
                        yield np.array([[p,c,r],[r,c,q]])
        new,=common()
        before,x=error(orig);after,y=error(new)
        assert np.all(x*y>0) and abs(x.sum()-y.sum())<1.e-10
        assert after<before and after<np.radians(10.)
        t[[i,j]]=new
def fair(n,t,m):
    p=t[:,:,:3]*1000.+datum
    x,y,d=np.moveaxis(p,-1,0)
    a=abs(x)
    side=n.startswith('Duct_')
    # Share the small shoulder correction on both sides of the join.
    # It evens the grade on either side of the 7.2 m hoop. The highest
    # point, adjoining fuselage, lamp, drawn seam and lip stay fixed.
    hoop=np.isin(m,[9,77])[:,None]&(abs(d-7200.)<.01)&(abs(a-657.62)<.15)&(abs(y-1755.54)<.06)
    assert len(np.unique(p[hoop],axis=0))==(1 if side else 2)
    t[hoop,1]+=.0027
    if side:
        skin=(m==77)[:,None]
        roll=(m==42)[:,None]
        corner=np.isin(m,[11,77])[:,None]&(d>6214.)&(d<6215.)&(a<520.)&(y>1662.)
        assert np.unique(p[corner],axis=0).shape[0]==5
        t[corner,1]+=.01180
        count=0
        for station,u,height in levels:
            use=skin&(abs(a-station)<.14)&(abs(d-u)<.14)&(y>1590.)
            if not use.any():continue
            assert len(np.unique(p[use],axis=0))==1
            assert abs(height-y[use]).max()<21.
            count+=1
            t[use,1]=height*.001
        print('Upper fairing',n,count,'stations',flush=True)
        assert count>=17
        assert np.array_equal(p[m==42],t[m==42,:,:3]*1000.+datum)
        # Match the tangent right to the curved outside of the rolled
        # metal. Keep all positions on the mouth and the entire lining.
        apex={(i,j,k)for i,j,k in p[m==42].reshape(-1,3) if j>1550.}
        ends=np.array([tuple(v)in apex for v in p.reshape(-1,3)]).reshape(a.shape)
        patch=(skin|ends)&(a>530.)&(d>6021.95)
    else:
        patch=np.isin(m,[9,77])[:,None]&(abs(d-7200.)<.02)
    v=t[:,:,3:6]
    k=patch&(v[:,:,1]>.42)&(y>1550.)&(a<985.)
    X=a[k];D=d[k];sign=np.sign(x[k]);N=v[k]
    # Longitudinal grade over the cheeks. Blend back to the unmodified
    # transverse arc before the light and to the aft shoulder at 7.2 m.
    u=ease((D-6575.)/615.)
    slope=np.interp(X,[520,700,750,800,840,880,925,980],[.087,.092,.093,.100,.111,.133,.154,.167])
    after=np.interp(X,[520,670,745,812,847,891,940,981],[.094,.080,.083,.082,.064,.045,.02,0.])
    grade=(1.-u)*slope+u*after
    transverse=np.interp(X,[530,555,585,610,650,700,735,760,791,810,828,842,865,890,930],
        [0.,.009,.046,.078,.087,.102,.135,.197,.283,.348,.463,.584,.863,1.39,1.72])
    fraction=ease((X-535.)/55.)*ease((895.-X)/54.)*(1.-u)
    twist=ease((X-530.)/13.)*ease((y[k]-1550.)/42.)
    normal_x=sign*N[:,0]/N[:,1]
    xgrade=(1.-fraction)*normal_x+fraction*transverse
    aimed=normalize(np.column_stack([xgrade*sign,np.ones_like(X),-grade]))
    v[k]=normalize(N+(aimed-N)*twist[:,None])
    if side:rejoin(t,m,n[-1])
    if n=='Duct_L':
        # Use the same diagonal as the opposite cheek to keep the highest
        # line on the skin all the way to the body. The two triangle UV
        # boundaries and each of the four UV/position pairs are unchanged.
        pick=np.flatnonzero((m==77)&(y.min(1)>1700.)&(d.min(1)>7020.)&(a.max(1)<685.))
        assert len(pick)==2
        q,r=t[pick]
        assert np.array_equal(q[[0,2],:8],r[[0,1],:8])
        t[pick]=[[r[2],q[0],q[1]],[r[2],q[1],q[2]]]
    return t
