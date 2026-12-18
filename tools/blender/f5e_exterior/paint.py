"""Mirrored half-shell atlas and conformal transfer artwork for 01549.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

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


def transfers(out):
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


def relief(out,height,density,skin):
    """Broad, shallow dishing between frames. Keep flat islands neutral."""
    from PIL import Image
    from ocs_mil_std.pbr_bake import heightfield_to_opengl_normal_rgb8
    if skin:
        y,x = np.ogrid[:height.shape[0],:height.shape[1]]
        wave = np.cos(x*.033)+np.sin(y*.031)
        height += (.27*wave).astype(np.float32)
    normal = heightfield_to_opengl_normal_rgb8(height,density)
    im = Image.fromarray(normal)
    im.save(out,optimize=True)


def weather(out):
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
            box = xx-1.55,yy-ry,xx+1.55,yy+ry
            c.ellipse(box,84,outline=rng.randrange(170,228),width=.85)
            r.arc(box,34,132,174,.65)
            if rng.random()<.12:
                o.line((xx+2,yy,xx+rng.randrange(22,113),yy+rng.randrange(-3,4)),rng.randrange(40,130),2)

    def seam(points):
        c.line(points,207,1)
        r.line([(x+1,y+1) for x,y in points],128,1)

    def dzus(x,y,angle):
        aspect = 1.95 if y<1318 else 1.
        ring = (x-3,y-3*aspect,x+3,y+3*aspect)
        c.ellipse(ring,outline=205,width=1.25)
        r.arc(ring,15,120,fill=185)
        dx,dy = 2*cos(angle),2*aspect*sin(angle)
        c.line((x-dx,y-dy,x+dx,y+dy),207)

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
        p.rounded_rectangle(box,15,rng.randrange(117,137))
        c.rounded_rectangle(box,15,outline=205,width=2)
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
                p.rectangle((x,y,u,v),128+rng.randrange(-6,7))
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
    # Recessed inspection panel ahead of the static port.
    for mask,value in ((p,125),(c,0),(o,0),(r,0)):
        mask.rectangle((1780,635,1860,727),value)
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
    # Burnished aft barrel, exposed stainless splice straps and doublers.
    # Start at station 12.1 on the second longitudinal UV island.
    for canvas,value in [(p,128),(c,0),(o,0),(r,0)]:
        canvas.rectangle((2762,1358,4095,2668),value)
    for j,(x,u) in enumerate(zip((2762,3016,3292,3564,3798,3947),(3016,3292,3564,3798,3947,4050))):
        for y,v in zip((1358,1595,1798,2038,2300,2492),(1595,1798,2038,2300,2492,2668)):
            p.rectangle((x,y,u,v),rng.randrange(115,142))
            seam([(x,y),(u,y)])
            fasteners(x+12,y+6,u-12,y+6,17)
            if j in (1,3,4) and y in (1798,2300):
                box = x+28,y+26,u-24,v-31
                p.rounded_rectangle(box,10,156)
                c.rounded_rectangle(box,10,outline=200,width=1.5)
                for xx in (x+38,u-34):
                    for yy in range(y+38,v-36,32):
                        dzus(xx,yy,.4)
                latch(x+61,y+88)
        p.rectangle((x-9,1358,x+9,2668),151)
        for s in (-1,1):
            seam([(x+s*10,1358),(x+s*10,2668)])
            fasteners(x+s*5,1358,x+s*5,2668,14)
        for _ in range(21):
            y = rng.randint(1385,2644)
            o.polygon([(x+10,y),(u,y+3),(x+10,y+7)],rng.randint(26,103))
    # One high-density strip for structural rails, jambs and their screws.
    for canvas,value in [(p,137),(c,0),(o,0),(r,0)]:
        canvas.rectangle((100,2680,2400,2783),value)
    for x in range(132,2380,78):
        c.ellipse((x-6,2727,x+6,2737),90,outline=215,width=1.5)
        r.arc((x-6,2727,x+6,2737),33,153,212)
        c.line((x-4,2733,x+4,2731),245,1.5)
    for y in (2711,2753):
        seam([(106,y),(2395,y)])
    for x,y,text in [(1130,731,"OIL"),(2376,795,"LIFT"),(1525,2121,"DRAIN"),
                     (2259,2183,"HYD"),(3090,2100,"HOT")]:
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
    shade = surface + mottling + grain - 85*groove + 47*edge - 72*stain
    # Heat tint and trailing soot remain local to the liner UV island.
    liner = np.s_[143:1247,3768:4041]
    y,x = np.mgrid[143:1247,3768:4041]
    cross = (x-3904)/106.
    hot = np.exp(-2*cross**2-((y-990)/295)**2)
    bore = (abs(cross)<1)&(y>179)&(y<1211)
    soot = np.clip(.47*bore+.59*hot+.016*np.sin(x*.24)*hot,0,1)
    # Reserve a tile clear of all flying surfaces for the continuous
    # inlet throat. Fade direct colour, ambient and normal relief together.
    tile = np.s_[3460:4040,3568:4050]
    depth = np.clip((np.arange(3568,4050)-3596)/420,0,1)
    falloff = (1-depth)**2.1
    lip = np.exp(-((depth-.018)/.042)**2)
    aft = np.s_[1358:2669,2762:]
    t = np.linspace(0,1,1334)
    tint = [(143,146,150),(169,163,149),(142,129,111),(102,95,109),
            (92,104,123),(126,114,105),(166,151,133)]
    colors = [np.interp(t,[0,.23,.48,.70,.82,.90,1],v) for v in zip(*tint)]
    brushed = mist(16,2880)[aft]*12
    def save(name,channels,fmt):
        for i,ch in enumerate(channels):
            if name=="Alloy":
                ch[tile] = (np.array([150,159,163])[i]+shade[tile]+28*lip)*falloff+13
                ch[aft] = colors[i]+shade[aft]+brushed
                ch[liner] -= soot*[130,149,165][i]
                # Fall into the shadow of the first curved duct section.
                ch[2800:3420,3780:4040] *= np.interp(np.arange(260),[0,132,194,250],[.88,.81,.68,.40])
            else:
                ch[tile] = [44+206*falloff-51*groove[tile],182-72*lip-45*edge[tile],88+116*lip][i]
                ch[aft] = [ch[aft],99+surface[aft]*.82+brushed*1.6+60*stain[aft],
                           204+.82*surface[aft]+37*edge[aft]-36*groove[aft]][i]
                ch[liner] = [ch[liner]-65*soot,78+98*soot-21*edge[liner],218-65*soot][i]
        im = Image.fromarray(np.stack([np.clip(c,0,255).astype(np.uint8) for c in channels],axis=2))
        im.save(out/(name+fmt),quality=90 if name=='Alloy' else 86,optimize=True,subsampling=2)
    save("Alloy",[178+shade,189+shade,198+shade],".jpg")
    save("ORM",[249-81*groove-34*stain,137+surface*2+mottling*2-41*edge+77*stain,
                87+surface*1.35+edge*124-39*groove],".jpg")
    height = -.38*groove+.08*edge
    relief(out/"Normal.png",height,.56,True)


if __name__ == "__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    target = Path(sys.argv[1])
    target.mkdir(exist_ok=True,parents=True)
    transfers(target)
    weather(target)
