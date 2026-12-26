# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Local wear in the actual moving-part and service-panel charts."""
from data49 import *
from PIL import Image,ImageDraw
from scipy.ndimage import distance_transform_edt,gaussian_filter

# A spare pocket below the starboard root. Positive scales preserve both
# tangent axes. The full wing remains on its original 4K page.
source=(3376,238,4016,2398)
corner=(1948,2488)
size=(484,1580)
scale=np.array(size)/[640,2160]

def unmirror(uv):
    uv[:]=((uv*4096-source[:2])*scale+corner)/4096

def leaves(im,k):
    from coat49 import byte,ramp,noise,plan
    # Keep the trailing flap joints and relief identical in position.
    # Give each moving leaf a different polish and different runoff.
    a,b,c,d=source
    with np.load(scratch/'formed/TrailingEdgeFlap_R.npz') as data:
        paper=data['r'][data['m']==78,:,6:8]*4096-[a,b]
    silhouette=Image.new('L',(c-a,d-b))
    brush=ImageDraw.Draw(silhouette)
    for tri in paper:brush.polygon(tri.ravel().tolist(),255)
    on=np.asarray(silhouette)>0
    margin,ids=distance_transform_edt(~on,return_indices=True)
    w,h=silhouette.size
    y,x=np.mgrid[b:d,a:c].astype('f')+.5
    pad=margin<3
    original=np.asarray(im.crop(source),'f')
    for hand in (1,0):
        rng=np.random.default_rng(6258+131*hand)
        grain=noise(rng,161,667,(w,h))
        skin=noise(rng,49,74,(w,h))
        diff=np.zeros_like(x)
        warm=np.zeros_like(x)
        buff=np.zeros_like(x)
        # At selected joints a warm narrow trace with fine broken tails.
        # Leave the field around the midspan control largely undisturbed.
        draws=[(1.452,.73,1.27),(2.515,.34,.59)] if hand else [(1.465,.42,.66),(2.496,.94,1.48)]
        for span,amount,length in draws:
            u,v=plan(span,10.026)
            dx=x-u;dy=y-v
            buff+=np.exp(-((dx-3)/8.)**2-(dy/63.)**2)*.71
            diff+=np.exp(-((dx-5)/13.)**2-(dy/36.)**2)*amount
            for i in range(7):
                offset=rng.normal()*19
                k0=rng.uniform(-.078,.072)
                f=dy-offset-dx*k0+1.7*np.sin(dx/31.)
                reach=rng.uniform(45,173)*length
                width=rng.uniform(1.45,6.1)
                level=amount*rng.uniform(.24,.89)
                streak=np.exp(-(f/width)**2)*ramp(dx,-12.,2.)*ramp(dx,reach,-2.)
                warm+=level*streak
                diff+=level*.72*streak
        u,v=plan(2.07 if hand else 1.674,10.098)
        faint=np.exp(-((x-u)/5.4)**2-((y-v)/221.)**2)
        diff+=np.maximum(0.,faint*(.23+.28*skin))
        diff=np.minimum(1.48,diff*np.clip(1+.24*grain+.57*skin,.16,1.87))
        warm=np.minimum(1.,warm)
        value=original.copy()
        if k=='C':
            value+=(-21*diff+5*buff)[:,:,None]+warm[:,:,None]*[4.,-2.,-7.6]
        elif k=='M':
            value[:,:,0]-=4.*diff
            value[:,:,1]+=15*warm-26*buff-14*diff
            value[:,:,2]+=13*buff
        if hand:
            # Extend each leaf into its own gutters before compression.
            tile=value[tuple(ids)]
            tile=Image.fromarray(byte(tile)).resize(size,Image.Resampling.LANCZOS)
            mask=Image.fromarray(byte((margin<=42)*255.)).resize(size,Image.Resampling.NEAREST)
            im.paste(tile,corner,mask)
        else:
            im.paste(Image.fromarray(byte(value)),(a,b),Image.fromarray(pad.astype('B')*255))
    return im

def deck(p):
    from coat49 import ramp,noise
    # Perimeter of the opening, read from the external chart boundary.
    # Follow the missing triangles, never bridge the void with a decal.
    s=p.skin
    uv=s.uv
    pt,ix=np.unique(uv.round(3).reshape(-1,2),axis=0,return_inverse=True)
    tri=ix.reshape(-1,3)
    links,cnt=np.unique(np.sort(np.stack([tri,np.roll(tri,-1,axis=1)],2).reshape(-1,2),axis=1),axis=0,return_counts=True)
    rim=pt[links[cnt==1]]
    keep=(rim.min(1)>[1095,238]).all(1)&(rim.max(1)<[1320,331]).all(1)
    assert keep.sum()>19
    area=np.s_[161:401,914:1450]
    y,x=np.mgrid[area].astype('f')+.5
    d=np.full_like(x,1e6)
    for a,b in rim[keep]:
        u,v=(b-a)*[1.78,1.02]
        dx=(x-a[0])*1.78;dy=(y-a[1])*1.02
        f=np.clip((u*dx+v*dy)/(u*u+v*v),0.,1.)
        d=np.minimum(d,np.hypot(dx-f*u,dy-f*v))
    rng=np.random.default_rng(5731+59*p.rh)
    n=lambda w,h:noise(rng,w,h,x.shape[::-1])
    grain=n(86,81);chips=n(263,163);vary=n(13,12)
    marks=np.clip(.82+.24*vary+.21*grain+.17*chips,.17,1.47)
    near=np.exp(-d/7.2);faint=np.exp(-d/27.4)
    wash=near*marks*.74+faint*marks*.268
    # A much fainter trail behind the lip. Keep the gun deck fasteners
    # distinct from both the streak and the sparse access scuffs.
    for i in range(13):
        offset=rng.normal()*12.
        width=rng.uniform(1.6,8.3)
        length=rng.uniform(27,122)
        v=(y-275.-offset+.054*(x-1310.)+.44*grain)/width
        wash+=np.exp(-v*v)*ramp(x,1292.,1311.)*ramp(x,1310.+length,1314.)*rng.uniform(.037,.137)
    wear=np.exp(-((d-1.35)/.88)**2)*np.maximum(0.,.48+chips*.53)
    # Same UV island on both doors. Keep shared wear confined to thin
    # bearing lands. Let the stationary skins differ side to side.
    hinge=np.exp(-((y-365.)/6.3)**2)*ramp(x,965,986)*ramp(x,1114,1087)
    rub=hinge*np.clip(.67+.4*grain+.29*chips,.07,1.24)
    p.polish[area]+=wear*.95+rub*.89
    p.dust[area]+=np.minimum(wash,1.11)+rub*.47
    p.gloss[area]+=wash*16.5-rub*22.
    p.tone[area]+=wear*9+rub*3.5
    for u,v,sign in [(984,365,1),(1091,359,-1),(1316,241,1)]:
        for j in range(4):
            p.streak(u+rng.normal()*1.4,v+rng.normal()*5,rng.uniform(8,43),
                     rng.uniform(1.,2.6),sign*rng.uniform(.06,.34),rng.uniform(.14,.47))
    # Light abrasion from keys and fingertips at a selection of catches.
    from forebody import cam_u,lap,cam_lift,project
    for (x0,y0),k in zip(project(p.skin,cam_u,lap,cam_lift),
                        (.94,.11,.53) if not p.rh else (.26,.71,.16)):
        x0+=9 if p.rh else -10
        y0+=14 if k>.4 else -19
        p.rub(x0,y0,18,49,-.07,k*.85)
        for j in range(7):
            p.streak(x0+rng.normal()*4,y0+rng.normal()*18,rng.uniform(3,21),
                     rng.uniform(.68,1.9),rng.uniform(-1.,.38),rng.uniform(.19,.65)*k,p.polish)

def underbody(p):
    from aft49 import patch
    from coat49 import noise,ramp
    sl,xyz,on=patch(p.skin,np.array([[1876,2362],[3530,2640]]),openings=True)
    # Anchor the ends in plan, irrespective of the strong change of
    # chart scale as the nacelle underside rolls towards the hook.
    x=np.abs(xyz[:,:,0]);d=xyz[:,:,2]
    rng=np.random.default_rng(2864 if p.rh else 483)
    n=lambda w,h:noise(rng,w,h,x.shape[::-1])
    grain=n(592,177);broken=n(48,110);broad=n(16,21)
    wet=np.zeros_like(x)
    buff=np.zeros_like(x)
    def drag(station,span,length,rad,angle,level):
        u=d-station
        v=x-span-u*angle+(.33*broken+.86*broad)*rad*.19
        env=ramp(u,-12.,41.)*ramp(u,length,length*.216)
        stripe=np.exp(-(v/rad)**2)*env
        return level*stripe*np.clip(.77+.69*broken+.28*grain+.32*broad,0,1.42)
    # The strongest directional staining stays immediately either side
    # of the hook and at a few locally handled access points.
    routes=([(10732,207,1236,32,.44),(11166,383,1649,19,.37),
             (11958,136,913,20,.63),(12078,277,1193,41,.58),
             (12763,368,675,20,.26),(11352,637,463,11,.31)] if p.rh else
            [(10848,262,1438,33,.56),(11287,423,1068,24,.35),
             (11612,94,1597,23,.49),(12078,318,1155,37,.56),
             (12451,175,1358,30,.62),(11997,508,538,9,.45),(11394,642,363,12,.32)])
    for start,offset,length,width,k in routes:
        wet+=drag(start,offset,length,width,-.018,k*.74)
        for j in range(8):
            layer=drag(start+rng.uniform(-64.,185.),offset+rng.normal()*width*.65,
                        length*rng.uniform(.36,1.06),rng.uniform(2.7,9.7),rng.uniform(-.035,.012),k*rng.uniform(.35,1.04))
            if j==7:buff+=layer
            else:wet+=layer
    wash=np.clip(wet,0,1.29)*on*ramp(x,15,44)*ramp(d,13482.,13352.)*ramp(d,10560.,10700.)
    p.dust[sl]+=wash
    p.gloss[sl]-=19.8*wash+16.8*buff*on
    p.tone[sl]+=np.clip(buff,0,1)*6.1*on
    p.polish[sl]+=.26*wash+.55*buff*on

def skirt_uv(r):
    # The whole cap has a one-to-one projection from below, including
    # the two returns and the small triangular corner fans.
    q=r[:,:,[0,2]]*1000
    q[:,:,0]=abs(q[:,:,0])
    q[:,:,1]+=7340.5
    uv=(q-[274.,8743.])*[.375,.46]+[40.,685.]
    assert (uv>=[39.,684.]).all() and (uv<=[672.,1254.]).all()
    assert np.min(abs(np.linalg.det(uv[:,1:]-uv[:,:1])))>1.
    r[:,:,6:8]=uv/4096

def skirts(im,k):
    from coat49 import byte,ramp,noise
    sl=np.s_[646:1293,0:704]
    v,u=np.mgrid[sl].astype('f')+.5
    x=(u-40.)/.375+274.
    d=(v-685.)/.46+8743.
    grain=noise(582,227,186,u.shape[::-1])
    wash=noise(774,31,23,u.shape[::-1])
    # Continuous, lightly polished land at the gear aperture.
    xi=np.maximum(x-1740.,0.)
    di=np.maximum(np.abs(d-9400.)-345.,0.)
    gap=np.hypot(xi,di)
    near=np.exp(-((gap-4.5)/6.8)**2)
    buff=np.exp(-((gap-9.)/5.7)**2)*np.clip(.54+.6*wash+.38*grain,0,1.16)
    stain=np.exp(-(gap/18.)**2)*np.clip(.48+.36*wash+.31*grain,.0,1.11)
    shade=np.zeros_like(x)
    height=np.zeros_like(x)
    def seam(delta,keep,amp):
        f=np.exp(-(delta/1.42)**2)
        large=np.exp(-(delta/3.71)**2)
        shade[:]+=keep*amp*(.214*f+.06*large)
        height[:]-=keep*amp*(.69*f+.32*large)
    # Continue the wing rib on the forward ramp and meet the door land.
    # Continue both spar lines and the end rib around the outer corner.
    spar=9090.+.309*(x-1400.)
    rear=9690.+.112*(x-1400.)
    seam(x-1440.,d<9056.,1.)
    seam(d-spar,x>1738.,.97)
    seam(d-rear,x>1738.,.97)
    seam(x-1790.,(d>=spar)&(d<=rear),1.02)
    shoulder=np.exp(-((gap-7.)/1.45)**2)
    shade+=.257*shoulder
    height-=.76*shoulder
    for y in np.arange(8802,9054,44.):
        r=np.hypot(d-y,x-(1440.+8./.85))
        rim=np.exp(-((r-2.32)/1.19)**2)
        shade+=.166*rim
        height+=.185*ramp(r,2.51,.2)-.29*rim
    # Flush heads along the door land stop before the two return bends.
    for s in (-1,1):
        for a in np.linspace(297.,1706.,32):
            if abs(a-1440.)<9.5:continue
            r=np.hypot(x-a,d-(9400.+s*362.))
            rim=np.exp(-((r-2.51)/1.25)**2)
            shade+=.196*rim
            height+=.185*ramp(r,2.7,.4)-.324*rim
    for z in np.linspace(9076.,9724.,16):
        r=np.hypot(x-1757.,d-z)
        rim=np.exp(-((r-2.51)/1.25)**2)
        shade+=.196*rim
        height+=.185*ramp(r,2.7,.4)-.324*rim
    if k=='C':
        val=wash*1.87+grain*.92+buff*5.9-17.2*stain-10*near-97*shade
        out=[158,165,172]+val[:,:,None]
    elif k=='M':
        out=np.stack([249-79*shade-9*stain,131+wash*5+26*shade-34*buff-22*stain,29+buff*28],axis=2)
    else:
        dy,dx=np.gradient(gaussian_filter(height,.43))
        out=127.5*(1.+normalize(np.stack([-dx,dy*1.22,np.ones_like(x)],axis=2)))
    im.paste(Image.fromarray(byte(out)),(0,646))
    return im
