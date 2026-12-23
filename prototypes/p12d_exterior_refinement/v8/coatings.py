# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""1986 aircraft 49. Procedural airframe plates, restrained lacquer and local wear."""
import math
import sys
from pathlib import Path
import random
from PIL import Image,ImageFilter
import numpy as np
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parents[2]/'tools'/'blender'),str(HERE.parent)]
from f5e_exterior import paint,wing_paint
from f5e_exterior.paint import Draft,relief
from whole_aircraft.scheme import alconbury,ramp,band
from closure import metal
from underside.laps import spine
from patina import equipment
from ocs_mil_std.pbr_bake import verify_normal_concavity


class Press:
    """Flush rows and cover fasteners follow their actual local UV scales."""
    def __init__(self,p,c,r,o):
        self.layers=(p,c,r,o)
        self.p,self.c,self.r,self.o=self.layers
        self.random=random.Random(1549)

    def head(self,x,y,r,h=1.,quarter=False):
        q=self.random
        box=x-r,y-h*r,x+r,y+h*r
        self.c.ellipse(box,39,outline=q.randint(151,213),width=.82 if not quarter else 1.13)
        self.r.arc(box,40,134,q.randrange(84,154),.65)
        if quarter:
            t=q.random()*math.pi
            dx,dy=.68*r*math.cos(t),.68*r*h*math.sin(t)
            self.c.line([(x-dx,y-dy),(x+dx,y+dy)],223,1.1)

    def run(self,path,step=0,shift=5.,aspect=1.,rad=1.45,strength=175,width=1.1):
        self.c.line(path,strength,width)
        self.r.line([(x+1.2,y+1.2) for x,y in path],min(88,strength//2),.74)
        if not step:return
        for (x,y),(a,b) in zip(path,path[1:]):
            dx,dy=a-x,(b-y)/aspect
            length=math.hypot(dx,dy)
            n=int(length/step)
            for j in range(n):
                f=(j+.5)/n
                self.head(x+f*dx-dy*shift/length,y+aspect*(f*dy+dx*shift/length),rad,aspect)

    def wash(self,x,y,l,w,n=7,k=60):
        q=self.random
        for j in range(n):
            u=x+q.uniform(-2,3)
            v=y+q.uniform(-w,w)
            self.o.polygon([(u,v),(u+q.uniform(.25,1.)*l,v+q.uniform(-1,4)),
                           (u,v+q.uniform(.74,3.4))],q.randint(int(k*.28),k))

    def cover(self,path,centres,shade=124,aspect=1.,rad=2.45):
        for sheet,k in zip(self.layers,(shade,0,0,0)):
            sheet.polygon(path,k)
        self.run(path+path[:1],strength=206,width=1.4)
        for x,y in centres:self.head(x,y,rad,aspect,True)


def plating(p,c,r,o):
    """Draft against the project forebody, aft body, fin and stabilator islands."""
    w=Press(p,c,r,o)
    for panel,k in zip(w.layers,(128,0,0,0)):
        panel.rectangle((0,0,4095,4095),k)
    # Small value steps in formed and removable sheets. Keep the steps
    # co-located with real breaks and use the same boundaries in roughness.
    # Large sheets abutting the walkway, gun deck and fuselage spine.
    # Vary the cured sheen across actual lap lines only. No global overlay.
    for plate,value in [
      ([(2270,1026),(2993,1026),(2993,1104),(2270,1104)],130),
      ([(1850,1027),(2270,1027),(2270,1104),(1850,1104)],127),
      ([(2993,721),(3190,721),(3190,1026),(2993,1026)],125),
      ([(3451,720),(3740,720),(3740,1026),(3451,1026)],130),
      ([(18,2181),(338,2181),(338,2482),(18,2482)],130),
      ([(339,2181),(591,2181),(591,2427),(483,2482),(339,2482)],126),
      ([(1259,1450),(1701,1540),(1701,1596),(1259,1580)],132),
      ([(1701,1540),(2018,1540),(2018,1613),(1701,1596)],125),
      ([(1715,1620),(2017,1620),(2017,1898),(1715,1888)],130),
      ([(1833,2219),(2170,2219),(2170,2440),(1833,2440)],126),
      ([(144,1856),(1147,1856),(1147,2018),(150,2018)],126),
      ([(593,2020),(902,2020),(902,2180),(593,2180)],131),
      ([(1140,1598),(1704,1610),(1704,1821),(1140,1844)],126),
      ([(2240,1622),(2510,1622),(2510,1901),(2240,1901)],132),
      ([(2698,1460),(3125,1460),(3125,1878),(2698,1903)],125),
      ([(2470,2482),(3140,2482),(3140,2658),(2470,2658)],124)]:
        p.polygon(plate,value)
        w.run(plate+[plate[0]],strength=123,width=1.)
    # Stations are measured from the probe. Keep the moistened streaks
    # local to hinges, troughs, fasteners and fluid servicing.
    for fore,rows,lines in [
        (True,[(1.83,0,1318),(2.37,183,1295),(2.972,392,1136),(3.617,80,1317),
               (4.11,540,1050),(4.795,475,1308),(5.103,412,1177),(5.862,336,1317),
               (6.212,182,688),(6.68,486,1317)],
         [[(739,531),(1260,554),(1736,554),(1850,585),(2228,585)],
          [(739,959),(1850,1026),(3484,1026)],[(1850,1104),(2913,1104),(3740,1093)],
          [(1850,820),(2072,820),(2124,855),(2956,855)],
          [(760,412),(1096,382),(1735,380)],[(2992,720),(3738,720)]]),
        (False,[(7.767,1476,2566),(8.226,1385,2519),(8.78,1452,2064),(9.42,1385,2045),
                (10.21,1436,2656),(10.78,1432,2656),(11.157,1433,1923),
                (11.626,1489,2657),(12.15,1514,2657),(12.747,1650,2657),(13.312,1652,2660)],
         [[(15,1581),(1495,1581),(2172,1622),(3070,1622)],
          [(5,1856),(1188,1856),(1910,1903),(2473,1903),(3180,1878),(3552,1878)],
          [(4,2180),(1638,2180),(1960,2219)],[(113,2482),(486,2482)],
          [(1790,2440),(2540,2440),(2805,2337),(3536,2337)],
          [(354,1450),(1390,1450),(1698,1540)],[(1703,2586),(2260,2586),(3560,2535)]])]:
        aspect=1.92 if fore else 1.07
        for i,(d,start,end) in enumerate(rows):
            x=18+560*(d-(.55 if fore else 7.20))
            w.run([(x,start),(x,end)],22+i%3*3,6.,aspect,rad=1.58,strength=165)
            if i in (0,4,7):
                w.run([(x+12,start),(x+12,end)],24,2.,aspect,rad=1.25,strength=48,width=.68)
        for line in lines:
            w.run(line,28,5,aspect,rad=1.35,strength=147)
    # Two differently formed forward doors, around existing panel breaks.
    w.cover([(1068,571),(1112,562),(1318,571),(1318,714),(1271,788),(1081,764),(1068,731)],
             [(1083,588),(1158,578),(1263,585),(1304,597),(1304,695),(1266,769),
              (1185,756),(1091,742)],129,1.69)
    w.cover([(1443,985),(1485,982),(1517,1026),(1517,1165),(1504,1185),(1440,1185),(1427,1165),(1427,1016)],
             [(1446,1003),(1481,1001),(1505,1064),(1504,1161),(1439,1160),(1439,1050)],127,1.45)
    w.cover([(2571,916),(2950,916),(2987,951),(2987,997),(2571,997)],
             [(2581,929),(2665,929),(2799,929),(2946,929),(2974,976),(2878,983),
              (2761,983),(2583,983)],126,1.27)
    # Skin service areas adjacent to the engine and accessory bays.
    w.cover([(1602,2256),(1621,2247),(1768,2247),(1802,2293),(1781,2367),
             (1615,2367),(1602,2355)],[(1615,2266),(1680,2258),(1765,2259),
             (1788,2297),(1772,2355),(1693,2355),(1619,2355)],131)
    w.cover([(2537,1714),(2701,1714),(2701,1838),(2676,1854),(2537,1854)],
            [(2549,1727),(2629,1727),(2687,1727),(2689,1827),(2617,1841),(2549,1841)],125)
    w.cover([(3074,2067),(3225,2022),(3338,2022),(3338,2090),(3106,2119),(3074,2112)],
            [(3091,2076),(3161,2053),(3234,2034),(3325,2034),(3325,2079),(3186,2098),(3091,2102)],126)
    for i in (0,1,2):
        w.wash(1771+i*17,2338+i*4,198,12,7,71)
        w.wash(2705,1786+i*8,171,5,4,54)
    # A pale fin cap and two access breaks across the fairing. The photo
    # supports the cap boundary but does not resolve its individual heads.
    p.rectangle((14,2778,1666,3056),147)
    w.run([(243,3056),(1023,3056),(1182,3073),(1554,3073)],25,8,rad=1.65,strength=196,width=1.58)
    w.run([(691,3036),(1009,3036),(1168,3053),(1548,3053)],strength=85)
    w.run([(1327,3125),(1409,3127),(1412,3272),(1327,3272),(1327,3125)],24,6,
          strength=172,width=1.36)
    # Individual stabilator and rudder returns in their own developed coordinates.
    for edge in [[(67,4028),(940,4010),(1318,3959)],[(608,3918),(1036,3261),(1348,2983)],
                 [(1025,4011),(1316,3690)],[(979,3618),(1374,3618)],
                 [(1380,2981),(1380,4078)],[(1630,3510),(1630,4054)],
                 [(2166,3992),(2912,2954)],[(2532,4056),(3290,3023)],
                 [(3116,4054),(3470,3546)],[(2299,3933),(3453,3933)]]:
        w.run(edge,30,6,1.12,rad=1.55,strength=141)
    spine(p,c,r,o)

class Skin:
    """Finish callbacks for the original P-12d gun and canopy atlas generator."""
    JACKET=metal.JACKET

    def enamel(self,surface,groove,edge,stain):
        metal.enamel(surface,groove,edge,stain)
        self.plate=surface
        self.stain=stain
        # Do not stretch the fastener motif around a compound D turn.
        rect=np.s_[3460:4040,3568:4050]
        y,x=np.mgrid[rect]
        seams=band(x-3703,1.14)*ramp(y,3496,3564)*ramp(y,4000,3964)
        returns=band(y-3644,1.)*ramp(x,3628,3664)+band(y-3890,.99)*ramp(x,3624,3672)
        groove[rect]=.28*seams+.23*returns
        edge[rect]=.12*band(x-3705,1.4)
        stain[rect]=.13*band(y-3689,82.)*band(x-3900,121.)
        # A few lines along the splitter, avoiding oblique UV stretch.
        for x0 in (3809,3899,3993):
            slot=np.s_[2862:3360,x0-5:x0+6]
            groove[slot]*=.57
            edge[slot]*=.62

    def livery(self,grain,mist,groove):
        self.grain=grain
        # Keep the weather from concealing the roll of the airframe.
        overlay=alconbury(grain,mist*.142,groove,jacket=metal.jacket)
        # Old fin repairs are obsolete after redrawing the riveting.
        return [p for p in overlay if p[0]==self.JACKET or p[0][0].start==6]

    def inlet_finish(self,ch,name,i,tile,depth,shade,groove,edge,lip):
        for r in (np.s_[4:1319,687:3756],np.s_[1358:2670,5:4066],
                  np.s_[2792:4090,6:3567]):
            p,g,e,d=self.plate[r],groove[r],edge[r],self.stain[r]
            # Thin colour at high spots and broken reflectivity in the
            # access zones. Painted sheets are predominantly dielectric.
            if name=='Alloy':
                ch[r]=[169.,181.,191.][i]+p*1.23+1.3*self.grain[r]-98*g+23*e-d*(85+i*5)
            elif i==0:ch[r]=249-91*g-38*d
            elif i==1:ch[r]=127-p*3.81-28*e+72*d+19*g+2.01*self.grain[r]
            else:ch[r]=29+99*e+1.42*p-9*g+3*d
        # Reserve only the actual inner face for the soft axial darkening.
        # The P12d perforations continue across the plane change.
        across=np.clip((np.arange(3780,4040)-3780)/250,0,1)
        for r,t in ((tile,depth),(np.s_[2800:3420,3780:4040],.09+.34*across)):
            fall=ramp(t,.021,.99)
            relief=groove[r]
            if name=='Alloy':
                bias=191 if r==tile else 187
                ch[r]=(bias+(i-1)*8-68*relief+23*edge[r]+.83*self.grain[r])*(1-.775*fall)
            elif i==0:ch[r]=249-164*fall-42*relief
            elif i==1:ch[r]=123+65*fall-13*edge[r]
            else:ch[r]=48-24*fall+16*edge[r]


def wings(folder):
    verify_normal_concavity()
    n=4096
    p,c,r,o=[Draft('L',(n,n),k) for k in (128,0,0,0)]
    drawing=Press(p,c,r,o)
    pt=wing_paint.plan
    def seam(path,step=38,shift=7,**kwargs):
        drawing.run([pt(x,d) for x,d in path],step,shift,1.447,rad=2.,**kwargs)
    # Bent over the spars, two-piece leading flaps and a reinforced root.
    # End the lines at each physical hinge. No random service stamp grid.
    ribs=(.987,1.222,1.42,1.82,2.15,2.531,2.916,3.273,3.56,3.838)
    def nose(x):return 8.386+.516*(x-1.4)
    def spar(x):return 9.09+.309*(x-1.4)
    def rear(x):return 9.69+.112*(x-1.4)
    def edge(x):return 10.02+.624-.096*(x-.9)
    for i,(a,b) in enumerate(zip(ribs,ribs[1:])):
        if b>=1.422:
            panel=[pt(x,d) for x,d in [(a,nose(a)+.074),(b,nose(b)+.074),(b,spar(b)),(a,spar(a))]]
            p.polygon(panel,(129,126,123,129,133,127,131,125,130)[i])
    for i,x in enumerate(ribs):
        lead=(6.88+2.5*(x-.98) if x<1.422 else nose(x)+.068)
        seam([(x,lead),(x,rear(x))],36+(i%3)*2,strength=163,width=1.48)
    for f in (spar,rear):
        seam([(x,f(x)) for x in (.849,1.42,2.55,3.25,3.875)],39 if f==spar else 32,
             strength=178,width=1.7)
    seam([(.854,9.052),(1.395,8.558),(1.85,8.704),(3.847,9.733)],39,-6)
    seam([(.85,7.209),(1.248,7.883),(1.431,8.494)],38,7)
    seam([(.82,7.763),(1.224,8.279),(1.42,8.602)],34,7)
    # Only the outer skin picks up walkway scuff. Break it at the
    # actual edge of the root panel. Rare drips align with the local flow.
    for x in (1.446,1.86,2.354,2.553,2.99,3.339,3.836):
        seam([(x,10.058),(x,edge(x)-.048)],42,6.,strength=124,width=1.42)
    for a,b in ((.917,2.538),(2.564,3.858)):
        seam([(a,10.113),(b,10.113)],33,7)
        seam([(a,edge(a)-.073),(b,edge(b)-.073)],34,-7)
    for x in (1.932,2.863,3.59):
        seam([(x,nose(x)-.161),(x,nose(x)-.047)],31,7)
    # Unequal access panels with individually laid-out quarter turns.
    for x,d,pts,heads,k in [
      (1.119,7.97,[(-129,-50),(-65,-78),(103,-78),(132,-49),(132,56),(112,81),(-96,81),(-129,47)],
       [(-109,-37),(-26,-63),(104,-58),(119,29),(83,63),(-38,63),(-110,47)],124),
      (1.676,9.586,[(-84,-112),(71,-86),(109,-46),(109,106),(-68,106),(-93,77)],
       [(-71,-88),(66,-66),(93,30),(90,85),(-66,84),(-72,6)],131),
      (3.451,9.797,[(-76,-92),(62,-81),(82,49),(70,98),(-54,86)],
       [(-63,-72),(48,-61),(59,77),(-41,66)],126)]:
        a,b=pt(x,d)
        drawing.cover([(a+i,b+j) for i,j in pts],[(a+i,b+j) for i,j in heads],k,1.44,3.57)
        drawing.wash(a+111,b+34,259,12,5,50)
    # A filler and a small jacking point, apart and clearly different.
    for x,d,radius,bolts in ((1.286,8.345,50,8),(3.088,9.762,23,4)):
        a,b=pt(x,d)
        # Stop the underlying panel joint and hardware at the perimeter
        # before stamping the access ring and its own countersunk screws.
        for sheet,level in zip(drawing.layers,(126,0,0,0)):
            rr=radius+2.7
            sheet.ellipse((a-rr,b-rr*1.45,a+rr,b+rr*1.45),level)
        for rad in (radius,radius*.727):
            c.ellipse((a-rad,b-rad*1.45,a+rad,b+rad*1.45),outline=186,width=1.69)
        for i in range(bolts):
            u=math.tau*i/bolts
            drawing.head(a+.866*radius*math.cos(u),b+1.26*radius*math.sin(u),2,1.45)
        drawing.wash(a+radius,b+2,218,14,8,42)
    # Measured sweep of the canopy flange at 27 mm intervals on the hoop.
    # No shell vertices move. Flush fasteners, the fixed-width gasket and
    # the access plate relief fit inside the two fold radii in reference 13.
    hoop=lambda u,y:(24+u*1.5,784+(y-970)*1.5)
    fore=(1330,1330,1330,1330,1330,1331,1331,1332,1333,1335,1337,1340,1344,
          1349,1354,1360,1367,1375,1383,1392,1401,1410,1418,1426)
    aft=(1022,1022,1024,1028,1032,1038,1045,1054,1064,1074,1086,1100,1114,
          1129,1146,1163,1181,1200,1220,1241,1262,1283,1304,1323)
    for values,k,j in ((fore,-12,0),(aft,12,1)):
        edgepoints=[hoop(27*i,y+k*.16) for i,y in enumerate(values)]
        drawing.run(edgepoints,0,0,rad=0,strength=102 if not j else 79,width=1.32)
        if j:continue  # The aft row already has turned heads in the mesh.
        for u in range(12,609,34):
            y=np.interp(u,np.arange(len(values))*27,values)
            drawing.head(*hoop(u,y+k),5.9 if not j else 4.,1.,j==0)
    plate=[(334,1165),(367,1185),(482,1260),(491,1273),(491,1348),(478,1356),
           (336,1313),(326,1304),(326,1174)]
    panel=[hoop(*q) for q in plate]
    p.polygon(panel,124)
    drawing.run(panel+[panel[0]],0,strength=193,width=2.)
    for a,b in ((335,1179),(371,1201),(422,1234),(479,1270),(481,1301),(481,1340),
                (435,1332),(384,1318),(337,1301),(336,1268),(336,1227)):
        drawing.head(*hoop(a,b),4.36,1.,True)
    clean=o.image.crop((0,0,8192,2472)).resize((1760,1236),Image.Resampling.LANCZOS)
    # Localised sliding and twisting feet around service points. Different
    # densities, orientations and roughness for the frequently used port
    # walk and the area around the starboard filler.
    def scuffs(seed,locations):
        rng=random.Random(seed)
        draft=Draft('L',(4096,1096),0)
        for a,b,width,height,heading,count in locations:
            for _ in range(count):
                x=a+rng.gauss(0,width*.52)
                y=b+rng.gauss(0,height*.63)
                th=heading+rng.gauss(.0,.37)
                bend=rng.uniform(-.35,.35)
                length=rng.uniform(5.,44.)
                mark=rng.randint(20,101)
                for j in range(rng.randint(1,3)):
                    start=rng.uniform(-.32,.14)
                    end=rng.uniform(.5,.99)
                    trace=[]
                    for i in range(6):
                        f=start+(end-start)*i/5
                        t=th+bend*f
                        trace.append((x+length*f*math.cos(t)+j*2.4*math.sin(t),
                                      y+length*f*1.365*math.sin(t)-j*3.0*math.cos(t)))
                    draft.line(trace,mark,rng.uniform(.63,2.39))
        paper=draft.resolve()
        fine=np.asarray(paper.filter(ImageFilter.GaussianBlur(.72)),dtype=np.float32)/255
        bloom=np.asarray(paper.filter(ImageFilter.GaussianBlur(6.4)),dtype=np.float32)/255
        return .73*fine+1.19*bloom
    port=scuffs(85,[(1542,389,101,52,.96,16),(1854,283,70,65,.58,31),
                   (2109,428,124,104,-.64,30),(2450,489,143,76,.12,19),
                   (2675,543,112,57,.4,29),(3169,335,126,94,-.54,14)])
    stbd=scuffs(1986,[(1838,494,60,79,1.24,10),(2017,630,89,71,-.75,25),
                    (2118,738,68,68,.45,19),(2814,390,122,89,-1.27,19),
                    (2967,481,113,102,.016,18),(3058,291,89,67,1.29,10)])
    # Use spare atlas space under the outboard leading edge for
    # the unwalked underside, recorded before traffic scuffs.
    panel,cut,wear,oil=[s.resolve() for s in drawing.layers]
    g=np.asarray(cut,dtype=np.float32)/255
    e=np.asarray(wear,dtype=np.float32)/255
    s=np.asarray(oil.filter(ImageFilter.GaussianBlur(1.27)),dtype=np.float32)/255
    v=np.asarray(panel,dtype=np.float32)-128.
    grain=np.random.default_rng(49).standard_normal(v.shape,dtype=np.float32)
    xx=np.arange(n,dtype=np.float32)
    yy=xx[:,None]
    def traffic(centres):
        out=np.zeros_like(port)
        for x,y,wx,wy,weight in centres:
            out+=weight*band(xx-x,wx)*band(yy[:1096]-y,wy)
        return out.clip(0,1)*(.82+.17*grain[:1096])
    t0=traffic(((1883,352,416,173,.59),(2540,478,528,180,.47),(3110,398,318,157,.32)))
    t1=traffic(((2068,635,241,159,.47),(2772,411,315,176,.35),(3157,351,162,173,.12)))
    abrasion=.29*s
    abrasion[:1096]+=t0
    s[:1096]+=port
    shade=v*1.32+1.29*grain-104*g+17*e-84*s-16*abrasion
    # The bow is satin lacquer on a harder formed substrate.
    rim=np.s_[760:1554,0:1118]
    shade[rim]+=6.
    for key,fields in [('Color',(169+shade,181+shade,191+shade)),
                       ('ORM',(249-91*g-38*s,124-2.51*v-23*e+37*s+32*abrasion+grain*2,
                               29+95*e-9*g+11*abrasion))]:
        out=np.stack(fields,axis=-1).clip(0,255).astype(np.uint8)
        if key=='ORM':
            out[rim]=np.clip(out[rim].astype(np.float32)+[0.,-11.,35.],0,255)
        root=np.s_[0:1236,:]
        dirt=np.asarray(clean,dtype=np.float32)/255
        base=Image.fromarray(out)
        if key=='Color':
            region=shade[root]+84*s[root]+16*abrasion[root]
            buf=[169+region,181+region,191+region]
        else:
            buf=[249-91*g[root],124-2.51*v[root]-23*e[root]+grain[root]*2,29+95*e[root]-9*g[root]]
        shape=Image.fromarray(np.stack(buf,2).clip(0,255).astype(np.uint8)).resize((1760,1236),Image.Resampling.LANCZOS)
        trim=np.asarray(shape,dtype=np.float32)+dirt[:,:,None]*np.array([-57]*3 if key=='Color' else [-38,37,0])
        base.paste(Image.fromarray(trim.clip(0,255).astype(np.uint8)),(12,2770))
        face=out[:1096].astype(np.float32)
        dw,dt=stbd-port,t1-t0
        if key=='Color':
            face+=(-84*dw-16*dt)[:,:,None]
        else:
            face+=np.dstack([-38*dw,37*dw+32*dt,11*dt])
        right=Image.fromarray(face.clip(0,255).astype(np.uint8))
        base.paste(right.resize((2048,1096),Image.Resampling.LANCZOS),(16,1560))
        base.save(folder/('Wing'+key+'.jpg'),quality=94,optimize=True,subsampling=0)
    bump=-.365*g+.064*e+.0072*abrasion
    bump[2770:4006,12:1772]=np.asarray(Image.fromarray(-.365*g[:1236]+.064*e[:1236]).resize(
                          (1760,1236),Image.Resampling.LANCZOS))
    bump[1560:2656,16:2064]=np.asarray(Image.fromarray(bump[:1096]+.0072*(t1-t0)).resize(
                          (2048,1096),Image.Resampling.LANCZOS))
    relief(folder/'WingNormal.png',bump,.93)


def lettering(folder):
    from ocs_mil_std.typography import MS33558_GLYPHS
    from PIL import ImageDraw
    # Restore real word spacing on the narrow fuselage title. The two
    # stops occupy a fraction of a capital. Hold the project stroke font.
    path=folder/'Numbers.png'
    ink=Image.open(path).convert('RGBA')
    box=paint.ART['service']
    x,y,w,h=box
    letters='U.S. AIR FORCE'
    s=3
    patch=Image.new('RGBA',(w*s,h*s))
    pen=ImageDraw.Draw(patch)
    widths=[.36 if k=='.' else .52 if k==' ' else .70 if k=='I' else 1 for k in letters]
    cap=h*.76*s
    unit=w*.95*s/sum(widths)
    u=.016*w*s
    for k,advance in zip(letters,widths):
        if k=='.':
            pen.ellipse((u,h*.75*s,u+.255*unit,h*.75*s+.255*unit),(18,24,33,255))
        elif k!=' ':
            for pathpoints in MS33558_GLYPHS[k]:
                pts=[(u+unit*(advance*.5+(a-3)/8.5),h*.11*s+cap*(1-b/8)) for a,b in pathpoints]
                pen.line(pts,fill=(18,24,33,255),width=round(cap*.143),joint='curve')
        u+=advance*unit
    ink.paste(patch.resize((w,h),Image.Resampling.LANCZOS),(x,y))
    ink.save(path,optimize=True)
    # The stencil band above the starboard emergency panel on 49 is
    # dark. Keep the inscription and high contrast in the exterior read.
    path=folder/'Transfers.png'
    ink=Image.open(path).convert('RGBA')
    x,y,w,h=paint.ART['data']
    field=Image.new('RGBA',(w,h),(24,28,33,254))
    text=ink.crop((x,y,x+w,y+h)).getchannel('A')
    field.paste((214,212,198,255),(13,10,w-13,h-10),text.resize((w-26,h-20)))
    ink.paste(field,(x,y))
    ink.save(path,optimize=True)


def build(folder):
    folder.mkdir(exist_ok=True,parents=True)
    paint.SERVICE_LABELS=()
    paint.transfers(folder,lettering=True)
    lettering(folder)
    if '--wings' not in sys.argv:
        finish=Skin()
        paint.weather(folder,lettering=True,gun_doors=True,livery=finish.livery,spine=plating,detailing=finish)
        del finish
    wings(folder)
    equipment(folder)


if __name__=='__main__':
    build(HERE/'_renders'/'maps' if len(sys.argv)<2 else Path(sys.argv[1]))
