# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Split repeated hand contact surfaces without moving controls or artwork."""
import numpy as np
from PIL import Image
from consolework import coat
from tread import field,smooth,bell,indexed


def vacant(a,material,x,y,w,h):
    # A different material can still read the same atlas. In particular
    # the lamp reflector and diffuser share all three hardware maps.
    def source(i):
        tex=a.doc['materials'][i]['pbrMetallicRoughness']['baseColorTexture']
        return a.doc['textures'][tex['index']]['source']
    target=next(i for i,m in enumerate(a.doc['materials']) if m['name']==material)
    image=source(target)
    for key,part in a.parts.items():
        if not isinstance(key,tuple):
            continue
        i=part['material']
        if 'baseColorTexture' not in a.doc['materials'][i].get('pbrMetallicRoughness',{}):
            continue
        if source(i)==image:
            _,_,uv,tri=a.unpack(key)
            p=uv[tri]
            assert not ((p.max(1)>[x,y])&(p.min(1)<[x+w,y+h])).all(1).any(),key


def unique_uv(a,key,t):
    # Keep shared positions, indices and normals. Allocate a UV stream
    # for each part that has an independent painted surface.
    attrs=a.parts[key]['attributes']
    original=a.doc['accessors'][attrs['TEXCOORD_0']]
    data=(t/2048).astype('<f4')
    idx=len(a.doc['bufferViews'])
    attrs['TEXCOORD_0']=len(a.doc['accessors'])
    spec=dict(original,bufferView=idx,byteOffset=0)
    if 'min' in spec:
        spec.update(min=data.min(0).tolist(),max=data.max(0).tolist())
    a.doc['accessors'].append(spec)
    a.doc['bufferViews'].append(dict(buffer=0,byteOffset=len(a.blob),
                                      byteLength=data.nbytes,target=34962))
    a.blob+=data.tobytes()


def rear_grips(a,sheet):
    for right,x0 in enumerate((224,1344)):
        key='Rear_ThrottleLever_'+('R' if right else 'L'),'F2_Finishes'
        vacant(a,key[1],x0,64,330,83)
        _,_,t,f=a.unpack(key)
        mask=(t[:,0]>=711)&(t[:,0]<=1016)&(t[:,1]>653)&(t[:,1]<820)
        assert mask[f].all(1).sum()==mask[f].any(1).sum()==(660 if right else 306)
        t[mask]+=[x0-700,64-654-83*right]
        unique_uv(a,key,t)
        # Independent of the pilot casting. The instructor's palm
        # polishes the top of the grip and the outboard parting land.
        y,x=np.indices((83,330))
        s=(x-11)%305
        dust=field(s,y,21,2073+right)
        grain=field(s,y,1.94,1481+right)
        edge=bell((y-63)/2.4)+.56*bell((y-11)/3.4)
        seam=bell((y-57)/1.86)
        grip=bell((s-156+24*right)/79)*bell((y-32)/22)
        rub=edge*bell((s-148)/102)
        chip=smooth((grain+.59*dust-1.37)*1.4)*rub
        tone=4*dust+1.9*grain+7*grip+11*rub-56*seam-38*chip-17*bell((s-251)/39)
        body=([150,155,159] if right else [171,166,153])+np.rint(tone/3)[:,:,None]*3
        coat(a,sheet,(x0,64),body,153-35*grip-24*rub+14*seam+3*dust,
             15+112*chip,255-75*seam,.024*np.rint(grain)-.34*seam-.12*chip)


def covers(a,sheet):
    # Profile is in the original developed coordinates, on the outer
    # face only. Retain the return, journal and master arm arrow.
    for k,(x0,y0) in enumerate(((1776,1392),(1776,1632),(1056,1920),(1312,1920))):
        key='fuel_shutoff_'+('r' if k%2 else 'l')+'_guard'+('_001' if k>1 else ''),'F2_hardware_Paint_PBR'
        vacant(a,key[1],x0,y0,240,96)
        _,_,t,f=a.unpack(key)
        face=t[:,0]<440
        assert face[f].all(1).sum()==face[f].any(1).sum()==60
        t[face]=[x0+120,y0+48]+(t[face]-[225.58,1634.5])*[.566,.5]
        unique_uv(a,key,t)
        y,x=np.indices((96,240))
        s=(x-10)/220
        w=(y-47.5)/39.15
        breeze=field(x,y,18,519+k)
        fine=field(x,y,2.1,319+k)
        shoulder=bell((abs(w)-.83)/.14)
        press=bell((s-.16-.06*(k%2))/.16)*bell((w-.23*(-1)**k)/.61)
        knuckle=bell((s-.84)/.09)*bell((w-.37*(-1)**k)/.45)
        edge=smooth((fine+.51*breeze-1.08)*1.36)*shoulder*bell((s-[.16,.31,.12,.25][k])/.24)
        shade=2.3*breeze+1.6*fine+4*shoulder+7*press+3*knuckle-4*s
        rgb=[147,44,37]+shade[:,:,None]+edge[:,:,None]*[-12,53,58]
        rough=126+5*breeze+3*fine-26*press-14*knuckle-17*shoulder-20*edge
        orm=np.stack([252-10*edge,rough,24+137*edge],axis=2)
        gy,gx=np.gradient(.024*fine-.26*edge)
        nm=np.stack([128-112*gx,128+112*gy,255-52*(gx*gx+gy*gy)],axis=2)
        indexed(sheet(a,2),np.rint(rgb).astype('uint8'),x0,y0)
        for layer,arr in [(0,nm),(1,orm)]:
            arr=np.clip(np.rint(arr/4)*4,0,255).astype('uint8')
            sheet(a,layer).paste(Image.fromarray(arr),(x0,y0))


def tuning(a,repair):
    # Preserve the original axial projection from channel_wheel. The
    # small ivory wheels have duplicate seam corners. A topology change
    # can retain a removed point's ink coordinate at a different radius.
    for prefix in ('','Rear_'):
        for i in range(1,6):
            key=prefix+'uhf_tuning_'+str(i)+'_knob','F2_Finishes'
            v,n,t,f=a.unpack(key)
            (_,s),(paint,c),_=a.parts[key]['extras']['source_runs']
            assert paint=='Console engraved faces'
            cap=f[s:s+c]
            ids=np.unique(cap)
            assert not np.isin(np.vstack((f[:s],f[s+c:])),ids).any()
            r=5.6 if i%2 else 7.44
            expected=[1973,221]+v[ids][:,[0,2]]*(40/r)
            delta=np.max(np.abs(t[ids]-expected))
            if repair and i%2 and delta>.001:
                t[ids]=expected
                uv=t[cap].astype('float16').astype(float)
                assert min(abs(np.linalg.det(uv[:,1:]-uv[:,:1])))>.02
                a.put(key,v,n,t,f)
            else:
                assert delta<.001,(key,delta)


def apply(a,sheet,repack):
    tuning(a,True)
    rear_grips(a,sheet)
    covers(a,sheet)
