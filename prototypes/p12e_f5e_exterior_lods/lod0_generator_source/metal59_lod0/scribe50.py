# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""C11, C04. Developed curves on the actual reduced halves. SI millimetres.

The fore and aft charts have a common u pitch but not a common origin.
At the sill the same fore chart has independent edges at both sides of
the lap. Every crossing is defined once in station space. Solve the
distance of each row from its physical crease before sampling the paint.
"""
from data49 import *
from scipy.interpolate import PchipInterpolator,CubicSpline
from forebody import sill
from PIL import Image

class Register:
    def __init__(self,p):
        self.p=p
        self.s=p.skin
        self.audit=p.audit
        self.stationary=[]
        self.seams=[]
        self.rail=[]
        self.lost=[]
    def point(self,u,v):
        i,b,x=self.s.find(u,v)
        assert b>-.001,(u,v,b)
        return x
    def offset(self,u,v,r):
        # A distance in the cross section. Keep station fixed. The sign
        # selects the side of the crease. Invert in the piecewise linear mesh.
        start=self.point(u,v)
        k=abs(r)
        dv=r/1.68
        for j in range(12):
            i,b,x=self.s.find(u,v+dv)
            actual=np.linalg.norm(x-start)
            if b>-.0003 and abs(actual-k)<.006:break
            dv*=k/max(.0001,actual)
        if abs(actual-k)>=.006:
            # Strong cross-chart scale changes near a fold can cause
            # successive chord corrections to overshoot on alternate
            # faces. Bracket the physical offset before accepting it.
            lo,hi=0.,max(abs(dv),1.)
            for j in range(10):
                if np.linalg.norm(self.point(u,v+np.sign(r)*hi)-start)>=k:break
                hi*=1.35
            for j in range(23):
                mid=(lo+hi)*.5
                dv=np.sign(r)*mid
                i,b,x=self.s.find(u,v+dv)
                actual=np.linalg.norm(x-start)
                if actual<k:lo=mid
                else:hi=mid
        assert b>-.001 and abs(actual-k)<.25,(u,v,r,b,actual)
        return v+dv
    def trip(self,label,path,pitch=0,gap=0,width=1.2,r=1.44):
        self.p.line(path,pitch,gap,width,r)
        self.seams.append(dict(part=label,line=np.asarray(path).tolist()))
    def screw(self,u,v,r,slot=False,guard=4):
        x=int(u);y=int(v)
        if guard and np.max(self.p.cut[y-guard:y+guard+1,x-guard:x+guard+1])>.055:return False
        self.point(u,v)
        self.p.head(u,v,r,slot)
        return True
    def line(self,path):
        a=path[0]
        # New routes, including the lip of the under-hood service panel.
        if a==(1355,126):
            # Original pitch, metric and order up to the first former turn.
            self.trip('deck stringer fore',[(1355.,126.),(1943.,126.)],25,-6,1.27,1.39)
            return True
        if a in ((3035,436),(3559,399),(2881,758),(2290,555)):
            return True
        # D01. Only the buried portion of the belly cut is common to
        # these bays. All other fittings use the developed sheet below.
        if a in ((1645,1811),(305,2047),(1085,2047),(2231,1811),
                 (2231,2015),(2806,1811),(2522,2015),(3102,1983),(3142,1943)):
            return True
        if a[1]==1664:return True
        if 3060<=a[1]<=4053 and a[0] in (656,807,1140,1298,1412):return True
        if a in ((477,3056),(958,3056),(958,3439),(477,3657)):return True
        if a[1]==1366 or a in ((12,1654),(12,2047),(120,1654),(748,1654),
             (956,1654),(1169,1811),(1875,1811),(3431,1654)):
            return True
        return False

    def crown(self):
        p=self.p
        # Two independent traces meet exactly at station 7200.
        for u0,u1,base,name in [(3332,3742,316.4,'shoulder'),(18,3506,1666.4,'spine')]:
            p.a=.95 if name=='shoulder' else 1.12
            crease=lambda x:base
            def depth(x):
                # Close behind the fin the fold fades into the hot jacket.
                # Terminate both fastener courses before this convergence.
                return 27. if name=='shoulder' else np.interp(x,[18,3366,3420,3506],[27.,27.,24.,15.])
            x=np.r_[np.arange(u0,u1,3.),float(u1)]
            v=np.array([self.offset(u,crease(u),-depth(u)) for u in x])
            f=PchipInterpolator(x,v)
            if name=='shoulder':self.crest=f
            else:self.back=f
            # Overscan into the gutter only at the 7.2 m UV boundary.
            path=list(zip(x,v))
            if name=='shoulder':path.append((3748.,v[-1]))
            else:path.insert(0,(12.,v[0]))
            self.trip(name+' seam',path,width=1.16)
            if name=='spine':
                for u in (120,748,1188,1645,2202,2715):
                    # Upper covers and side skins have independent divisions.
                    # Stop at the rounded shoulder, clear of the tube.
                    through=u in (120,748,2715)
                    stop={120:1829.,748:1820.,2715:1775.}.get(u,float(f(u)))
                    if through or u==1645:
                        depth=64 if u==2715 else 42
                        zone=np.s_[:,int(stop)-depth:int(stop)+6,u-5:u+6]
                        saved=p.fields[zone].copy()
                        self.trip('frame '+str(u),[(u,1366.),(u,stop)],width=1.24)
                        if through:
                            t=np.clip(1.-np.arange(saved.shape[1])/depth,0.,1.)
                            p.fields[zone]=saved+(p.fields[zone]-saved)*(t*t*(3.-2.*t))[None,:,None]
                    for w in np.linspace(1384.,float(f(u))-20.,11):
                        self.screw(u-6.,w,1.44)
                    if through:
                        for w in np.arange(1683.,stop-6.,25.):
                            self.screw(u-6.,w,1.45)
                from sheets51 import tube
                end=tube(self)
                # No abrupt turn at the last station. The diagonal and the
                # closing panel meet the upper course in the same texel.
                diagonal=PchipInterpolator([2758.,3019.,3205.,3431.],[2327.,2054.,1878.,1666.4])
                ux=np.r_[np.arange(2758.,3431.,6.),3431.]
                lower=[end,*zip(ux,diagonal(ux)),(3431.,float(f(3431)))]
                self.trip('lower shell',lower,0,width=1.39)
                self.trip('jacket return',[(3506,float(f(3506))),(3506,2343),(3040,2343),(3040,2656)],0,width=1.16)
                for first,last,t,dx in [(1681,2330,3506,-6),(2344,2651,3040,6)]:
                    for v0 in np.arange(first,last,25.):
                        if v0<1682.:continue
                        self.screw(t+dx,v0,1.45)
                for first,last,t,dy in [(3053,3505,2343,-6)]:
                    for u in np.arange(first,last,25.):self.screw(u,t+dy,1.43)
                # Stagger the lower-shell row along its local normal. A
                # square keepout centred five pixels above a 45 degree
                # diagonal is tangent to the groove and loses most heads.
                rivets=[]
                for u in np.linspace(2775.,3409.,35):
                    y=diagonal(u)
                    slope=diagonal(u,1)
                    dy=-8.24/np.hypot(1.,slope)
                    a,b=u-dy*slope,y+dy
                    if self.screw(a,b,1.51,False,3):rivets.append([a,b])
                print('Lower shell course',len(rivets))
                self.audit.append(dict(part='tail diagonal',centres=rivets))
                # The short aft end is an unperforated closeout.
            self.stationary.append(dict(part=name,datum_v=base,range=[u0,u1],
                  curve=np.c_[x,v].round(5).tolist()))
        p.a=.88
        # Centre of each break and its continuation on the side share u.
        for u,v in [(3332,316.4),(3559,316.4)]:
            self.trip('hood continuation',[(u,float(self.crest(u))),(u,v+5)],width=1.16)
        # Preserve the round inspection panel and avoid an offset at
        # the formerly doubled vertical line, including both top halves.
        first=float(self.crest(3332))
        ys=np.linspace(first,12.,93)
        curve=3332+117*np.sin(np.pi*.5*(first-ys)/(first-12.))
        self.trip('aft shoulder cover',list(zip(curve,ys)),width=1.15)
        for i,v in enumerate(range(35,298,21)):
            if abs(v-184)<11:continue
            u=3341+117*np.sin(np.pi*.5*(first-v)/(first-12.))
            self.screw(u,v,3.12 if i%3==0 else 1.71,i%3==0)
        start=3332+117*np.sin(np.pi*.5*(first-184)/(first-12.))
        self.trip('shoulder cover return',[(start,184),(3559,184),(3559,float(self.crest(3559)))],24,7,1.16)
        self.trip('spine division',[(3559,184),(3559,10)],25,7,1.15)
        # Do this after the cross cuts so the staggered rows don't run
        # across them. Maintain centre-to-bend spacing through the cone.
        for rec in self.stationary:
            u0,u1=rec['range']
            base=rec['datum_v']
            for tag,depth,pitch,r in [('top',39.,24.,1.48),('lower',14.,18.,1.68)]:
                heads=[]
                end=3370. if base>1000 else u1-7.
                n=round((end-u0)/pitch)
                for u in np.linspace(u0+10.,end,n):
                    if base>1000 and min(abs(u-c)for c in (120,748,1645,2715))<11:continue
                    if base<1000 and min(abs(u-c) for c in (3332,3559))<11:continue
                    v=self.offset(u,base,-depth)
                    if self.screw(u,v,r,False,3):heads.append([u,v])
                rec[tag]=dict(clearance=depth,centres=heads,r=r*.965)
        self.audit.append(dict(part='dorsal registration',charts=self.stationary))
        p.a=1.06

    def cockpit(self):
        p=self.p
        # The crosswise break is in the lacquer, 55.3 mm ahead of the
        # most forward land on the rim. The two old corner diagonals are
        # replaced by two T-joints. No probe or mount appears here.
        p.a=1.46
        cross=2088.
        lower=p.routes.point(sill,cross)
        join=p.routes.point(sill,2290.)
        self.trip('deck stringer',[(1943.,126.),(cross,126.)],25,-6,1.27,1.39)
        self.trip('deck break',[(cross,12.),lower],0,width=1.53)
        # Bow-side edge. Start at a third point on the same break and
        # turn onto the shoulder, then follow the projected sill.
        curve=CubicSpline([0,.15,.42,.7,.87,1.],
            [[cross,245.],[2099.,291.5],[2140.,351.],[2209.,395.],[2257.,414.],join],
            bc_type=((1,[6.,339.]),(1,[248.,106.])))
        k=np.linspace(0,1,107)
        x=curve(k)[:,0]
        # Work around the shoulder in physical side projection. In the
        # taper the two charts have different texture scales. A curve in
        # v alone would introduce an S-bend just ahead of the T-joint.
        y=CubicSpline([0.,.25,.56,.8,1.],[self.point(cross,245.)[1],1868.,1828.,1811.,1804.5],
                      bc_type=((1,-152.),(1,-24.)))(k)
        turn=self.s.side(np.c_[y,(x+290.)/.56],([2050,220],[2330,485]))
        assert np.max(abs(turn[:,0]-x))<.002
        turn[0]=[cross,245.]
        turn[-1]=join
        self.trip('deck outside',turn,width=1.17)
        # Service-panel front and lower edge. The shared junction is in
        # physical elevation and has the same endpoint in both directions.
        u0,v0=p.routes.lands[sill]
        self.trip('lower edge ahead',list(zip(u0[u0>=cross],v0[u0>=cross])),width=1.11)
        # Develop the next edge in a side projection. Offset from the
        # rail in millimetres rather than from the varying chart pitch.
        pts=self.s.rows.reshape(-1,12)
        from hood52 import travel
        e=np.unique(pts[(abs(pts[:,7]-406.)<.005)&(pts[:,2]>5090.)&(pts[:,2]<=6040.58+travel),:3].round(4),axis=0)
        e=e[e[:,2].argsort()]
        assert len(e)==17
        back=np.unique(pts[(pts[:,2]>6040.59+travel)&(pts[:,2]<6530.)&(abs(pts[:,7]-316.4)<.01),:3].round(4),axis=0)
        e=np.vstack([e,back[back[:,2].argsort()]])
        # Ease progressively from the curved windscreen surround to the
        # straight joint below the moving rail. No change to latch labels.
        k=np.r_[2290.,2355.,2460.,2517.,e[:,2]*.56-290.]
        y=np.r_[self.point(*join)[1],1837.,1893.,1917.,e[:,1]-35.4]
        f=PchipInterpolator(k,y)
        def follow(x,drop=0.):
            y=f(x)-drop
            return self.s.side(np.c_[y,(x+290.)/.56],([2258,342],[3390,528]))
        u=np.r_[np.arange(2290.,3332.,2.),3332.]
        rail=follow(u)
        assert abs(rail[0,1]-join[1])<.04 and abs(rail[:,0]-u).max()<.003
        self.trip('sill lap',rail,width=1.27)
        self.rail=rail
        def at(x):return float(np.interp(x,u,rail[:,1]))
        self.trip('service cover',[(2290,555),(2556,555),(2601,601),(2601,1059),(2881,1059),(2881,at(2881))],24,7,1.2)
        self.trip('cockpit lower',[(2881,758),(3332,758),(3559,758)],24,-6,1.12)
        below=[]
        for x in [3332.,3559.]:
            # Find the actual lower boundary. Shoulder triangles have a
            # second chart under the fold. Traverse its edge normal to u.
            d=(x+290.)/.56
            b=pts[(pts[:,2]>6300)&(pts[:,2]<7200.01)&(pts[:,1]>2010)&(pts[:,1]<2036)&(pts[:,7]>320.)&(pts[:,7]<=406.01)]
            b=b[b[:,2].argsort()]
            start=np.interp(d,b[:,2],b[:,7])
            assert np.linalg.norm(self.point(x,start)-self.point(x,316.4))<.012
            below.append(dict(u=x,v0=316.4,v1=float(start)))
            self.trip('side division',[(x,start-4.),(x,758.)],0,width=1.14)
            for v in np.arange(start+17,749.,24.):
                self.screw(x-7,v,1.48)
        # Offset two rows from the same rail. The second row is the
        # removable service panel hardware. Keep its slotted heads.
        courses=[]
        for pitch,drop,r,slot in [(18.,13.,1.47,False),(57.,35.,2.67,True)]:
            u1=np.arange(2305. if not slot else 2326.,3318.,pitch)
            path=follow(u1,drop)
            marks=[]
            for x,y in path:
                if any(abs(x-a)<8 for a in [2290,2881,3332]):continue
                if self.screw(x,y,r,slot,3):marks.append([x,y])
            courses.append(dict(offset_mm=drop,centres=marks))
        self.audit.append(dict(part='deck and rail registration',cross=cross,breaks=below,
                          rail=rail.round(5).tolist(),courses=courses))
        p.a=1.06
    def finish(self):
        self.cockpit()
        self.crown()
        self.audit.append(dict(part='registered joints',paths=self.seams))

def mask(sheet,k):
    # Preserve all black ahead of the deck. Only the old ragged tail of
    # the paint on the changed footprint needs a new, smooth cutoff.
    if k=='N':return
    box=(2160,14,2564,415)
    v,u=np.mgrid[box[1]:box[3],box[0]:box[2]]+.5
    data=np.asarray(sheet.crop(box),dtype='f')
    low={'C':[44.55,48.55,49.55],'M':[246.,173.,16.]}[k]
    high={'C':[168.6,181.2,190.5],'M':[249.,126.4,28.5]}[k]
    # Join the original anti-glare paint, maintaining its angle, then
    # curl the last painted edge into the foot of the windscreen.
    edge=PchipInterpolator([2160.,2210.,2300.,2375.,2423.,2462.,2491.,2510.,2564.],
                           [253.,270.,303.,330.,345.,355.,357.,347.,322.])
    w=np.clip((u-2160.)/50.,0.,1.)
    w=w*w*(3.-2.*w)
    a=np.clip(.5+(edge(u)-v)/1.8,0.,1.)
    a=a*a*(3.-2.*a)
    y=np.array(high)+a[:,:,None]*(np.array(low)-np.array(high))
    out=np.clip(np.rint(data+(y-data)*w[:,:,None]),0,255).astype('B')
    sheet.paste(Image.fromarray(out),box[:2])
