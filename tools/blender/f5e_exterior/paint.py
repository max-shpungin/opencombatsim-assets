"""Mirrored half-shell atlas and conformal transfer artwork for 01549.

SPDX-License-Identifier: LGPL-3.0-only — Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors (https://github.com/max-shpungin/opencombatsim-assets).

Run with host Python (Pillow and NumPy). No fonts or file-backed artwork.
"""
from math import sin, cos, pi
from pathlib import Path
import random
import sys

import numpy as np

# Pixel rectangles, top left first. Leave gutters for mip filtering.
ART = {
    "49": (24, 24, 2000, 1150), "01549": (24, 1220, 2000, 464),
    "service": (24, 1740, 2000, 268),
    "E": (24, 24, 904, 792), "PULL": (1090, 24, 580, 620),
    "RESCUE": (24, 864, 1500, 352), "USAF": (28, 1825, 884, 200),
    "star": (20, 1268, 1130, 530), "data": (1200, 1380, 804, 326),
    "intake": (974, 678, 1040, 150),
}
NUMBERS = ("49","01549","service")
SERVICE_LABELS = ((1130,731,"OIL"),(2376,795,"LIFT"),(1525,2121,"DRAIN"),
                  (2259,2183,"HYD"),(3090,2100,"HOT"))
LABEL_ART = {name: (1560, 865+i*83, 440, 73)
             for i,name in enumerate(("OIL","LIFT","DRAIN","HYD","HOT","FUEL"))}


def transfers(out, *, lettering=False):
    from PIL import Image, ImageDraw
    from ocs_mil_std.typography import MS33558_GLYPHS
    ink, red, gold = "#101927", "#ac2223", "#ffbc2f"
    white, navy = "#fffdf0", "#102447"
    scale = 3
    def box(key):
        return [v*scale for v in ART[key]]
    def save(name):
        im.resize((2048,2048),Image.Resampling.LANCZOS).save(out/name,optimize=True)
    im = Image.new("RGBA", (2048*scale, 2048*scale))
    pen = ImageDraw.Draw(im)

    def letters(key, label=None, color=ink, area=(.04,.08,.96,.92), weight=.145, border=None):
        x,y,w,h = box(key)
        l,t,r,b = area
        label = label or key
        step, cap = (r-l)*w/len(label), (b-t)*h
        for paint, thickness in ([(border, weight+.095)] if border else []) + [(color,weight)]:
            for i,c in enumerate(label):
                for path in MS33558_GLYPHS[c]:
                    pts = [(x+l*w+step*(i+.5+(u-3)/8.5), y+t*h+cap*(1-v/8)) for u,v in path]
                    pen.line(pts, fill=paint, width=round(cap*thickness), joint="curve")
                    if pts[0] == pts[-1]:
                        pen.line(pts[-2:]+pts[1:2],fill=paint,width=round(cap*thickness),joint="curve")

    # Draw both aircraft digits against a single cap line and baseline.
    # Closed paths avoid the unequal square and rounded stroke terminals
    # that a single-line instrument font gives the 4 and 9.
    x,y,w,h = box("49")
    for offset,outer,counter in [
        (95,[(0,613),(466,0),(665,0),(665,613),(780,613),(780,778),
             (665,778),(665,1000),(491,1000),(491,778),(0,778)],
            [(202,613),(491,223),(491,613)]),
        (1115,[(0,154),(154,0),(617,0),(776,154),(776,845),(617,1000),
               (151,1000),(0,849),(0,742),(174,742),(174,781),(229,836),
               (545,836),(602,778),(602,593),(547,634),(154,634),(0,480)],
              [(174,221),(231,164),(545,164),(602,221),(602,412),(545,469),
               (231,469),(174,412)])]:
        def contour(points):
            return [(x+(offset+u)*scale,y+(75+v)*scale) for u,v in points]
        a,b = contour(outer),contour(counter)
        pen.polygon(a,"#9c2025")
        pen.polygon(b,(0,0,0,0))
        for path in (a,b):
            pen.line(path[-1:]+path+path[:1],gold,38*scale,joint="curve")
    letters("01549")
    letters("service","U. S. AIR FORCE",area=(0,.1,1,.9))
    save("Numbers.png")
    im.paste((0,0,0,0),(0,0,*im.size))
    letters("USAF",weight=.153)
    x,y,w,h = box("star")
    cx,cy = x+w/2,y+h/2
    for p,col in [(0,navy),(22*scale,white)]:
        pen.rectangle((x+p,cy-99*scale+p,x+w-p,cy+99*scale-p),col)
    pen.rectangle((x+22*scale,cy-25*scale,x+w-22*scale,cy+25*scale),red)
    pen.ellipse((cx-h/2,y,cx+h/2,y+h),navy)
    pen.polygon([(cx+sin(i*pi/5)*r*scale,cy-cos(i*pi/5)*r*scale)
                 for i,r in enumerate([241,92]*5)],white)
    x,y,w,h = box("E")
    for inset,col in [(0,red),(27,white),(42,red)]:
        inset *= h/580
        pen.polygon([(x+1.73*inset,y+inset),(x+w-1.73*inset,y+inset),
                     (x+w/2,y+h-2*inset)],col)
    letters("E","DANGER",white,(.265,.135,.735,.216))
    letters("E",color=white,area=(.37,.273,.63,.496),weight=.17)
    letters("E","SEAT",white,(.395,.555,.605,.603))
    x,y,w,h = box("PULL")
    pen.rounded_rectangle((x,y,x+w,y+h),48*scale,gold,ink,16*scale)
    letters("PULL",area=(.04,.64,.96,.82))
    pen.line([(x+w*.5,y+h*.12),(x+w*.5,y+h*.4)],ink,32*scale)
    pen.polygon([(x+w*.33,y+h*.34),(x+w*.67,y+h*.34),(x+w*.5,y+h*.52)],ink)
    x,y,w,h = box("RESCUE")
    for a,col in [(0,ink),(h*.06,gold)]:
        pen.polygon([(x+a*1.65,y+h/2),(x+w*.193+a,y+a),(x+w-a,y+a),
                     (x+w-a,y+h-a),(x+w*.193+a,y+h-a)],col)
    letters("RESCUE",area=(.178,.252,.971,.748),weight=.16)
    for i,label in enumerate(("F-5E   01549","EMERGENCY CANOPY RELEASE","OPEN PANEL  PULL HANDLE","STAND CLEAR OF CANOPY")):
        letters("data",label,ink,(.02,.04+.25*i,.49 if not i else .98,.18+.25*i))
    letters("intake","DANGER   INTAKE",red)
    if lettering:
        # Spare space to the right of RESCUE, clear of the data placard.
        for label, (u,v,width,height) in LABEL_ART.items():
            cap = height*.76
            for i,char in enumerate(label):
                for path in MS33558_GLYPHS[char]:
                    pen.line([((u+width/2+cap*(i-len(label)/2+.1+x/8))*scale,
                               (v+height*.88-cap*y/8)*scale) for x,y in path],
                             "#34404c",round(cap*.14*scale),joint="curve")
    save("Transfers.png")


class Draft:
    """Draw in atlas units, resolving coverage once for every PBR mask."""
    def __init__(self,mode,size,fill=0):
        from PIL import Image, ImageDraw
        self.size = size
        self.image = Image.new(mode,tuple(2*v for v in size),fill)
        self.pen = ImageDraw.Draw(self.image)

    def resolve(self):
        from PIL import Image
        image = self.image.resize(self.size,Image.Resampling.LANCZOS)
        del self.pen,self.image
        return image

    @staticmethod
    def coords(points):
        if isinstance(points[0],(list,tuple)):
            points = [v for pair in points for v in pair]
        return tuple(round(2*v) for v in points)

    def line(self,points,fill,width=1):
        self.pen.line(self.coords(points),fill,round(2*width),joint="curve")

    def polygon(self,points,fill):
        self.pen.polygon(self.coords(points),fill)

    def rectangle(self,box,fill=None,outline=None,width=1):
        self.pen.rectangle(self.coords(box),fill,outline,round(2*width))

    def rounded_rectangle(self,box,radius,fill=None,outline=None,width=1):
        self.pen.rounded_rectangle(self.coords(box),2*radius,fill,outline,round(2*width))

    def ellipse(self,box,fill=None,outline=None,width=1):
        self.pen.ellipse(self.coords(box),fill,outline,round(2*width))

    def arc(self,box,start,end,fill,width=1):
        self.pen.arc(self.coords(box),start,end,fill,round(2*width))

    def stencil(self,x,y,label,color,h=8):
        from ocs_mil_std.typography import MS33558_GLYPHS
        for i,char in enumerate(label):
            for line in MS33558_GLYPHS[char]:
                self.line([(x+h*(i+u/8),y+h*(1-v/8)) for u,v in line],color,h*.15)


def relief(out,height,density):
    """Retain a neutral normal between stamped features."""
    from PIL import Image
    from ocs_mil_std.pbr_bake import heightfield_to_opengl_normal_rgb8
    normal = heightfield_to_opengl_normal_rgb8(height,density)
    im = Image.fromarray(normal)
    im.save(out,optimize=True)


def _gun_finish(grain):
    """Front atlas gutter. Strip coordinates correspond to gun_deck.atlas().
    Derive colour, roughness and shallow tooling marks from the same masks.
    """
    from PIL import Image
    rng = np.random.default_rng(317)
    tiles = []

    def patch(y0,y1):
        tile = np.s_[y0:y1,24:672]
        y,x = np.mgrid[tile]
        def field(w,h):
            src = Image.fromarray(rng.normal(size=(h,w)).astype(np.float32))
            return np.asarray(src.resize((x.shape[1],x.shape[0]),Image.Resampling.BICUBIC))
        return tile,x,y,field(23,13)+.62*field(122,74)+.38*grain[tile]

    def finish(value,ao,rough,metal,height,tint):
        color = [value-3+tint,value+1,value+5-tint]
        tiles.append((tile,color,[ao,rough,metal],height))

    def band(a,width):
        return np.exp(-(a/width)**2)

    tile,x,y,g = patch(24,322)
    # Worn blue-black tube. The machined face breaks into small catches of
    # light at its two edges. Keep the transition to the bore fully dark.
    phase = (x-48)*np.pi/300
    face = np.clip((y-201)/9,0,1)
    wear = np.clip(.53+.15*np.sin(phase*7)+.21*g,0,1)
    roll = band(y-207,4)+band(y-250,3)
    fade = np.clip((276-y)/21,0,1)
    steel = (57+12*band(y-184,42)+g*3+face*(26+12*g)+68*wear*roll)
    finish(4+fade*steel,6+fade*233,192-fade*(90+24*roll+6*g),
           211+32*roll,.032*g*face+roll*.08,face*(5+4*g))

    tile,x,y,g = patch(328,612)
    # The unrolled liner follows 16/6/16/6 perimeter intervals.
    u,v = (x-48)*44/600,(y-354)/202
    joint = np.minimum.reduce([abs(u-n) for n in (0,16,22,38,44)])
    corner = band(joint,.7)
    roll = band(joint-.48,.09)+band(v-.11,.022)+band(v-.89,.025)
    fold = band(joint-.35,.07)+band(v-.135,.023)
    hollow = np.maximum(band(v,.16),band(v-1,.21))
    lip = band(v-.04,.04)
    d = np.hypot((joint-1.15)*13.6,(v-.205)*202)
    marks = band(d-3.4,.9)
    streak = np.exp(-3.5*v.clip(0,1))*np.sin(.36*x+g*.25)
    finish(74+g*5-28*hollow-20*corner+37*roll-23*fold+21*lip-28*marks+5*streak,
           206-90*corner-85*hollow-25*fold,160+10*g-44*roll-27*lip,
           143+55*roll,.19*roll-.24*fold-.43*marks+.02*g,4*streak)

    tile,x,y,g = patch(620,920)
    # The two pressed cheeks share the same form but pick up different wear.
    u,v = (x-np.where(x<346,191,501))/2210,(846-y)/1840
    radial = np.hypot(u,v)
    rim = band(radial-.0183,.00105)
    ridge = band(radial-.0205,.00082)
    flame = np.clip((.067-v)*14,0,1)
    wear = np.clip(.69+g*.15+.09*np.sin(37*np.arctan2(v,u)),0,1)
    panel = np.hypot((u+.006)/.015,(v-.059+.17*u)/.026)
    pressed = np.clip((.97-panel)*6,0,1)
    stripe = band(panel-1,.08)
    finish(107+6*g-44*flame-23*pressed+wear*(74*rim+34*ridge)+26*stripe,
           235-32*pressed-56*band(v-.107,.023),117+39*flame+8*g-52*rim,
           205-55*flame+31*rim,.34*stripe+.1*ridge-.62*pressed+.032*g,
           5*g*flame+11*band(radial-.024,.009))

    tile,x,y,g = patch(928,1280)
    # Curved doubler and hinge strap. Recessed heads with a glint on one side.
    strap = x<170
    dx = np.where(strap,x-104,abs(x-346)-112)
    dy = abs(y-1112)-104
    radius = np.hypot(dx,dy)
    seat = band(radius-9,1.35)
    head = np.clip((8-radius)*.68,0,1)
    line = band(np.minimum(abs(dx),abs(dy)),1.25)*head
    step = np.where(strap,abs(x-104)-19,np.maximum(abs(x-346)-128,abs(y-1112)-121))
    fold = band(step,2)
    stamp = band(step+4,1.7)
    rub = np.clip(.72+.21*g,0,1)*fold
    root = band((y-1112)-.18*(x-346)-4,25)+band((y-1112)-.18*(x-346)-86,24)
    finish(102+g*6+48*rub-32*root-44*seat+35*head-60*line-19*stamp,
           226-67*root-82*seat,135+7*g+20*root-34*head-44*rub,
           174+41*head+39*rub,.2*fold-.24*stamp-.58*seat-.38*line+.25*head+.02*g,3+3*g)
    return tiles


def weather(out, *, lettering=False, gun_doors=False, livery=None, spine=None, detailing=None):
    from PIL import Image,ImageFilter
    from ocs_mil_std.pbr_bake import verify_normal_concavity
    verify_normal_concavity()
    rng = random.Random(1549)
    size = (4096,4096)
    p,c,r,o = (Draft("L",size,i) for i in (128,0,0,0))

    def fasteners(x,y,u,v,step=24):
        count = int(max(abs(x-u),abs(y-v))/step)
        for i in range(count):
            a = (i+.5)/count
            xx,yy = x*(1-a)+u*a,y*(1-a)+v*a
            # The narrow forward barrel has nearly twice as many texels
            # per metre around the girth as it does along the station axis.
            ry = 2.85 if yy<1318 else 1.55
            if spine and 3293<=xx<=3810 and yy<=318:
                ry = 1.24  # Dorsal arch has its own girth scale.
            under_sill = spine and 2100<xx<3030 and 390<yy<538
            if under_sill:
                ry = 2.04
            # At each frame let the longitudinal row own the intersection.
            # Consume the same wear samples even if a rivet is omitted.
            omit = under_sill and x==u and 422<yy<463
            box = xx-1.55,yy-ry,xx+1.55,yy+ry
            shade = rng.randrange(211,254)
            if not omit:
                c.ellipse(box,44,outline=shade,width=.85)
                r.arc(box,34,132,174,.65)
            if rng.random()<.12:
                trail = (xx+2,yy,xx+rng.randrange(22,113),yy+rng.randrange(-3,4))
                tone = rng.randrange(40,130)
                if not omit:
                    o.line(trail,tone,2)

    def seam(points):
        c.line(points,226,1)
        r.line([(x+1,y+1) for x,y in points],103,.5)

    def dzus(x,y,angle):
        aspect = 1.95 if y<1318 else 1.
        if spine and y==454 and 2100<x<3030:
            aspect = 1.32
            if min(abs(x-frame) for frame in (2280,2660,2940))<12:
                x -= 17
        ring = (x-3,y-3*aspect,x+3,y+3*aspect)
        c.ellipse(ring,outline=244,width=1)
        r.arc(ring,15,120,fill=185)
        dx,dy = 2.3*cos(angle),2.3*aspect*sin(angle)
        c.line((x-dx,y-dy,x+dx,y+dy),253,1.5)

    def latch(x,y):
        # Recessed surround, inset tongue, pivot, spring catch and wear.
        box = (x-6,y-17,x+6,y+17)
        p.rounded_rectangle(box,4,119)
        c.rounded_rectangle(box,4,outline=204,width=1)
        r.rounded_rectangle((x-4,y-15,x+4,y+12),2,fill=71)
        c.rectangle((x-3,y+7,x+3,y+12),fill=189)
        c.line((x-5,y-9,x+5,y-9),174,2)
        r.line((x-4,y-8,x+4,y-8),204)
        for xx in (x-3,x+3):
            c.ellipse((xx-.75,y-13.75,xx+.75,y-12.25),224)

    def door(x,y,w,h):
        box = x,y,x+w,y+h
        for mask in (c,r,o):
            mask.rounded_rectangle(box,15,0)
        p.rounded_rectangle(box,15,128+2*rng.randrange(-6,6))
        c.rounded_rectangle(box,15,outline=231,width=1)
        for j in (y+8,y+h-8):
            fasteners(x+3,j,x+w-3,j,30)
        if w>100:
            latch(x+15,y+h//2)

    for k,(a,b) in enumerate([(8,1318),(1358,2668),(2810,4086)]):
        # Skin laps on station frames, staggered longitudinal joints and
        # smaller inspection covers. Keep the dorsal strip relatively quiet.
        xs = ([0,758,1040,1530,2070,2280,2660,2940,3440,3820,4095],
              [0,317,687,1223,1765,2060,2410,2940,3230,3560,3950,4095],
              [0,348,708,1186,1452,1776,2074,2486,2795,3246,3620,4095])[k]
        for i,(x,u) in enumerate(zip(xs,xs[1:])):
            ys = [a,a+176,a+385,a+726,a+1001,b]
            if i%3==1:
                ys.pop(1)
            for j,(y,v) in enumerate(zip(ys,ys[1:])):
                p.rectangle((x,y,u,v),128+2*rng.randrange(-6,7))
                seam([(x,y),(u,y)])
                fasteners(x,y+7,u,y+7,27)
                if rng.random()<.34 and v-y>150 and u-x>230:
                    w,h = rng.randrange(72,168),rng.randrange(65,110)
                    if k!=0 or x<2940:
                        start = 117 if k==1 and not x else x+40
                        if k==1 and x==2060:
                            start = 2210  # Clear the auxiliary door jambs.
                        door(start,y+34,w,h)
            seam([(x,a),(x,b)])
            fasteners(x+7,a,x+7,b)
            if i%3==0:
                fasteners(x-8,a,x-8,b)
            for j in range(15):
                y = rng.randrange(a,b)
                length = rng.randrange(75,455)
                width = rng.randrange(3,18)
                o.polygon([(x,y),(x+length,y+rng.randrange(-7,8)),(x,y+width)],rng.randrange(23,73))
        for x in xs[1:-1]:
            for y in range(a+208,a+380,42):
                dzus(x+13,y,rng.random()*pi)
    if spine:
        spine(p,c,r,o)
    # Recessed inspection panel ahead of the static port.
    door(1783,638,74,86)
    for x in (1801,1838):
        for y in (665,682,699):
            dzus(x,y,rng.random()*pi)
    # Fastener strips under the canopy. The crown atlas is mapped by
    # arc length and longitudinal station independently of collar sweep.
    seam([(2025,442),(2220,431),(3026,431),(3110,404)])
    fasteners(2228,438,3024,438,17)
    for x in range(2140,3026,57):
        dzus(x,454,rng.random()*pi)
    for x in (1388,1704,2015,2228):
        latch(x,536)
    for x,y in [(1202,512),(1970,630),(2846,691),(3618,697),(1260,1940)]:
        for i in range(7):
            o.polygon([(x,y+i*2),(x+8,y+i*2+2),(x+rng.randrange(55,223),y+3+i*2)],
                      rng.randrange(43,105))
    # Short, tapering deposits trail the M39 troughs, service latches
    # and aft engine panels. Keep the mirrored tail in painted lacquer.
    for x,y,length in [(1138,329,314),(1171,363,221),(1550,740,176),
                       (2228,550,209),(3240,2140,380),(3570,2260,395)]:
        for j in range(12):
            v = y+rng.randrange(-15,16)
            o.polygon([(x,v-2),(x,v+3),(x+rng.randint(length//4,length),v+6)],
                      rng.randint(36,114))
    # Two columns of staggered, individually punched bleed holes. Their
    # highlights are in the same relief and roughness maps as the panels.
    for canvas,value in [(p,128),(c,0),(o,0),(r,0)]:
        canvas.rectangle((3750,2790,4060,3430),value)
    for left in (3824,3909):
        for bank in range(5):
            top = 2891+90*bank
            for j in range(16):
                for i in range(14):
                    x,y = left+5*i+2*(j%2),top+5*j
                    c.ellipse((x-1,y-1,x+1,y+1),255)
                    r.line((x-1,y+2,x+1,y+2),155)
    for x in (3809,3899,3993):
        fasteners(x,2884,x,3340,17)
    for y in (2878,3348):
        fasteners(3802,y,4002,y,18)
    for bank in range(5):
        top = 2886+90*bank
        for x in (3819,3904):
            c.rounded_rectangle((x,top,x+79,top+85),4,outline=158)
    # The D return is unwrapped separately, with a darkening axial run
    # and a rolled leading edge. Alternate panel splices along the duct.
    for canvas,value in [(p,128),(c,0),(o,0),(r,0)]:
        canvas.rectangle((3568,3460,4050,4040),value)
    for x in (3604,3634,3722,3827,3952):
        seam([(x,3486),(x,4004)])
        fasteners(x+4,3490,x+4,4000,13)
    for y in range(3490,4002,85):
        seam([(3608,y),(4017,y)])
        fasteners(3611,y+4,4012,y+4,16)
    # Keep the aft barrel in the same painted lap pattern as the waist.
    # The recessed nozzle sockets have an independent circumferential strip.
    for mask,value in ((p,128),(c,0),(r,0),(o,0)):
        mask.rectangle((2432,2680,4078,2783),value)
    for x in range(2460,4061,100):
        seam([(x,2686),(x,2776)])
        fasteners(x+9,2690,x+9,2773,20)
    for y in (2710,2757):
        seam([(2440,y),(4070,y)])
    # One high-density strip for structural rails, jambs and their screws.
    for canvas,value in [(p,137),(c,0),(o,0),(r,0)]:
        canvas.rectangle((100,2680,2400,2783),value)
    for x in range(132,2380,78):
        c.ellipse((x-6,2727,x+6,2737),90,outline=215,width=1.5)
        r.arc((x-6,2727,x+6,2737),33,153,212)
        c.line((x-4,2733,x+4,2731),245,1.5)
    for y in (2711,2753):
        seam([(106,y),(2395,y)])
    for x,y,text in SERVICE_LABELS:
        if not lettering:
            p.stencil(x,y,text,47,9)
        p.line((x,y+14,x+48,y+14),68,1.5)
    # Rolled stainless gun trough, with a narrow row of flush fasteners.
    for canvas,value in [(p,128),(c,0),(o,0),(r,0)]:
        canvas.rectangle((3760,130,4056,1260),value)
    for inset in (3,23):
        c.rectangle((3776+inset,160+inset,4032-inset,1230-inset),outline=191,width=2)
    for x in (3789,4019):
        for y in range(195,1220,74):
            c.ellipse((x-6,y-6,x+6,y+6),outline=242,width=3)
            r.ellipse((x-3,y-3,x+3,y+3),225)
    if gun_doors:
        # Keep the stock panel joint and access hatch off the moving skin.
        for canvas, value in ((c,0),(o,0),(r,0)):
            canvas.rectangle((942,185,1350,392),value)
        panel = [(962,393),(962,184),(1339,184),(1339,342),
                 (1092,374),(1092,393)]
        p.polygon(panel,128)
        # The fixed blast panel wraps around a notch for the door. Follow
        # the sloping arc-length UVs rather than crossing the lip of the slot.
        seam(panel)
        for i,(x,y) in enumerate(((975,205),(975,245),(975,285),(975,326),(975,367),
                                  (1007,195),(1055,193),(1104,207),(1104,354),
                                  (1132,207),(1178,207),(1224,207),(1270,207),
                                  (1314,207),(1328,245),(1328,294),(1316,329),
                                  (1272,334),(1226,340),(1181,345),(1136,350))):
            a = (i*1.97)%pi
            c.ellipse((x-2.5,y-5,x+2.5,y+5),outline=205,width=.85)
            r.arc((x-2,y-4,x+2,y+4),25,145,158)
            for angle in (a,a+pi*.5):
                dx,dy = 1.85*cos(angle),3.6*sin(angle)
                c.line((x-dx,y-dy,x+dx,y+dy),248,1.2)
        # Restrained rubbing behind the muzzle. Keep the door exterior painted.
        for x,y,length in ((1102,291,43),(1165,321,81),(1245,236,55)):
            for k in range(5):
                o.ellipse((x+2*k,y-13+k,x+length-2*k,y+13-k),14+10*k)
        for y in (225,339):
            for x in (1001,1068):
                c.ellipse((x-1.5,y-3,x+1.5,y+3),outline=147,width=.7)
    plate,cut,wear,oil = (mask.resolve() for mask in (p,c,r,o))
    # Correlated tonal wash, with elongated streaks along local airflow.
    noise = np.random.default_rng(49)
    def mist(w,h):
        field = Image.fromarray(noise.integers(0,256,(h,w),dtype=np.uint8))
        return np.asarray(field.resize(size,Image.Resampling.BICUBIC),dtype=np.float32)/255-.5
    stain = np.asarray(oil.filter(ImageFilter.GaussianBlur(2)),dtype=np.float32)/255
    groove = np.asarray(cut,dtype=np.float32)/255
    edge = np.asarray(wear,dtype=np.float32)/255
    surface = np.asarray(plate,dtype=np.float32)-128
    mottling = mist(48,72)*13+mist(148,243)*8+mist(385,465)*4
    grain = noise.normal(0,1.05,size).astype(np.float32)
    # Smooth to zero cross-slope at the mirrored crown and match the
    # weathering at d=7.20, including AO, height and roughness. Keep the
    # horizontal panel lines going through both texture gutters.
    for field in (surface,mottling,grain,groove,edge,stain):
        for y in (22,1372):
            field[y-9:y+10] = field[y+9]
            for i in range(10,42):
                t = (i-10)/32
                field[y+i] = field[y+9]*(1-t)+field[y+i]*t
        # A median rejects individual rivet or chip samples so they cannot
        # turn into long streaks at the edge of either UV island.
        common = .5*(np.median(field[8:1318,3670:3720],axis=1)+
                     np.median(field[1358:2668,49:99],axis=1))
        for y,x,sign in ((8,3742,-1),(1358,18,1)):
            for i in range(-16,78):
                t = min(1,max(0,(i-6)/72))
                col = field[y:y+1310,x+sign*i]
                col[:] = common*(1-t)+col*t
    if detailing:
        detailing.enamel(surface,groove,edge,stain)
    shade = surface + mottling + grain - 109*groove + 38*edge - 72*stain
    # Heat tint and trailing soot remain local to the liner UV island.
    liner = np.s_[143:1247,3768:4041]
    y,x = np.mgrid[143:1247,3768:4041]
    cross = (x-3904)/106.
    hot = np.exp(-2*cross**2-((y-990)/295)**2)
    bore = (abs(cross)<1)&(y>179)&(y<1211)
    soot = np.clip(.47*bore+.59*hot+.016*np.sin(x*.24)*hot,0,1)
    finishes = _gun_finish(grain) if gun_doors else []
    if gun_doors:
        # Replace the old stainless liner tile. The new pressed lip runs
        # from painted skin into a shadowed heel with a smooth transition.
        height_field = np.clip((y-243.5)/192,0,1)
        fade = np.clip((1-np.hypot((x-3904)/110,(y-414)/240))/.28,0,1)
        scuff = np.exp(-2.3*cross**2-((y-261)/67)**2)
        debris = np.clip(.66+grain[liner]*.12+mottling[liner]*.09,0,1)
        track = np.exp(-((abs(cross)-.46)/.23)**2-((y-316)/138)**2)
        soot = np.maximum(np.clip(height_field*fade+.42*scuff*debris*fade+
                          .38*track*debris*fade,0,1),
                          (y>664).astype(float))
        groove[liner] = 0
        edge[liner] = 0
        # In the same island, reserve two small tiles for the pan and inner
        # face. Darken the returns and two mounting rows. Expose rubbed metal
        # along the edges of the stamped sheet. No source imagery is used.
        trim = np.s_[700:1228,3768:4041]
        ty,tx = np.mgrid[700:1228,3768:4041]
        leaf = ty>=960
        u,v = (tx-3904)/110.,(ty-np.where(leaf,1096,828))/110.
        margin = 1-np.maximum(abs(u),abs(v))
        shadow = np.exp(-np.maximum(0,margin)*7)
        bay_grain = mottling[trim]+grain[trim]*2
        rub = np.exp(-((margin-.08)*45)**2)*leaf
        deposit = np.exp(-3.6*(u-.24)**2-13*(abs(v-.03)-.43)**2)
        # Local drain on the floor. Its precise position is illustrative.
        drain = np.hypot(u+.56,(v+.72)*1.65)*(~leaf)+leaf
        relief_band = np.exp(-((drain-.076)*61)**2)
        recess = np.clip((.07-drain)*60,0,1)
        # Pressed floor with a stepped return and shallow longitudinal beads.
        pan = ~leaf
        step = np.exp(-((margin-.114)*43)**2)*pan
        beads = np.hypot((abs(u)-.59)*1.5,np.maximum(abs(v)-.39,0))
        ridge = np.exp(-((beads-.086)*44)**2)*pan
        recess += np.clip((.082-beads)*19,0,1)*.54*pan
        rub += step+.67*ridge
        groove[trim] = .55*rub+.7*relief_band+recess-.86*ridge
        metal = (79+26*leaf+bay_grain+43*rub+59*relief_band-26*deposit
                 -31*shadow)*(1-.88*recess)
    # Reserve a tile clear of all flying surfaces for the continuous
    # inlet throat. Fade direct colour, ambient and normal relief together.
    tile = np.s_[3460:4040,3568:4050]
    depth = np.clip((np.arange(3568,4050)-3596)/420,0,1)
    falloff = (1-depth)**2.1
    lip = np.exp(-((depth-.018)/.042)**2)
    # The last 55 mm of paint collect a little soot. Keep the cone
    # on clean paint and start the heat treatment at the shroud UV seam.
    edge_soot = np.clip(np.arange(47)/31,0,1)**2
    shade[1358:2669,3963:4010] -= (16+mottling[1358:2669,3963:4010])*edge_soot
    collar = np.s_[2680:2784,2432:4079]
    patina = [(105,105,107),(114,99,83),(79,72,84),(57,65,79),(42,44,48)]
    colors = [np.interp(np.arange(104),[0,25,52,76,103],v)[:,None] for v in zip(*patina)]
    patches = livery(grain,mottling,groove) if livery else []
    def save(name,channels,fmt):
        for i,ch in enumerate(channels):
            if name=="Alloy":
                ch[tile] = (np.array([150,159,163])[i]+shade[tile]+28*lip)*falloff+13
                ch[collar] = colors[i]+.66*shade[collar]
                ch[liner] -= soot*[130,149,165][i]
                # Fall into the shadow of the first curved duct section.
                ch[2800:3420,3780:4040] *= np.interp(np.arange(260),[0,132,194,250],[.88,.81,.68,.40])
            else:
                ch[tile] = [44+206*falloff-51*groove[tile],182-72*lip-45*edge[tile],88+116*lip][i]
                ch[collar] = [220-72*groove[collar],98+stain[collar]*36,201+edge[collar]*24][i]
                ch[liner] = [ch[liner]-65*soot,78+98*soot-21*edge[liner],218-65*soot][i]
            if gun_doors:
                paint = [178,189,198][i]+mottling[liner]+grain[liner]
                ch[liner] = (paint*(1-.985*soot) if name=="Alloy" else
                             [249-237*soot,100+122*soot,76+176*soot][i])
                ch[trim] = (metal*[.94,1.,1.06][i] if name=="Alloy" else
                            [218-120*shadow-68*deposit-80*recess,
                             154+29*deposit-30*rub+bay_grain,163+35*rub-78*deposit][i])
                for rect,base,orm,tooling in finishes:
                    ch[rect] = (base if name=="Alloy" else orm)[i]
            if detailing:
                detailing.inlet_finish(ch,name,i,tile,depth,shade,groove,edge,lip)
            for rect,mask,base,orm,relief_delta in patches:
                value = (base if name=="Alloy" else orm)[i]
                ch[rect] += mask*(value-ch[rect])
        im = Image.fromarray(np.stack([np.clip(c,0,255).astype(np.uint8) for c in channels],axis=2))
        im.save(out/(name+fmt),quality=90 if name=='Alloy' else 86,optimize=True,subsampling=2)
    save("Alloy",[178+shade,189+shade,198+shade],".jpg")
    # Green stores perceptual roughness. Restored sheets vary in gloss
    # while oil, abrasion and recesses retain independent local responses.
    lacquer = np.clip(97-.9*surface+1.25*mottling,82,112)
    save("ORM",[249-111*groove-43*stain,lacquer-33*edge+62*stain,
                76+surface*1.5+edge*124-39*groove],".jpg")
    height = -.38*groove+.08*edge
    for rect,base,orm,tooling in finishes:
        height[rect] = tooling
    for rect,mask,base,orm,relief_delta in patches:
        if detailing and detailing.JACKET==rect:
            height[rect] *= 1-mask
        height[rect] += mask*relief_delta
    relief(out/"Normal.png",height,.72)


if __name__ == "__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    target = Path(sys.argv[1])
    target.mkdir(exist_ok=True,parents=True)
    transfers(target)
    weather(target)
