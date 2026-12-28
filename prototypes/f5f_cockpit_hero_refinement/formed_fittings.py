# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""F-2 Pass 3. Measured station datums, inferred tool radii, local RFU mm."""
import numpy as np
from quadrants import join
from sill_fit import Station,strip,surface,ears
from structure import unit,rfu,gltf,SHELL,BAYS
from rail_fittings import panel,radii,ring,edge,GRAY,PAINT,METAL,BLACK,RUBBER,chart


def band(p,q,n,m,tone):
    w=np.arange(len(p)+1)%len(p)
    x=np.linspace(*( (1962,2026) if tone==RUBBER else (1850,2022) ),len(w))
    return strip(p[w],q[w],n[w],m[w],np.c_[x,x*0+tone-6],np.c_[x,x*0+tone+6])


def axis_profile(center,axis,U,profile,count=24,drive=False):
    V=np.cross(axis,U)
    a=np.arange(count)*np.pi*2/count
    d=np.c_[np.cos(a),np.sin(a)]
    radial=d@np.array([U,V])
    parts=[]
    for i,(r,h,theta,style) in enumerate(profile):
        c=center+axis*h
        v=c+radial*r
        ang=np.radians(theta)
        n=np.sin(ang)*radial+axis*np.cos(ang)
        if i:parts.append(band(p,v,m,n,style))
        p,m=v,n
    if drive:
        j=np.arange(count)
        parts.append(surface(np.vstack((v,c+axis*.12)),np.vstack((n,axis)),
              np.vstack(([1928,696]+d*111,[1928,696])),np.c_[j,(j+1)%count,0*j+count]))
    return join(*parts)


def handhold(a):
    st=Station(a,'InstructorCanopy_Frame',[0,-2114,-76])
    width=399*np.sin(np.pi/20)
    y=-864.
    mask=st.match(1,46.72,78.12,-870.62,-857.38,288.13,295.76)
    p=np.unique(st.v[st.b.f[mask]].reshape(-1,3),axis=0)
    heel=p[:,2].min()
    roof=p[p[:,2]>heel+1.]
    roof=roof[roof[:,0].argsort()]
    top=roof[abs(roof[:,0]-width)<.001,2].mean()
    low=top-40.2
    Y=np.array([0.,1,0])
    down=np.array([0.,0,-1])
    # U-bend with analytic tangents and identical contact lines on both flats.
    radius=13.55
    arc=width-radius
    path=[(-width,heel,-np.pi/2)]
    for s in (-1,1):
        for t in np.linspace(-np.pi/2,0,15) if s<0 else np.linspace(0,np.pi/2,15):
            path.append((s*arc+radius*np.sin(t),low+radius*(1-np.cos(t)),t))
    path.append((width,heel,np.pi/2))
    tube=[]
    travel=np.r_[0,np.linalg.norm(np.diff(np.array(path)[:,:2],axis=0),axis=1).cumsum()]
    phase=np.linspace(0,2*np.pi,33)
    for i,(u,v,t) in enumerate(path):
        n=np.c_[np.cos(phase),np.sin(phase)]@np.array([Y,[-np.sin(t),0,np.cos(t)]])
        z=[u,y,v]+6.04*n
        uv=np.c_[1057+np.arange(33)*5,20+210*travel[i]/travel[-1]+0*phase]
        if i:tube.append(strip(prev,z,pn,n,pt,uv))
        prev,pn,pt=z,n,uv
    st.fit(st.match(1,-68.46,68.46,-870.04,-857.96,247.72,288.13),join(*tube),1)
    # Round the two pads in plan. The wider central shoulder wraps the tube.
    q=radii([(-15,-5.75),(-7.8,-5.75),(0,-6.075),(7.8,-5.75),(15,-5.75),
             (15,5.75),(7.8,5.75),(0,6.075),(-7.8,5.75),(-15,5.75)],
             [3.55,2.3,3.4,2.3,3.55,3.55,2.3,3.4,2.3,3.55],4)
    q+=[width,y]
    normal,out=edge(q)
    J=np.arange(len(q))
    parts=[]
    for i,(r,d,angle,tone) in enumerate([(0,0,0,PAINT),(.37,.06,21,PAINT),
             (.72,.33,54,PAINT),(.86,.77,88,PAINT),(.86,1.26,90,GRAY),
             (.74,1.6,104,BLACK),(.72,2.,90,BLACK)]):
        xy=q+r*out
        if i>=4:xy[:,1]=y+(xy[:,1]-y)*.981
        ceiling=np.interp(xy[:,0],roof[:,0],roof[:,2])
        z=np.full(len(q),heel+d) if i<4 else ceiling-[.72,.50,-.04][i-4]
        v=np.c_[xy,z]
        n=np.c_[normal*np.sin(np.radians(angle)),np.full(len(q),-np.cos(np.radians(angle)))]
        if i:parts.append(band(p,v,m,n,tone))
        else:
            t=chart(q,PAINT)
            parts.append(surface(v,n,t,ears(t)))
        p,m=v,n
    parts.append(axis_profile(np.array([width,y,heel]),down,Y,
           [(6.65,-.42,87,GRAY),(6.65,.46,88,GRAY),(6.49,.84,50,METAL),
            (6.18,1.03,15,METAL),(6.01,1.04,0,BLACK)],32))
    for d in (-1,1):
        parts.append(axis_profile(np.array([width+d*10.94,y,heel]),down,Y,
           [(3.38,-.03,77,GRAY),(3.21,.21,35,METAL),(2.98,.22,-34,METAL),
            (2.77,.09,0,BLACK)],20,True))
    for side in (-1,1):
        pad=st.match(side,46.72,78.12,-870.62,-857.38,288.13,295.76)
        screws=(st.lo[:,2]>287.85)&(st.hi[:,2]<288.2)&(side*st.lo[:,0]>42)&(abs(st.lo[:,1]+866.8)<.25)
        assert screws.sum()==2
        st.fit(pad|screws[st.ids],join(*parts),side)
    st.b.end()

def hood(points):
    # Six tangency points trace the existing glass bezel. At the top, a
    # radiused pressing tucks under the lip of the sidewall.
    low=points[[0,2,8,24,22,6]]
    corners=points[[1,3,9,25,23,7]]
    q=low[:,:2]
    d,out=edge(q)
    Z=np.array([0.,0,1.])
    p=low
    m=np.c_[d,d[:,0]*0]
    pieces=[]
    for r,z,angle,tone in [(0,1.29,90,BLACK),(.14,.71,62,BLACK),
                            (.52,.26,36,GRAY),(1.13,.05,8,BLACK),(1.65,0.,0,BLACK)]:
        v=corners.copy()
        v[:,:2]-=r*out
        v[:,2]-=z
        ang=np.radians(angle)
        n=unit(np.c_[d*np.sin(ang),np.full(len(d),np.cos(ang))])
        pieces.append(band(p,v,m,n,tone))
        p,m=v,n
    cap=np.vstack((v,v.mean(0)))
    j=np.arange(len(v))
    pieces.append(surface(cap,np.tile(Z,(len(cap),1)),chart(cap[:,:2],BLACK),
                    np.c_[j,(j+1)%len(j),j*0+len(j)]))
    return join(*pieces)


def liner(a):
    for i,name in enumerate(('CockpitTub_Front','CockpitTub_Rear')):
        st=Station(a,name)
        # Follow the original datum around the console opening. Raise a small
        # rim, ease the two ends and turn back onto a bedding strip.
        def rim(n):return radii([(424.45,-279.35),(607.43,-278.52),(608.44,-288.7),
                 (580,-301.2),(568.3,-316.7),(557,-324.34),(547.7,-325.23),
                 (438.2,-306.55),(424.45,-298.6)], [7,4,4,8,6,4,4,7,6],n)
        fine=rim(9)
        q=np.vstack((fine[:9],rim(4)[4:-4],fine[-9:]))
        parts=[panel(q,432.8,3.23,paint=GRAY,raised=True)]
        for y,z in [(435,-291),(553,-305)]:parts.append(ring(432.8,y,z,3.91,1.27))
        st.fit(st.match(-1,432.8,435,422,611,-328,-276),join(*parts),-1)
        for side in (-1,1):
            for _,_,_,h,*_,lamp in BAYS[2*i+int(side>0)]:
                mask=st.match(side,432.7,448.5,lamp-14,lamp+14,h-23.8,h-6.16)
                v=st.v*[side,1,1]
                points=np.unique(v[st.b.f[mask]].reshape(-1,3),axis=0)
                assert len(points)==26
                cover=mask&(v[st.b.f,2].max(1)>h-10)
                st.fit(cover,hood(points),side)
        st.b.end()

def course(q,sub=3):
    t=np.arange(sub)[None,:,None]/sub
    v=np.gradient(q,axis=0)
    p=q[:-1,None]
    delta=q[1:,None]-p
    return np.vstack(((p+delta*t*t*(3-2*t)+t*(1-t)*((1-t)*v[:-1,None]-t*v[1:,None])).reshape(-1,3),q[-1]))


def sweep(a,b,profile,look,sub=3):
    # Both glass contact edges remain exactly as assembled. The inner
    # courses follow the smooth formed curve between those contact chords.
    l,r=course(a,sub),course(b,sub)
    axis=unit(np.cross(np.gradient((l+r)/2,axis=0),r-l))
    axis*=np.sign(axis[len(l)//2]@look)
    pts=[l+(r-l)*u+axis*d for u,d,t in profile]
    pieces=[]
    normals=[]
    for i,x in enumerate(pts):
        along=np.gradient(x,axis=0)
        turn=unit(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)])
        n=unit(np.cross(along,turn))
        normals.append(n*np.sign(n[len(n)//2]@look))
    for i in range(1,len(pts)):
        v,w=pts[i-1:i+1]
        m,n=normals[i-1:i+1]
        t=profile[i][2]
        x=np.linspace(*( (1960,2026) if t==RUBBER else (1849,2025) ),len(v))
        u0,u1=np.c_[x,x*0+t-6],np.c_[x,x*0+t+6]
        if t==RUBBER:
            y=np.linspace(18,235,len(v))
            u0,u1=np.c_[y*0+542,y],np.c_[y*0+566,y]
        if i not in (1,len(pts)-1):
            pieces.append(strip(v,w,m,n,u0,u1))
        else:
            if i==len(pts)-1:v,w,m,n,u0,u1=w,v,n,m,u1,u0
            faces=[]
            for j in range(len(a)-1):
                k=j*sub+len(a)
                faces.append([j,j+1,k+sub//2])
                for s in range(sub):faces.append([j+int(s>=sub//2),k+s,k+s+1])
            pieces.append(surface(np.vstack((v[::sub],w)),np.vstack((m[::sub],n)),
                                  np.vstack((u0[::sub],u1)),faces))
    return join(*pieces),pts,axis


def strip_land(a):
    # Fixed inter-seat windblast retaining strip. Remove the sixteen
    # low-resolution die marks and seat a shallow screw at each full pitch.
    st=Station(a,'Pilot_Panels')
    t=st.b.t
    mask=((t[:,0]>=1068.9)&(t[:,0]<=1079.1)&(t[:,1]>1080))[st.b.f].all(1)
    assert mask.sum()==80
    jj=np.unique(st.b.f[mask])
    def loop(x):return np.unique(st.v[jj[abs(t[jj,0]-x)<.01]],axis=0)[::-1]
    p,q=loop(1069),loop(1079)
    profile=[(0,0,BLACK),(.13,.49,RUBBER),(.18,.83,BLACK),(.24,.94,GRAY),
             (.76,.94,BLACK),(.83,.85,BLACK),(.88,.48,BLACK),(1,0,RUBBER)]
    part,rows,n=sweep(p,q,profile,[0,-1,-.45],4)
    mid=.5*(rows[3]+rows[4])
    pieces=[part]
    for k in range(10,len(mid)-1,10):
        unit_u=unit(mid[k+1]-mid[k-1])
        up=unit(np.cross(unit_u,rows[4][k]-rows[3][k]))
        if up@n[k]<0:up=-up
        pieces.append(axis_profile(mid[k],up,unit_u,
                      [(3.82,-.28,78,BLACK),(3.73,.19,44,GRAY),
                       (3.41,.34,6,GRAY),(3.1,.28,-32,METAL),(2.88,.17,0,BLACK)],20,True))
    st.fit(mask,join(*pieces),1)
    st.b.end()



def windscreen(a):
    # Blend the fixed windscreen's lower four bays into the matching
    # analytic tangent of the upper arch. Keep original hidden-face cuts.
    from restore_bow import FIXED
    st=Station(a,'WindscreenBow_Front')
    u,t=st.b.t.T
    for side in (-1,1):
        v=st.v*[side,1,1]
        near=(v[:,0]>372.80)&(v[:,1]>558)&(v[:,1]<586)&(v[:,2]<-105)&(v[:,2]>=-198)&(t<250)
        for j,(a0,a1) in enumerate(((312.6,265),(503,455.4),(455.4,407.8))):
            first=abs(u-a0)<.01
            last=abs(u-a1)<.01
            sel=(near&(first|last))[st.b.f].all(1)
            assert 4<=sel.sum()<=8
            idx,faces=np.unique(st.b.f[sel],return_inverse=True)
            pos=v[idx]
            n=rfu(st.b.n[idx])*[side,1,1]
            top=[]
            for k,field in enumerate((first,last)):
                hits=np.where(field[idx])[0]
                top.append(hits[pos[hits,2].argmax()])
            for k,tip in enumerate(top):
                _,w,h=FIXED[j+k]
                tangent=[-w*np.sin(np.pi/10),0,h*np.cos(np.pi/10)]
                smooth=unit(np.cross(tangent,pos[top[1]]-pos[top[0]]))
                if j==2:smooth=-smooth  # reverse side of the forward lip
                assert n[tip]@smooth>.85
                n[tip]=smooth
            level=np.rint((t[idx]-9)/5.95)
            chart=np.c_[np.where(first[idx],364,404),8+6*level]
            st.fit(sel,(pos,n,chart,faces.reshape(-1,3)[:,::side]),side)
    st.b.end()


def edging(a):
    # Fixed inter-station coaming. A rounded return with a recessed
    # reveal before the brushed metal retainer. The two outer courses
    # and contact faces at each sill stay at the original stations.
    st=Station(a,'Pilot_Panels')
    x,t=st.b.t.T
    near=(st.v[:,1]<-630)&(st.v[:,1]>-850.1)&(t<250)
    def rail(u):
        p=np.unique(st.v[near&(abs(x-u)<.001)],axis=0)
        assert len(p)==41,(u,len(p))
        return p
    l,c,r=map(rail,[452,469,486])
    sel=(near&((abs(x-452)<.001)|(abs(x-469)<.001)|(abs(x-486)<.001)))[st.b.f].all(1)
    assert sel.sum()==160
    # Only the interior rows are refined, so there are no new edge
    # points on the glass or the fixed bulkhead.
    sub=3
    left,mid,right=(course(q,sub) for q in (l,c,r))
    width=unit(left-mid)
    across=unit(right-mid)
    ease=np.ones(len(mid))
    ease[[0,-1]]=0.
    ease[[1,-2]]=.65
    pieces=[]
    arc=[]
    for u in np.linspace(0,1,7):
        arc.append(mid+5.2*ease[:,None]*((1-u)**2*width+u**2*across))
    direction=unit(np.cross(np.gradient(mid,axis=0),across))
    assert direction[len(mid)//2,1]<0
    for frac,h in ((.48,0),(.56,.34),(.60,.81),(.65,1.14),(.73,1.14),(.79,.83),(.84,.32),(.91,0)):
        arc.append(mid+frac*(right-mid)+h*ease[:,None]*direction)
    profile=[left]+arc+[right]
    norms=[]
    for i,p in enumerate(profile):
        span=profile[min(len(profile)-1,i+1)]-profile[max(i-1,0)]
        span[[0,-1]]=across[[0,-1]] if i>=4 else -width[[0,-1]]
        n=unit(np.cross(np.gradient(p,axis=0),span))
        norms.append(n)
    for i in range(1,len(profile)):
        p,q=profile[i-1:i+1]
        m,n=norms[i-1:i+1]
        tone=BLACK if i<9 else (RUBBER if i in (9,15,16) else BLACK)
        u=np.linspace(10,245,len(p))
        a0,a1=(452,469) if i==1 else ((524,564) if tone==RUBBER else (368,400))
        ta,tb=np.c_[u*0+a0,u],np.c_[u*0+a1,u]
        if i in (1,len(profile)-1):
            if i>1:p,q,m,n,ta,tb=q,p,n,m,tb,ta
            faces=[]
            for k in range(len(l)-1):
                j=len(l)+k*sub
                faces.extend([[k,j,j+1],[k,j+1,k+1],[k+1,j+1,j+2],[k+1,j+2,j+3]])
            pieces.append(surface(np.vstack((p[::sub],q)),np.vstack((m[::sub],n)),
                                  np.vstack((ta[::sub],tb)),faces))
        else:
            part=strip(p,q,m,n,ta,tb)
            verts,normal,tags,faces=part
            a1,b1,c1=verts[faces].transpose(1,0,2)
            valid=np.linalg.norm(np.cross(b1-a1,c1-a1),axis=1)>.0001
            pieces.append((verts,normal,tags,faces[valid]))
    st.fit(sel,join(*pieces),1)
    # Finish the silver retaining channel outboard of the cushion. Keep
    # the original one-sided return under the starboard sill. Seat a dark
    # gasket and two eased lands against the full-width pressing.
    x1,x2=rail(2022),rail(2039)
    assert np.allclose(x1,r,rtol=0,atol=1.e-4)
    use=(near&((abs(x-2022)<.001)|(abs(x-2039)<.001)))[st.b.f].all(1)
    use&=rfu(st.b.n)[st.b.f,1].mean(1)<0
    assert use.sum()==80
    profile=[(0.,0.,BLACK),(.075,.18,RUBBER),(.12,.24,BLACK),
             (.143,.57,GRAY),(.168,.83,GRAY),(.22,.94,PAINT),
             (.32,.95,PAINT),(.37,.78,GRAY),(.42,.55,GRAY),
             (.73,.55,GRAY),(.785,.42,GRAY),(.81,.2,BLACK),
             (.88,.18,RUBBER),(1.,0.,BLACK)]
    piece,rows,axis=sweep(x1,x2,profile,[0,-1,-.23],3)
    caps=[piece]
    for j in (0,-1):
        p=np.array([row[j] for row in rows])
        along=unit(x2[j]-x1[j])
        h=axis[j]
        n=unit(np.cross(along,h))
        if n[2]>0:n=-n
        poly=np.array([[q,d] for q,d,_ in profile])
        uv=np.array([1854.,1630.])+np.round(poly*[162,62])
        caps.append(surface(p,np.tile(n,(len(p),1)),uv,ears(uv)))
    st.fit(use,join(*caps),1)
    st.b.end()

def flange(a):
    windscreen(a)
    edging(a)
    for name,base,y,z in [('PilotCanopy_Frame',[0,-776,-36],530,-189),
                           ('InstructorCanopy_Frame',[0,-2114,-76],-880,-59)]:
        st=Station(a,name,base)
        mask=(abs(st.v[:,1]-y)<.001)[st.b.f].all(1)
        assert mask.sum()==80
        # Continue the same enamel and tangent all the way to the shoe.
        # The old texture included a painted fastener intersecting the haunch.
        x0,t0,w0,low,high=(1074,1140,5,536,548) if y>0 else (544,1356,20,-871,-857)
        for side in (-1,1):
            v=st.v*[side,1,1]
            u,t=st.b.t.T
            end=(v[:,0]>379.46)&(v[:,2]<=z+91)&(abs(u-x0)<w0+3)&(t>1078)
            end&=(abs(v[:,1]-low)<.001)|(abs(v[:,1]-high)<.001)
            sel=end[st.b.f].all(1)
            pts=np.unique(v[st.b.f[sel]].reshape(-1,3),axis=0)
            # On two feet one triangle behind the shoe was originally omitted.
            assert sel.sum() in (7,8)
            p=pts[abs(pts[:,1]-low)<.001][::-1]
            q=pts[abs(pts[:,1]-high)<.001][::-1]
            assert len(q)==len(p)==5
            tangent=unit(np.diff(p,axis=0))
            n=unit(np.cross(np.vstack((tangent[:1],tangent[1:]+tangent[:-1],tangent[-1:])),[0.,1.,0.]))
            h=358 if y>0 else 386.7219
            n[-1]=unit(np.array([-h*np.cos(np.pi/10),0.,-399*np.sin(np.pi/10)]))
            tex=t0+np.arange(5)*16-32
            skin=strip(p,q,n,n,np.c_[tex*0+x0-w0,tex],np.c_[tex*0+x0+w0,tex])
            st.fit(sel,skin,side)
            # Match the upper bow’s tangent and coating on both returns.
            # Preserve the original shared edges at the grooves and glass.
            from restore_bow import PILOT,REAR
            frame=PILOT if y>0 else REAR
            xs=(299,333,367,401,435) if y>0 else (247,217.25,187.5,157.75)
            for j in range(len(xs)-1):
                if j==len(xs)-3:continue  # central strip above
                first,last=xs[j:j+2]
                near=(v[:,0]>379.46)&(v[:,2]>=z-.01)&(v[:,2]<z+99)
                near&=(v[:,1]>=y-.01)&(v[:,1]<y+27)&(t<255)
                sel=(near&((abs(u-first)<.001)|(abs(u-last)<.001)))[st.b.f].all(1)
                def course_at(k):
                    pts=np.unique(v[near&(abs(u-xs[k])<.001)],axis=0)
                    pts=pts[pts[:,2].argsort()]
                    assert len(pts)==5
                    return pts
                l,r=course_at(j),course_at(j+1)
                assert sel.sum()==8
                def normals(p,k):
                    tangent=unit(np.gradient(p,axis=0))
                    _,width,rise=frame[k]
                    tangent[-1]=unit(np.array([-width*np.sin(np.pi/10),0,rise*np.cos(np.pi/10)]))
                    return unit(np.cross(tangent,r-l))
                n0,n1=normals(l,j),normals(r,j+1)
                tex=128 if y<0 else 384
                uv=248-6*(np.arange(5) if side==1 else 40-np.arange(5))
                part=strip(l,r,n0,n1,np.c_[uv*0+tex-20,uv],np.c_[uv*0+tex+20,uv])
                st.fit(sel,part,side)
        # Follow the two full boundaries by walking the single-use edges.
        tri=st.v[st.b.f[mask]]
        p,f=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True)
        idx=f.reshape(-1,3)
        e,c=np.unique(np.sort(np.stack((idx,np.roll(idx,1,1)),2).reshape(-1,2),axis=1),axis=0,return_counts=True)
        e=e[(c==1)&~(abs(p[e,2]-z)<.001).all(1)]
        paths=[]
        for start in np.where((p[:,0]>400)&(abs(p[:,2]-z)<.001))[0]:
            path=[start]
            for _ in range(40):
                j,=set(e[(e==path[-1]).any(1)].ravel())-set(path)
                path.append(j)
            paths.append(p[path])
        assert len(paths)==2
        profile=[(0,0,BLACK),(.084,.72,BLACK),(.125,1.86,GRAY),
             (.169,2.36,GRAY),(.22,2.46,BLACK),(.27,2.23,BLACK),
             (.315,1.38,BLACK),(.36,1.07,RUBBER),(.69,1.07,BLACK),
             (.73,.78,BLACK),(.78,.47,RUBBER),(.812,.75,BLACK),
             (.873,1.6,BLACK),(.914,1.59,BLACK),(1,0,RUBBER)]
        body,rows,axis=sweep(*paths,profile,[0,-1,0])
        # A compressed foot bridges the lowered gasket channel at both ends.
        pieces=[body]
        for i,s in [(0,1),(-1,-1)]:
            q=np.array([r[i] for r in rows])
            heel=q.copy()
            heel[:,2]-=np.interp(abs(q[:,0]),[420,423,426,429,431,434,438,441],
                            [1,1,1,3.6,3.5,2,3.6,1.1])
            heel[:,1]+=.21
            n=unit(np.cross(np.gradient(q,axis=0),heel-q))
            if n[:,1].mean()>0:n=-n
            u=np.linspace(1963,2025,len(q))
            pieces.append(strip(q,heel,n,n,np.c_[u,u*0+1900],np.c_[u,u*0+1950]))
        st.fit(mask,join(*pieces),1)
        st.b.end()

def morph(q,N):
    # Arc-length slopes. At a turning point keep the exact peak or trough.
    d=np.roll(q,-1,0)-q
    l=np.linalg.norm(d,axis=1)[:,None]
    a,b=unit(d),np.roll(unit(d),1,0)
    slope=np.divide(2*a*b,a+b,out=np.zeros_like(a),where=a*b>0)
    t=(np.arange(N)/N)[None,:,None]
    v=q[:,None]+d[:,None]*t*t*(3-2*t)+t*(1-t)*l[:,None]*(
         (1-t)*slope[:,None]-t*np.roll(slope,-1,0)[:,None])
    return v.reshape(-1,2)


def arm():
    from forward_saddle import ARM,slot,X
    # Fair the short arcs and the changing width of the forged neck without
    # shifting the bearing, the deck end or the hole's centreline.
    q=morph(ARM,3)
    hole=morph(slot(5.52),3)
    pieces=[]
    def return_edge(q,sgn,r,color):
        d,spread=edge(q)
        d*=sgn
        spread*=sgn
        # Rounded cheeks, a broad flat side and a slightly smaller back return.
        h=.76*r
        positions=[]
        for j,(x,w,deg,coat) in enumerate([
            (362,r,0,color),(362+.08*r,.618*r,23,color),
            (362+.29*r,.29*r,45,color),(362+.62*r,.076*r,68,color),
            (362+r,0,90,color),(387.4-h,0,90,GRAY if sgn>0 else BLACK),
            (387.4-.29*h,.29*h,135,color),(387.4,h,180,color)]):
            v=np.c_[np.full(len(q),x),q-w*spread]
            n=np.c_[np.full(len(q),-np.cos(np.radians(deg))),d*np.sin(np.radians(deg))]
            if j:pieces.append(band(p,v,m,n,coat))
            positions.append(v)
            p,m=v,n
        return positions[0],positions[-1]
    front,back=return_edge(q,1,1.84,PAINT)
    throat,rear=return_edge(hole,-1,1.28,GRAY)
    def cap(p,v,ax):
        for i,j in ((np.arange(12,49),np.arange(36,-1,-1)),
            (np.r_[48:len(p),0:13],np.r_[0,len(v)-1:35:-1])):
            polygon=np.vstack((p[i],v[j]))
            t=polygon[:,1:]
            f=ears(t*6)
            uv=(t-[-444,-27])*[1.13,-.56]+[1936,1544]
            # Give needles at the circular tangent their own developed chart
            # when half precision would collapse the common paint coordinates.
            def area(u):
                q,r=(u[:,1:]-u[:,:1]).transpose(1,0,2)
                return q[:,0]*r[:,1]-q[:,1]*r[:,0]
            exact=area(uv[f])
            quant=area(uv.astype(np.float16).astype(float)[f])
            short=quant*exact<=0
            if short.any():
                pts=polygon[f[short]]
                # Use the same neutral enamel, on small isolated triangles.
                uv2=np.tile([[1880,1540],[1936,1551],[1992,1540]],(len(pts),1))
                points=pts.reshape(-1,3)
                pieces.append(surface(points,np.broadcast_to(ax,points.shape),uv2,
                                        np.arange(len(points)).reshape(-1,3)))
            use,order=np.unique(f[~short],return_inverse=True)
            pieces.append(surface(polygon[use],np.broadcast_to(ax,(len(use),3)),uv[use],order.reshape(-1,3)))
    cap(front,throat,-X)
    cap(back,rear,X)
    pieces.append(ring(362,-497,33,9.28,1.98,METAL,40))
    return join(*pieces)

def post():
    # Rounded rectangular press tool riding the datum planes from
    # forward_saddle.tower. Keep the complete pin and screw footprints flat.
    stock=[(-102.9,338,379,-375.7,-356.7,3.9),
           (-102.,336.3,380.6,-376.7,-355.4,4.2),
           (-100,335,381,-377,-355,4.6),
           (-81,336,387,-378,-354,4.8),(-32,347,391,-394,-363,4.8),
           (4,354,397,-405,-373,4.8),(50,362,398,-413,-383,4.8),
           (56,362,398,-412.8,-384.5,4.8),(60,362,398,-412.42,-385.41,4.7)]
    for angle in [9,18,27,36,45,54,62,69,75,81,87,90]:
        u=np.radians(angle)
        z=60+12.3*np.sin(u)
        span=3.1+10.32*np.cos(u)
        turn=min(1,max(0,(z-67.3)/5.))
        d=4.1*(1-np.sqrt(max(0,1-turn**2)))
        stock.append((z,362+d,398-d,-399-span,-399+span,2.13+.19*span))
    rows=[]
    for z,x,e,b,c,r in stock:
        q=[]
        for j,center in enumerate(((x+r,b+r),(e-r,b+r),(e-r,c-r),(x+r,c-r))):
            t=np.linspace(0,np.pi/2,8)+np.pi+j*np.pi/2
            q.extend(center+r*np.c_[np.cos(t),np.sin(t)])
        rows.append(np.c_[q,np.full(len(q),z)])
    v=np.array(rows)
    dv=unit(np.roll(v,-1,1)-v)
    tangent=unit(dv+np.roll(dv,1,1))
    along=unit(np.diff(v,axis=0))
    rise=unit(np.concatenate((along[:1],along[:-1]+along[1:],along[-1:])))
    n=unit(np.cross(tangent,rise))
    n[-1]=[0,0,1]
    n[0]=unit(.58*n[0]-[0,0,.78])
    parts=[]
    for j in range(8):
        k=(j*4 if j%2==0 else j//2*8+7)
        js=np.arange(k,k+(8 if j%2==0 else 2))%32
        if j==5:
            x,y,z=v[:,js].transpose(2,0,1)
            tex=np.stack((627+.98*(x-np.interp(z,[-103,-81,-32,4,50,61,67,71,72.3],
                         [351,353,362,370,379,381,382,382,382])),np.round(83-z)),axis=2)
        else:
            u=1936+np.linspace(-1,1,len(js))*(12 if j%2 else 4)
            along=np.array([1736,1737,1738,1743,1756,1766,1779,1781,1783,*range(1784,1796)])
            tex=np.stack(np.broadcast_arrays(u,along[:,None]),axis=2)
        if j==5:
            tex[-6:,:,1]=np.arange(15,9,-1)[:,None]
        for i in range(len(rows)-1):
            parts.append(strip(v[i,js],v[i+1,js],n[i,js],n[i+1,js],tex[i],tex[i+1]))
    for i,sgn in [(0,-1),(-1,1)]:
        cap=np.vstack((v[i],v[i].mean(0)))
        t=chart(cap[:,:2],PAINT)
        j=np.arange(len(cap)-1)
        parts.append(surface(cap,np.tile([0.,0,sgn],(len(cap),1)),t,np.c_[j,(j+1)%len(j),j*0+len(j)]))
    parts.append(ring(362,-399,60,6.91,1.56,METAL,36))
    return join(*parts)


def bearings(a):
    st=Station(a,'Intercockpit_Bulkhead')
    web,column=arm(),post()
    for side in (-1,1):
        st.fit(st.match(side,362,387.4,-512,-374,-101,48),web,side)
        st.fit(st.match(side,335,398,-413,-354,-102.9,72.3),column,side)
    st.b.end()
