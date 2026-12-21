"""P-11 magnetic compass bowl. Real glass, float, band and sleeve sightings.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
from pathlib import Path

import numpy as np

from instrument_audit import Export
from views import VIEWS


HERE=Path(__file__).resolve().parent
CENTRE=np.array([124.,65.,0.])
FRONT=-547.83
BODY,STRIP,FLOAT,LINER,GLASS=1,2,3,4,5


def camera(key):
    _,(x,y,z),(a,b,c),fov=VIEWS[key]
    return np.array([x,z,-y],float),np.array([a,c,-b],float),float(fov)


def faces(model):
    # Isolate this housing. Omitting any other cockpit obstruction can
    # only admit additional directions from which the band might be seen.
    rotor,=[p for p in model.parts if p.node=='Dial_MagneticCompass']
    bearing=model.transforms[rotor.node][:3,3]*1000
    assert np.allclose(bearing,[124.,65.,-575.5])
    triangles=[rotor.xyz[rotor.faces]]
    kinds=[np.full(len(rotor.faces),FLOAT)]
    radius=np.linalg.norm(rotor.xyz[:,[0,2]]-bearing[[0,2]],axis=1)
    height=abs(rotor.xyz[:,1]-bearing[1])
    assert np.max(abs(radius-24.35))<.001 and np.max(abs(height-5.05))<.001
    for p in model.parts:
        if p.node!='WindscreenBow_Front':
            continue
        vertices=p.xyz[p.faces]
        r=np.linalg.norm(vertices[:,:,:2]-CENTRE[:2],axis=2)
        z=vertices[:,:,2]
        clip=vertices[((r<49)&(z>-649)&(z<-538)).all(axis=1)]
        if not len(clip):
            continue
        z=clip[:,:,2]
        r=np.linalg.norm(clip[:,:,:2]-CENTRE[:2],axis=2)
        def span(a,b):
            return (abs(z.max(1)+a)<.001)&(abs(z.min(1)+b)<.001)
        labels=np.full(len(clip),BODY)
        if not p.opaque:
            labels[:]=GLASS
            assert span(547.83,547.83).all()
        else:
            labels[span(584,610)&(abs(r-28.5)<.001).all(1)]=STRIP
            labels[span(570.2,632)&(r<28.45).all(1)]=LINER
        triangles.append(clip)
        kinds.append(labels)
    xyz=np.concatenate(triangles)
    role=np.concatenate(kinds)
    assert (role==STRIP).sum()==64 and (role==GLASS).sum()==46
    return xyz,role,float(max(radius)),float(max(height))


def cast(assembly,eye,pitch=.25):
    """Rasterise perspective-correct forward distance on the physical glass.

    All positions are mm. The stationary housing is tested both including
    and excluding the rotor. The latter is the conservative exposure
    bound at EVERY possible card heading for these sightlines.
    """
    xyz,kind,_,_=assembly
    depth=eye[2]-xyz[:,:,2]
    assert (depth>0.).all()
    grid=np.array([45.,27.])/pitch
    assert (grid==grid.astype(int)).all()
    origin=(grid-1)*.5
    plane=(eye[:2]+(xyz[:,:,:2]-eye[:2])*(eye[2]-FRONT)/depth[:,:,None]-CENTRE[:2])/pitch+origin
    lo=np.maximum(np.ceil(plane.min(1)),0).astype(int)
    hi=np.minimum(np.floor(plane.max(1)),grid-1).astype(int)
    layers=np.zeros((GLASS+1,*grid.astype(int)[::-1]))
    for i in np.flatnonzero((lo<=hi).all(1)):
        a,b,c=plane[i]
        determinant=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        if abs(determinant)<1.e-10:
            continue
        x0,y0=lo[i]
        x1,y1=hi[i]+1
        y,x=np.ogrid[y0:y1,x0:x1]
        u=((x-a[0])*(c[1]-a[1])-(y-a[1])*(c[0]-a[0]))/determinant
        v=((y-a[1])*(b[0]-a[0])-(x-a[0])*(b[1]-a[1]))/determinant
        w=1.-u-v
        zinv=w/depth[i,0]+u/depth[i,1]+v/depth[i,2]
        inside=(u>=-1.e-9)&(v>=-1.e-9)&(w>=-1.e-9)
        target=layers[kind[i],y0:y1,x0:x1]
        np.maximum(target,zinv,where=inside,out=target)
    glass=layers[GLASS]>0.
    whole=np.argmax(layers[:GLASS],0)
    static=layers[:GLASS].copy()
    static[FLOAT]=0
    exposed=np.argmax(static,0)
    def count(mask):
        return int((mask&glass).sum())
    stats=dict(glass=count(glass),band=count(whole==STRIP),card=count(whole==FLOAT),
               bound_without_card=count(exposed==STRIP),sleeve=count(whole==LINER),
               no_return=count(whole==0))
    return stats,whole,glass


def containment(assembly):
    xyz,kind,radius,top=assembly
    flats=xyz[kind==LINER]
    assert len(flats)==16
    # Measure the support of each real edge, independently of generation
    # order. A complete revolution stays in |x|<=radius, |y|<=top. The
    # mounting hole is a rectangle Minkowski-summed with 3 mm rounds.
    ends=[]
    for z,nominal in [(570.2,28.34),(632.,27.875)]:
        section=flats[abs(flats[:,:,2]+z)<.001][:,:2]-CENTRE[:2]
        points=np.unique(section,axis=0)
        assert len(points)==8 and abs(np.linalg.norm(points,axis=1)-nominal).max()<.001
        p=points[np.argsort(np.mod(np.arctan2(points[:,1],points[:,0])+.1,2*np.pi))]
        edge=np.roll(p,-1,axis=0)-p
        norm=edge[:,::-1]*[1.,-1.]
        norm/=np.linalg.norm(norm,axis=1)[:,None]
        support=(norm*p).sum(1)
        rotor=support-abs(norm)@[radius,top]
        hole=support-abs(norm)@[23.6,8.]-3.
        assert rotor.min()>2.4
        if z==570.2:
            assert hole.min()>.08
        ends.append((norm,float(rotor.min()),float(hole.min())))
    # All eight side planes taper linearly between corresponding edges.
    assert abs(ends[0][0]-ends[1][0]).max()<.00002
    return dict(minimum_float_margin_mm=min(e[1] for e in ends),flange_overlap_mm=ends[0][2])


def contrast(web,ue,mask):
    from PIL import Image
    eye,aim,fov=camera('mag_card')
    direction=aim-eye
    direction/=np.linalg.norm(direction)
    side=np.cross(direction,[0.,1.,0.])
    side/=np.linalg.norm(side)
    up=np.cross(side,direction)
    y,x=np.where(mask)
    pts=np.stack([(x-89.5)*.25+124.,(y-53.5)*.25+65.,np.full(len(y),FRONT)],1)-eye
    f=400./np.tan(np.radians(fov*.5))
    xy=np.floor((pts@np.stack((side,-up)).T)*f/(pts@direction)[:,None]+[600.,400.]).astype(int)
    result={}
    for root in (web,ue):
        with Image.open(root/'mag_card.png') as image:
            rgb=np.asarray(image.convert('RGB'))
            assert rgb.shape==(800,1200,3)
        colors=rgb[xy[:,1],xy[:,0]]@[.2126,.7152,.0722]
        result[root.name]=dict(samples=len(colors),median=float(np.median(colors)),
                               p90=float(np.percentile(colors,90)))
    return result


def audit(root=HERE,archive=None,paired=False):
    out=root/'_renders'/'p5bench'
    archive=archive or root/'_renders'/'archive'/'c7d69e7'
    prev=Export((archive/'f5f_2seat.glb').read_bytes(),read_art=False)
    model=Export((root/'f5f_2seat.glb').read_bytes(),read_art=False)
    old,new=faces(prev),faces(model)
    report=dict(before=prev.hash,after=model.hash,containment=containment(new),views={})
    for name,eye in [
        ('macro',camera('mag_card')[0]),('design',[0,0,0]),('left',[-32,0,0]),('right',[32,0,0]),
        ('lean',[205,-39,-157]),('inboard',[-110,0,-110]),('outboard',[110,0,-110]),
        ('low',[0,-65,-110]),('high',[0,145,0]),('bracket',camera('mag_bracket')[0]),
    ]:
        before,initial,glass=cast(old,np.array(eye))
        after,final,other=cast(new,np.array(eye))
        assert np.array_equal(glass,other)
        report['views'][name]=dict(eye_mm=list(map(float,eye)),before=before,after=after)
        print(name,before['band'],after['band'],after['bound_without_card'],after['no_return'])
        if name=='macro' and paired:
            report['previous_band_luma']=contrast(out/'surfaces',out/'ue',glass&(initial==STRIP))
            report['other_interior_luma']=contrast(out/'surfaces',out/'ue',glass&(final==LINER)&(initial!=STRIP))
    (out/'compass.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
    assert not any(r['after']['bound_without_card'] or r['after']['no_return'] for r in report['views'].values())
    return report


if __name__=='__main__':
    import sys
    audit(paired='--paired' in sys.argv)
