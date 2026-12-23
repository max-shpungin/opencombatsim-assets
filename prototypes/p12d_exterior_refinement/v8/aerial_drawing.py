# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Side and plan projections of the actual exported blade pair and forward door."""
import math
import json
import numpy as np
from drawings import Page,SC,PAPER,PLATE,TEXT,DIM,GRID,TURQ,YELLOW,PARIS,PINK,transform
from aerial_check import bounds,DATUM,BLADES,DOORS
from inventory import array
from reader import OUT,MOVE,Clip,unpack


def draw():
    src=OUT/MOVE
    d,b=unpack(src)
    report=bounds(src)
    gap=report['longitudinal_lower_bounds_m']
    chart=Page(1920,1330)
    chart.label(65,52,'F-5E     /     49       •       FORWARD FUSELAGE                                              V8     /     GLB',21,TURQ,True)
    chart.label(61,114,'Ventral antennas and forward door',49,TEXT,True)
    chart.label(64,173,'Along the keel, measured aft from the probe tip. The nose points left. Both views include the bases and fasteners.',25,DIM)
    scale=1360
    def x(station):
        return 112+(station-2.)*scale
    stop=report['doors'][DOORS[0]]['from_tip_lower_bound_m']
    def projected(name,at):
        pose=clip.pose(at)
        obj=next(n for n in d['nodes'] if n['name']==name)
        pos=obj.get('translation',[0.,0.,0.])
        rot=transform(pose.get((name,'rotation'),obj.get('rotation',(0.,0.,0.,1.))))
        rows=[]
        for p in d['meshes'][obj['mesh']]['primitives']:
            v=array(d,b,p['attributes']['POSITION']).astype(float)@rot.T+pos
            v[:,2]+=DATUM
            rows.append((d['materials'][p['material']]['name'],v[array(d,b,p['indices']).reshape(-1,3)]))
        return rows
    def fill(rows,mapy,tint):
        for mat,tri in rows:
            colour=tint if isinstance(tint,str) else tint[0] if mat=='Dielectric' else tint[1]
            for t in tri:
                poly=[(round(x(p[2])*SC),round(mapy(p)*SC)) for p in t]
                chart.d.polygon(poly,fill=colour)
    clip=Clip(src)
    views=[(238,644,lambda v:318+(1.-v[1])*scale),(818,1139,lambda v:981-v[0]*scale)]
    for a,bottom,mapy in views:
        chart.rect((63,a,1858,bottom),PLATE)
        for j in range(13):
            at=2.+.1*j
            chart.line([(x(at),a),(x(at),bottom)],GRID)
            if a==818:chart.label(x(at),1166,f'{at:.1f}',17,DIM,False,'mm')
        chart.line([(x(stop),a),(x(stop),bottom)],YELLOW,1.7)
    # Door projection ends in a cut at the right frame border. A smooth
    # envelope fills the sweep. Actual rest and opening positions are overlaid.
    side,plan=views[0][-1],views[1][-1]
    def crop(rows):
        return [(mat,tri[tri[:,:,2].min(1)<3.34]) for mat,tri in rows]
    for t in np.linspace(15,16.04,26):
        parts=crop(projected(DOORS[0],float(t)))
        for fn in [side,plan]:fill(parts,fn,'#374650')
    for t,c in [(16.2,'#bc8852'),(0.,YELLOW)]:
        parts=crop(projected(DOORS[0],t))
        for fn in [side,plan]:fill(parts,fn,c)
    for q,name in enumerate(BLADES):
        projected_rows=projected(name,0)
        tint=(TURQ,PARIS)
        for fn in [side,plan]:fill(projected_rows,fn,tint)
        obj=next(k for k in d['nodes'] if k['name']==name)
        spec=obj['extras']
        at=x(spec['station_m'])
        chart.label(at,269,f"{spec['aerial']}     /     {spec['station_m']:.3f} m",22,TEXT,True,'mm')
    # Trim the continuation of the door projection with explicit frames.
    for x0,y0,x1,y1 in [(1858,212,1920,1250),(62,202,1858,237),(62,645,1858,817),(62,1139,1858,1142)]:
        chart.rect((x0,y0,x1,y1),PAPER)
    # The y projection of a completely open leaf extends beyond the plan.
    chart.rect((x(stop)-5,1140,1858,1217),PAPER)
    for j in range(10,13):
        at=2.+.1*j
        chart.label(x(at),1166,f'{at:.1f}',17,DIM,False,'mm')
    chart.label(83,580,'SIDE',20,DIM,True)
    chart.label(83,610,'True profile',20,DIM)
    chart.label(83,855,'PLAN     /     STARBOARD UP',19,DIM,True)
    chart.label(83,1105,'Centreline placement inferred from the available views',20,DIM)
    chart.label(1804,1100,'Door shut',19,PAPER,True,'rm')
    for x1,x2 in [(72,x(2.093)),(x(2.313),x(2.63)),(x(2.874),x(stop)-4)]:
        for s in np.arange(x1,x2-8,20):
            chart.line([(s,981),(s+10,981)],DIM,1)
    chart.label(x(stop)+19,296,'Forward door   /   2.963 m',21,PAPER,True)
    chart.label(x(stop)+19,591,'Leaf at full travel',20,PAPER,True)
    for q,name in enumerate(BLADES):
        back=report['blades'][name]['from_tip_m'][1]
        y=691+q*72
        f=x(back)
        g=x(stop)
        chart.line([(f,647),(f,y+10)],DIM)
        chart.line([(g,647),(g,y+10)],YELLOW)
        chart.line([(f,y),(g,y)],TURQ,2)
        for pos,dirn in [(f,1),(g,-1)]:
            chart.line([(pos+9*dirn,y-6),(pos,y),(pos+9*dirn,y+6)],TURQ,2)
        center=(f+g)/2
        label=f'{gap[name][DOORS[0]]*1000:.1f} mm'
        if g-f>210:
            chart.rect((center-87,y-16,center+87,y+16),PAPER)
            chart.label(center,y,label,24,TURQ,True,'mm')
        else:chart.label(f-20,y,label,24,TURQ,True,'rm')
    chart.label(64,1221,'Longitudinal separation is independent of the forward door angle. The short aft door stays beyond 4.058 m even for a full revolution.',22,TEXT)
    chart.label(64,1273,'GLB projections    /    0.1 m grid    /    Door continues out of frame    /    Dimensions are model measurements, rounded to 0.1 mm.',20,DIM)
    chart.save(OUT/'Nose-stations.png')


if __name__=='__main__':draw()
