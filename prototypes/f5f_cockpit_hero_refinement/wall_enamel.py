# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""F-5F Pass 3 owner revision. Continuous port wall, satin gull gray enamel.
Dimensions in local RFU mm. Preserve every other aperture and control.
"""
import numpy as np
from PIL import Image,ImageDraw
from structure import SHELL,FINISH,rfu,gltf,X
from sill_fit import Station,surface
from quadrants import Batch
from tread import field,bell,indexed


def flat(a,sheet,refresh):
    st=Station(a,'CockpitTub_Front')
    mask=st.match(-1,435,448.5,565,685,-479.35,-307,.3)
    assert mask.sum()==418
    st.b.keep[mask]=False
    st.b.end()
    refresh(a)
    # The old blank made room for the gear pull's yellow paint on the
    # same atlas. Relocate that island with all three registered maps.
    k=('alternate_gear_handle',FINISH)
    v,n,t,f=a.unpack(k)
    inside=(t[f,1]>1000).all(1)
    ids=np.unique(f[inside])
    assert inside.sum()==104 and not np.intersect1d(ids,f[~inside]).size
    assert (t[ids].min(0)>=[184,1031]).all() and (t[ids].max(0)<=[232,1122]).all()
    occupancy=Image.new('L',(2048,2048))
    draw=ImageDraw.Draw(occupancy)
    for key in a.parts:
        if key[1]==FINISH:
            _,_,uv,faces=a.unpack(key)
            for poly in uv[faces]:draw.polygon(list(map(tuple,poly)),fill=1)
    assert not occupancy.crop((1059,41,1131,160)).getbbox()
    for i in (28,29,30):
        pic=sheet(a,i)
        patch=pic.crop((178,1024,238,1131))
        pic.paste(patch,(1065,47))
    t[ids]+=[887,-977]
    a.put(k,v,n,t,f)
    refresh(a)

    # Derive the replacement surface directly from the open border in
    # the front liner. Reuse exact corner positions and UVs at every edge.
    b=Batch(a,('Pilot_Panels',FINISH))
    p=rfu(b.v)
    wall=(abs(p[b.f,0]+435)<.001).all(1)
    ringzone=(abs(p[:,0]+435)<.001)&(p[:,1]>564.99)&(p[:,1]<685.01)&(p[:,2]>-479.36)&(p[:,2]<-306.99)
    p[ringzone]=np.round(p[ringzone],3)
    b.v[ringzone]=gltf(p[ringzone])
    b.t[ringzone]=[725.,763.]-.81*p[ringzone,1:]
    nodes,back=np.unique(p[b.f[wall]].reshape(-1,3),axis=0,return_inverse=True)
    i=back.reshape(-1,3)
    e=np.sort(np.c_[i.ravel(),np.roll(i,1,1).ravel()],axis=1)
    edges,count=np.unique(e,axis=0,return_counts=True)
    lim=nodes[edges[count==1]]
    use=((lim[:,:,[1,2]]>=[564.99,-479.36])&(lim[:,:,[1,2]]<=[685.01,-306.99])).all((1,2))
    ring=lim[use]
    v,f=np.unique(ring.reshape(-1,3),axis=0,return_inverse=True)
    assert len(v)==len(ring)==38
    v=np.vstack((v,[-435.,625.,-398.]))
    faces=np.c_[f.reshape(-1,2),np.full(len(ring),len(v)-1)]
    uv=[725.,763.]-.81*v[:,1:]
    part=surface(gltf(v),np.tile(X,(len(v),1)),uv,faces)
    b.add('FS_36231_DARK_GULL_GRAY',part)
    b.end()
    refresh(a)


def wall_maps(a,sheet):
    # Paint each installed side on its own physical sheet. The narrow
    # band under the sill and the screw seats get localized contact.
    # Keep UV islands nested in the other lamp cutouts untouched.
    occupied=Image.new('L',(2048,2048))
    draw=ImageDraw.Draw(occupied)
    for key in a.parts:
        if key[1]!=FINISH:continue
        v,n,t,f=a.unpack(key)
        if key[0] in ('Pilot_Panels','Instructor_Panels'):
            f=f[~(abs(abs(v[f,0])-435)<.001).all(1)]
        for pts in t[f]:draw.polygon(list(map(tuple,pts)),fill=255)
    from PIL import ImageFilter
    locked=np.asarray(occupied.filter(ImageFilter.MaxFilter(15)))>0
    from structure import BAYS
    for j,bays in enumerate(BAYS):
        l,r=152,1021
        top=948+j*274
        bot=1183+j*274
        y,x=np.mgrid[top:bot,l:r]
        f=(725-x-.5)/.81
        z=(763+j*274-y-.5)/.81
        # Small tone and gloss variations. Distinct seeds for front/rear
        # and left/right. No baked suggestion of a cutout behind LG DOWN.
        grain=field(f,z,3.4,390+j)
        haze=field(f,z,38,297+j)
        d=np.minimum(f+358,701-f)
        edge=bell((z+270)/3.0)+.69*bell((z+507)/6)+.8*bell((z+236)/8)
        edge+=.52*bell(np.maximum(d,0)/7.)
        bolts=np.zeros_like(f)
        for pos in (-203,bays[0][0]-21,bays[0][1]+17,bays[1][0]-15,688):
            bolts+=bell(np.hypot(f-pos,z+484)/4.5)
        shade=np.minimum(1,edge+.92*bolts)
        # Contact halo at the actual canopy crank, only on the right.
        if j%2:
            yf,zf=[(433,-444),(496,-398)][j//2]
            dist=np.hypot(f-yf,z-zf)
            shade+=.38*bell((dist-24)/6.2)
        coat=.56*haze+.25*grain+.28*field(f,z,15,221+j)
        rgb=[83,91,99]+np.rint(coat-8*shade)[:,:,None]
        orm=np.stack((255-45*shade,150+1.4*haze+1.1*grain+8*edge-6*bolts,
                      np.full_like(z,20)),axis=2)
        normal=np.zeros_like(rgb)+[128,128,255]
        for i,pixels in ((28,orm),(29,rgb),(30,normal)):
            pic=sheet(a,i)
            buf=np.array(pic.crop((l,top,r,bot)))
            safe=~locked[top:bot,l:r]
            buf[safe]=np.rint(pixels[safe]).clip(0,255).astype('uint8')
            pic.paste(Image.fromarray(buf),(l,top))


def unfold(a,refresh):
    # Avoid projecting a full side console onto a narrow span reserved
    # for the cross section of a folded extrusion. Develop the cheeks,
    # the webs around the hatches and the shelf beside the fuel switch.
    stats={}
    for k,name in enumerate(('CockpitTub_Front','CockpitTub_Rear','Pilot_Panels','Instructor_Panels')):
        b=Batch(a,(name,SHELL))
        p=rfu(b.v)
        f=b.f
        area=(b.t[f]<256).all((1,2))
        spans=[(281,530,926,-842,-531),(287.475,-212,662,-839,-538)] if k<2 else [(435,0,672,-624,-511)]
        rows=np.cumsum([r[1] for r in b.runs])
        num=0
        for x,y0,y1,z0,z1 in spans:
            for side in (-1,1):
                mask=area&(abs(p[f,0]-side*x)<.002).all(1)
                assert mask.any(),(name,x,side)
                ids,back=np.unique(f[mask],return_inverse=True)
                yy,zz=p[ids,1:].T
                s=222./max(y1-y0,z1-z0)
                T=np.c_[128+side*s*(yy-(y1+y0)/2),128-s*(zz-(z1+z0)/2)]
                if k%2:T=256-T
                assert T.min()>8 and T.max()<248,(name,x,T.min(),T.max())
                run,=np.unique(np.searchsorted(rows,np.flatnonzero(mask),side="right"))
                b.replace(mask,(b.v[ids],b.n[ids],T,back.reshape(-1,3)),run)
                num+=int(mask.sum())
        b.end()
        stats[name]=num
    refresh(a)
    return stats


def shell(a,sheet):
    # Replace the original repeating 8x8 stipple on the two shared metal
    # patches. Use distinct non-periodic fields across the full cells.
    # No lettering, seat fabric, functional stamps or wear masks here.
    y,x=np.mgrid[:256,:256]
    color=sheet(a,23)
    remain=np.bincount(np.asarray(color).ravel(),minlength=256)
    spare=np.flatnonzero(remain==0)
    assert len(spare)>=2
    pal=np.array(color.getpalette()).reshape(-1,3)
    pal[spare[:2]]=np.array([[82,90,98],[84,92,100]])
    color.putpalette(pal.astype('uint8').ravel().tolist())
    for j,c,r,m in [(0,[83,91,99],147,20),(7,[111,119,125],133,51)]:
        rng=np.random.default_rng(351+j)
        fine=rng.normal(0.,1.,x.shape)
        tooth=field(x,y,2.8,243+j)
        flow=field(x,y,17.,129+j)
        grain=.26*tooth+.19*flow+.31*fine
        paint=np.rint(grain.clip(-1.,1.))[:,:,None]+c
        gloss=r+1.4*tooth+.68*flow+.42*fine
        orm=np.stack((255+0*x,gloss,m+0*x),axis=2)
        # Sub-texel sheen lives in the roughness map. The former normal
        # pattern produced repeated dark patches under moving lights.
        normal=np.zeros_like(paint)+[128,128,255]
        for layer,data in ((21,normal),(22,orm),(23,paint)):
            indexed(sheet(a,layer),np.rint(data).astype('uint8'),j*256,0)
    # Quiet the panel centres on all seven pressed shell dies. Keep
    # their existing dimples, corner radii, rubbed edges and seat shadows.
    from pressed_skins import TILES
    for code,(l,u,w,h,scale) in TILES.items():
        box=(l,u,l+w,u+h)
        base=np.array([83,91,99] if code!=77 else [72,79,86])
        col=np.array(color.crop(box).convert('RGB'),int)
        orm=np.array(sheet(a,22).crop(box).convert('RGB'),int)
        nrm=np.array(sheet(a,21).crop(box).convert('RGB'),int)
        safe=(orm[:,:,0]>252)&(orm[:,:,2]<30)&(np.abs(col-base).max(2)<7)
        safe&=np.abs(nrm[:,:,:2]-128).max(2)<2
        col[safe]=base+np.rint((col[safe]-base)*.25).astype(int)
        orm[:,:,1][safe]=np.rint(151+(orm[:,:,1][safe]-151)*.32)
        indexed(color,col.astype('uint8'),l,u)
        indexed(sheet(a,22),orm.astype('uint8'),l,u)
