# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Matched 24 Hz editor inspection. Every frame is another actual UE camera."""
import math
from angles10 import point
def film(brief=False):
    result={}
    def add(no,title,n,camera):
        for i in ([0,n//2,n-1] if brief else range(n)):
            u=i/(n-1)
            s=(1.-math.cos(u*math.pi))*.5
            v=camera(u,s)
            result['reel50_%02d_%04d'%(no,i)]=dict(v,chapter=title,shot=no,frame=i,rate=24)
    def see(x,d,z,ray,r,f,source,when=0.,air=True):
        return dict(point((x,7.3405-d,z),ray,r,f,when,'hangar',1.75,air),direction=source)
    add(1,'1986 IHQ    /    Port quarter',84,lambda u,s:
        see(0,7.382,1.68,(-.79-.74*s,1,.196+.237*s),19.66,45.5,(-658,460,551),air=False))
    add(2,'C06    /    Intake roof',88,lambda u,s:
        see(.658,7.251,1.626,(1,.012+.74*s,.005+.27*s),5.12,32.2,(252,822,293)))
    add(3,'C07    /    The return over the wing',92,lambda u,s:
        see(-.109-.307*s,8.255+.705*s,1.722,(-.015-.408*s,(.015+.408*s)*(.087-.30*s),1),9.22,34,(-763,423,245)))
    add(4,'C10    /    The upper wing root',84,lambda u,s:
        see(-.778,9.625,1.391,(-1,-.03+1.081*s,.075+.023*s),1.5,18.8,(-429,764,343)))
    add(5,'C10    /    Gear and doors',96,lambda u,s:
        see(-1.23,9.111,1.103,(-.092,-.235,-1),5.23,48,(-390,271,-615),17.04+4.*u))
    add(6,'C04    /    The windscreen foot',88,lambda u,s:
        see(0.,4.53,1.961,(.069+.201*s,1.,1.52-.90*s),2.305,38.5,(267,616,539)))
    add(7,'C05    /    Along the sill',90,lambda u,s:
        see(.452,5.709+.098*s,2.017,(.089+.371*s,1,.164+.238*s),2.232,33.8,(304,-816,310)))
    add(8,'C03    /    Bow and aft opening',89,lambda u,s:
        see(-.182,5.586,2.334+.237*s,(-1,.046,.169),4.563,39.,(-617,670,375),u*2.704))
    # Camera following the known lift. The vertices are animated by the
    # marker clip. These interpolants move the camera target only.
    def track(u,table):
        f=min(len(table)-1.-.00001,u*2.60/.2)
        j=int(f)
        return [a+(b-a)*(f-j)for a,b in zip(table[j],table[j+1])]
    def arc(u,s):
        d,y=track(u,[(5.920,2.469),(5.920,2.469),(5.923,2.477),(5.942,2.531),
           (5.979,2.584),(6.031,2.632),(6.094,2.680),(6.161,2.721),(6.225,2.751),
           (6.277,2.770),(6.307,2.779),(6.311,2.78),(6.311,2.78),(6.311,2.78)])
        return see(0,d,y,(.0001,.03+.32*s,1.),1.963,30.,(524,518,435),u*2.6)
    add(9,'C01    /    Moving crown and rolled edge',90,arc)
    def mirror(u,s):
        d,y=track(u,[(5.189,2.157),(5.189,2.157),(5.189,2.169),(5.196,2.255),
                (5.214,2.366),(5.248,2.49),(5.300,2.623),(5.366,2.750),
                (5.437,2.858),(5.500,2.936),(5.538,2.978),(5.543,2.984),
                (5.543,2.984),(5.543,2.984)])
        return see(.337,d,y,(-.549,-1,.004-.72*(y-2.157)/.827),.55,39.,(-306,-735,268),u*2.60)
    add(10,'C02    /    Starboard mirror',90,mirror)
    add(11,'C11    /    Crossing the spine',90,lambda u,s:
        see(-.148,11.948+.14*s,1.991,(-.803,.08+.667*s,.498),1.56,25.5,(-332,814,210)))
    add(12,'C08    /    Upper panels in grazing light',114,lambda u,s:
        see(-2.102,9.454,1.421,(.005,-.221,1.),1.9,65.,(-410.,800*math.cos(s*math.pi),176.)))
    add(13,'C09    /    Port lamp and seal',78,lambda u,s:
        see(-.874,6.892,1.47,(-1,.173-.859*s,.23),1.5,17.6,(-575,715,370),4.012+u*3.08))
    add(14,'C09    /    Starboard lamp and seal',78,lambda u,s:
        see(.874,6.892,1.47,(1,.23-.899*s,.21),1.5,17.6,(535,738,328),4.012+u*3.08))
    add(15,'1986 IHQ    /    Clean configuration',92,lambda u,s:
        see(0.,7.643,1.724,(1.,.714-.555*s,.754-.412*s),20.68,45.,(531,550,679),25.))
    return result
