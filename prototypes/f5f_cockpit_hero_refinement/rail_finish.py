# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""New, non-repeating rail and fitting charts in the unused corner of the shell."""
import numpy as np
from structure import SHELL
from pivot_metals import patch


def coat(a,sheet):
    # Called before forming rails. The packing assertion includes every old UV triangle.
    for key in a.parts:
        if key[1]==SHELL:
            v,n,t,f=a.unpack(key)
            assert not ((t[f].max(1)>[1670,1478]).all(1)).any(),key
    maps=[sheet(a,i) for i in (21,22,23)]
    y,x=np.mgrid[1480:2040,1672:2040].astype(float)+.5
    rng=np.random.default_rng(9337)
    def cloud(q,r):
        a=rng.normal(size=x.shape)
        for i in range(q):
            a=.25*(np.roll(a,1,0)+2*a+np.roll(a,-1,0))
        for i in range(r):
            a=.25*(np.roll(a,1,1)+2*a+np.roll(a,-1,1))
        return a/a.std()
    # Die paths in transverse texels. Metal rubbed bright on the peaks and
    # shaded where the elastomer sits beneath each shoulder.
    def keys(v,keys):
        tab=np.array(keys)
        return np.interp(v,tab[:,0],tab[:,1])
    val=keys(x,[(1680,78),(1712,100),(1727,110),(1731,137),(1734,98),
                (1738,53),(1742,34),(1746,25),(1753,40),(1766,41),(1773,24),
                (1778,31),(1782,47),(1787,88),(1792,139),(1796,117),
                (1803,110),(1810,144),(1816,97),(1824,64),(1830,50)])
    trim=keys(x,[(1844,20),(1857,26),(1868,22),(1880,15),(1891,18),
                 (1900,38),(1914,44),(1925,24),(1940,19),(1962,13),
                 (1981,21),(2004,33),(2016,20),(2028,13)])
    dark=(x>=1838)&(y>1872)
    # Additional regions are used by cast shoes and the formed panels.
    shade=np.select([y<1604,y<1726,y<1810,y<1872],[89,32,107,146],default=trim)
    val=np.where(x>=1838,shade,val)
    scuff=cloud(36,1)
    coarse=cloud(13,9)
    grain=rng.normal(size=x.shape)
    wear=np.clip(.35*scuff+.30*coarse+.22*grain,0,1)*np.clip((val-109)/28,0,1)
    guide=((x>1736)&(x<1783))|dark
    finish=val+1.14*grain+.90*coarse+np.where(guide,.44,.62)*scuff+wear*8
    metal=np.where(guide,3,np.clip((val-88)*2.5+32+wear*52,22,202))
    rough=np.where(guide,179,146-48*wear-.37*(val-101))+4*grain+4*coarse
    rgb=finish[:,:,None]+np.clip(val/100,0,1)[:,:,None]*[-5,1,6]
    patch(maps,1672,1480,rgb,rough,metal,np.clip(215+val*.45,224,255),
          grain*.009+scuff*.003+coarse*.004+wear*.015)
