# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Bind independent 4k pages, retaining the existing vertex frames and animation."""
from paths10 import *
from inventory import array
import copy
import numpy as np

def assign(root):
    folder=root/'aircraft-source'
    path=folder/'F5E.glb'
    d,b=unpack(path)
    data=bytearray(b)
    def append(buf):
        v=len(d['bufferViews'])
        d['bufferViews'].append(dict(buffer=0,byteOffset=len(data),byteLength=len(buf)))
        data.extend(buf)
        data.extend(bytes(-len(data)%4))
        return v
    def texture(idx,prefix):
        src=d['textures'][idx]
        old=d['images'][src['source']]
        name=prefix+old['name']
        ext='.jpg' if old['mimeType']=='image/jpeg' else '.png'
        f=folder/'maps'/(name+ext)
        if not f.is_file():
            assert name=='RH_WingNormal'
            return idx
        n=len(d['images'])
        d['images'].append(dict(old,name=name,bufferView=append(f.read_bytes())))
        d['textures'].append(dict(src,source=n))
        return len(d['textures'])-1
    def material(src,prefix,title):
        first=next(i for i,m in enumerate(d['materials']) if m['name']==src)
        mat=copy.deepcopy(d['materials'][first])
        mat['name']=title
        p=mat['pbrMetallicRoughness']
        mat['normalTexture']['index']=texture(mat['normalTexture']['index'],prefix)
        mat['occlusionTexture']['index']=p['metallicRoughnessTexture']['index']=texture(mat['occlusionTexture']['index'],prefix)
        p['baseColorTexture']['index']=texture(p['baseColorTexture']['index'],prefix)
        d['materials'].append(mat)
        return len(d['materials'])-1
    main=material('Weathered alloy','RH_','Starboard alloy')
    lower=material('Wing','Low_','Lower planes')
    right=material('Wing','RH_','Starboard walk')
    for n in d['nodes']:
        name=n['name']
        if name!='Airframe' and not name.startswith(('WingBox_','LeadingEdgeFlap_','Aileron_','TrailingEdgeFlap_')):continue
        mesh=d['meshes'][n['mesh']]
        dest=[]
        for p in mesh['primitives']:
            src=d['materials'][p['material']]['name']
            if src not in ('Wing','Weathered alloy'):
                dest.append(p)
                continue
            idx=array(d,b,p['indices']).reshape(-1,3)
            pos=array(d,b,p['attributes']['POSITION'])[idx]
            if name=='Airframe':
                choice=np.where(pos[:,:,0].mean(1)>0,main,p['material'])
            else:
                norm=array(d,b,p['attributes']['NORMAL'])[idx]
                choice=np.where(norm[:,:,1].mean(1)<-.35,lower,right if name=='WingBox_R' else p['material'])
            for key in np.unique(choice):
                tri=idx[choice==key]
                ac=dict(d['accessors'][p['indices']],bufferView=append(tri.tobytes()),
                        count=tri.size,byteOffset=0,min=[int(tri.min())],max=[int(tri.max())])
                d['bufferViews'][ac['bufferView']]['target']=34963
                d['accessors'].append(ac)
                dest.append(dict(p,indices=len(d['accessors'])-1,material=int(key)))
        mesh['primitives']=dest
    save(d,data,path)

if __name__=='__main__':assign(work(sys.argv[1]))
