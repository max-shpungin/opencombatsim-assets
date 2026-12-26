# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Orthographic detail transfer from v10's passive flight station.

Keep physical castings, sight, hood, grip, throttles and other prominent
levers. Capture the faces, needle positions, lettering, switch groups and
their local changes in depth on separate charts in the cabin.
"""
from scan49 import *
from PIL import Image
from scipy.ndimage import gaussian_filter,maximum_filter,distance_transform_edt,map_coordinates
from functools import lru_cache
# Pixel rectangles on the final sheet and ranges in local eye millimetres.
# Project one parallel surface at a time, leaving padding around all lands.
layout={
    'panel':(2062,3084,1486,772,-400,386,101,510),
    'left':(3570,3084,244,1000,-402,-273,-614,210),
    'right':(3837,3084,244,1000,273,402,-614,210),
    'pedestal':(2062,3876,270,207,-75,75,394,625),
    'fenders':(2354,3878,1195,204,-396,396,505,609)}
def coords(key,p):
    x,y,z=np.moveaxis(1000*p,-1,0)
    u,v,w,h,x0,x1,y0,y1=layout[key]
    deck=key in ('left','right')
    return np.stack([(x-x0)*w/(x1-x0),((z if deck else -y)-y0)*h/(y1-y0),
                     y if deck else (z+.249*y if key=='pedestal' else z)],axis=-1)
def mapped(key,r):
    u,v,w,h,*_=layout[key]
    q=coords(key,r[:,:,:3])[:,:,:2]
    r[:,:,6:8]=(q+[u,v])/4096
    return r
def tag(name,t):
    p=t[:,:,:3].reshape(-1,3)*1000
    x,y,z=p.mean(0);a,b,c=p.min(0);e,f,g=p.max(0)
    if 'E3' in name:
        if g< -675 and f< -100 and g> -722:return 'panel'
        return
    if 'Consoles' not in name:return
    if abs(x)>269 and b>=-522 and c>=-618 and g<=212 and f< -468:
        return 'left' if x<0 else 'right'
    if abs(x)<76 and b>=-622 and f<=-398 and c>=-598 and g< -491:
        return 'pedestal'
    if c>=-719 and g< -646 and b>=-626 and f< -396 and abs(x)>72:
        return 'fenders' if y< -506 else 'panel'
def lane(name,t):
    # Keep the original tilted console ink planes and lower instrument
    # panels, replacing the many small raised markings on those planes.
    q=tag(name,t)
    if q is None:return
    p=t[:,:,:3].reshape(-1,3)*1000
    if name=='StationView_E3Casting' and len(t)==848:return 'casting'
    if name=='StationView_ConsolesRelief' and len(t) in (16,78,80) and np.ptp(p[:,0])>220:return
    if name=='StationView_ConsolesInk' and len(t) in (2,20) and np.ptp(p[:,0])>100:
        return q
    return 'omit'
def hardware(name,t):
    x,y,z=t[:,:,:3].mean((0,1))*1000
    if name=='StationView_ConsolesInk' and abs(z+651.7)<.08 and abs(x-348)<10 and abs(y+479)<6:
        return 'band'
    if name=='StationView_ConsolesRelief':
        if len(t)==36 and (abs(z+547)<5 and x>275 or x< -300 and abs(z+391)<18):
            return 'baton'
        if abs(x-347)<4 and abs(y+479)<3 and -679<z<-650:return 'pull'

def select(name,t,m,goal,j,simplify):
    item=hardware(name,t)
    if item=='band':
        u=t[:,:,6:8]
        u[:]=(u-u.min((0,1)))/np.ptp(u,axis=(0,1))
        return t,np.full(len(t),91,np.int32)
    if item=='baton':return t,m
    if item=='pull':
        if len(t)==26:return t,m
        return simplify(t,m,20)
    if name=='StationView_GripInk':return
    action=lane(name,t)
    if name=='StationView_ConsolesRelief':
        p=t[:,:,:3].reshape(-1,3)
        if abs(p[:,0].mean())<.084 and np.ptp(p[:,1])>.19 and p[:,1].max()<-.39:return t,m
        if abs(p[:,0].mean())<.084 and np.ptp(p[:,0])>.127 and len(t)==18:return t,m
        if set(m)&{37,38} and np.ptp(p,axis=0).max()>.017:
            if len(t)>25:return simplify(t,m,14)
            return simplify(t,m,8)
    if name=='StationView_E3Relief' and len(t)==152 and t[:,:,1].max()>-.06:
        return simplify(t,m,103,strict=1)
    if action=='omit':return t[:0],m[:0]
    if action=='casting':
        # Retain the actual 48 triangles of the front, including its
        # concave outline and the clearance around the sight.
        p=t[:,:,2]
        front=p.min(1)>-.70001
        assert front.sum()==48
        a,b=simplify(t[~front],m[~front],110,lambda p:p[:,2]>-.70001)
        return np.vstack([a,mapped('panel',t[front].copy())]),np.r_[b,np.full(front.sum(),80,np.int32)]
    if action:
        # A slight forward offset keeps the decals registered against
        # the reduced console castings at the lowest inclinations.
        if action in ('left','right'):t[:,:,1]+=.00072
        else:t[:,:,2]+=.00045
        return mapped(action,t),np.full(len(t),80,np.int32)
    if name=='StationView_E3Ink' and len(t)==2:return t,m
    if name=='StationView_E3Relief' and len(t) in (116,62,40,36,28,44,152) and t[:,:,2].max()>-.68:
        return simplify(t,m,min(len(t),18 if len(t)<80 else 23))
    if name=='StationView_ConsolesRelief':
        x=t[:,:,:3].reshape(-1,3)
        if np.ptp(x[:,2])>.126 and np.ptp(x[:,0])<.003 and len(t)>60:return simplify(t,m,8)
        if x[:,1].max()>-.42 and x[:,0].mean()<-.277 and x[:,2].min()>-.54:
            return simplify(t,m,max(12,min(65,round(len(t)*.4))))
        if len(t)==282:return simplify(t,m,75)
        if len(t)==100:return simplify(t,m,29)
    if name=='StationView_E3Casting' and len(t)==2016:return simplify(t,m,206)
def lists(ob):
    result={k:[] for k in layout}
    for n in ob.mesh:
        if not n.startswith(('StationView_E3','StationView_Consoles')):continue
        r,m=get(ob,n)
        for i in pieces(r):
            t=r[i];key=tag(n,t)
            if hardware(n,t):continue
            if not key:continue
            if key=='panel' and n=='StationView_E3Casting' and len(t)==848:
                sel=t[:,:,2].min(1)>-.70001;t=t[sel];i=i[sel]
            if n=='StationView_ConsolesRelief' and len(t) in (78,80) and np.ptp(t[:,:,0])>.22:continue
            result[key].append((t,m[i]))
    return result
def raster(ob,key,inputs):
    from atlas49 import cols,image
    scale=2
    _,_,w,h,*_=layout[key];H,W=scale*h,scale*w
    top=np.full((H,W),-1e4,np.float32)
    uv=np.zeros((H,W,2),np.float32)
    mat=np.full((H,W),-1,np.int16)
    for t,ms in inputs:
        xyz=coords(key,t[:,:,:3])
        xyz[:,:,:2]*=scale
        for v,attr,code in zip(xyz,t,ms):
            a,b,c=v
            p,q=b-a,c-a
            det=p[0]*q[1]-p[1]*q[0]
            if det>-.00001:continue
            x0,y0=np.maximum(0,np.floor(v[:,:2].min(0)).astype(int))
            x1,y1=np.minimum([W,H],np.ceil(v[:,:2].max(0)).astype(int))
            if x0>=x1 or y0>=y1:continue
            sl=np.s_[y0:y1,x0:x1]
            x=(np.arange(x0,x1,dtype='f')+.5-a[0])[None,:]
            y=(np.arange(y0,y1,dtype='f')+.5-a[1])[:,None]
            u=(x*q[1]-y*q[0])/det
            v=(y*p[0]-x*p[1])/det
            z=a[2]+u*p[2]+v*q[2]
            pick=(u>-.000005)&(v>-.000005)&(u+v<1.000005)&(z>top[sl])
            if not pick.any():continue
            top[sl][pick]=z[pick];mat[sl][pick]=code
            s,t1,r=attr[:,6:8]
            uv[sl][pick]=s+u[pick,None]*(t1-s)+v[pick,None]*(r-s)
    mask=mat>=0
    print(key,'facets',sum(len(t) for t,m in inputs),'coverage',round(mask.mean(),3),flush=True)
    assert mask.any(),key
    cc=np.zeros((H,W,3),'f')
    orm=np.zeros_like(cc)
    for code in np.unique(mat[mask]):
        code=int(code)
        sel=mat==code
        orm[sel]=cols(ob,code)['M']
        p=ob.d['materials'][code]['pbrMetallicRoughness']
        if 'baseColorTexture' not in p:cc[sel]=cols(ob,code)['C'];continue
        im=np.array(image(ob,p['baseColorTexture']['index']).convert('RGB'))
        loc=(uv[sel]*im.shape[1::-1]-.5)[:,::-1].T
        cc[sel]=np.stack([map_coordinates(band,loc,order=1,mode='nearest') for band in im.transpose(2,0,1)],axis=1)
    # Extend the nearest finish into the empty gutter, then form a shallow
    # relief from the local height changes without baking a lighting direction.
    ids=distance_transform_edt(~mask,return_indices=True,return_distances=False)
    for a in [top,cc,orm]:a[~mask]=a[ids[0][~mask],ids[1][~mask]]
    z=gaussian_filter(top,1.32)
    high=gaussian_filter(z,5.8)
    valley=np.clip(high-z,0,1.3)
    occl=np.clip(maximum_filter(z,11)-z,0,3)
    orm[:,:,0]-=22*valley+18*occl
    cc*=1.-.054*valley[:,:,None]-.022*occl[:,:,None]
    cc+=np.clip(z-high,-1,1)[:,:,None]*5.
    y,x=np.gradient(z)
    mid=normalize(np.stack([-.83*x,-.83*y,np.ones_like(x)],-1))
    for kind,v in [('C',cc),('M',orm),('N',127.5+127.5*mid)]:
        img=Image.fromarray(np.clip(np.rint(v),0,255).astype('B'))
        yield kind,img.resize((w,h),Image.Resampling.LANCZOS)
def bake():
    ob=Read();inputs=lists(ob)
    out=scratch/'plates';out.mkdir(exist_ok=True)
    maps={k:Image.new('RGB',(2048,1024),color) for k,color in [('C',(56,59,62)),('M',(255,145,20)),('N',(128,128,255))]}
    for key in layout:
        x,y,w,h,*_=layout[key]
        for k,img in raster(ob,key,inputs[key]):
            a=np.pad(np.array(img),[(8,8),(8,8),(0,0)],mode='edge')
            maps[k].paste(Image.fromarray(a),(x-2056,y-3080))
    for k,v in maps.items():v.save(out/(k+'.png'),compress_level=2)
if __name__=='__main__':bake()


