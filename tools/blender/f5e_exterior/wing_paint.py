"""Procedural finishing for the Tiger II wing skins and removable equipment.
Run with the host Python and Pillow. Texture coordinates are in atlas pixels.

SPDX-License-Identifier: LGPL-3.0-only — Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors (https://github.com/max-shpungin/opencombatsim-assets).
"""
import math
from pathlib import Path
import random
import sys

# Paint code, sRGB, perceptual roughness and metal fraction.
CHIPS = {
    "seal": ("24272a",175,8), "black": ("10151a",202,0), "rubber": ("303237",194,0),
    "steel": ("a7adb0",88,210), "piston": ("e0e6e9",46,241), "dark": ("535659",107,174),
    "white": ("dadcd6",117,41), "grey": ("a8b4c0",135,79), "well": ("818787",168,57),
    "olive": ("646343",158,30), "amber": ("efb83d",101,45), "brown": ("87543a",122,55),
    "ceramic": ("876d54",166,60), "burnt": ("564844",150,142), "hot": ("b79572",95,192),
    "navy": ("384247",94,149), "red": ("a93020",113,22), "brass": ("bea068",104,182),
    "blue": ("456a88",98,155), "chalk": ("f2f0df",123,4), "inner": ("525859",176,61),
    "tread": ("1f2225",185,0), "aluminium": ("bec2c5",104,155), "rim": ("94938b",123,96)
}


def chip(key):
    i = list(CHIPS).index(key)
    return 82+170*(i%12),1852+126*(i//12)


def plan(x,d):
    return 32+(d-6)*850,52+(x-.7)*1230


PANEL_FIELDS = ((1.04,7.79,275,141),(1.75,9.67,333,236),(2.83,9.64,246,283),
                (1.02,9.22,268,145),(3.4,9.64,137,85),(2.19,10.27,132,90))


def bake(folder,wing, *, lettering=False,formed_rack=False):
    import numpy as np
    from PIL import Image, ImageFilter
    from ocs_mil_std.pbr_bake import verify_normal_concavity
    verify_normal_concavity()
    rng = random.Random(1986)
    gen = np.random.default_rng(21)
    n = 4096 if wing else 2048
    size = (n,n)
    from f5e_exterior.paint import Draft, relief
    p = Draft("RGB",size,(178,189,198))
    m = Draft("RGB",size,(247,98,76) if wing else (247,137,87))
    c,w,o = (Draft("L",size) for _ in range(3))

    def joint(path,spacing=36):
        c.line(path,201,2)
        w.line([(x+2,y+1) for x,y in path],146,1)
        for (x,y),(u,v) in zip(path,path[1:]):
            length = math.hypot(u-x,v-y)
            count = int(length/spacing)
            for i in range(count):
                t = (i+.5)/count
                a,b = x+(u-x)*t+8*(v-y)/length,y+(v-y)*t-8*(u-x)/length
                c.ellipse((a-2,b-(3 if wing else 2),a+2,b+(3 if wing else 2)),67,outline=rng.randrange(162,223),width=1)
                w.arc((a-2,b-1,a+2,b+3),30,130,156,1)
                if rng.random()<.12:
                    o.polygon([(a,b-2),(a+rng.randrange(20,153),b+1),(a,b+2)],rng.randrange(32,122))

    if wing:
        # Chordwise panels break up the reflection without masking joints.
        ribs = (.91,1.19,1.39,1.76,2.03,2.34,2.58,2.98,3.29,3.59,3.82)
        for x,y in zip(ribs,ribs[1:]):
            for ds in ((8.61,8.61,9.15,9.15),(9.15,9.15,10.03,10.03)):
                def station(u,d):
                    return d+(.516 if d==8.61 else .307 if d==9.15 else -.075)*(u-1.33)
                panel = [plan(u,station(u,d)) for u,d in zip((x,y,y,x),ds)]
                tone = 2*rng.randint(-5,5)
                p.polygon(panel,(178+tone,189+tone,198+tone))
                m.polygon(panel,(248,97-tone,76+3*tone//2))
        def seam(*pts):
            joint([plan(x,d) for x,d in pts])
        for x in ribs:
            d = 6.1+(x-.72)*2.02 if x<1.4 else 8.16+.548*(x-1.4)
            seam((x,d+.03),(x,10.11-.08*(x-1.4)))
        for a,b in [(6.26,7.24),(6.82,7.98),(7.71,8.24)]:
            seam((.73,a),(1.21,b),(1.40,b+.28))
        seam((.71,8.61),(1.33,8.61),(3.88,9.93))
        seam((.79,10.04),(3.86,9.81))
        seam((1.41,8.39),(3.88,9.73))
        seam((1.41,8.46),(3.88,9.80))
        seam((1.35,9.15),(2.48,9.52),(3.85,10.09))
        seam((.8,10.47),(3.86,10.20))
        for x,d,width,height in PANEL_FIELDS:
            a,b = plan(x,d)
            box = (a-width/2,b-height/2,a+width/2,b+height/2)
            for mask in (c,w,o):
                mask.rounded_rectangle(box,28,0)
            tone = -12 if x<2 or d>10 else 10
            p.rounded_rectangle(box,28,(178+tone,189+tone,198+tone))
            m.rounded_rectangle(box,28,(244,98-tone,79+tone))
            w.rounded_rectangle(box,28,outline=166,width=5)
            c.rounded_rectangle(box,28,outline=210,width=2)
            if not lettering:
                p.stencil(a-28,b-6,"LIFT" if x>2 else "FUEL","#495463",11)
            c.rounded_rectangle((a-47,b-17,a-37,b+17),3,outline=180,width=2)
            c.line((a-46,b+8,a-38,b+8),213,3)
            for j in (-1,1):
                for i in range(6):
                    u,v = a+(i/5-.5)*(width-40),b+j*(height/2-12)
                    c.ellipse((u-4,v-5.75,u+4,v+5.75),outline=201,width=2)
                    c.line((u-2,v+3,u+2,v-3),239,2)
        for x in (1.07,1.53,2.41,3.12,3.71):
            for d in ([8.17,8.32,8.47] if x<1.4 else [9.43,9.58,9.73] if x<3.6 else [9.88]):
                a,b = plan(x,d)
                for r in (42,31):
                    c.ellipse((a-r,b-r,a+r,b+r),outline=200,width=2)
                for j in range(8):
                    u,v = a+36*math.cos(j*math.pi/4),b+36*math.sin(j*math.pi/4)
                    c.ellipse((u-2,v-2,u+2,v+2),181)
                o.polygon([(a+30,b-16),(a+258,b+3),(a+35,b+19)],72)
        # A few oil tracks start at the hydraulic access covers.
        for x,d in ((1.04,7.79),(1.02,9.22),(1.75,9.67),(2.83,9.64)):
            a,b = plan(x,d)
            for j in range(6):
                v = b+rng.uniform(-35,35)
                o.polygon([(a+133,v-2),(a+133,v+3),(a+rng.randrange(185,396),v+7)],
                          rng.randint(49,118))
        # Dissimilar sheets and scuffed walkways at the root.
        for i in range(65):
            a,b = rng.randrange(2400,3970),rng.randrange(160,3650)
            o.line((a,b,a+rng.randrange(55,244),b+rng.randrange(-3,5)),rng.randrange(17,110),rng.randrange(2,7))
    else:
        for key,(color,rough,metal) in CHIPS.items():
            x,y = chip(key)
            rect = x-81,y-56,x+81,y+56
            p.rectangle(rect,"#"+color)
            m.rectangle(rect,(241,rough,metal))
        # Oxide bands run down the hot end of the nozzle. Axial burn trails
        # vary between adjacent leaves. The upper tile spans four petals.
        stops = [0,265,488,688,975,1360,1630,1910,2047]
        hues = [(72,72,73),(159,153,137),(185,149,97),(129,87,70),(102,88,110),
                (96,114,132),(130,130,125),(92,83,80),(187,160,125)]
        gradient = np.array([np.interp(np.arange(2048),stops,s) for s in zip(*hues)]).T
        for x,col in enumerate(gradient):
            p.line((x,0,x,517),tuple(map(int,col)))
            m.line((x,0,x,517),(238,round(90+50*x/2048),210))
        for lo in range(10,515,124):
            for y in (lo+8,lo+112):
                joint([(245,y),(605,y),(1822,y)],161)
                o.rectangle((0,y-4,2047,y+4),115)
            for j in range(27):
                y = rng.randint(lo+6,lo+115)
                a = rng.randrange(180,1800)
                o.line((a,y,a+rng.randrange(93,779),y+rng.randint(-1,1)),rng.randrange(29,158),rng.randrange(1,5))
        # The underside sealing leaves see direct flame. Dull and darken
        # their oxide layer, with a narrow pale band around the rolled exit.
        for x,col in enumerate(gradient):
            rgb = tuple(round(v*.48+add) for v,add in zip(col,(31,21,15)))
            p.line((x,381,x,517),rgb)
            m.line((x,381,x,517),(163+round(52*x/2048),141,159))
        for y in (402,475):
            w.line((280,y,1836,y),112,3)
            c.line((280,y+3,1836,y+3),208,3)
        # Soot-darkened ceramic with punched cooling rows.
        for x in range(2048):
            k = x/2047
            p.line((x,524,x,869),(int(53+99*k),int(46+86*k),int(42+68*k)))
            m.line((x,524,x,869),(int(110+115*k),171,42))
        for i in range(9):
            for x in range(60+i*222,166+i*222,16):
                for y in range(533+(x//16%2)*7,865,15):
                    c.ellipse((x-4,y-4,x+4,y+4),255)
                    w.arc((x-4,y-4,x+4,y+5),15,156,157,1)
        # Separate enamel fields for door skins, bay liners, pylon and
        # launcher. All webs, flanges and lightening apertures are mesh.
        for top,bottom,color in ((880,1138,"#d5d8cd"),(1140,1380,"#c5c9bf")):
            p.rectangle((0,top,1024,bottom),color)
            m.rectangle((0,top,1024,bottom),(238,139,41))
            for y,sign in ((top+26,1),(bottom-26,-1)):
                for x in range(40,994,37):
                    c.ellipse((x-2,y-2,x+2,y+2),52,outline=194)
                    w.arc((x-2,y-2,x+2,y+2),25,128,184)
                    if rng.random()<.25:
                        o.polygon([(x-2,y),(x+2,y),(x+rng.randint(-6,6),y+sign*rng.randrange(12,84))],84)
                for i in range(12):
                    o.line((0,y+i*sign,1024,y+i*sign),95-7*i)
            for x in (31,990):
                joint([(x,top+25),(x,bottom-25)],32)
        # Recessed quarter-turn heads, narrow access seams and ID plates
        # remain readable on the short outboards and the long keel mount.
        for y,h in ((900,266),(1210,142)):
            p.rectangle((1032,y-19,2047,y+h+19),"#acb7c1")
            m.rectangle((1032,y-19,2047,y+h+19),(246,136,75))
            for x in (1160,1825):
                joint([(x,y+1),(x,y+h-1)],37)
            for j in range(2):
                for i in range(16):
                    x,v = 1110+i*55,y+23+j*(h-46)
                    if formed_rack and y==900 and j and any(
                            abs(x-pin)<20 for pin in (1347,1443,1621,1717)):
                        # Leave the cross-pin washers a clear seating land.
                        continue
                    # Correct for the longer rail's anisotropic unwrap.
                    rx,ry = (2.5,9) if y==1210 else (5,5)
                    box = x-rx,v-ry,x+rx,v+ry
                    c.ellipse(box,66,outline=228,width=1.5)
                    w.arc(box,28,147,203)
                    c.line((x-rx*.5,v+ry*.57,x+rx*.5,v-ry*.57),245,1.5)
            for x,length in ((1210,124),(1420,240),(1710,69)):
                v = y+h//2
                box = (x,v-33,x+length,v+33)
                p.rounded_rectangle(box,9,"#a2aeb8")
                c.rounded_rectangle(box,9,outline=213,width=1.5)
                for u in (x+10,x+length-10):
                    for t in (v-22,v+22):
                        c.ellipse((u-3,t-3,u+3,t+3),68,outline=219,width=1.5)
                        c.line((u-2,t-1,u+2,t+1),220)
            if y==1210:
                for x in range(1446,1635,24):
                    c.rounded_rectangle((x,v-18,x+5,v+18),2,fill=156)
                    w.line((x+6,v-16,x+6,v+16),165)
                continue
            if formed_rack:
                # A recessed access cover and two slotted quarter turns.
                # The inspection photos do not support a large black ID plate.
                c.rounded_rectangle((1491,v-19,1587,v+19),7,outline=149,width=1)
                for x in (1501,1577):
                    c.ellipse((x-3,v-3,x+3,v+3),45,outline=189,width=1)
                    c.line((x-2,v-1,x+2,v+1),178,1)
                continue
            p.rectangle((1450,v-17,1628,v+16),"#394450")
            p.stencil(1465,v-7,"LOCK", "#ede9d4",14)
            for line in range(3):
                p.line((1543,v-8+line*8,1615-9*line,v-8+line*8),"#cbcabb",3)
        # Door panels and oleo body wraps.
        p.rectangle((0,1391,2047,1772),"#bcc4c7")
        for y in (1422,1723):
            joint([(6,y),(2040,y)],42)
        for x in (67,722,1451,1982):
            joint([(x,1416),(x,1734)],31)
        # Captive latch in a recessed surround.
        c.rounded_rectangle((1590,1508,1750,1607),13,outline=184,width=3)
        c.rounded_rectangle((1611,1532,1729,1583),8,outline=199,width=6)
        w.line((1618,1586,1725,1586),170,3)
        for x in (1603,1737):
            for y in (1520,1595):
                c.ellipse((x-5,y-5,x+5,y+5),179)

        # Rolled recess from shoulder to floor, with a soft dirt line
        # inside the fillet. UV depth follows the actual wall geometry.
        for y in range(1740,1791):
            t = (y-1740)/50
            k = int(227-83*t)
            p.line((1076,y,2024,y),(k,k+3,k-5))
            m.line((1076,y,2024,y),(int(248-75*t),int(116+37*t),48))
        for x in range(1090,2010,36):
            c.ellipse((x-2,1746,x+2,1750),54,outline=197,width=1.5)
        # Moulded rubber sidewall from bead to shoulder. The inscription
        # and balance dot wrap once around the circumference.
        for layer,fill in [(p,"#313236"),(c,0),(o,0),(w,0),(m,(238,194,3))]:
            layer.rectangle((8,1741,1040,1790),fill)
        for y in (1747,1784):
            w.line((10,y,1038,y),64,2)
            c.line((10,y+2,1038,y+2),27)
        p.stencil(131,1760,"NYLON  TUBELESS","#414245",9)
        w.stencil(131,1760,"NYLON  TUBELESS",48,9)
        p.ellipse((723,1758,734,1768),"#b19246")
        for x in range(330,640,7):
            c.line((x,1758,x+3,1771),25)
        # Oleo placard, pressure bands and wiped chrome highlights.
        p.rectangle((189,1442,521,1566),"#28343a")
        p.stencil(208,1453,"SERVICE","#f6e9c9",29)
        p.stencil(209,1496,"NITROGEN","#e2e5db",16)
        for i in range(4):
            p.line((210,1527+i*7,477-39*(i%2),1527+i*7),"#bcc8c5",2)
        for y in (1585,1658):
            p.line((180,y,540,y),"#ae812b",7)
    paint,orm,cut,wear,oil = (mask.resolve() for mask in (p,m,c,w,o))
    def field(width,height):
        grid = Image.fromarray(gen.integers(0,256,(height,width),dtype=np.uint8))
        return np.asarray(grid.resize(size,Image.Resampling.BICUBIC),dtype=np.float32)/255-.5
    streak = np.asarray(oil.filter(ImageFilter.GaussianBlur(2)),dtype=np.float32)/255
    groove = np.asarray(cut,dtype=np.float32)/255
    edge = np.asarray(wear,dtype=np.float32)/255
    weather = field(42,65)*13+field(122,159)*8+field(55,440)*4
    def save(name,im,delta,q):
        rgb = np.asarray(im,dtype=np.float32)
        for i,v in enumerate(delta):
            rgb[:,:,i] += v
        Image.fromarray(rgb.clip(0,255).astype(np.uint8)).save(folder/(prefix+name+".jpg"),quality=q,optimize=True,subsampling=2)
    prefix = "Wing" if wing else "Equipment"
    save("Color",paint,[weather+field(n,n)*3-96*groove-83*streak+46*edge]*3,88)
    if wing:
        save("ORM",orm,[-113*groove-43*streak,weather*.9-36*edge+60*streak,98*edge-41*groove],86)
    else:
        save("ORM",orm,[-92*groove-35*streak,weather*1.35-42*edge+55*streak,88*edge-41*groove],86)
    height = -.34*groove+.07*edge
    relief(folder/(prefix+"Normal.png"),height,.86 if wing else 1.35)


if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True,exist_ok=True)
    for wing in (True,False):
        bake(folder,wing)
