# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Develop the long forebody joints on the finished skin. Elevations in mm.
The difference in port and starboard texture space is intentional.
"""
import numpy as np
from scipy.interpolate import PchipInterpolator

def datum(u):
    return (np.asarray(u)+290.)/.56

def gun(u):
    return np.interp(u,[730,1355],[1320.5,1453.8])

lap=PchipInterpolator([766,1355,1610,1752,2015,2228,2260],
                      [1274,1379,1420,1449,1529,1618,1633])

# Fractions along the service door between the trough frame and the
# windscreen step. A19 gives the pitch, A04 the edge the catches sit on.
# These are fitted model coordinates, not manufacturing dimensions.
cam_u=(1452,1734,2016)
cam_scale=1.37
cam_lift=43.5*cam_scale+18.0

def chin(u):
    return np.interp(u,[730,1752],[1101.6,1155.])

def sill(u):
    return np.interp(u,[2070,2290],[1676.7,1804.5])

def project(s,u,fn,shift=0.):
    u=np.atleast_1d(u)
    return s.side_uv(np.c_[fn(u)+shift,datum(u)])

class Routes:
    def __init__(self,press):
        self.p=press
        self.s=press.skin
        self.lands={}
        for name,u,v,fn in [('trough',730,1355,gun),('lower lap',766,2260,lap),
                               ('chin',730,1752,chin),('sill',2070,2290,sill)]:
            a=np.arange(u,v+1,dtype=float)
            p=project(self.s,a,fn)
            assert abs(a-p[:,0]).max()<.006
            self.lands[fn]=(a,p[:,1])
            press.audit.append(dict(part=name,perimeter=p[::4].tolist()+[p[-1].tolist()]))
    def point(self,fn,u):
        a,b=self.lands[fn]
        return u,float(np.interp(u,a,b))
    def path(self,fn,depth=1.):
        # Evaluate by column. Use the actual local metric for the width
        # of the recess and roll the two mating lands in opposite directions.
        a,b=self.lands[fn]
        i,j=int(a[0]),int(a[-1])
        x=a[:-1]+.5
        centre=(b[1:]+b[:-1])*.5
        length=np.array([np.linalg.norm(self.s.vec[self.s.find(u,v)[0],1]) for u,v in zip(x,centre)])
        down=np.gradient(b)[:-1]*length*.56
        length=np.clip(length/np.hypot(1.,down),.38,1.55)
        first,last=int(min(b)-14),int(max(b)+15)
        sl=np.s_[first:last,i:j]
        v=np.arange(first,last)[:,None]+.5
        dist=(v-centre)*length
        joint=np.exp(-(dist/.79)**2)
        shoulder=np.exp(-(dist/2.02)**2)
        sides=np.exp(-((abs(dist)-2.43)/1.23)**2)
        p=self.p
        p.cut[sl]=np.maximum(p.cut[sl],depth*(.219*joint+.058*shoulder))
        p.z[sl]=np.minimum(p.z[sl],-depth*(.704*joint+.458*shoulder)/np.sqrt(length))
        p.z[sl]+=sides*depth*.11
        p.polish[sl]=np.maximum(p.polish[sl],.32*sides)
        p.gloss[sl]+=np.exp(-(dist/3.93)**2)*7.6
    def course(self,fn,n,delta,r,slot=False):
        a,b=self.lands[fn]
        x=a[0]+(a[-1]-a[0])*(np.arange(n)+.5)/n
        pts=project(self.s,x,fn,delta)
        placed=[]
        for (u,v) in pts:
            # Leave an unbroken strip beside the pressed access panel.
            if fn==gun and delta<0 and 1084<u<1278:continue
            if fn==chin and abs(u-1355)<7:continue
            self.p.head(u,v,r,slot)
            placed.append([u,v])
        self.p.audit.append(dict(part=fn.__name__+' fasteners',heads=placed,offset_mm=delta))
    def line(self,path):
        a=path[0];p=self.p;point=self.point
        if a==(730,8):
            self.path(lap,.96)
            p.line([(730,8),(730,558),point(lap,766)],0,w=1.57)
            p.line([point(lap,2260),(2290,555),point(sill,2290)],0,w=1.57)
        elif a==(730,982):
            self.path(chin,1.03)
            self.course(chin,42,7.7,1.46)
            p.line([point(chin,1752),point(lap,1752)],23,-7,1.36)
        elif a==(1364,575):
            p.line([point(lap,1355),point(chin,1355)],0,w=1.25)
        elif a==(745,454):
            self.path(gun,1.18)
            # A17: the finer upper course is more closely spaced.
            self.course(gun,36,7.56,1.43)
            self.course(gun,20,-6.93,1.78,True)
            p.line([point(gun,1355),(1355,8)],26,7)
        elif a==(1355,454):
            p.line([point(gun,1355),point(lap,1355)],0)
        elif a==(1355,126):
            p.line(path[:-1]+[point(sill,2070)],25,-6,1.27)
        else:return False
        return True
    def aft(self):
        self.path(sill,1.)
        self.p.line([self.point(sill,2290),(3026,431)],0,w=1.26)

