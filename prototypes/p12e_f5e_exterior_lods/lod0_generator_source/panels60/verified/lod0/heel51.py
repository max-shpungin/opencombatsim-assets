# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""D04. The rail and rear bow share a circular tangent in the installed side plane.
Lengths are in millimetres. Only the hidden back flange of the pane is shortened.
"""
from cabin50 import *
# Unit tangents point aft and up. The in-plane perpendicular points into the hood.
a0,a1=np.radians([1.44,50.62])
R=52.
theta=np.linspace(a0,a1,7)
def normal(a):return panel(a*0,np.cos(a),-np.sin(a))
# Work back from the unaltered upper land to the sill.
end=np.array([429.615,2143.266,6083.686])
start=5972.
for _ in range(6):
    y=2035.9831+(start-5955.1188)*np.tan(a0)
    start=end[2]-(end[1]-(y+R*(np.cos(a0)-np.cos(a1))))/np.tan(a1)-R*(np.sin(a1)-np.sin(a0))
heel=np.array([447.3654-.02783*(start-5955.1188),y,start])
def wall():
    curve=heel+R*(normal(a0)-normal(theta))
    elev=np.array([2063.619,2089.242,2116.399,2143.266])
    tail=panel(0,elev,end[2]-(end[1]-elev)/np.tan(a1))
    p=np.vstack([curve,tail])
    p[:,0]=PchipInterpolator([y,2056.,2063.619,2089.242,2116.399,2143.266,2169.805],
              [heel[0],444.67,443.85,440.77,435.70,429.615,422.437])(p[:,1])
    return p
def stations():
    p=wall()
    n=normal(np.r_[theta,[a1]*4])
    return p,n

def skirt(r,u):
    # The eight courses never terminate at the radius. Keep all vertices of
    # the rear hoop, changing the station and slope only on its lower arc.
    p,n=stations()
    q=r[45:56]
    last=q[-1].copy()
    w=ease((p[:,1]-2040.)/104.)
    outer=p+n*(2.62+2.05*w)[:,None]
    outer[:,0]-=1.17+.36*w
    # Carry the tiny radius over both shoulders, clear of the pressure seal.
    q[:,2]=outer
    tangent=panel(0,-n[:,2],n[:,1])
    q[:,1]=outer-n*.29+panel(-2.96+.87*w,0,0)+tangent*(1.39-.78*w)[:,None]
    q[:,0]=q[:,1]+panel(-19.72+10.36*w,-.2-2.*w,-.1-17.4*ease((p[:,1]-2038.)/65.))
    q[:,3]=outer+n*.81+panel(1.37+.25*w,0,0)-tangent*.88
    # Keep the original upper hoop on the original optical prescription.
    q[-1]=last
    # Preserve the station-pitch rule. Above the sill a millimetre of rise
    # at the corner corresponds to about 0.9 pixels on the unrolled sheet.
    for h in range(4):
        row=q[:,h]
        u[45:56,h,0]=54+1.29*(row[:,2]-5120.)
        ds=np.linalg.norm(np.diff(row[:,:2],axis=0),axis=1)
        v=np.r_[0.,np.cumsum(ds)]
        u[45:56,h,1]=u[44,h,1]+(u[55,h,1]-u[44,h,1])*(.004+.996*v/v[-1])
    assert np.all(np.diff(q[:,2,1])>0.)

def hidden(t,m,g):
    # Preserve the actual exposed pane and all original optical normals.
    # Clip on the old generator lines, under the opaque frame, keeping UVs
    # in register with the old edge and leaving the front arch alone.
    p=t[:,:,:3]*1000+[0.,1960.,5950.]
    orig=p.copy()
    for j,d in enumerate([5972.62,6015.1,6034.4,6056.]):
        sel=(m[:,None]==21)&(abs(p[:,:,1]-g[-1,j,1])<.005)&(p[:,:,2]>6025.)
        assert sel.sum()>=2 and d>g[-2,j,2]
        ratio=(d-g[-2,j,2])/(p[sel,2]-g[-2,j,2])
        prev=g[-2,j].copy()
        v=abs(p[sel])-prev
        dest=prev+v*ratio[:,None]
        dest[:,0]*=np.sign(p[sel,0])
        for sign in (-1,1):
            mask=sel&(orig[:,:,0]*sign>0)
            before=(m[:,None]==21)&(np.linalg.norm(orig-prev*[sign,1,1],axis=2)<.005)
            vv=t[before][0]
            t[mask,3:8]=vv[3:8]+ratio[0]*(t[mask,3:8]-vv[3:8])
            t[mask,3:6]=normalize(t[mask,3:6])
        t[sel,:3]=(dest-[0.,1960.,5950.])*.001
    # Trim the hidden laminated edge as well. Its dark end follows the
    # rolled diagonal rather than extending into the fixed bow.
    for ix in pieces(t):
        if m[ix[0]]!=24:continue
        a=orig[ix]
        if a[:,:,2].max()<6020. or a[:,:,1].min()>2130.:continue
        y=a[:,:,1]
        back=np.interp(y,[2038.,2052.,2063.,2068.,2093.,2120.,2147.],
                        [5964.,5983.,5996.,6001.,6022.,6044.,6070.])
        d=a[:,:,2]
        dec=np.maximum(0.,d-back)
        t[ix,:,2]-=dec*.001
        t[ix,:,0]+=np.sign(a[:,:,0])*dec*.000027
    # Continue the buried glass cut around the same tangent rather than
    # drawing a diagonal chord through the gasket. Use the original optical
    # loft on the two flanks as interpolation control.
    pos=t[:,:,:3]*1000+[0,1960,5950]
    branch=wall()[1:7]+normal(theta[1:])*1.56
    insert=[]
    for s in [-1,1]:
        sel=(m==21)&(pos[:,:,0].mean(1)*s>430)&(abs(pos[:,:,2]-5972.62)<.01).any(1)&(abs(pos[:,:,2]-6015.1)<.01).any(1)
        assert sel.sum()==1
        v=t[sel][0]
        d=pos[sel][0,:,2]
        a,b,c=v[np.argsort(d)]
        row=[b]
        for p in branch:
            u=(p[2]-5972.62)/(6015.1-5972.62)
            v=b+(c-b)*u
            v[0]=s*(439.23-.028*(p[2]-5955.12)-.034*(p[1]-2038.))*.001
            v[1:3]=(p[1:3]-[1960.,5950.])*.001
            v[3:6]=normalize(v[3:6])
            row.append(v)
        row.append(c)
        f=np.array([[a,r,l] for l,r in zip(row,row[1:])])
        if normals(f[:,:,:3])[0,0]*s<0:f=f[:,::-1]
        assert (normals(f[:,:,:3])[:,0]*s>.9).all()
        t[sel]=f[0]
        insert.extend(f[1:])
    return np.vstack([t,insert]),np.r_[m,np.full(len(insert),21,'i')]

def rubber(t,m,s):
    # A single compressible wedge from the front sill through the bend.
    # Reuse the original sealing ridge and its outboard corner, merging
    # the two buried returns and dispensing with the separate end block.
    v=np.unique(t[:136,:,:3].reshape(-1,3),axis=0)*1000+base
    ctrl=[]
    for d in sorted(np.unique(v[:,2]))[:-1]:
        section=v[v[:,2]==d]
        assert len(section)==5
        a=section[section[:,1].argmax()]
        ctrl.append([a,a+[3*s,-1.,0.],a+[-1.25*s,-10.75,0.]])
    # Two shallow chords in the straight sill leave room for the
    # pressure seal to continue up the bow. Preserve its outer datums.
    ctrl=[row for j,row in enumerate(ctrl) if j not in (1,3)]
    p,n=stations()
    p=np.vstack([p,[[422.437,2169.805,6104.78],[413.72,2195.85,6126.15],
                    [403.49,2221.30,6147.27],[387.61,2253.7,6174.36]]])
    n=np.vstack([n,np.tile(n[-1],(4,1))])
    # Each tip is under the turned metal of the moving frame. The foot
    # seats against the fixed return as its depth changes at the diagonal.
    # In the short 52 mm bend two gasket chords span alternate knots.
    def vec(dx,t):
        return q*np.array([s,1.,1.])+np.array([-s*dx,0.,0.])+d*t
    for j,(q,d) in enumerate(zip(p,n)):
        if j in (1,3):continue
        if j<6:
            ctrl.append([vec(8.41,3.49),vec(5.33,2.49),vec(9.36,-7.23)])
            continue
        x,z,w,deep=[
            (7.85,3.75,4.65,-6.5),(6.16,4.42,3.92,-11.3),
            (4.54,5.07,2.67,-5.82),(4.17,5.24,2.33,-1.6),
            (4.56,4.18,2.6,-.46),(4.78,4.09,2.87,-.46),
            (4.99,4.01,3.1,-.46),(5.12,3.93,3.17,-.46),
            (5.41,3.78,3.51,-.46)][j-6]
        ctrl.append([vec(x,z),vec(w,z-1.44),vec([6.25,4.12,4.02,4.16,4.24,4.25,4.29,4.52,4.68][j-6],deep)])
    from shape49 import solid
    return solid((np.array(ctrl)-base)*.001,[7,7,7])
