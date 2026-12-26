# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Gun panel short proof before the integrated reduction."""
from data49 import *
from seams49 import form,plate,mm
from bc49 import image,compress,png,Image,ktx
from concurrent.futures import ThreadPoolExecutor
def pressed(k,sheet):
    # Use the undisturbed body colour under the hardware and remove the old painted perimeter.
    y,x=np.mgrid[176:406,944:1351]+.5
    x=x.astype('f');y=y.astype('f')
    texture=np.asarray(sheet)[176:406,944:1351].astype('f')
    old=np.array([[962,393],[962,184],[1339,184],[1339,342],[1092,374],[1092,393]])
    def distance(points):
        d=np.full_like(x,1.e6)
        for a,b in zip(points,np.roll(points,-1,axis=0)):
            u,v=(b-a)*mm
            r,s=(x-a[0])*mm[0],(y-a[1])*mm[1]
            t=np.clip((u*r+v*s)/(u*u+v*v),0,1)
            d=np.minimum(d,np.hypot(r-u*t,s-v*t))
        return d
    sel=(distance(old)<5.8)|(distance(plate)<4)
    grain=np.random.default_rng(1549).normal(size=x.shape)
    base={'C':[169,181,191],'M':[249,128,29],'N':[128,128,255]}[k]
    texture[sel]=base+grain[sel,None]*{'C':1.1,'M':1.6,'N':0}[k]
    d=distance(plate)
    bump=np.exp(-((d-1.27)/.95)**2)
    if k=='M':
        texture[:,:,1]-=24*bump
        texture[:,:,2]+=21*bump
    if k=='C':texture+=bump[:,:,None]*4.5
    sheet.paste(Image.fromarray(np.clip(texture+.5,0,255).astype('B')),(944,176))
    sheet.paste({'C':(60,68,76),'N':(128,128,255),'M':(155,183,31)}[k],(3,3,38,38))
    return sheet
if __name__=='__main__':
    check()
    ob=Read()
    d,b=ob.d,bytearray(ob.b)
    prim=ob.mesh['Airframe']['primitives'][:2]
    out=scratch/'plate';out.mkdir(exist_ok=True)
    for p,t in zip(prim,form([asrows(ob,p) for p in prim])):
        x,f=uniquep(t.astype('f'))
        n=x[:,3:6];tt=x[:,8:11]
        x[:,8:11]=normalize(tt-(n*tt).sum(1)[:,None]*n)
        p['attributes']={k:put(d,b,x[:,i:j],mm=i==0) for k,i,j in [('POSITION',0,3),('NORMAL',3,6),('TEXCOORD_0',6,8),('TANGENT',8,12)]}
        p['indices']=put(d,b,f.ravel(),5123)
    def finish(k):
        idx='NMC'.index(k)
        im=pressed(k,image(ob,idx).convert('RGB'))
        im,meta=compress(im,k,out/(k+'.ktx2'))
        print(meta,flush=True)
        return png(im)
    ktx()
    with ThreadPoolExecutor(3) as pool:
        for i,raw in enumerate(pool.map(finish,'NMC')):
            for j in (i,i+18):
                d['images'][j].update(bufferView=view(d,b,raw),mimeType='image/png')
    save(d,b,out/files[0].name)
