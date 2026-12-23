# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Data figures for the owner's retest. Drawn from exported vertices and keys."""
import sys
import math
import json
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from inventory import array
from reader import OUT, V7, MOVE, Clip, unpack, digest
from events import DOORS

FONT=Path('C:/Windows/Fonts')
PAPER='#101b24'
PLATE='#182733'
TEXT='#f2f3ec'
DIM='#b1c7cf'
GRID='#334553'
TURQ='#4be2cf'
YELLOW='#ffbc5a'
PINK='#ff8575'
PARIS='#84bdf6'
SC=2


class Page:
    def __init__(self,w,h):
        self.i=Image.new('RGB',(w*SC,h*SC),PAPER)
        self.d=ImageDraw.Draw(self.i)
        self.w=w
        self.h=h

    def line(self,p,c=GRID,width=1):
        self.d.line([(round(x*SC),round(y*SC)) for x,y in p],c,width=max(1,round(width*SC)),joint='curve')

    def rect(self,b,c):
        self.d.rectangle([round(k*SC) for k in b],c)

    def label(self,x,y,s,pt=22,c=TEXT,heavy=False,anchor='lm'):
        f=ImageFont.truetype(str(FONT/('segoeuib.ttf' if heavy else 'segoeui.ttf')),pt*SC)
        self.d.text((x*SC,y*SC),s,c,f,anchor=anchor)

    def save(self,path):
        self.i.resize((self.w,self.h),Image.Resampling.LANCZOS).save(path)


def transform(q):
    x,y,z,w=q
    return np.array([[1-2*y*y-2*z*z,2*x*y-2*w*z,2*x*z+2*w*y],
                     [2*x*y+2*w*z,1-2*x*x-2*z*z,2*y*z-2*w*x],
                     [2*x*z-2*w*y,2*y*z+2*w*x,1-2*x*x-2*y*y]])


def section_data(path,include_pin):
    d,b=unpack(path)
    parts={}
    for n in d['nodes']:
        k=n['name']
        if k not in ('Fittings_Hook','Hook_arm','Hook_latch','GroundSafety_Hook'):continue
        if not include_pin and k=='GroundSafety_Hook':continue
        ts=[]
        for p in d['meshes'][n['mesh']]['primitives']:
            x=array(d,b,p['attributes']['POSITION'])
            ts.append(x[array(d,b,p['indices']).reshape(-1,3)])
        parts[k]=n,np.vstack(ts)
    return parts


def section(parts,p,t,plane=4.742215):
    """Exact transverse section, y up and x starboard in glTF, z aft."""
    for k,(node,x) in parts.items():
        if k=='GroundSafety_Hook' and t!=0:continue
        pos=p.get((k,'translation'),node.get('translation',(0,0,0)))
        rot=p.get((k,'rotation'),node.get('rotation',(0,0,0,1)))
        points=x@transform(rot).T+pos
        z=points[:,:,2]
        active=points[(z.min(1)<plane)&(z.max(1)>=plane)]
        for face in active:
            seg=[]
            for a,b in zip(face,[face[1],face[2],face[0]]):
                if (a[2]<plane)!=(b[2]<plane):
                    seg.append((a+(b-a)*((plane-a[2])/(b[2]-a[2])))[:2])
            if len(seg)==2:yield k,np.array(seg)*1000


def restraint():
    old=V7/'F-5E-1986-Exterior-Motion-v7.glb'
    c=Clip(OUT/MOVE)
    v=Clip(old)
    rows=section_data(OUT/'F5E.glb',True)
    prior=section_data(old,False)
    page=Page(1920,1410)
    page.label(65,52,'F-5E     /     49       •       LANDING EQUIPMENT                                     01     /     02',21,TURQ,True)
    page.label(62,118,'Arresting hook     /     Uplock section',49,TEXT,True)
    page.label(63,179,'Transverse cut 4.7422 m aft of the model origin. View along the arm, looking forward. Starboard is to the right.',25,DIM)
    colours={'Fittings_Hook':DIM,'Hook_arm':TURQ,'Hook_latch':YELLOW,'GroundSafety_Hook':PINK}
    for (k,name),x in zip(zip(colours,['Fixed support','Hook and wear sleeve','Uplock plunger','Removable pin']),(65,392,802,1150)):
        page.line([(x,239),(x+43,239)],colours[k],4)
        page.label(x+59,239,name,23)
    cases=[(True,0,'v7   /   Stowed','The fixed crosspiece occupies the shaft.'),
           (False,0,'v8   /   Safety fitted','Ground pin in the withdrawal path.'),
           (False,39.45,'v8   /   Release command','Ground pin removed. Plunger under the wear sleeve.'),
           (False,39.77,'v8   /   Released','102 mm of lateral travel before spring deployment.'),
           (False,39.86,'v8   /   Deployment','The arm passes between the open guides.'),
           (False,46.12,'v8   /   Inspection reset','Plunger remains withdrawn until the arm is seated.')]
    for j,(before,t,k,caption) in enumerate(cases):
        x=60+917*(j%2)
        y=289+344*(j//2)
        page.rect((x,y,x+885,y+321),PLATE)
        page.label(x+24,y+34,k,26,TEXT,True)
        page.label(x+859,y+34,f'{t:.2f} s',24,DIM,False,'rm')
        # Equal physical scales in the cut. Extra horizontal room permits
        # the safety pin and rear guide pocket to remain in frame.
        def pos(u,w):
            return x+265+1.725*u,y+66+(1075.-w)*1.725
        for u in range(-100,251,50):
            page.line([pos(u,1074),pos(u,950)],GRID,.6)
        for w in range(950,1076,25):
            page.line([pos(-100,w),pos(250,w)],GRID,.6)
        page.line([pos(0,1074),pos(0,950)],'#65737e',1.2)
        for label,endpoints in section(prior if before else rows,(v if before else c).pose(t),t):
            if np.max(endpoints[:,1])<948:continue
            if np.min(endpoints[:,1])>1079:continue
            page.line([pos(*point) for point in endpoints],colours[label],1.83)
        page.label(x+828,y+202,'50 mm',18,DIM,False,'rm')
        page.line([(x+743,y+225),(x+829.25,y+225)],DIM,2)
        page.label(x+25,y+295,caption,21,DIM)
    page.label(65,1355,'GLB triangle sections in airframe coordinates. An operating demonstration and a bench reset are shown. Centre grid spacing is 50 × 25 mm.',21,DIM)
    page.save(OUT/'Hook-section.png')

def travel():
    """Decode local orientations independently of the rig's door solver."""
    from reader import interpolate
    movie=OUT/MOVE
    clip=Clip(movie)
    page=Page(2180,1620)
    page.label(61,56,'F-5E     /     49       •       LANDING EQUIPMENT                                     02     /     02',21,TURQ,True)
    page.label(58,121,'Six leaves, three legs and the nose telescope',49,TEXT,True)
    page.label(62,186,'Exported glTF motion    /    Each trace runs from zero at the baseline to its own maximum. Times below each column are seconds on the 118 s clip.',24,DIM)
    cols=[('Normal up',15,21),('Normal down',34,40),('Main service',61,67.5),
          ('Hiked start',75,84),('Alternate and reset',85,105)]
    report={'motion':digest(movie),'channels':{}}
    tracks=list(zip(list(DOORS),['Nose, forward','Nose, aft','Inboard, port','Inboard, starboard','Trunnion, port','Trunnion, starboard']))
    tracks.extend([('LandingGear_Nose','Nose leg'),('LandingGear_Main_L','Port main leg'),
                   ('LandingGear_Main_R','Starboard main leg'),('NoseSlider','Hike')])
    for j,(k,title) in enumerate(tracks):
        up=308+j*105+(18 if j>=6 else 0)
        stroke=k=='NoseSlider'
        field='translation' if stroke else 'rotation'
        x,v=clip.channels[k,field]
        def dist(q):
            if stroke:return -q[1]*1000.
            return math.degrees(2*math.atan2(math.hypot(*q[:3]),abs(q[3])))
        peak=max(map(dist,v))
        label=f'{peak:.1f} mm' if stroke else f'{peak:g}°'
        if not stroke:label=f'{peak:.1f}°'.replace('.0°','°')
        data={'maximum':peak,'unit':'mm' if stroke else 'degrees','ranges':[]}
        report['channels'][k]=data
        tone=PINK if stroke else YELLOW if j>=6 else TURQ if j in (0,2,3) else PARIS
        page.label(63,up+43,title,23,TEXT,True)
        page.label(380,up+43,label,22,tone,True,'rm')
        for i,(name,a,b) in enumerate(cols):
            left=410+345*i
            w=324
            if not j:
                page.label(left+3,253,name,25,TEXT,True)
                page.label(left+3,285,f'{b-a:g} s window',19,DIM)
                for f in (0,.5,1.):
                    page.label(left+3+(w-6)*f,1411,f'{a+f*(b-a):g}',20,DIM,False,{0:'lm',.5:'mm',1:'rm'}[f])
            page.rect((left,up,left+w,up+93),PLATE)
            if i==4:
                page.rect((left+w*.9,up,left+w,up+93),'#453443')
            for f in (0.,.25,.5,.75,1.):
                page.line([(left+w*f,up+8),(left+w*f,up+85)],GRID,.95)
            for f in (0,1):
                page.line([(left,up+9+75*f),(left+w,up+9+75*f)],GRID,.95)
            # Uniform, physical 60 Hz samples, including both boundaries.
            count=round((b-a)*60)
            times=[a+f/60 for f in range(count+1)]
            mm=[dist(interpolate(x,v,t,not stroke)) for t in times]
            curve=[(left+w*f/count,up+84-75*m/peak) for f,m in enumerate(mm)]
            page.line(curve,tone,3.2)
            data['ranges'].append(dict(name=name,start_s=a,end_s=b,start=mm[0],end=mm[-1],
                                       min=min(mm),max=max(mm)))
    for x,tone,name in ((62,TURQ,'Reseating doors'),(415,PARIS,'Clearance doors'),(745,YELLOW,'Leg fold from down'),(1090,PINK,'Hike travel'),(1432,'#bc8fab','Inspection reset after 103 s')):
        page.line([(x,1481),(x+45,1481)],tone,5)
        page.label(x+65,1481,name,23)
    page.label(62,1545,'Local angle magnitudes sampled at 60 Hz. The short nose shield and both trunnions stay clear of deployed legs. The two strut covers follow the mains.',22,DIM)
    page.save(OUT/'Gear-curves.png')
    (OUT/'curves.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    restraint()
    travel()
