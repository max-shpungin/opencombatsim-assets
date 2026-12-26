# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Atlas partitions shared by UV generation, compression and the binding checks."""
from data49 import *
from bc49 import ktx,compress,image,png,Image
from PIL import ImageDraw
from scipy.ndimage import distance_transform_edt,maximum_filter
from functools import lru_cache
from concurrent.futures import ThreadPoolExecutor
from coat49 import noise,byte,ramp
from copy import deepcopy
stock=scratch/'stock'
rootout=scratch/'runtime'
maps=rootout/'maps'
pngs=scratch/'decoded'
groups=('Port','Starboard','Upper','Lower','Gear','Cabin','Markings','Optics')
textures=[(name,k) for i,name in enumerate(groups) for k in ('CMN' if i<6 else 'C')]
cab={34:(0,0,2048),35:(2048,0,2048),36:(0,2048,2048),40:(2048,2048,1024),41:(3072,2048,1024)}
lenses={46:(128,128),47:(384,128),55:(128,384),24:(320,384),63:(448,384)}
flipx=654;topwidth=3480
blank={'C':(158,165,172),'M':(249,127,29),'N':(128,128,255)}
def lin2srgb(c):
    a=np.array(c)
    return byte(255*np.where(a<=.0031308,12.92*a,1.055*a**(1/2.4)-.055))
def cols(ob,i):
    p=ob.d['materials'][i].get('pbrMetallicRoughness',{})
    c=p.get('baseColorFactor',[1,1,1,1])
    color=tuple(int(j) for j in lin2srgb(c[:3]))
    if i==44:
        # Only the two exterior teardrops. Keep an alloy edge in raking
        # light without the former mirror-like cap, bright tip or white tail.
        return {'C':(175,180,185),'A':255,'N':blank['N'],'M':(255,148,86)}
    # Painted trim keeps its slight value difference from the sheet.
    color={11:(166,173,180),15:(144,151,158),23:(149,157,163),52:(134,141,147)}.get(i,color)
    return {'C':color,
            'A':round(255*c[3]),'N':blank['N'],
            'M':(255,round(255*p.get('roughnessFactor',1)),round(255*p.get('metallicFactor',1)))}
def chip(i):return (140+192*(i%10),2194+222*(i//10))
def upper(uv,right):
    uv[:,:,0]=(flipx+topwidth*uv[:,:,0])/4096
    if right:uv[:]=1-uv
    return uv
def remap(n,m,r):
    # One chart transform per input material except the fin crown, which occupied
    # an unrelated auxiliary intake rectangle on the original forebody.
    uv=r[:,:,6:8]
    if 92<=m<=98:
        from trim49 import project
        project(uv,m)
        return 3
    if m in (90,91):
        uv[:]=(np.array(chip(m-10))+(uv-.5)*166)/4096
        return 3
    if m in (84,85,86):
        uv[:]=(np.array(chip(m))+(uv-.5)*128)/4096
        return 3
    assert m!=35
    if m in (14,80):return 5
    if m==81:return 3
    if m==9 and n in ['Chute_Bay','Chute_Lid']:
        uv[:]+=np.array([58-2048,1626-864])/4096
        return 3
    if m==9 and n.startswith('Aux'):
        uv[:]+=np.array([727-1806,1601-859])/4096
        return 3
    if m==9 and n.startswith('MainWell_'):
        from patina49 import skirt_uv
        skirt_uv(r)
        return 1
    if m==9 and n=='VerticalFin':
        cap=uv[:,:,1].mean(1)<.6
        uv[cap]+=np.array([3120-1900,70-1024])/4096
        # Lead-in tongue on the swept fin has a negative source UV.
        uv[~cap, :,0]=(178.+uv[~cap,:,0]*4096)/4096
        return 0
    if m==9 and n=='Rudder':
        uv[:,:,0]+=178/4096
        return 0
    if m==9:return 0
    if m==77:return 1
    if m in [22,79] and n!='Canopy':
        upper(uv,n.endswith('_R'))
        return 2
    if m==78 and n=='TrailingEdgeFlap_R':
        from patina49 import unmirror
        unmirror(uv)
    if m in [22,78]:return 3
    if m==16:return 4
    if m in cab:
        x,y,f=cab[m];uv[:]=(uv*f+[x,y])/4096
        return 5
    if m==62:return 6
    assert m not in (61,76)
    if m in lenses:
        x,y=lenses[m]
        uv[:]=([x,y]+(np.clip(uv,0,1)-.5)*40)/512
        return 7
    if m==21:return 8
    # Each untextured metal, elastomer and dielectric keeps its original
    # response in one generously padded tile. Light stations occupy distinct
    # addresses even when two pieces share the same nominal finish.
    x,y=chip({87:40,89:41}.get(m,m))
    uv[:]=(np.array([x,y])+(np.clip(uv,.0,1.)-.5)*76)/4096
    return 9 if m in (20,51,53,54,56,57,58,59,60) else 3
def descriptors(ob):
    titles=['IHQ_Port','IHQ_Starboard','IHQ_Upper','IHQ_Lower_And_Fittings','IHQ_Gear',
        'IHQ_Cockpit','IHQ_Transfers','IHQ_Lens','OCS_CANOPY_GLASS','IHQ_Reflectors']
    mats=[]
    for i,title in enumerate(titles):
        m={'name':title};p=m['pbrMetallicRoughness']={}
        if i<6 or i==9:
            j=(i if i!=9 else 3)*3
            p.update(baseColorTexture=dict(index=j),metallicRoughnessTexture=dict(index=j+1))
            m.update(normalTexture=dict(index=j+2),occlusionTexture=dict(index=j+1))
        elif i in (6,7):
            m['alphaMode']='BLEND'
            p.update(baseColorTexture=dict(index=18 if i==6 else 19),metallicFactor=.03 if i==6 else .13,
                     roughnessFactor=.499 if i==6 else .084)
        else:m=deepcopy(ob.d['materials'][21])
        mats.append(m)
    return mats
def prepare(ob):
    masks=[Image.new('L',(4096,4096)) for _ in range(3)]
    for n in ob.mesh:
        data=np.load(scratch/'formed'/(n+'.npz'))
        r,m=data['r'],data['m']
        for k in set(m).intersection([22,78,79]):
            uv=r[m==k,:,6:8].copy()
            i=2 if k==78 or n=='Canopy' else int(k==79 or n.endswith('_R'))
            if i!=2:upper(uv,i==1)
            p=ImageDraw.Draw(masks[i])
            for t in uv:p.polygon((t*4096).ravel().tolist(),255)
    a,b,c=[np.asarray(t)>0 for t in masks]
    gap=distance_transform_edt(~a)[b].min()
    print('upper island minimum clearance',round(gap,2),flush=True)
    assert gap>=48 and not c[1518:,0:2012].any()
    pad=maximum_filter(np.asarray(masks[1]),size=63)
    assert not (a&(pad>0)).any()
    return Image.fromarray(pad)
def lower(ob,im,k):
    # Hardware displaced from the generic hull to dedicated, padded islands.
    base=Image.open(scratch/'blank'/dict(C='Alloy.jpg',M='ORM.jpg',N='Normal.png')[k]).convert('RGB')
    im.paste(blank[k],(0,1530,2012,4096))
    if k=='C':
        a=np.array(base,'f')
        a-=((ramp(a[:,:,1],109,153)*ramp(a[:,:,2]-a[:,:,0],9,19))[:,:,None]*[11,16,19])
        base=Image.fromarray(byte(a))
    im.paste(base.crop((2024,846,2584,1192)),(34,1608))
    im.paste(base.crop((1787,842,2042,1276)),(708,1584))
    if k=='C':im.paste((177,184,191),(1100,1560,1602,1976))
    if k=='M':im.paste((249,139,29),(1100,1560,1602,1976))
    for i in range(80):
        x,y=chip(i)
        im.paste(cols(ob,i)[k],(x-96,y-111,x+96,y+111))
    # The weather seal around the two forward receiver covers mirrors on
    # a small island of its own. Keep a restrained groove at the outside.
    ry,rx=np.mgrid[-104:104,-96:96].astype('f')+.5
    q=np.clip((.193+rx*.452/166)/.386,0.,1.)
    h=.081*2*np.sqrt(q*(1.-q))*(1.02-.66*q)
    from scipy.spatial import cKDTree
    phase=np.arange(512)*np.pi/256
    param=.5-.5*np.cos(phase)
    ring=np.column_stack([(.386*param-.193)*166/.452,
        (-.081*np.sin(phase)*(1.02-.66*param)-.019*(.386*param-.148))*166/.176])
    dist=cKDTree(ring).query(np.stack([rx,ry],axis=-1))[0]
    lip=h-np.abs(.176*ry/166+.019*(.045+rx*.452/166))
    rim=np.exp(-((dist-1.04)/1.31)**2)
    if k=='C':tile=[157,164,171]-(rim*48+4.7*ramp(lip,.009,.004))[:,:,None]*np.ones(3)
    elif k=='M':tile=np.stack([245-rim*55,140+rim*22,41-9*rim],axis=2)
    else:
        dy,dx=np.gradient(-.81*rim)
        tile=127.5*(normalize(np.stack([-dx,dy,np.ones_like(dx)],axis=-1))+1)
    a,b=chip(80)
    im.paste(Image.fromarray(byte(tile)),(a-96,b-104))
    # Move the handle's warning stripes off the console face and back
    # onto its protruding end. Use the original procedural lever artwork.
    a,b=chip(81)
    im.paste(cols(ob,38)[k],(a-96,b-111,a+96,b+111))
    if k=='C':
        from scan49 import get
        t,ms=get(ob,'StationView_ConsolesInk')
        h=1000*t[:,:,:3].mean(1)
        sel=(ms==35)&(abs(h[:,2]+651.7)<.08)&(abs(h[:,0]-348)<21)&(abs(h[:,1]+479)<8)
        assert sel.sum()==2
        p=ob.d['materials'][35]['pbrMetallicRoughness']
        art=image(ob,p['baseColorTexture']['index']).convert('RGB')
        uv=t[sel,:,6:8]*art.size
        xy=np.concatenate([uv.min((0,1)),uv.max((0,1))])
        im.paste(art.crop(tuple(xy.round().astype(int))).resize((166,166),Image.Resampling.BILINEAR),(a-83,b-83))
    # High-loss coating on the cheek radomes, brushed aft shells and their
    # aft dielectric windows. These are static fittings in the opaque page.
    for i,c,rgh,metal in ((40,(46,47,51),96,7),(41,(63,61,56),125,16)):
        x,y=chip(i)
        im.paste(dict(C=c,M=(243,rgh,metal),N=blank['N'])[k],(x-96,y-111,x+96,y+111))
    # Duplicate only the small two colour chips. Position and formation
    # lenses can now be powered separately without touching shared glass.
    for i,ref in ((82,59),(83,60)):
        x,y=chip(i)
        im.paste(cols(ob,ref)[k],(x-96,y-111,x+96,y+111))
    # A slotted screw, the backs of the lift-shaft bosses, and the dark
    # flush heads on the canopy bow. Face normals roll toward the rim.
    y,x=np.mgrid[-96:96,-96:96].astype('f')+.5
    radius=np.hypot(x,y)
    for i in (84,85,86):
        c=np.array(cols(ob,{84:1,85:2,86:4}[i])[k])
        rim=np.exp(-((radius-54)/3.7)**2)
        ring=ramp(radius,58,50)
        edge=ramp(radius,47,61)
        slot=ramp(abs(y),6.7,4.1)*ramp(abs(x),51,46)
        if i==84:
            h=-rim*1.33-slot*3.1-edge*5
            shade=5*ring-34*rim-46*slot
        elif i==85:
            r2=ramp(radius,34,30)
            r3=ramp(radius,26,22)
            keyhole=ramp(np.maximum(abs(x),.5*abs(x)+.866*abs(y)),13,11)
            h=-1.35*rim+3.7*r2-.74*r3-2.3*keyhole-2.8*edge
            shade=6*ring-12*rim+31*r2-18*r3-34*keyhole
        else:
            h=-rim*.74-3.1*edge
            shade=-24*ring+13*rim
        if k=='C':v=c+shade[:,:,None]
        elif k=='N':
            dy,dx=np.gradient(h)
            v=127.5*(normalize(np.stack([-dx,dy,np.ones_like(dx)],-1))+1)
        else:
            v=c+np.stack([shade*.7,-shade*.68,shade*.43],axis=2)
        a,b=chip(i)
        im.paste(Image.fromarray(byte(v)),(a-96,b-96))
    # Rolled pierced rib edges in the same light equipment finish.
    # The aperture remains open in geometry. Tangent X follows the run.
    y,x=np.mgrid[1660:1900,1640:1980].astype('f')
    radius=np.hypot(x+.5-1810,y+.5-1780)/1.19
    edge=ramp(radius,15.6,12.0)
    polish=np.exp(-((radius-15.5)/.88)**2)
    light=1-.054*ramp(radius,14.2,10)
    if k=='C':
        tile=(np.array([218,220,214])[None,None,:]-(edge*65)[:,:,None])*light[:,:,None]
    if k=='M':
        tile=np.stack([241-99*edge,117+12*edge-29*polish,41+34*edge+25*polish],axis=2)
    if k=='N':
        h=-4.5*edge+.41*polish
        dy,dx=np.gradient(h)
        tile=127.5*(1+normalize(np.stack([-dx,dy,np.ones_like(dx)],axis=2)))
    im.paste(Image.fromarray(byte(tile)),(1640,1660))
    from sash import paint
    from trim49 import paint_locks,receivers
    paint_locks(im,k)
    receivers(im,k)
    from patina49 import leaves
    return leaves(paint(im,k),k)
def equipment(ob,k):
    im=image(ob,dict(C=5,M=4,N=3)[k]).convert('RGB')
    # Give the perforations the small amount of contrast lost by the
    # new block encoding. The rolling surface supplies their highlights.
    if k=='C':
        from scipy.ndimage import gaussian_filter
        box=(1190,1802,1352,1907)
        trim=np.array(im.crop(box),'f')
        im.paste(Image.fromarray(byte(trim-[9,14,19])),box[:2])
        b=(15,528,2030,862)
        a=np.array(im.crop(b),'f')
        fine=a-gaussian_filter(a,(1.45,1.45,0))
        im.paste(Image.fromarray(byte(a+np.clip(fine*.58,-18,9))),b[:2])
    # Fold three 2 mm rubber rings into the existing sidewall detail.
    # One axial scale shared by all three tyres. Preserve the weight dot.
    box=8,1742,1041,1790
    z=np.array(im.crop(box),'f')
    v=np.arange(box[1],box[3])[:,None]+.5
    amp=sum(np.exp(-((v-t)/.79)**2) for t in (1749.95,1756.87,1778.78))
    if k=='C':z+=4.3*amp[:,:,None]
    elif k=='M':
        z[:,:,1]-=22.4*amp
    else:
        n=z/127.5-1;n[:,:,1]+=np.gradient(amp,axis=0)*.79;z=127.5*(normalize(n)+1)
    im.paste(Image.fromarray(byte(z)),box[:2])
    from launch52 import paint as fairing
    return fairing(im,k)
def cabin(ob,k):
    scale=1 if k=='C' else 2
    im=Image.new('RGB',(4096//scale,)*2,blank[k])
    for i,(x,y,size) in cab.items():
        if i==35:continue
        j=ob.d['materials'][i]['pbrMetallicRoughness']['baseColorTexture']['index']
        w=size//scale
        if i==34 or k=='C':
            if i==34:j=dict(C=11,M=10,N=9)[k]
            tile=image(ob,j).convert('RGB').resize((w,)*2,Image.Resampling.LANCZOS)
        else:tile=Image.new('RGB',(w,)*2,cols(ob,i)[k])
        im.paste(tile,(x//scale,y//scale))
    plate=Image.open(scratch/'plates'/(k+'.png'))
    im.paste(plate.resize((2048//scale,1024//scale),Image.Resampling.LANCZOS),(2048//scale,3072//scale))
    from ihq import laminate
    return laminate(im,k)
def ink(ob):
    x=np.array(Image.open(scratch/'technical.png').convert('RGBA'))
    # Straight-alpha edge dilation prevents dark filters at glancing angles.
    empty=x[:,:,3]<4
    inds=distance_transform_edt(empty,return_distances=False,return_indices=True)
    x[:,:,:3][empty]=x[inds[0][empty],inds[1][empty],:3]
    return Image.fromarray(x)
def optics(ob):
    im=Image.new('RGBA',(512,512))
    for i,(x,y) in lenses.items():
        w=64 if i in (24,63) else 128
        p=cols(ob,i)
        im.paste(p['C']+(p['A'],),(x-w,y-128,x+w,y+128))
    return im
def on_skin(im,g,k):
    # Only the former pressure-band strip occupies this island. Carry the
    # backbone's neutral finish over the slim fixed bow and landing instead
    # of the old polished steel, paired grooves and enlarged screw heads.
    from paint50 import arch
    arch(im,g,k)
    # The black release background belongs to the two adjoining sheets.
    # Keep the underlying BC5 field, even at the exact break. The small
    # contrasting type stays at the full transfer resolution.
    if k=='N':return im
    uv=np.load(scratch/('release_'+g+'.npy'))
    a,b=np.floor(uv.min((0,1))-2).astype(int)
    c,d=np.ceil(uv.max((0,1))+2).astype(int)
    mask=Image.new('L',((c-a)*8,(d-b)*8))
    pen=ImageDraw.Draw(mask)
    for tri in uv:
        pen.polygon(((tri-[a,b])*8-.5).ravel().round().astype(int).tolist(),255)
    coverage=np.array(mask.resize((c-a,d-b),Image.Resampling.BOX),'f')/255
    arr=np.array(im.crop((a,b,c,d)),'f')
    v=np.arange(b,d)[:,None]+.5
    if k=='C':
        pigment=[27.,31.,36.]+(arr-[157,165,171])*.36
        pigment-=np.exp(-((v-555)/.99)**2)[:,:,None]*4.
    else:
        pigment=arr.copy()
        pigment[:,:,1]-=9.4
        pigment[:,:,2]*=.58
    im.paste(Image.fromarray(byte(arr+(pigment-arr)*coverage[:,:,None])),(a,b))
    return im
def make(ob,g,k,stencil,bare=False):
    stamp=lambda name:Image.open(stock/(name+'_'+k+'.png')).convert('RGB')
    if g=='Upper':
        im=Image.new('RGB',(4096,4096),blank[k])
        for side in (0,1):
            part=stamp('Right' if side else 'Left').resize((topwidth,4096),Image.Resampling.LANCZOS)
            sheet=Image.new('RGB',im.size,blank[k])
            sheet.paste(part,(flipx,0))
            if side:
                sheet=sheet.transpose(Image.Transpose.ROTATE_180)
                if k=='N':
                    r,g,b=sheet.split()
                    reverse=list(range(255,-1,-1))
                    sheet=Image.merge('RGB',(r.point(reverse),g.point(reverse),b))
                im.paste(sheet,(0,0),stencil)
            else:im=sheet
        return im
    if g=='Lower':return lower(ob,stamp(g),k)
    if g=='Starboard':
        from patina49 import skirts
        im=skirts(stamp(g),k)
        return im if bare else on_skin(im,g,k)
    if g=='Port':
        im=stamp(g)
        im.paste(im.crop((0,2790,2036,4096)),(178,2790))
        im.paste(blank[k],(0,2790,178,4096))
        # Only the fin tongue uses the upper cutout now.
        im.paste(dict(C=(163,170,177),M=(249,140,22),N=blank[k])[k],(3072,14,3184,152))
        # Both internal ducts share this island. As the visible solid
        # angle of the opening collapses, ambient fill falls quickly.
        # Keep the light rim, perforated plates and rotating faces clear.
        if k=='C':
            # Carry the v10 tonal falloff a little farther up the two
            # recessed side walls. Their shared inlet UV runs nonlinearly
            # in depth. Retain the light lip, vanes and dark end value.
            box=(3584,3429,4064,4068)
            wall=np.array(im.crop(box),dtype='f')
            x=np.arange(3584,4064)+.5
            t=ramp(x,3655,3819)*(1.-ramp(x,3866,4041)*.91)
            wall*=1.-.355*t[None,:,None]
            im.paste(Image.fromarray(byte(wall)),box[:2])
        if k=='M':
            box=(3584,3429,4064,4068)
            v=np.array(im.crop(box),dtype='f')
            t=ramp(np.arange(3584,4064)+.5,3622,3845)
            v[:,:,0]*=1.-.88*t
            v[:,:,1]+=t*12
            im.paste(Image.fromarray(byte(v)),box[:2])
        return im if bare else on_skin(im,g,k)
    if g=='Gear':return equipment(ob,k)
    if g=='Cabin':return cabin(ob,k)
    if g=='Markings':return ink(ob)
    if g=='Optics':return optics(ob)
    return stamp(g)
def key(g,k):return 'F5E_'+g+'_'+dict(C='Color',M='ORM',N='Normal')[k]
def batch(keep):
    check();ob=Read();ktx()
    maps.mkdir(exist_ok=True,parents=True);pngs.mkdir(exist_ok=True)
    todo=[t for t in textures if not keep or t[0] in keep or '_'.join(t) in keep]
    stencil=prepare(ob) if any(g=='Upper' for g,k in todo) else None
    def build(t):
        g,k=t;name=key(g,k)
        im=make(ob,g,k,stencil)
        print('coding',name,im.size,flush=True)
        top,meta=compress(im,k,maps/(name+'.ktx2'))
        raw=png(top)
        (pngs/(name+'.png')).write_bytes(raw)
        meta.update(png_sha256=hashlib.sha256(raw).hexdigest())
        dump(pngs/(name+'.json'),meta)
        print('verified',name,meta['rms'],flush=True)
    with ThreadPoolExecutor(4) as pool:list(pool.map(build,todo))
    if len(list(maps.glob('*.ktx2')))==20:
        checks=[load(pngs/(key(g,k)+'.json')) for g,k in textures]
        print('BC bytes',sum(a['gpu'] for a in checks))
        dump(scratch/'packed.json',checks)
if __name__=='__main__':batch(sys.argv[1:])
