# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Carry the relief of the aircraft's own painted panels through its stencils.

Use each labelled patch as a projector. Fit the projector from glTF pairs,
then sample the matching triangles of the underlying project-built skin.
Work before packing the review derivatives. No reference library access.
"""
from pathlib import Path
from io import BytesIO
import sys,json
import numpy as np
from PIL import Image
from reader import HERE,OUT,digest,unpack,save
from inventory import array

sys.dont_write_bytecode=True
sys.path.insert(0,str(HERE.parents[2]/'tools'/'blender'))
from f5e_exterior.paint import ART


def print_area(key,side,wing):
    """Unshared print areas. Preserve character shape in projector space."""
    x,y,w,h=ART[key]
    i=int(side>0)
    if key in ('49','service','01549'):return (x+i*2048,y,w,h)
    if key=='E':return (20+i*1540,16,w,h)
    if key=='PULL':return (956+i*1540,16,w,h)
    if key=='data':return (3124,24+i*372,w,h)
    if key=='RESCUE':return (20+i*1540,839,w,h)
    if key=='star':
        if wing:return (23+i*1168,1232,w,h)
        return (2358+i*867,1248,832,390)
    assert key=='USAF'
    return (24+(2*int(wing)+i)*1009,1810,w,h)


def layer(doc,data,name):
    ref=next(i for i in doc['images'] if i['name']==name)
    view=doc['bufferViews'][ref['bufferView']]
    x=view['byteOffset']
    return Image.open(BytesIO(data[x:x+view['byteLength']]))


def replace(doc,data,name,image):
    f=BytesIO()
    image.save(f,format='PNG',compress_level=7)
    replacement=f.getvalue()
    ref=next(i for i in doc['images'] if i['name']==name)
    view=doc['bufferViews'][ref['bufferView']]
    a=view['byteOffset']
    b=a+view['byteLength']
    # Keep inter-view padding and four-byte alignment, even if the image
    # was followed by another payload sharing the same buffer.
    shift=len(replacement)-view['byteLength']
    pad=(-shift)%4
    shift+=pad
    view['byteLength']=len(replacement)
    for v in doc['bufferViews']:
        if v.get('byteOffset',0)>a:v['byteOffset']+=shift
    return data[:a]+replacement+bytes(pad)+data[b:]


def interp(img,uv):
    cols=uv*[img.shape[1],img.shape[0]]-.5
    i,j=np.floor(cols).astype(int).T
    f,g=(cols-np.floor(cols)).T
    x=(i+1)%img.shape[1]
    y=(j+1)%img.shape[0]
    return (img[j,i]*(1.-f)+img[j,x]*f)*(1.-g)+(img[y,i]*(1.-f)+img[y,x]*f)*g


def raster(coords,tris,values,w,h):
    """Orthographic outermost sample in the direction of the card."""
    z=np.full((h,w),-np.inf,dtype=np.float32)
    channels=values.shape[1]
    out=np.zeros((h,w,channels),dtype=np.float32)
    q=coords[tris]
    lo,hi=np.floor(q[:,:,:2].min(1)).astype(int),np.ceil(q[:,:,:2].max(1)).astype(int)
    lo=np.maximum(lo,0)
    hi=np.minimum(hi,[w,h])
    for k in np.nonzero(np.all(hi>lo,axis=1))[0]:
        x0,y0=lo[k]
        x1,y1=hi[k]
        a,b,c=q[k]
        x=np.arange(x0,x1)+.5-a[0]
        y=np.arange(y0,y1)[:,None]+.5-a[1]
        dx,dy,_=b-a
        ex,ey,_=c-a
        det=dx*ey-ex*dy
        if abs(det)<1.e-7:continue
        u,v=(x*ey-y*ex)/det,(y*dx-x*dy)/det
        t=1.-u-v
        depth=t*a[2]+u*b[2]+v*c[2]
        skin=z[y0:y1,x0:x1]
        keep=(t>=-1.e-7)&(u>=-1.e-7)&(v>=-1.e-7)&(depth>skin)
        if not np.any(keep):continue
        skin[keep]=depth[keep]
        out[y0:y1,x0:x1][keep]=np.column_stack([k[keep] for k in (t,u,v)])@values[tris[k]]
    return z,out


def project(surface,frame,pos,tris,axes,w,h,wing):
    xyz,uv,idx=surface
    a,b,normal,sign=axes
    flat=np.column_stack((xyz[:,[a,b]],np.ones(len(xyz))))@frame
    z,data=raster(np.column_stack((flat,sign*xyz[:,normal])),idx,uv,w,h)
    card,_=raster(pos,tris,pos[:,2:],w,h)
    valid=np.isfinite(z)&np.isfinite(card)
    # A separate aluminium escutcheon stands proud of the numbered
    # skin. A lower seam must stop at the edge of the plate.
    delta=card[valid]-z[valid]
    if wing:valid[valid]=(delta>.001)&(delta<.0019)
    else:valid[valid]=(delta>.0002)&(delta<.00134)
    return data,valid

def apply(path,target):
    doc,blob=unpack(path)
    data=bytearray(blob)
    nodes={n['name']:n for n in doc['nodes']}
    def get(name,slot):
        n=nodes[name]
        assert set(n)=={'name','mesh'},name
        item,=[p for p in doc['meshes'][n['mesh']]['primitives'] if doc['materials'][p['material']]['name']==slot]
        pos,uv=[array(doc,data,item['attributes'][k]) for k in ('POSITION','TEXCOORD_0')]
        return pos,uv,array(doc,data,item['indices']).reshape(-1,3)
    tables={name:layer(doc,data,name).convert('RGBA') for name in ('Transfers','Numbers')}
    atlases={name:Image.new('RGBA',(4096,2048)) for name in tables}
    finish={}
    for wing in (False,True):
        # The red AO component and green lacquer component encode
        # seam depth, screw seats and a little local paint variation.
        ao,col=[np.asarray(layer(doc,data,name).getchannel(key),dtype=np.float32) for name,key in
               [('WingORM' if wing else 'ORM','R'),('WingColor' if wing else 'Alloy','G')]]
        finish[wing]=np.clip(1.+(ao-249)*.00265+(col-181)*.00348,.49,1.055)
        del ao,col
    details=[]
    for name,slot,labels in (('Markings','Numbers',['49','service','01549']),
                    ('Markings','Transfers',['E','PULL','data','RESCUE','star','USAF']),
                    ('WingTransfers_L','Insignia',['star','USAF']),
                    ('WingTransfers_R','Insignia',['star','USAF'])):
        wing=name.startswith('Wing')
        table='Transfers' if wing else slot
        vertices,export_uv,tris=get(name,slot)
        original=export_uv.astype(float)*2048
        assigned=np.zeros(len(vertices),int)
        for side in (-1,1):
            if wing and (side>0)!=(name[-1]=='R'):continue
            for label in labels:
                x,y,w,h=ART[label]
                left,top,W,H=print_area(label,side,wing)
                uv=(original-[x,y])/[w,h]
                mask=(vertices[:,0]*side>0)&(uv.min(1)>-1.e-5)&(uv.max(1)<1.00001)
                assigned+=mask
                assert mask.sum()>3 and np.all(np.ptp(uv[mask],0)>.999),label
                assert np.all(mask[tris].sum(1)%3==0)
                ids=tris[mask[tris[:,0]]]
                if wing:
                    axis=side if label=='USAF' else -side
                    axes=(0,2,1,axis)
                    model=get('WingBox_'+name[-1],'Wing')
                else:
                    axes=(1,2,0,side)
                    model=get('VerticalFin' if label in ('USAF','01549') else 'Airframe','Weathered alloy')
                xy=uv*[W,H]
                ab=np.column_stack((vertices[:,axes[:2]],np.ones(len(vertices))))[mask]
                frame=np.linalg.lstsq(ab,xy[mask],rcond=None)[0]
                error=float(np.abs(ab@frame-xy[mask]).max())
                assert error<.01,(label,error)
                coords=np.column_stack((xy,axes[-1]*vertices[:,axes[2]]))
                skin,mask2=project(model,frame,coords,ids,axes,W,H,wing)
                src=tables[table].crop((x,y,x+w,y+h))
                if (W,H)!=(w,h):src=src.resize((W,H),Image.Resampling.LANCZOS)
                tile=np.array(src)
                printed=tile[:,:,3]>127
                share=np.count_nonzero(printed&mask2)/int(printed.sum())
                assert share>(.97 if side>0 and label=='49' else .999),(name,label,side,share)
                factor=interp(finish[wing],skin[mask2])
                # A second coat softens a shallow groove, particularly
                # beneath the densely printed rescue instructions.
                response=.68 if label in ('PULL','RESCUE','data') else .80
                factor=1.+response*(factor-1.)
                rgb=tile[:,:,:3]
                rgb[mask2]=np.rint(rgb[mask2]*factor[:,None]).clip(0,255).astype('uint8')
                dest=atlases[table]
                assert left+W<=dest.width and top+H<=dest.height
                assert not dest.crop((left,top,left+W,top+H)).getbbox()
                dest.paste(Image.fromarray(tile),(left,top))
                export_uv[mask]=(xy[mask]+[left,top])/[4096.,2048.]
                details.append(dict(node=name,side=side,key=label,print=[left,top,W,H],
                         max_reprojection_px=error,physical_skin_share=share,
                         ink_range=np.percentile(factor,[0,1,50,99,100]).tolist()))
        assert np.all(assigned==1),name
    from islands import align
    swatches=align(doc,data)
    for name,im in atlases.items():
        data=replace(doc,data,name,im)
    target.parent.mkdir(exist_ok=True,parents=True)
    # The operator controls formation lights separately from the wing
    # auxiliaries. Split only the two rail lenses after all atlas work.
    from formation import split
    save(doc,split(doc,data),target)
    (target.parent/'ink.json').write_text(json.dumps(dict(sha256=digest(target),coverage=details,swatches=swatches),indent=2))
    print('Pigment',len(details),min(d['physical_skin_share'] for d in details),digest(target))


if __name__=='__main__':
    original=Path(sys.argv[1])
    apply(original,Path(sys.argv[2]) if len(sys.argv)>2 else original)
