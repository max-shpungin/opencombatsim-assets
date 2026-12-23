# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Developed skins. Draw hardware after sheet and stiffener fields, before slope generation."""
from paths10 import *
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
import math
from lacquer import sill

N=4096
def ring(x,y,r,a=1):
    return [(x+r*math.cos(i*math.tau/72),y+r*a*math.sin(i*math.tau/72)) for i in range(72)]
def panel(x,y,w,h,r=10):
    return [(x+sx*(w/2-r)+r*math.cos(t),y+sy*(h/2-r)+r*math.sin(t))
            for k,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
            for t in [(k+i/6)*math.pi/2 for i in range(7)]]
def plan(x,d):return 32+(d-6)*850,52+(x-.7)*1230

class Layout:
    def __init__(self,wing=False):
        self.wing=wing
        self.defaults=[128,128,128,0,0,0]
        self.maps=[Image.new('L',(2*N,2*N),k) for k in self.defaults]
        self.pens=[ImageDraw.Draw(m) for m in self.maps]
        self.a=1.447 if wing else 1.05
        self.audit=[]
    def fill(self,path,tone,gloss,step=0,margin=0):
        pts=[(round(x*2),round(y*2)) for x,y in path]
        for pen,val in zip(self.pens,[128+tone,128+gloss,128+step,0,0,0]):
            if margin:pen.line(pts+pts[:1],val,width=margin*4,joint='curve')
            pen.polygon(pts,val)
    def head(self,x,y,r,slot=False):
        a=self.a
        box=(round(2*(x-r)),round(2*(y-r*a)),round(2*(x+r)),round(2*(y+r*a)))
        self.pens[3].ellipse(box,fill=31,outline=176 if slot else 132,width=2 if slot else 1)
        self.pens[4].arc(box,34,155,151 if slot else 93,1)
        if slot:
            t=math.sin(x*1.34+y)*1.56
            u,v=r*1.39*math.cos(t),r*1.39*a*math.sin(t)
            self.pens[3].line((2*x-u,2*y-v,2*x+u,2*y+v),215,2)
    def run(self,path,pitch=26,off=6,w=1.0,r=1.39):
        if w:
            pts=[(round(x*2),round(y*2)) for x,y in path]
            self.pens[3].line(pts,155 if w<1.35 else 202,round(w*2),joint='curve')
            self.pens[4].line([(x+2,y+2) for x,y in pts],84,1)
        if not pitch:return
        for (x,y),(a,b) in zip(path,path[1:]):
            u,v=a-x,(b-y)/self.a
            length=math.hypot(u,v)
            n=int(length/pitch)
            for j in range(n):
                f=(j+.5)/n
                self.head(x+u*f-v*off/length,y+self.a*(v*f+u*off/length),r)
    def lid(self,label,path,bolts,tone=-5,rough=22,lip=19):
        # Owned surfaces reset all six fields, including stain and both
        # hardware masks. A small land clears the inner half of stray heads.
        self.fill(path,tone,rough,lip,2)
        self.run(path+path[:1],0,w=1.55)
        for a,b in bolts:self.head(a,b,3.05 if self.wing else 2.4,True)
        self.audit.append(dict(part=label,perimeter=path,heads=bolts))
    def hatch(self,label,x,y,w,h,sign=-1):
        a,b=w/2-10,h/2-11
        pts=[(x+i*a,y+j*b) for i in (-1,1) for j in (-1,1)]
        if w>94:pts.extend([(x,y-b),(x,y+b)])
        if h>97:pts.extend([(x-a,y),(x+a,y)])
        self.lid(label,panel(x,y,w,h,8),pts,sign*5,-sign*24)
    def collar(self,label,x,y,r,count=6):
        a=self.a
        self.lid(label,ring(x,y,r,a),[(x+math.cos(t)*r*.842,y+math.sin(t)*r*a*.842)
                 for t in [i*math.tau/count for i in range(count)]],-7,26,21)
        p=ring(x,y,r*.675,a)
        self.fill(p,-2,-13,2)
        self.run(p+p[:1],0,w=1.4)
    def wear(self,x,y,rx,ry,level=90):
        # Contiguous soft contact field. Never stamp a mirrored runoff strip.
        for j in range(17,0,-1):
            a,b=rx*j/17,ry*j/17
            self.pens[5].ellipse((2*(x-a),2*(y-b),2*(x+a),2*(y+b)),round(level*(1-(j/17)**2)**2))
    def save(self,root,prefix,source):
        def asfloat(m):return np.asarray(m.resize((N,N),Image.Resampling.LANCZOS),dtype='f')
        c,r,h,g,e,d=[asfloat(m)-v for m,v in zip(self.maps,self.defaults)]
        self.maps.clear()
        self.pens.clear()
        def blur(field,factor):
            return np.asarray(Image.fromarray(np.clip(field+128,0,255).astype('uint8')).filter(ImageFilter.GaussianBlur(factor)),dtype='f')-128
        g/=255
        e/=255
        d=blur(d,3)/128
        # A formed edge has both a narrow joint and a much shallower
        # rolled shoulder. Different roughness follows the same edge.
        soft=blur(h,2.7)
        seam=blur(112*g,1.72)/112
        edge=h-soft
        height=soft*.011-.405*g+.085*e-.24*seam
        dy,dx=np.gradient(height)
        scale=(.85,1.23) if self.wing else (.56,.58)
        for i,target in enumerate(('WingColor.jpg','WingORM.jpg','WingNormal.png') if self.wing else ('Alloy.jpg','ORM.jpg','Normal.png')):
            img=Image.open(source/target).convert('RGB')
            out=np.array(img)
            for y in range(0,N,256):
                q=np.s_[y:y+256,:]
                a=out[q].astype('f')
                stain=d[q]
                cut=g[q]
                glitter=e[q]
                if i==0:
                    delta=c[q]+.19*edge[q]-108*cut+23*glitter-16*seam[q]-9*stain
                    a+=delta[:,:,None]*[1.,.985,.95]
                elif i==1:
                    a[:,:,0]-=91*cut+7*stain
                    a[:,:,1]+=r[q]-.45*edge[q]+25*cut-27*glitter-41*stain
                    a[:,:,2]+=82*glitter-9*cut
                else:
                    sel=(abs(dx[q])+abs(dy[q]))>.0001
                    axis=a[sel]/127.5-1
                    axis[:,0]-=dx[q][sel]*scale[0]
                    axis[:,1]+=dy[q][sel]*scale[1]
                    axis/=np.linalg.norm(axis,axis=1,keepdims=True)
                    a[sel]=(axis+1)*127.5
                out[q]=np.clip(a+.5,0,255).astype('uint8')
            path=root/(prefix+target)
            if target.endswith('.jpg'):Image.fromarray(out).save(path,quality=98,subsampling=0)
            elif prefix!='RH_' or not self.wing:Image.fromarray(out).save(path,compress_level=4)
        dump(root.parent/(prefix+('wing' if self.wing else 'skin')+'.json'),self.audit)

def wing(w,face):
    # The root cuff boundary meets the spar at the flap return.
    pt=lambda *pairs:[plan(x,d) for x,d in pairs]
    run=lambda pts,*args:w.run(pt(*pts),*args)
    nose=lambda x:8.386+.516*(x-1.4)
    spar=lambda x:9.09+.309*(x-1.4)
    rear=lambda x:9.69+.112*(x-1.4)
    ribs=[1.44,1.82,2.15,2.531,2.916,3.273,3.56,3.855]
    lower=face=='Low_'
    # End each butt joint at the spar, not beyond an intersection.
    for j,(a,b) in enumerate(zip(ribs,ribs[1:])):
        if j in (1,4):
            w.fill(pt((a,nose(a)+.081),(b,nose(b)+.081),(b,spar(b)),(a,spar(a))),
                   3 if j==1 else -3,-14 if j==1 else 14,10)
    run([(.845,spar(.845)),(3.855,spar(3.855))],37,9,1.54,2.15)
    run([(.845,rear(.845)),(3.855,rear(3.855))],33,-8,1.4,2)
    run([(1.44,nose(1.44)+.081),(3.855,nose(3.855)+.081)],32,9,1.57,2)
    for j,x in enumerate(ribs):
        run([(x,nose(x)+.081),(x,spar(x))],38,8,1.14 if j in (0,1,2,4,5,7) else 0,2)
        run([(x,spar(x)),(x,rear(x))],39,-8,0,1.86)
    for a,b in ((.93,2.533),(2.568,3.845)):
        run([(a,10.095),(b,10.095)],28,6,1.2,1.94)
        run([(a,10.57-.096*(a-.9)),(b,10.57-.096*(b-.9))],33,-6,0,1.8)
    for x in (1.448,1.916,2.355,2.588,3.326,3.81):
        run([(x,10.095),(x,10.57-.096*(x-.9))],34,0,0,1.92)
    for x in (1.48,2.11,2.97,3.768):
        run([(x,nose(x)-.168),(x,nose(x)-.048)],27,0,0,2.01)
    # Upper fairing seam lands on the forward end of the fixed cuff.
    if not lower:
        run([(.847,7.16),(1.176,7.68),(1.44,nose(1.44)+.081)],36,8,1.48,1.97)
        run([(1.012,7.446),(1.012,7.82)],36,0,0,1.9)
        if face=='RH_':
            w.wear(2264,483,291,166,77)
            w.wear(1731,445,150,104,42)
        else:
            for x,y,a,b in ((1530,330,328,158),(2011,438,342,208),(2591,470,436,185),(3043,327,240,173)):
                w.wear(x,y,a,b,119)
        u,v=plan(1.119,7.97)
        w.lid('forward root cover',[(u+a,v+b) for a,b in [(-129,-50),(-65,-78),(87,-78),(107,-47),
            (107,55),(87,81),(-96,81),(-129,47)]],[(u+a,v+b) for a,b in [(-110,-39),(-52,-62),
            (13,-62),(80,-60),(94,2),(79,64),(4,64),(-87,64),(-111,30)]],-6,28)
        w.collar('root inspection fitting, purpose unknown',*plan(1.286,8.345),50,8)
        w.wear(3243,3448 if face else 3388,140,156,57 if face else 86)
        w.hatch('outboard hinge inspection',*plan(3.475,9.807),107,142,1)
        w.collar('tip attachment',*plan(3.774,9.85),22,4)
    else:
        run([(.84,7.335),(1.25,8.123),(1.44,nose(1.44)+.081)],38,-8,1.2,1.94)
        # Underside rows frame the wheel pocket, station shoes and rail.
        run([(1.79,spar(1.79)),(1.79,rear(1.79))],26,7,1.61,2.26)
        for x in (2.13,3.12):
            for off in (-.083,.083):
                run([(x+off,nose(x)+.128),(x+off,9.948)],32,0,0,2.04)
        w.hatch('lower root inspection',*plan(1.14,8.541),118,99)
        w.hatch('lower hinge bay',*plan(3.349,9.758),123,72)
        w.collar('tip underside attachment',*plan(3.69,9.819),26,4)


def fuselage(w,rh):
    # Gun bay doors with latches on the lower return. The upper fixed
    # sill and the gun trough surround are embossed in base10.
    w.a=1.46
    s=w.run
    s([(730,8),(730,558),(766,575),(2260,575),(2290,555),(2290,433)],0,w=1.7)
    s([(730,558),(730,1310)],23,6)
    s([(730,982),(1752,982),(1752,575)],23,-7,1.4)
    s([(1364,575),(1364,982)],0,w=1.25)
    s([(745,454),(1355,454),(1355,8)],26,7)
    s([(1355,454),(1355,575)],0)
    s([(1355,126),(1943,126),(2070,251),(2070,429)],25,-6,1.27)
    for x in (807,904,1487,1711,1892):
        s([(x,125),(x,427)],28,0,0)
    for x in (1388,1704,2015,2228):
        w.wear(x+(-8 if rh else 14),552,69,42,52 if rh else 90)
    w.lid('paired gun access',panel(1181,506,183,73,16),
          [(1099,506),(1262,506)],-4,14,11)
    for x in (1134,1226):
        for y in (494,520):
            w.head(x,y,4.3,True)
    w.hatch('forward equipment',1548,846,156,99)
    if rh:w.collar('right servicing point',1001,793,35,5)
    s([(2290,555),(2556,555),(2601,601),(2601,1059),(2881,1059),(2881,434)],24,7,1.2)
    s([(2601,758),(2881,758)],24,7)
    s([(2881,758),(3559,758),(3559,12)],24,-6)
    s([(3035,436),(3154,399),(3334,399),(3334,758)],26,7)
    s([(3100,529),(3100,757)],23,0,0)
    w.hatch('cockpit service',2758,645,134,98)
    if not rh:w.hatch('left sill inspection',3043,603,110,76,1)
    s([(2601,1059),(2601,1310)],24,6,0)
    s([(2881,1059),(3559,1059),(3559,758)],26,6)
    s([(3559,399),(3737,399)],23,6)
    # Developed half shell. Dorsal filling group, spine and nacelle fairings.
    w.a=1.06
    w.wear(1328 if rh else 1175,1699,286,145,69 if rh else 48)
    w.wear(3020 if rh else 2891,1842,243,159,75 if rh else 58)
    for x in (120,748,1188,1645,2202,2715):
        s([(x,1366),(x,1654)],26,6,1.26 if x in (120,748,1645,2715) else 0)
    for y in (1531,1654):s([(12,y),(3506,y)],24,-6,1.25 if y==1654 else 0)
    for x in (309,578):
        w.wear(x+(23 if rh else -24),1515,134,86,48 if rh else 72)
        w.collar('internal fuel filler',x,1448,54,10)
        w.run([(x-12,1448),(x+12,1448)],0,w=2)
    if not rh:
        w.hatch('hydraulics access',1377,1479,179,108)
    s([(12,2047),(1095,2047),(1169,1990),(1169,1654)],27,-6)
    for x in (120,748,956):
        s([(x,1654),(x,2047)],24,6,1.19 if x!=956 else 0)
    s([(1169,1811),(2709,1811),(2709,1654)],26,-6)
    s([(1645,1811),(1645,2125),(1875,2125)],26,6)
    for x in (1357,1890,2172,2482):
        s([(x,1664),(x,1800)],23,0,0)
    # Port single point refuel and lower right drain bank are separate.
    s([(10,2370),(1859,2370),(1859,2657)],27,-6)
    for x in (305,1085):
        s([(x,2047),(x,2370)],26,7)
    if rh:
        for x in (319,409,499):w.collar('drain group',x,2490,18,4)
    else:
        w.wear(407,2335,123,122)
        w.lid('single point refuel',panel(433,2351,165,111,16),
              [(364,2324),(364,2384),(503,2324),(503,2384)],-4,19,12)
        s([(375,2305),(491,2305)],17,4,1.8)
    # Frame the auxiliary doors and carry the diagonal into the keel lap.
    s([(1875,1811),(1875,2327),(2758,2327),(3431,1654)],23,-7,1.45)
    s([(2231,1811),(2231,2327)],25,7,1.25)
    s([(2758,2327),(2758,2658)],23,7)
    s([(2231,2015),(2806,2015),(2806,1811)],23,-6,1.27)
    s([(2806,1811),(3016,1811),(3016,1971),(3114,1971)],24,-6,1.28)
    s([(2522,2015),(2522,2327)],21,6,0)
    # Fitting above the dark round port in the strip ahead of the bank.
    w.hatch('forward auxiliary service',1774,1883,75,52)
    w.collar('forward auxiliary opening',1774,1975,28,5)
    w.fill(ring(1774,1975,16,w.a),-106,19,-24)
    w.wear(1862,2069,74,194,31 if rh else 73)
    w.wear(2610 if rh else 2690,1969,119,85,82 if rh else 66)
    w.hatch('engine inspection',2375,1907,153,85,1)
    w.hatch('oil service',2641,1906,170,122)
    w.hatch('upper nacelle access',2906,1891,114,91)
    w.collar('nacelle check point',2695,2121,36,7)
    if not rh:
        w.hatch('electrical access',2384,2185,186,154)
        w.wear(2297,2279,90,84,54)
    else:w.hatch('right lower check',2445,2153,83,117,1)
    s([(3431,1654),(3506,1654),(3506,2343),(3040,2343),(3040,2656)],25,6)
    s([(3290,1795),(3506,1795)],24,-6)
    s([(3102,1983),(3102,2343)],26,6,0)
    s([(3142,1943),(3142,2343)],26,6,0)
    s([(2758,2327),(3040,2327),(3040,2343)],0)
    s([(3506,2343),(3555,2472),(3555,2660)],23,-6,1.55)
    w.hatch('stabilator bearing access',3338,2184,133,126)
    s([(1860,2506),(3040,2506)],22,-5)
    for x in (2159,2441):
        s([(x,2327),(x,2506)],24,6,1.04)
    for x in (2057,2487,2904,3353):
        s([(x,2550),(x,2655)],21,0,0)
    w.hatch('lower keel inspection',2306,2422,143,83,1)
    w.hatch('hook attachment access',3215,2503,157,97)
    # Jacket doubler. Keep the original burn gradients and nozzle laps.
    w.lid('lower tail doubler',[(3570,2274),(3650,2296),(4013,2296),(4013,2332),
        (3650,2332),(3570,2360)],[(x,y) for x in range(3590,4010,32)
        for y in (2304,2324)],-7,16,16)
    for x in (3650,3794,3932):
        for a,b in ((1700,2296),(2332,2646)):s([(x,a),(x,b)],24,6,1.23)
    # Cap attaches at a continuous transverse break. Aft rib rows
    # terminate at the lamp land. No stacked rectangle on the light.
    w.a=.95
    w.fill([(26,2799),(1925,2799),(1925,3056),(26,3056)],19,12)
    s([(40,3056),(1864,3056)],23,7,1.45)
    s([(477,3056),(477,4053)],24,7)
    s([(958,3056),(958,4053)],26,-7)
    s([(958,3439),(1470,3439),(1470,4053)],24,-6,1.35)
    s([(477,3657),(958,3657)],24,6)
    for x in (656,807,1140,1298):
        s([(x,3069),(x,4048)],24,0,0)
    s([(1412,3254),(1412,3439)],27,0,0)
    w.collar('upper fin fitting',1405,3133,35,6)
    s([(1470,3439),(1890,3439)],22,-7,1.24)
    s([(1470,3409),(1890,3409)],22,6,1.24)
    s([(1470,3409),(1470,3439)],0)
    for y in (3154,3268):
        s([(1552,y),(1884,y)],23,-6,0)
    for x in (1002,1323,1609):
        s([(x,2801),(x,3056)],25,6,1.19 if x==1323 else 0)
    for y in (3548,3832,3966):
        s([(1492,y),(1891,y)],24,0,0)
    for x in (2694,3209):
        s([(x,2970),(x,4054)],24,0,0)
    s([(2386,3190),(3530,3871)],27,0,0)
    s([(2415,3334),(3519,3983)],27,0,0)

if __name__=='__main__':
    root=Path(sys.argv[1])
    sill(root)
    for prefix in ('Low_','RH_',''):
        obj=Layout(True)
        wing(obj,prefix)
        obj.save(root,prefix,root)
    for prefix in ('RH_',''):
        obj=Layout()
        fuselage(obj,bool(prefix))
        obj.save(root,prefix,root)
