# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Analytic paint, contact and edge response from the installed hardware.
Project only stationary geometry onto the actual plate plane. Do not cast
the shadow of a moving switch, hand, pilot or canopy into a texture.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from generate import unit
from tread import smooth,bell,field,indexed


def fill(wh,tri):
    bitmap=Image.new('L',wh)
    draw=ImageDraw.Draw(bitmap)
    for t in tri:
        draw.polygon(list(map(tuple,t)),255)
    return bitmap


def blurred(image,r):
    return np.asarray(image.filter(ImageFilter.GaussianBlur(float(r)))).astype(float)/255


def casting(points,xy,surface,ppm,rear,seed):
    # Outline and gasket concentrations from the components themselves.
    subset=(points[:,:,2].max(1)>.19)&(points[:,:,2].min(1)<6)
    tri=points[subset,:,:2]@xy[:2]+xy[2]
    w,h=surface.size
    keep=(tri.min(1)<[w+14,h+14]).all(1)&(tri.max(1)>-14).all(1)
    tri=tri[keep]
    # Clip at the sealing plane. Exclude the rear of the mounting sheet.
    stamp=fill((w,h),tri)
    cut=blurred(stamp,1.8*ppm)
    shade=blurred(stamp,6.1*ppm)
    rim=blurred(surface,2.65*ppm)
    inner=blurred(surface,.73*ppm)
    occlusion=np.clip(.66*cut+.41*shade+.27*(1-rim),0,1)
    y,x=np.indices((h,w))
    variation=field(x,y,24*ppm,92+seed)
    grain=field(x,y,6.3*ppm,204+seed)
    patch=smooth((grain*.5+variation*.45-.27)*1.5)
    # Narrow witness of rubbed enamel on the actual boundary, interrupted
    # at handling points. Put the darkest line inside the edge of the land.
    exposed=smooth((.97-inner)*3.4)*patch
    color=-40*occlusion+1.1*variation+.7*grain+36*exposed
    rough=15*occlusion+3*variation+1.7*grain-47*exposed
    return color,rough,occlusion,exposed


def panel_maps(a,sheet,assembly,rear,seat,obstacles):
    # Original panel coordinates from the exported glTF. Every pixel outside
    # the two approved B8 enamel islands is checked after final packing.
    key=(seat+'_Fittings','B8_Albedo_PBR')
    v,n,t,f=a.unpack(key)
    src=v[:,:2]
    transform=np.linalg.lstsq(np.c_[src,np.ones(len(src))],t,rcond=None)[0]
    assert np.max(abs(np.c_[src,np.ones(len(src))]@transform-t))<.002
    start=np.array([1124,12+800*rear])
    xy=transform.copy()
    xy[2]-=start
    face=fill((157,776),t[f]-start)
    depth=obstacles.copy()
    depth[:,:,2]+=700
    color,rough,occlusion,exposed=casting(depth,xy,face,.73,rear,rear+17)
    for i in (19,20):
        pic=sheet(a,i)
        tile=tuple([*start,*(start+[157,776])])
        art=np.array(pic.crop(tile)).astype(float)
        if i==20:
            art+=np.rint(color/3)[:,:,None]*3
        else:
            art[:,:,0]=np.minimum(art[:,:,0],255-np.rint(occlusion*97/8)*8)
            art[:,:,1]=np.clip(art[:,:,1]+np.rint(rough/10)*10,93,198)
            art[:,:,2]=np.maximum(art[:,:,2],np.rint(exposed*116/12)*12)
        pic.paste(Image.fromarray(np.clip(art,0,255).astype('uint8')),tile)


def walls(a,sheet,seat,rear,obstacles,repack):
    # Station-specific gull gray skins, each on a separate projection.
    # Map the actual inner wall without changing the shape of a cut-out.
    shell=('CockpitTub_'+('Rear' if rear else 'Front'),'E3_shell_Paint_PBR')
    panel=seat+'_Panels'
    v,n,t,f=a.unpack(shell)
    pv,pn,pt,pf=a.unpack(panel)
    remove=np.zeros(len(f),bool)
    extra=[]
    for side in (-1,1):
        k=rear*2+int(side>0)
        index=((abs(v[:,0]*side-435)<.02)&(t[:,0]<256))[f].all(1)
        assert index.sum() in (44,61,47,43)
        ids,local=np.unique(f[index].ravel(),return_inverse=True)
        remove|=index
        pos=v[ids]
        coords=np.c_[pos[:,2],pos[:,1]]
        xy=np.array([[.81,0],[0,-.81],[585,-171.]])
        uv=coords@xy[:2]+xy[2]
        assert uv.min()>4 and uv[:,0].max()<892 and uv[:,1].max()<251
        projected=obstacles[:,:,[2,1,0]].copy()
        projected[:,:,2]=435-side*projected[:,:,2]
        shape=fill((896,256),uv[local.reshape(-1,3)])
        c,r,o,chip=casting(projected,xy,shape,.81,rear,k+4)
        y,x=np.indices(c.shape)
        contact=bell((y-31)/38)+.6*bell((y-224)/22)
        # The upper and lower flanges collect dirt. A few wiped patches at
        # the latch height interrupt the broad, dry, rolled-enamel finish.
        s=np.rint(( c-12*contact+1.6*np.sin(x/110.+k))/5)*5
        tone=np.stack([87+s,95+s,102+s],axis=-1)
        rr=np.rint((155+r+9*contact)/14)*14
        au=np.rint((255-o*102-18*contact)/16)*16
        finish=np.stack([au,rr,18+np.rint(chip*11)*9],axis=-1)
        start=np.array([140,934+274*k])
        for i,data in [(29,tone),(28,finish)]:
            sheet(a,i).paste(Image.fromarray(np.clip(data,0,255).astype('uint8')),tuple(start))
        extra.extend(len(pv)+local.reshape(-1,3))
        pv=np.vstack((pv,pos))
        pn=np.vstack((pn,n[ids]))
        pt=np.vstack((pt,uv+start))
    repack(a,shell,v,n,t,f,~remove)
    repack(a,panel,pv,pn,pt,pf,np.ones(len(pf),bool),('FS_36231_DARK_GULL_GRAY',extra))


def apply(a,sheet,repack):
    fixed=[]
    for rear,seat in enumerate(('Pilot','Instructor')):
        local=[seat+'_Panels',seat+'_Fittings','CockpitTub_'+('Rear' if rear else 'Front')]
        objects=[]
        for key in a.parts:
            if not isinstance(key,tuple) or key[0] not in local:
                continue
            if 'crystal' in key[1] or 'GLASS' in key[1]:
                continue
            v,_,_,f=a.unpack(key)
            objects.append(v[f])
        geo=np.concatenate(objects)
        fixed.append(geo)
        panel_maps(a,sheet,local,rear,seat,geo)
        walls(a,sheet,seat,rear,geo,repack)
    for layer in [5,8,17]:
        console(a,sheet,layer,fixed)

def flat_charts(v,t,f):
    # Calibrate on the widest face first. Quantising a world-origin
    # intercept per triangle split even an unbroken plate into strips
    # where a thin triangle amplified float32 vertex roundoff. Compare
    # each projected corner on the actual plate instead. Front, recess,
    # chamfer and backs have independent depths or chart transforms.
    tri=v[f]
    uv=t[f]
    area=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    length=np.linalg.norm(area,axis=1)
    remaining=np.ones(len(f),bool)
    groups=[]
    for i in np.argsort(-length,kind='stable'):
        if not remaining[i] or length[i]<1.:
            continue
        normal=area[i]/length[i]
        span=np.vstack((tri[i,1:]-tri[i,0],normal))
        projection=np.linalg.solve(span,np.vstack((uv[i,1:]-uv[i,0],[0.,0.])))
        loc=tri-tri[i,0]
        same=remaining&(area@normal>0)&(abs(loc@normal).max(1)<.002)
        group=np.flatnonzero(same&(abs(loc@projection+uv[i,0]-uv).max((1,2))<.015))
        assert i in group
        remaining[group]=False
        groups.append([i,*group[group!=i]])
    return sorted(groups,key=min)


def console(a,sheet,layer,geo):
    # Restrict each ink sheet to installed coplanar regions. Stacked and
    # mirrored placards keep their existing coordinates. Make no changes to
    # any legend, luminous stencil, scale, or color-coded stencil pixel.
    material={5:'Console_Color_PBR',8:'Instructor_Color_PBR',17:'Quadrant_Color_PBR'}[layer]
    pic=sheet(a,layer)
    maps=np.array(pic)
    swatches=np.array(pic.getpalette()).reshape(-1,3)
    plain=np.where((swatches==[28,30,33]).all(1))[0][0]
    colors=[(12,14,16),(19,21,24),(24,26,29),(28,30,33),(32,35,39),
            (39,42,46),(49,52,56),(65,68,72),(82,87,93)]
    choices=[]
    for rgb in colors:
        delta=swatches-rgb
        blue=(swatches[:,2]>=swatches[:,0]+3)
        choices.append(np.argmin((delta*delta).sum(1)+~blue*20000))
    coverage=np.zeros_like(maps,bool)
    for rear,seat in enumerate(('Pilot','Instructor')):
        key=seat+'_Panels',material
        v,n,t,f=a.unpack(key)
        t[:,1]*=pic.height/2048
        for group in flat_charts(v,t,f):
            tri=f[group]
            xy=t[tri]
            lo=np.maximum(0,np.floor(xy.min((0,1))).astype(int)-2)
            hi=np.minimum(pic.size,np.ceil(xy.max((0,1))).astype(int)+2)
            if (hi-lo).min()<60 or np.prod(hi-lo)<9500:
                continue
            off=(slice(lo[1],hi[1]),slice(lo[0],hi[0]))
            cover=fill(tuple(hi-lo),xy-lo)
            mask=(np.asarray(cover)>0)&~coverage[off]&(maps[off]==plain)
            if mask.sum()<1800:
                continue
            abc=v[tri[0]]
            e=unit(abc[1]-abc[0])
            normal=unit(np.cross(e,abc[2]-abc[0]))
            basis=np.array([e,np.cross(normal,e),normal]).T
            transform=np.linalg.solve(np.c_[((abc-abc[0])@basis)[:,:2],np.ones(3)],xy[0]-lo)
            obs=(geo[rear]-abc[0])@basis
            rate=np.sqrt(abs(np.linalg.det(transform[:2])))
            c,r,o,wear=casting(obs,transform,cover,rate,rear,int(lo.sum())+19)
            value=29+.33*c
            # Black oxide stays very dark beneath the collars. Exposed
            # edges get a cool gray rub instead of a backlit white mark.
            banks=np.digitize(value,[12,19,24,32,40,51,63,73])
            maps[off][mask]=np.array(choices)[banks[mask]]
            coverage[off]|=mask
    print('Console area',material,int(coverage.sum()))
    pic.paste(Image.frombytes('P',pic.size,maps.tobytes()))
