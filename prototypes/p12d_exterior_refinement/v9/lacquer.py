# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Additional sheet relief and varnish in the existing aircraft atlas coordinates."""
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
from pathlib import Path
import sys,math
from paths9 import HERE

def plan(x,d):return (32+(d-6)*850,52+(x-.7)*1230)
def blur(x,s):
    return np.asarray(Image.fromarray((np.clip(x,0,1)*255).astype('uint8')).filter(ImageFilter.GaussianBlur(s)),dtype='f')/255
class Coat:
    def __init__(self,w,h,left=0,top=0):
        self.base=left,top
        self.w,self.h=w,h
        self.c,self.r,self.z=[np.zeros((h,w),'f') for _ in range(3)]
    def sheet(self,points,tone,rough,lip=.21,work=0,bolts=(),join=1.):
        xx,yy=zip(*points)
        x0=max(int(min(xx))-55,self.base[0])
        y0=max(int(min(yy))-55,self.base[1])
        x1=min(int(max(xx))+55,self.w+self.base[0])
        y1=min(int(max(yy))+55,self.h+self.base[1])
        if x1<=x0 or y1<=y0:return
        size=(x1-x0,y1-y0)
        x=np.arange(x0,x1,dtype='f')
        y=np.arange(y0,y1,dtype='f')[:,None]
        sl=np.s_[y0-self.base[1]:y1-self.base[1],x0-self.base[0]:x1-self.base[0]]
        m=Image.new('L',size)
        q=[(a-x0,b-y0) for a,b in points]
        ImageDraw.Draw(m).polygon(q,fill=255)
        face=np.asarray(m,dtype='f')/255
        core=blur(face,1.3)
        stop=blur(face,5)
        seat=blur(face,13)
        seam=4*core*(1-core)
        shoulder=4*stop*(1-stop)
        flange=4*seat*(1-seat)
        bead=core-stop
        # Soft slope across each shallow pressed edge. Narrow grooves and
        # fasteners in v8 remain the high frequency part of the surface.
        grain=np.sin(.032*x+.011*y)+.5*np.sin(.087*y-.021*x)+.3*np.sin(.131*x+.118*y)
        use=work*(.65+.19*grain)*flange
        self.c[sl]+=tone*core+1.0*bead*join-(17*seam+3.3*shoulder)*join-6.3*use
        self.r[sl]+=rough*core-13*bead+14*seam+19*use-1.8*grain*core
        self.z[sl]+=lip*stop-.25*join*seam-.35*join*shoulder+.111*grain*(flange+.54*core)
        for a,b in bolts:
            dx,dy=a-x0,b-y0
            if dx<15 or dx>size[0]-16 or dy<15 or dy>size[1]-16:continue
            yb,xb=np.mgrid[-14:15,-14:15]
            rad=np.hypot(xb,yb)
            region=np.s_[int(dy)-14:int(dy)+15,int(dx)-14:int(dx)+15]
            self.z[sl][region]-=.18*np.exp(-rad**2/47)
            self.r[sl][region]-=24*np.exp(-rad**2/74)
            self.c[sl][region]-=11*np.exp(-rad**2/40)
    def ellipse(self,x,y,w,h,tone,rough,lip,work=0,join=1):
        self.sheet([(x+w*math.cos(a),y+h*math.sin(a)) for a in np.arange(64)*math.tau/64],
                   tone,rough,lip,work,join=join)
    def apply(self,root,wing):
        for kind,name in enumerate((['WingColor.jpg','WingORM.jpg','WingNormal.png'] if wing else ['Alloy.jpg','ORM.jpg','Normal.png'])):
            path=root/name
            img=Image.open(path).convert('RGB')
            for left,top,scale,limit,wear in ([(0,0,1,self.h,1.),(16,1560,.5,1096,.83),(12,2770,1760/4096,1236,.39)] if wing else [(0,0,1,self.h,1.)]):
                def region(u):
                    if scale==1:return u
                    return np.asarray(Image.fromarray(u[:limit]).resize((round(self.w*scale),limit),Image.Resampling.LANCZOS))
                a=round(scale*self.base[0])+left
                b=self.base[1]+top
                box=(a,b,a+round(self.w*scale),b+min(limit,self.h))
                vals=np.asarray(img.crop(box),dtype='f')
                if kind==0:
                    colour=region(self.c)*wear
                    vals+=colour[:,:,None]*[1.06,1.,.91]
                elif kind==1:
                    vals[:,:,1]+=region(self.r)*wear
                else:
                    y,x=np.gradient(self.z)
                    dx,dy=region(x),region(y)
                    if wing:dx,dy=dx*.85,dy*1.23
                    else:dx,dy=dx*.56,dy*.58
                    # Add normal slopes while keeping untouched normal pixels exact.
                    sel=(abs(dx)+abs(dy))>.0006
                    axis=vals[sel]/127.5-1
                    axis[:,0]-=dx[sel]*wear
                    axis[:,1]+=dy[sel]*wear
                    axis/=np.linalg.norm(axis,axis=1,keepdims=True)
                    vals[sel]=(axis+1)*127.5
                img.paste(Image.fromarray(np.clip(vals+.5,0,255).astype('uint8')),box)
            if name.endswith('.jpg'):img.save(path,quality=97,subsampling=0)
            else:img.save(path,compress_level=5)

def root_panels(sheet):
    def cover(x,d,outline,bolts,c,r):
        u,v=plan(x,d)
        translate=lambda p:[(u+a,v+b) for a,b in p]
        sheet.sheet(translate(outline),c,r,.46,1.35,translate(bolts),1.42)
    cover(1.119,7.97,[(-129,-50),(-65,-78),(103,-78),(132,-49),(132,56),(112,81),(-96,81),(-129,47)],
       [(-109,-37),(-26,-63),(104,-58),(119,29),(83,63),(-38,63),(-110,47)],-11,39)
    cover(1.676,9.586,[(-84,-112),(71,-86),(109,-46),(109,106),(-68,106),(-93,77)],
       [(-71,-88),(66,-66),(93,30),(90,85),(-66,84),(-72,6)],6,-31)
    a,b=plan(1.286,8.345)
    sheet.ellipse(a,b,50,72,-9,25,.33,1.42,1.37)
    sheet.ellipse(a,b,36,52,6,-41,-.48,.45)
    for poly,c,r in [
        ([(.9,7.864),(1.224,8.279),(1.395,8.558),(.9,9.009)],-6,23),
        ([(.923,9.00),(1.222,8.73),(1.222,9.67),(.923,9.637)],-3,25),
        ([(1.42,8.47),(1.82,8.677),(1.82,9.22),(1.42,9.096)],4,-18),
        ([(1.222,9.035),(1.42,9.096),(1.42,9.692),(1.222,9.67)],-7,28)]:
        sheet.sheet([plan(x,d) for x,d in poly],c,r,.29,.59,join=.78)

def panels(w):
    # Spanwise bay breaks already registered to the seams on both flaps.
    for a,b,tone,r in [(1.82,2.15,-2,10),(2.531,2.916,3,-18),(3.273,3.56,-4,16)]:
        w.sheet([plan(x,d(x)) for x,d in [(a,lambda x:8.46+.516*(x-1.4)),(b,lambda x:8.46+.516*(x-1.4)),
            (b,lambda x:9.09+.309*(x-1.4)),(a,lambda x:9.09+.309*(x-1.4))]],tone,r,.21,.19,join=.67)
    for a,b,tone,r in [(1.445,1.86,3,-13),(2.354,2.531,-4,19),(2.99,3.339,5,-19),(3.339,3.836,-2,11)]:
        w.sheet([plan(x,d) for x,d in ((a,10.113),(b,10.113),(b,10.571-.096*(b-.9)),(a,10.571-.096*(a-.9)))],tone,r,.26,.25,join=.61)
    a,b=plan(3.451,9.797)
    w.sheet([(a+x,b+y) for x,y in [(-76,-92),(62,-81),(82,49),(70,98),(-54,86)]],-6,31,.38,.82,join=1.1)
    a,b=plan(3.088,9.762)
    w.ellipse(a,b,23,33,-8,-26,.31,1)
    w.ellipse(a,b,16,24,-5,41,-.35)
    # Slight tread burnish, localized along the approach to the filler.
    x=np.arange(4096,dtype='f')
    y=np.arange(1040,dtype='f')[:,None]
    for a,b,ax,ay,k,turn in [(1738,396,132,82,.68,.53),(2046,480,224,74,.66,-.21),
            (2540,449,215,122,.53,.41),(2810,531,201,93,.43,-.09),(3175,400,149,85,.36,.11)]:
        dx,dy=(x-a),(y-b)
        mask=np.exp(-((dx+dy*turn)/ax)**2-((dy-dx*turn)/ay)**2)
        mask*=k*(.80+.18*np.cos(dx*.074+dy*.041)+.13*np.sin(dx*.04-dy*.094))
        w.c[:1040]-=7.*mask
        w.r[:1040]-=42.*mask

def body(c):
    # Follow the existing root and service-panel drawing. Changes in gloss
    # are intentionally larger than changes in pigment.
    for path,t,r in [
        ([(18,1581),(336,1581),(336,1856),(18,1856)],3,-13),
        ([(336,1581),(592,1581),(592,1856),(336,1856)],-4,18),
        ([(592,1450),(901,1450),(901,1581),(592,1581)],-6,21),
        ([(901,1450),(1260,1450),(1260,1581),(901,1581)],-2,9),
        ([(1140,1598),(1704,1610),(1704,1821),(1140,1844)],-4,24),
        ([(1260,1450),(1701,1540),(1701,1596),(1260,1580)],4,-18),
        ([(1701,1540),(2018,1540),(2018,1613),(1701,1596)],-6,16),
        ([(1707,1615),(2017,1620),(2017,1898),(1707,1888)],4,-14),
        ([(2018,1622),(2234,1622),(2234,1901),(2018,1901)],-5,21),
        ([(2240,1622),(2510,1622),(2510,1901),(2240,1901)],2,-18),
        ([(2698,1460),(3125,1460),(3125,1878),(2698,1903)],-5,12),
        ([(2795,1902),(3125,1887),(3125,2337),(2805,2337)],2,-14),
        ([(3140,1881),(3438,1881),(3438,2337),(3140,2337)],-6,16),
        ([(2470,2482),(3140,2482),(3140,2658),(2470,2658)],-3,19),
        ([(2270,1026),(2993,1026),(2993,1104),(2270,1104)],2,-14),
        ([(2993,721),(3190,721),(3190,1026),(2993,1026)],-4,16),
        ([(3451,720),(3740,720),(3740,1026),(3451,1026)],3,12)]:
        c.sheet(path,t,r,.22,.17,join=.61)
    for q,t,r in [
        ([(1602,2256),(1621,2247),(1768,2247),(1802,2293),(1781,2367),(1615,2367),(1602,2355)],-9,29),
        ([(2537,1714),(2701,1714),(2701,1838),(2676,1854),(2537,1854)],-10,37),
        ([(3074,2067),(3225,2022),(3338,2022),(3338,2090),(3106,2119),(3074,2112)],-8,36),
        ([(1327,3125),(1409,3127),(1412,3272),(1327,3272)],-7,26),
        ([(2571,916),(2950,916),(2987,951),(2987,997),(2571,997)],-6,19)]:
        c.sheet(q,t,r,.45,1.23,join=1.28)
    c.sheet([(881,2791),(1664,2791),(1664,3073),(1182,3073),(1023,3056),(881,3056)],18,42,.43,.09,join=1.18)
    # Preserve the shared fillet coordinates at the very top of the cap.

def sill(root):
    # The frame station stops at the horizontal lap instead of intruding above it.
    for file in ['Normal.png','Alloy.jpg','ORM.jpg']:
        p=root/file
        im=Image.open(p).convert('RGB')
        x0,y0,x1,y1=2460,408,2670,497
        a=np.array(im.crop((x0,y0,x1,y1)),dtype='f')
        i=2565-x0
        a[:22,i:i+6]=.5*(a[:22,i-3:i-2]+a[:22,i+6:i+7])
        if file=='Normal.png':
            a[24:,:,:2]=127.5+(a[24:,:,:2]-127.5)*1.19
            a[24:,:,2]=127.5+np.maximum(0,127.5**2-((a[24:,:,:2]-127.5)**2).sum(2))**.5
        else:
            q=np.asarray(Image.fromarray(a.clip(0,255).astype('uint8')).filter(ImageFilter.GaussianBlur(1.28)))
            a[24:]+=.54*(a[24:]-q[24:])
        im.paste(Image.fromarray((a+.5).clip(0,255).astype('uint8')),(x0,y0))
        if file.endswith('jpg'):im.save(p,quality=98,subsampling=0)
        else:im.save(p,compress_level=5)

def make(root,stage):
    w=Coat(4096,4096)
    root_panels(w)
    if stage!='patch':panels(w)
    w.apply(root,True)
    del w
    if stage=='patch':return
    c=Coat(4096,4096)
    body(c)
    c.apply(root,False)
    del c
    sill(root)

if __name__=='__main__':make(Path(sys.argv[1]),sys.argv[2])
