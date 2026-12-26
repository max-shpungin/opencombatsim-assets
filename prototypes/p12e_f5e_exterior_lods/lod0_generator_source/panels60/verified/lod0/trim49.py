# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Higher density islands for the curved flanges and receiver hardware.
The unit on the part is one millimetre. Only use empty hardware cells.
"""
import numpy as np
from PIL import Image
from data49 import normalize
from coat49 import byte,ramp,noise
from scipy.ndimage import gaussian_filter
# key : original empty cell, consecutive cells and texels per mm (U,V)
zones={92:(14,1,3.7,2.06),93:(21,2,2.27,1.81),94:(16,1,1.81,1.81),
       95:(76,4,1.81,1.39),96:(86,4,1.24,.94),97:(34,2,3.14,1.55),
       98:(62,1,19.,19.)}

def coords(m):
    from atlas49 import chip
    tile,count,a,b=zones[m]
    x,y=chip(tile)
    return np.array([x+96*(count-1),y]),(a,b),192*count,222

def project(uv,m):
    mid,scale,w,h=coords(m)
    shift=uv*scale
    assert np.all(np.abs(shift)<[w/2-6,h/2-6]),(m,shift.min((0,1)),shift.max((0,1)))
    uv[:]=(mid+shift)/4096.

class Island:
    def __init__(self,m,paint=(165,171,177),rough=121,metal=64):
        mid,self.scale,self.w,self.h=coords(m);w,h=self.w,self.h
        self.corner=tuple(mid-[w//2,h//2])
        v,u=np.mgrid[-h//2:h//2,-w//2:w//2].astype('f')+.5
        self.u=u/self.scale[0];self.v=v/self.scale[1]
        cloud=noise(708+m,23,13,(w,h))
        self.grain=grain=noise(616+m,w,h,(w,h))
        self.color=paint+(cloud*1.15+grain*1.95)[:,:,None]
        self.height=np.zeros_like(u)
        self.ao=np.full_like(u,249)
        self.gloss=rough+cloud*4.+grain*3.
        self.metal=metal+cloud*2.2
    def mask(self,v,c,r,m):
        self.color+=(np.asarray(c)-self.color)*v[:,:,None]
        self.gloss+=(r-self.gloss)*v
        self.metal+=(m-self.metal)*v
    def lap(self,d,s):
        # d is signed distance in mm, positive toward the centre.
        rounded=ramp(d,s+.2,-.55)
        self.height-=.65*rounded
        self.ao-=38*rounded
        self.color-=np.array([31,30,29])*rounded[:,:,None]
        self.gloss-=18*np.exp(-((d-s)/.72)**2)
    def drive(self,x,y,r,theta,light,cross=False):
        u=self.u-x;v=self.v-y;d=np.hypot(u,v)
        w=max(.43,.146*r)
        ring=np.exp(-((d-r)/w)**2)
        head=ramp(d,r+.22,r-.68)
        u,v=u*np.cos(theta)+v*np.sin(theta),v*np.cos(theta)-u*np.sin(theta)
        if cross:
            slot=ramp(np.minimum(abs(u),abs(v)),.28*r,.081*r)*ramp(d,.83*r,.56*r)
        else:
            slot=ramp(abs(u),.193*r,.076*r)*ramp(d,.96*r,.73*r)
        self.height+=.151*head-.361*ring-.76*slot+.083*np.clip(1-d/r,0,1)
        self.ao-=43*ring+67*slot
        self.mask(head,light,86,168)
        self.color-=(43*ring+75*slot)[:,:,None]
        self.gloss+=40*slot+26*ring
    def finish(self,im,k):
        if k=='C':a=self.color
        elif k=='M':a=np.stack([self.ao,self.gloss,self.metal],axis=2)
        else:
            dy,dx=np.gradient(gaussian_filter(self.height,.545))
            a=127.5*(1+normalize(np.stack([-dx*self.scale[0],dy*self.scale[1],np.ones_like(dx)],axis=2)))
        im.paste(Image.fromarray(byte(a)),self.corner)

def rounded(u,v,x,y,r):
    a=np.abs(u)-(x-r);b=np.abs(v)-(y-r)
    return r-np.hypot(np.maximum(a,0),np.maximum(b,0))-np.minimum(np.maximum(a,b),0)

def lamp_heads(im,k):
    # One brushed 6 mm head on a padded, formerly unused cell. The lens
    # bezel uses the same drive at its own smaller diameter.
    t=Island(98,(125,132,134),119,99)
    d=np.hypot(t.u,t.v)
    t.drive(0.,0.,2.37,.0,(166,170,167))
    t.height*=.68
    t.height-=.145*ramp(d,2.44,3.03)
    t.finish(im,k)

def paint_locks(im,k):
    lamp_heads(im,k)
    t=Island(92,(160,166,169),109,95)
    u,v=t.u,t.v
    t.lap(rounded(u,v,12,43.5,5.17),1.01)
    t.drive(0,0,5.95,-.17,(169,170,169))
    for j in (-1,1):t.drive(0,j*33.,3.05,j*1.83,(123,121,115),True)
    t.finish(im,k)
    t=Island(93,(167,172,174),123,97)
    u,v=t.u,t.v
    t.lap(rounded(u,v,72,50,20),1.39)
    d=np.hypot(u,v)
    t.mask(ramp(d,17.5,16.84),(157,157,152),99,186)
    t.mask(ramp(d,12.4,11.5),(81,79,76),126,75)
    t.mask(ramp(d,3.8,2.5),(36,36,34),179,10)
    t.height+=.5*ramp(d,18,16)-.76*ramp(d,12.8,10.6)-.88*ramp(d,4.11,2.65)
    t.ao-=32*ramp(d,13,10)
    for j in (-1,1):
        for i in (-1,1):t.drive(j*56.,i*35.5,3.21,.14*j+1.23*i,(158,156,151),True)
    t.finish(im,k)
    t=Island(94,(166,169,169),115,141)
    u,v=t.u,t.v
    d=np.hypot(u,v)
    t.lap(45.-d,1.46)
    t.ao-=62*ramp(d,30.6,26.5)
    for j in (-1,1):
        for i in (-1,1):t.drive(j*24.75,i*24.75,4.02,1.07*j+.71*i,(143,142,138))
    t.finish(im,k)

def receivers(im,k):
    from scipy.spatial import cKDTree
    t=Island(95,(163,168,171),128,44)
    u,v=t.u,t.v
    # Follow the original pear around the light nose cover. The dark
    # dielectric is a separate convex cap on the forward end.
    a=np.linspace(0,2*np.pi,2049)
    s=.5-.5*np.cos(a)
    def groove(dx,dy):
        d=(386*s-148)*dx
        z=-.019*(d-5)-81*np.sin(a)*(1.02-.66*s)*dy
        return cKDTree(np.c_[d-45,z]).query(np.stack([u,v],axis=2))[0]
    outer=groove(.996,.984);land=groove(.91,.811)
    seam=np.exp(-((land-1.)/.98)**2)
    t.lap(outer,1.7)
    t.height-=.31*seam
    rub=np.exp(-((u+173)/19)**2)*np.clip(.67+.36*t.grain,0,1)
    t.ao-=(26+25*rub)*seam
    t.color-=((14+37*rub)*seam+5*np.exp(-(land/3.6)**2))[:,:,None]
    t.gloss+=10*seam-6*np.exp(-(land/5.6)**2)
    for j in (-1,1):
        for i,(x,h) in enumerate([(-160.,16.2),(6.,23.2),(101.,17.5)]):
            t.drive(x,j*h-.019*(x+40),3.03-i*.11,j*.47+i*2.,(141,144,144),True)
    t.finish(im,k)
    t=Island(96,(152,151,146),111,178)
    u,v=t.u,t.v
    brush=noise(37198,26,198,(t.w,t.h))
    end=np.exp(-((u-260)/1.24)**2)
    seat=np.exp(-((u-35.)/1.2)**2)
    t.height-=.27*seat;t.ao-=22*seat
    t.color-=(19*seat+4.6*ramp(u,32,39))[:,:,None]
    t.gloss+=brush*5.-8.3*np.exp(-((v-22)/24)**2)+10*ramp(u,38,34)
    t.lap(91.-abs(v),2.8)
    t.color+=(brush*2.4-end*27)[:,:,None]
    t.ao-=31*end;t.height-=.35*end
    for j in (-1,1):
        for i,d in enumerate([-148,-63,21,94,177,246]):
            t.drive(d,79*j,1.70+i*.16,j*1.42+i,(148,146,140),True)
    t.finish(im,k)
    t=Island(97,(177,174,161),122,70)
    u,v=t.u,t.v
    r=np.hypot(u,v)
    gasket=ramp(r,31.4,30.2)
    bezel=ramp(r,37.35,36.06)
    edge=np.exp(-((r-36.74)/.57)**2)
    t.mask(bezel,(152,149,137),86,188)
    t.mask(gasket,(49,46,45),145,35)
    t.height+=1.32*ramp(r,36.76,34.8)-.93*ramp(r,33.,30.15)
    t.height-=.35*edge
    t.ao-=41*gasket+27*edge
    t.color-=(26*edge)[:,:,None]
    # Roll the edge of the plate into the tapered shell.
    from scipy.interpolate import PchipInterpolator
    right=PchipInterpolator([0,16.,31.5,44.4,53.5,58.7,60.5,60.61],[48,45.6,39,29,15,-1,-17,-31])
    land=np.minimum(right(np.minimum(abs(v),60.61))-u,60.3-abs(v))
    t.lap(land,2.15)
    for j in (-1,1):t.drive(-28,j*42.,4.15,j*1.3,(132,128,121))
    t.finish(im,k)

