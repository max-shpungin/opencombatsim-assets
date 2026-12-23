# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Finish only the existing gull, pad, web and piping roughness tiles."""
from paths9 import *
from io import BytesIO
import numpy as np
from PIL import Image,ImageFilter
from pigment import replace

def trim(path):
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
    save(doc,replace(doc,data,'Northrop_ORM',Image.fromarray(pixels)),path)

if __name__=='__main__':trim(work(sys.argv[-1])/'aircraft-source/F5E.glb')
