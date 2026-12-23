# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Finish only the existing gull, pad, web and piping roughness tiles."""
from paths10 import *
from io import BytesIO
import numpy as np
from PIL import Image,ImageFilter
from pigment import replace

def trim(path,finish):
    doc,data=unpack(path)
    i=next(i for i in doc['images'] if i['name']=='Northrop_ORM')
    v=doc['bufferViews'][i['bufferView']]
    a=v['byteOffset']
    im=Image.open(BytesIO(data[a:a+v['byteLength']]))
    assert im.size==(2048,2048)
    pixels=np.array(im)
    rng=np.random.default_rng(149)
    for x,y,w,h,delta,nap in [(1536,0,512,1024,-27,2),(0,1024,640,512,37,6),
            (640,1024,384,1024,12,5),(1408,1968,320,80,14,3)]:
        green=pixels[y:y+h,x:x+w,1]
        noise=rng.standard_normal((h,w))*nap
        cloud=rng.integers(80,176,(h//32,w//32),dtype=np.uint8)
        broad=np.asarray(Image.fromarray(cloud).resize((w,h),Image.Resampling.BICUBIC),float)-128.
        green[:]=np.clip(green.astype(float)+noise+broad*(nap/38)+delta,0,255).round()
    data=replace(doc,data,'Northrop_ORM',Image.fromarray(pixels))
    if finish:
        def read(name):
            ref=next(i for i in doc['images'] if i['name']==name)
            v=doc['bufferViews'][ref['bufferView']]
            a=v['byteOffset']
            return np.array(Image.open(BytesIO(data[a:a+v['byteLength']])).convert('RGB'))
        color=read('Northrop_Albedo')
        normal=read('Northrop_Normal')
        y,x=np.mgrid[:512,:640]
        cloth=np.s_[1024:1536,:640,:]
        border=np.minimum.reduce([x,640-x,y,512-y])
        def nap(n):
            im=Image.fromarray(rng.integers(0,255,(512//n,640//n),dtype='uint8'))
            return np.asarray(im.resize((640,512),Image.Resampling.BICUBIC),dtype=float)/127.5-1.
        rumple=nap(52)
        gather=np.exp(-border/92)*np.sin(.076*x+.19*y+rumple*3)
        grain=nap(3)
        low=nap(15)
        tone=rumple*3.9+low*1.75+grain*5.6+gather*5.-10*np.exp(-border/31)
        color[cloth]=np.clip(color[cloth].astype(float)*[.92,.96,.97]+tone[:,:,None],2,252)
        normalxy=normal[cloth][:,:,:2].astype(float)
        r,s=np.gradient(.092*grain+.26*low+1.51*rumple+.43*gather)
        normalxy+=np.stack((-s,r),2)*110.
        normal[cloth][:,:,:2]=np.clip(normalxy,1,254)
        normal[cloth][:,:,2]=127.5+np.sqrt(np.maximum(0,127.5**2-((normalxy-127.5)**2).sum(2)))
        welt=color[1968:2048,1408:1728,:]
        welt[:]=np.clip(welt.astype(float)*.86,1,251)
        data=replace(doc,data,'Northrop_Normal',Image.fromarray(normal))
        data=replace(doc,data,'Northrop_Albedo',Image.fromarray(color))
    save(doc,data,path)

if __name__=='__main__':trim(work(sys.argv[1])/'aircraft-source/F5E.glb',sys.argv[2] in ('test','complete'))
