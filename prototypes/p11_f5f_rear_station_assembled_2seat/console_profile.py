"""Measure F-2 port and starboard forward consoles in the assembled GLB.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

The curves are upper surfaces of the fixed installation in a 250 mm
vertical band. Measurements are in millimetres, relative to each
seat's design eye. Fixed controls, castings, hardware and screw heads
remain in section. Moving controls and their shafts are excluded so the
profiles can be compared independently of hand and lever position.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from instrument_audit import Export, EYES

ROOT=Path(__file__).resolve().parent
ALONG=np.arange(240.,665.25,.25)
LATERAL=(284.5,303.,320.,347.,373.,394.,415.)


def section(t,x):
    """Cast parallel rays through the indexed triangles.
    Work in station coordinates (lateral, forward, up). Omit vertical
    triangles which have no area on the deck plane.
    """
    sides=t[:,:,0]
    t=t[(sides.min(1)<=x)&(sides.max(1)>=x)]
    a,b,c=t.transpose(1,0,2)
    u,v=b-a,c-a
    det=u[:,0]*v[:,1]-v[:,0]*u[:,1]
    keep=np.abs(det)>1.e-8
    a,u,v,det=a[keep],u[keep],v[keep],det[keep]
    dx=x-a[:,0]
    dy=ALONG[:,None]-a[:,1]
    s=(v[:,1]*dx-v[:,0]*dy)/det
    q=(u[:,0]*dy-u[:,1]*dx)/det
    z=a[:,2]+s*u[:,2]+q*v[:,2]
    ok=(s>=-1.e-7)&(q>=-1.e-7)&(s+q<=1.0000001)&(z<=-420.)&(z>=-670.)
    return np.max(z,axis=1,where=ok,initial=-np.inf)


def switch_seating(model):
    """Measure actual two-sided ridges and intersect the liner along each one.

    A corner at the correct X alone can survive a hidden-surface edit.
    Require both long facets to meet along the whole prescribed edge.
    """
    checks={}
    for name,seat,hand,y,half,wall,height in (
            ('nose',0,-1,477.,42.4,448.5,-461.08),
            ('manoeuvre',0,-1,356.,40.9,448.5,-461.08),
            ('rear_manoeuvre',1,-1,426.,40.9,448.5,-461.08),
            ('gauges',0,1,360.2,32.4,435.,-492.014)):
        panel,tub=(('Pilot_Panels','CockpitTub_Front'),
                   ('Instructor_Panels','CockpitTub_Rear'))[seat]

        def local(parts):
            triangles=np.concatenate([p.xyz[p.faces] for p in parts])
            t=(triangles-EYES[seat])[:,:,[0,2,1]]*[hand,-1,1]
            lower,upper=t.min(1),t.max(1)
            return t[((lower<=[wall+.1,y+half+1,height+5.])&
                      (upper>=[wall-4.,y-half-1,height-5.])).all(1)]

        shoe=local(p for p in model.parts if p.node==panel and
                   p.material=='FS_36231_DARK_GULL_GRAY')
        peak=(abs(shoe[:,:,0]-wall)<.001)&(abs(shoe[:,:,2]-height)<.02)
        ridge=peak.sum(1)==2
        assert ridge.sum()==2,(name,'missing switch contact facets',ridge.sum())
        start=(np.argmin(peak[ridge],axis=1)+1)%3
        edge=shoe[ridge][np.arange(2)[:,None],(start[:,None]+np.arange(2))%3]
        ends=edge[0,edge[0,:,1].argsort()]
        assert np.allclose(edge[0],edge[1,::-1],atol=.0005,rtol=0),name
        assert np.allclose(ends[:,1],[y-half,y+half],atol=.0005,rtol=0),name
        shoulders=shoe[ridge][~peak[ridge]][:,2]
        assert shoulders.min()<ends[:,2].min()<shoulders.max(),name
        x,y0,z=(ends[0]+np.linspace(0.,1.,256)[:,None]*(ends[1]-ends[0])).T

        # Cast from 4 mm inboard toward the first opaque lining surface.
        a,b,c=local(p for p in model.parts if p.node==tub and p.opaque).transpose(1,0,2)
        u,v=b-a,c-a
        den=u[:,1]*v[:,2]-u[:,2]*v[:,1]
        den=np.where(abs(den)<1.e-10,np.nan,den)
        dy,dz=y0[:,None]-a[:,1],z[:,None]-a[:,2]
        f=(dy*v[:,2]-dz*v[:,1])/den
        g=(dz*u[:,1]-dy*u[:,2])/den
        hit=a[:,0]+f*u[:,0]+g*v[:,0]
        inside=(f>=-1.e-7)&(g>=-1.e-7)&(f+g<=1.0000001)&(hit>=wall-4.)
        gap=np.where(inside,hit,np.inf).min(axis=1)-x
        worst=float(np.abs(gap).max())
        assert worst<.0005,(name,worst)
        checks[name]=dict(sections=len(gap),contact_length_mm=float(np.ptp(y0)),
                          worst_offset_mm=worst)
    return checks


def measure(raw, *, mounts=None):
    model=Export(raw,read_art=False)
    if mounts is not None:
        mounts.update(switch_seating(model))
    sections={}
    for seat,eye in enumerate(EYES):
        names=(('Pilot_Panels','Pilot_Fittings','CockpitTub_Front'),
               ('Instructor_Panels','Instructor_Fittings','CockpitTub_Rear'))[seat]
        tris=np.concatenate([p.xyz[p.faces] for p in model.parts
                             if p.opaque and not p.drive and p.node in names])
        t=(tris-eye)[:,:,[0,2,1]]*[1,-1,1]
        scope=(t.max(1)>=[-430,ALONG[0],-670]).all(1)&(t.min(1)<=[430,ALONG[-1],-420]).all(1)
        for sign in (-1,1):
            sections[seat,sign]=np.array([section(t[scope],sign*x) for x in LATERAL])
    return model.hash,sections


def metrology(z):
    def values(y):
        return z[:,np.searchsorted(ALONG,y)]
    def step(y0,y1):
        p=z[:,(ALONG>=y0)&(ALONG<=y1)]
        a,b=p[:,:-1],p[:,1:]
        return np.max(np.subtract(a,b,out=np.zeros_like(a),
                                  where=np.isfinite(a)&np.isfinite(b)),axis=1)
    return dict(misses=(~np.isfinite(z)).sum(1).tolist(),
                former_step_mm=np.round(values(532)-values(548),3).tolist(),
                deck_fall_mm=np.round(values(520)-values(610),3).tolist(),
                largest_drop_420_500_mm=step(420,500).round(3).tolist(),
                largest_drop_520_560_mm=step(520,560).round(3).tolist(),
                forward_grade_degrees=np.degrees(np.arctan((values(520)-values(650))/130.)).round(3).tolist())


def draw(base,old,current,dst):
    """Trace the same section at the same scale in all four plots.
    This local chart contains calculated geometry only.
    """
    ink='#eaf3f1'
    sub='#a6bbc1'
    amber='#efbc66'
    green='#45e4b1'
    lilac='#aabce3'
    height=1188
    scale=2
    out=Image.new('RGB',(1584*scale,height*scale),'#101b20')
    d=ImageDraw.Draw(out)
    def p(x,y):
        return round(scale*x),round(scale*y)
    def label(x,y,value,size=17,col=ink,anchor='lm'):
        font=ImageFont.load_default(size*scale)
        d.text(p(x,y),value,col,font,anchor=anchor)
    def line(a,b,col,w):
        d.line([p(*a),p(*b)],col,w*scale)
    label(48,45,'F-5F     /     Forward console profiles',31)
    label(48,87,'Horizontal distance forward of each design eye and vertical height relative to it, in millimetres. The nose is to the right.',19,sub)
    for x,col,title in ((48,amber,'Before  /  '+base),(365,green,'Current'),
                        (594,lilac,'Current flap housing at 415 mm left')):
        line((x,130),(x+40,130),col,3)
        label(x+52,130,title,18)
    label(1518,130,'Shaded band    532 to 548 mm forward',17,sub,'rm')
    for (seat,side),z in current.items():
        x0=105+(side>0)*759
        y0=235+seat*444
        prev=old[seat,side]
        s=1.50
        def X(y):
            return x0+(y-240)*s
        def Y(h):
            return y0+(-420-h)*s
        a,b=(X(240),X(665))
        l,h=Y(-420),Y(-640)
        name=('Pilot','Instructor')[seat]+'     /     '+('Left' if side<0 else 'Right')
        label(a,l-35,name,23)
        past=metrology(prev)['former_step_mm'][0]
        now=metrology(z)['former_step_mm'][0]
        label(b,l-35,f'Fall across band    {past:.1f} to {now:.1f} mm',17,ink,'rm')
        d.rectangle([p(a,l),p(b,h)],fill='#16242b')
        d.rectangle([p(X(532),l),p(X(548),h)],fill='#394544')
        for tick in range(250,651,50):
            line((X(tick),l),(X(tick),h),'#2b3e46',1)
            label(X(tick),h+21,str(tick),15,sub,'mm')
        for tick in range(-450,-640,-50):
            line((a,Y(tick)),(b,Y(tick)),'#30424a',1)
            label(a-14,Y(tick),str(tick),15,sub,'rm')
        def curve(values,col,width):
            pts=[p(X(y),Y(v)) for y,v in zip(ALONG,values,strict=True)]
            d.line(pts,col,width*scale,joint='curve')
        curve(prev[0],amber,3)
        if side<0:
            curve(z[-1],lilac,2)
        curve(z[0],green,3)
    label(48,1114,'The main traces pass 284.5 mm to either side of the centreline. The thin line follows the separate outboard flap housing.',17,sub)
    label(48,1151,'Sampled every 0.25 mm from the GLB with moving handles excluded. Installed slopes are estimates. No factory dimensions are implied.',17,sub)
    out.resize((1584,height),Image.Resampling.LANCZOS).save(dst)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous',default='1581063')
    base=parser.parse_args().previous
    assert re.fullmatch('[a-f0-9]{7,40}',base)
    path=ROOT/'f5f_2seat.glb'
    repo=ROOT.parents[1]
    key=base+':'+path.relative_to(repo).as_posix()
    prior,old=measure(subprocess.check_output(['git','show',key],cwd=repo))
    mounts={}
    digest,current=measure(path.read_bytes(),mounts=mounts)
    out=ROOT/'_renders'
    report=dict(sha256=digest,previous=base,previous_sha256=prior,offsets_mm=LATERAL,
                forward_mm=[240,665],step_mm=.25,sections={},switch_contacts=mounts)
    for key,v in current.items():
        seat,sign=key
        name=('front','rear')[seat]+('_left' if sign<0 else '_right')
        assert np.all(np.isfinite(v)) and np.all(np.isfinite(old[key])),name
        a,b=metrology(old[key]),metrology(v)
        report['sections'][name]=dict(previous=a,current=b)
        print(name,'drop across 532 to 548 mm, old and new',a['former_step_mm'],b['former_step_mm'])
        # Seven paths across each deck. A single fixture rising above the
        # console does not determine the slope. At the two sides of the
        # power quadrant also check the separate leading edges.
        assert max(map(abs,b['former_step_mm']))<6.
        assert max(map(abs,b['deck_fall_mm']))<30.
        if sign<0:
            edges=b['largest_drop_420_500_mm']
            assert edges[0]<17. and edges[-1]<10.,edges
    report['samples_per_model']=int(sum(v.size for v in current.values()))
    (out/'console_profiles.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    draw(base,old,current,out/'console_profiles.png')


if __name__=='__main__':
    main()
