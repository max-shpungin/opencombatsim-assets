# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""C08 against the ed0a8a648e65 control. Inspect the leading flap where it moves. Keep the full equality checks over all other leaves."""
from register50 import *
from PIL import ImageDraw
from scipy.ndimage import maximum_filter
from course49 import onchart

def range_px(uv):
    im=Image.new('L',(4096,4096))
    draw=ImageDraw.Draw(im)
    for t in uv:draw.polygon(t.ravel().tolist(),255)
    return np.asarray(im)>0

def map_point(x,y,h):
    from atlas49 import topwidth,flipx
    a,b=onchart(x,y)
    uv=np.stack([flipx+a*topwidth/4096.,b],-1)
    if h=='R':uv=4096.-uv
    return uv

def window(a,p):
    i,j=np.floor(p).astype(int)
    return a[j-6:j+7,i-5:i+6]

def checkwing():
    a,b=Read(control/'Bound.glb'),Read(scratch/'Bound.glb')
    result={'sha256':digest(runtime),'before':digest(control/'runtime'/runtime.name),'surfaces':{}}
    s=triangles(Read(runtime));old=triangles(Read(control/'runtime'/runtime.name))
    regions={}
    for h,k in [('L',22),('R',22)]:
        for part in ('LeadingEdgeFlap','TrailingEdgeFlap','Aileron'):
            name=part+'_'+h
            p,u=surface(s,name,[k])
            p0,u0=surface(old,name,[k])
            if part=='LeadingEdgeFlap':
                assert not np.array_equal(p,p0)
                regions[name]=range_px(u)|range_px(u0)
            else:
                assert np.array_equal(p,p0) and np.array_equal(u,u0)
                regions[name]=maximum_filter(range_px(u),size=9)
        x,d=np.meshgrid([.912,2.545],[9.994,10.052])
        regions['joint_'+h]=range_px(map_point(x,d,h).reshape(4,2)[[[0,1,2],[2,1,3]]])
    for layer in ('Color','ORM','Normal'):
        before=plane(a,'Upper',layer)
        after=plane(b,'Upper',layer)
        changed=(before!=after).any(2)
        data=result['surfaces'][layer]={}
        for name,area in regions.items():
            data[name]=dict(texels=int(area.sum()),changed=int(np.sum(area&changed)))
            if not name.startswith('LeadingEdgeFlap'):assert not (area&changed).any(),(name,layer,data[name])
        print(layer,'flaps, ailerons, joint',data)
        # Physical transverse profiles through the two spars. Independently
        # sample the rib joints, flush rivets and the quiet middle of a bay.
        for h,k in [('L','Left'),('R','Right')]:
            x=np.linspace(1.69,2.49,140)
            delta=np.arange(-6,7,1.)*.00125
            for tag,centre,axis in [('front',9.09+.309*(x-1.4),0),
                            ('rear',9.69+.112*(x-1.4),0),('rib',1.82+0*x,1)]:
                if axis:
                    pos=map_point(centre[:,None]+delta,np.repeat(np.linspace(8.87,9.16,len(x))[:,None],len(delta),1),h)
                else:
                    pos=map_point(np.repeat(x[:,None],len(delta),1),centre[:,None]+delta,h)
                i,j=np.moveaxis(pos.astype(int),2,0)
                amplitudes=[]
                for img in [before,after]:
                    signal=img[j,i].astype(float)
                    channel=(axis if layer=='Normal' else 0)
                    samples=signal[:,:,channel]
                    amplitudes.append(round(float(np.median(np.ptp(samples,axis=1))),2))
                data[h+tag]=amplitudes
                print(h,tag,layer,amplitudes)
            info=load(scratch/('stock/'+k+'.json'))
            tags=['forward spar','rear spar','leading cuff','cuff join']
            heads=np.vstack([np.asarray(next(x['heads'] for x in info if x['part']==n)) for n in tags])
            pts=map_point(.7+(heads[:,1]-52)/1230,6+(heads[:,0]-32)/850,h)
            data[h+'heads']=dict(samples=len(pts),swing=[float(np.median([np.ptp(window(img,p)[:,:,0]) for p in pts])) for img in (before,after)])
            print(h,data[h+'heads'])
    dump(scratch/'upper-check.json',result)
if __name__=='__main__':checkwing()
