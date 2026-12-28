# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-2 console finish on the existing indexed sheets.

Owner 17-23 show dark, even dye, with the few brighter breaks concentrated
at fasteners and touched edges. Positions below follow avionics.py and
catchwork.py, in local plate mm, positive y forward. Rub and tool marks
are estimates. The two lighting banks have separate Console charts.
"""
import numpy as np
from PIL import Image
from tread import field, bell, smooth


# Native chart rectangle, px/mm, controls (x,y,seat radius), dry dye index.
# The gray map cases use a different density at each station.
FRONT=(8,903,337,1292)
REAR=(377,1628,706,2017)
BANKS=(
    (FRONT,2.325,[(x,y,12) for x,y in ((-41,48),(0,48),(0,-2),(0,-52),
                                        (41,48),(41,-2))]+
                  [(-41,-3,8),(-41,-51,8),(41,-51,8)],144),
    (REAR,2.325,[(-30,48,12),(29,48,12),(29,-2,12),(29,-52,12),
                 (-30,-3,8),(-30,-51,8)],0),
    ((8,397,337,698),2.325,[(-39,37,10),(39,37,10),(-54,-39,8),(54,-39,8)]+
        [(x,-3,8) for x in (-54,-31.95,-10.65,10.65,31.95,54)],144),
    ((8,713,337,815),2.325,[(-25,0,8)],0),
    ((8,830,337,887),2.325,[(-31,-1.6,8),(2,-1.6,8),(33.5,-1.6,8)],144),
    ((378,765,785,973),2.875,[(-38,4,9),(3,4,9)],0),
    ((378,990,785,1198),2.875,[(-48,-3,8),(-23,-3,8),(27,-4,13)],144),
)
# These two engravings are reused in the rear station. Restore clean
# background only. Do not paint identifiable damage on a shared part.
COMMON=((378,457,785,747),(8,213,337,381))


def store(pic,rect,indices):
    w,h=indices.shape[::-1]
    pic.paste(Image.frombytes('P',(w,h),indices.tobytes()),rect)


def plate(a,sheet,rect,rate=0,controls=(),base=0):
    color,orm=sheet(a,5),sheet(a,4)
    c,r=[np.array(p.crop(rect)) for p in (color,orm)]
    h,w=c.shape
    j,i=np.indices(c.shape)
    edge=np.minimum.reduce((j,i,h-1-j,w-1-i))
    # consolework.plates() quantizes a free-floating thumb field to a
    # 133/255 roughness step, sometimes also 34/36/39 paint. On these charts
    # this pair occurs only on unlettered land. Preserve the rolled edge.
    old=(r==9)&((c==41)|(c==0))&(edge>7)
    c[old]=0
    r[old]=0
    if rate:
        # Only the plain dye and neutral ORM entries. Keep engraving down to
        # antialias samples, contact wells, AO, metal and +Y relief.
        ground=c==0
        free=ground&(r==0)
        x=(i+.5-w/2)/rate
        y=(h/2-j-.5)/rate
        seed=rect[1]
        fine=field(x,y,.67,seed)
        dry=field(x,y,6.9,seed+1)
        wipe=field(.42*x+.13*y,1.7*y-.49*x,1.4,seed+2)
        rng=np.random.default_rng(seed)
        polish=np.zeros_like(x)
        trace=np.zeros_like(x)
        for u,v,radius in controls:
            # Only part of the near side of the seat gets brushed by a
            # thumb. A broken arc sits outside the actual retaining nut.
            dx,dy=x-u,y-v
            d=np.hypot(dx,dy)
            angle=rng.uniform(-1.32,1.32)
            sector=smooth(((dx*np.sin(angle)-dy*np.cos(angle))/np.maximum(d,1)-.21)*1.38)
            reach=d-radius
            pressure=rng.uniform(.24,1.05)
            polish+=pressure*sector*bell((reach-3.4)/5.3)
            if radius>8:
                trace+=pressure*sector*bell((reach-rng.uniform(2.3,4.5)-.33*dry)/.38)
        # Catchwork seats five separate 6.92 mm screw heads on the
        # instructor bank. The pilot bank has no matching screws.
        seat=np.zeros_like(x)
        if rect==REAR:
            for u,v in ((0,64),(-56,24),(56,24),(-30,-26),(0,-65)):
                dx,dy=x-u,y-v
                d=np.hypot(dx,dy)
                seat=np.maximum(seat,bell(np.maximum(0,d-3.52)/.64))
                a0=rng.uniform(-np.pi,np.pi)
                nick=smooth(((dx*np.cos(a0)+dy*np.sin(a0))/np.maximum(d,1)-.74)*4.)
                trace+=1.65*nick*bell((d-4.37)/.43)
        # A short, intermittent mark can run off a slotted AJ5 rim
        # toward the open plate. Use the occupied rail locations only.
        pitch=9.525
        units=round((h/rate+4)/pitch)
        offsets=[0] if units<=5 else [pitch*(units-3)/2,-pitch*(units-3)/2]
        if units==14:
            offsets.append(-pitch/2)
        for sign in (-1,1):
            for v in offsets:
                if rng.random()<.46:
                    continue
                angle=rng.uniform(-1.02,1.02)
                dx,dy=68.2625-sign*x,y-v
                along=dx*np.cos(angle)+dy*np.sin(angle)
                across=dy*np.cos(angle)-dx*np.sin(angle)
                mark=bell((along-6.1)/rng.uniform(1.1,3.1))
                trace+=1.8*mark*bell((across-.12*fine)/.29)
        # Broken dry handling and two narrow levels of burnish. Keep the
        # cool color separation used by the console illumination shader.
        rim=bell((edge/rate-1.86)/1.42)
        rub=polish*(.75+.17*dry+.21*wipe+.16*fine)
        rub+=rim*(.34+.18*dry+.27*wipe)
        scratch=trace*(.81+.34*fine+.14*dry)
        # Change the stock under the AO too, avoiding a circular halo
        # where the old substrate would otherwise show around the bezel.
        c[ground]=base
        slope=rng.uniform(-.8,.61)
        brushing=field(.43*x-.09*y,1.42*y+slope*x+.42*dry,2.12,seed+6)
        c[free&(brushing+.32*fine>1.43)]=0 if base==144 else 151
        c[ground&(rub>.39)]=151
        c[ground&(rub>.72)]=41
        c[ground&(scratch>.42)]=232
        c[ground&(scratch>.87)]=28
        c[ground&(scratch>1.37)]=33
        c[free&(seat>.15)]=152
        c[free&(seat>.51)]=27
        r[free&(brushing+.21*dry>1.16)]=111
        r[free&(brushing+.21*dry< -1.39)]=170
        r[free&(rub>.17)]=111
        r[free&(rub>.39)]=43
        r[free&(rub>.61)]=9
        r[free&(scratch>.35)]=150
        r[free&(scratch>.82)]=5
    store(color,rect,c)
    store(orm,rect,r)
    return int(old.sum())


def case(a,sheet,layer,rect,rate):
    # Just the forward flat of the case, clear of repeated UV strips,
    # printing and the central pressing. Darken only the original gull
    # gray. The case remains passive under the legend light.
    color,orm=sheet(a,layer),sheet(a,layer-1)
    c,r=[np.array(p.crop(rect)) for p in (color,orm)]
    rear=layer==8
    h,w=c.shape
    j,i=np.indices(c.shape)
    x,y=(i+.5-w/2)/rate,(j+.5)/rate
    grain=field(x,y,.78,layer+10)
    stroke=field(.34*x+.12*y,1.8*y-.43*x,1.2,layer+61)
    raw,dim,dark=(1,143,52) if rear else (2,190,75)
    gloss,soft=(10,43) if rear else (9,111)
    free=(c==raw)&((r==0)|(r==gloss))
    land=np.hypot(abs(x)-49.5,y-7.65)
    rib=abs(x)-53
    lip=bell((rib-.58)/1.08)+bell((y-1.3)/1.1)
    sweep=bell((land-3.35)/1.13)
    shade=(.81+.29*grain+.34*stroke)*(lip+sweep)
    c[free&(shade>.23)]=dim
    c[free&(shade>.68)]=dark
    r[free]=0
    r[free&(shade>.12)]=soft
    r[free&(shade>.46)]=gloss
    store(color,rect,c)
    store(orm,rect,r)


def apply(a,sheet,repack):
    color,orm=sheet(a,5),sheet(a,4)
    for pic,ids,expected in (
        (color,[0,41,144,151,232,28,152,27,33],[[28,30,33],[34,36,39],[26,29,31],
            [30,33,36],[38,42,46],[57,60,64],[20,22,24],[13,15,17],[72,76,80]]),
        (orm,[0,9,111,43,150,5,170],[[255,g,6] for g in (148,133,143,140,124,112,149)]),
        (color,[2,190,75],[[110,118,121],[107,115,118],[104,111,115]]),
        (sheet(a,8),[1,143,52],[[110,118,121],[107,115,118],[102,109,112]]),
        (sheet(a,7),[0,10,43],[[255,g,6] for g in (148,133,140)])):
        assert pic.mode=='P' and np.array_equal(np.array(pic.getpalette()).reshape(-1,3)[ids],expected)
    # Distinguish the two lighting banks from the truly shared tiles.
    for name,own,other in (('Pilot',FRONT,REAR),('Instructor',REAR,FRONT)):
        _,_,uv,tri=a.unpack((name+'_Panels','Console_Color_PBR'))
        footprints=uv[tri]
        def hits(rect):
            return ((footprints.max(1)>rect[:2])&(footprints.min(1)<rect[2:])).all(1).sum()
        assert hits(own)==2 and not hits(other) and all(hits(r)==2 for r in COMMON)
    cleared=sum(plate(a,sheet,*bank) for bank in BANKS)
    cleared+=sum(plate(a,sheet,rect) for rect in COMMON)
    case(a,sheet,5,(8,1308,337,1361),2.325)
    case(a,sheet,8,(9,262,416,365),2.875)
    print('Replaced scattered console polish on',cleared,'blank texels')
