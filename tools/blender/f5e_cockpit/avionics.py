"""F-2 service panels, readouts and selectors, in these panels' local mm.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

The installation uses the F-2 vertical plates and the ARC-164, ARN-118,
IFF/SIF and lighting drawings in T.O. 1F-5E-1. The two-dimensional legends,
masks and drum strips are made from the shared stroke alphabet.
"""
import json
from math import cos, radians, sin

import bpy
import numpy as np
from mathutils import Vector

from . import front_consoles_pedestal as deck
from .instrument_mounts import alias, bearing
from ocs_mil_std.typography import draw_rounded_segment_mm


TWO = '0.0,1.0'
THREE = '0.0,0.5,1.0'
FOUR = '0.0,0.3333,0.6667,1.0'
SEVEN = '0.0,0.17,0.33,0.5,0.67,0.83,1.0'
OCTAL = '0.0,0.143,0.286,0.429,0.571,0.714,0.857,1.0'
RGB = {'yellow':(1.,.64,.057), 'green':(.057,.98,.267),
       'amber':(1.,.38,.035), 'white':(.94,.89,.76)}


def lens_color(name):
    return RGB[name]


def csv(values):
    return ','.join(map(str,values))


def linear(count):
    return csv(f'{i/(count-1):.4f}' for i in range(count))


def point(x,y,a,length):
    """Clockwise from the engraved twelve-o'clock mark."""
    return x+sin(radians(a))*length, y+cos(radians(a))*length


def arc(p,x,y,start,end,r,width=.5):
    points = [point(x,y,a,r) for a in np.linspace(start,end,1+max(3,int(abs(end)/6)))]
    for a,b in zip(points,points[1:]):
        p.line(*a,*b,width)


def stops(node,labels,angles=None,default=0,values=None):
    """Keep legacy normalized inputs intact. Calibrate real stops separately."""
    legacy = node['ocs_detents'].split(',')
    if values is None:
        values = legacy if len(legacy)==len(labels) else linear(len(labels)).split(',')
    assert len(labels)==len(values)
    node['ocs_legend'] = csv(labels)
    node['ocs_stops'] = csv(values)
    if list(map(float,legacy)) != list(map(float,values)):
        # Older assemblies used seven placeholders for either IFF selector
        # and a uniform ten for every radio wheel. Quantize inputs lacking a
        # named stop. Controls with a specified correspondence override below.
        node['ocs_legacy_values'] = csv([min(values,key=lambda v:abs(float(v)-float(x)))
                                         for x in legacy])
    node['ocs_rest'] = float(values[default])
    if angles is not None:
        assert len(angles)==len(labels)
        node['ocs_pointer_deg'] = float(angles[default])
        node['ocs_stops_deg'] = csv(angles)
    return node


def spring(node,labels,rest=.5,throw=None,default=None):
    values = [0.,.5,1.] if len(labels)==3 else [0.,1.]
    stops(node,labels,values=values,default=values.index(default if default is not None else rest))
    node['ocs_direction'] = -1
    node['ocs_spring_rest'] = rest
    if throw is not None:
        node['ocs_spring_from'] = throw
    return node


def selector(p,x,y,key,labels,angles,*,span,legacy,r=9.6,mat=None,default=0,
             bar=False,tick=None,typesize=2.55,position=None):
    knob = p.bar_knob if bar else p.knob
    pivot = knob(x,y,-angles[default],r,mat,key,span=span,stops=legacy)
    stops(pivot,labels,angles,default)
    # Leave an open sight line over the raised tip to each witness line.
    for i,(label,a) in enumerate(zip(labels,angles)):
        r0,r1,r2 = tick or (r*1.31,r*1.65,r*2.13)
        p.line(*point(x,y,a,r0),*point(x,y,a,r1),.69)
        lx,ly = position[i] if position else point(x,y,a,r2)
        for j,line in enumerate(label.split('|')):
            p.label(line,lx,ly-j*1.36*typesize,typesize)
    return pivot


def rheostat(p,x,y,key,r=10.1,*,rest=0.,scale=True):
    # The signed glTF axis is unchanged. Positive input advances clockwise,
    # from the left OFF index past 3 o'clock (90 deg) to the right BRT index.
    a = -125+250*rest
    knob = p.knob(x,y,-a,r,key=key)
    knob['ocs_direction'] = -1
    knob['ocs_rest'] = knob['ocs_shape_rest'] = rest
    knob['ocs_pointer_deg'] = a
    if scale:
        rad = 1.52*r
        arc(p,x,y,-125,125,rad,.63)
        for a in (-125,125):
            p.line(*point(x,y,a,r*1.19),*point(x,y,a,rad+1.5),.86)
    return knob


def retain(part,p,signal):
    """Parent at the physical face so rigid consolidation preserves its pivot."""
    part['ocs_instrument'] = json.dumps(signal,separators=(',',':'))
    local = p.face.matrix_basis.inverted() @ part.matrix_basis
    part.parent = p.face
    part.matrix_basis = local
    return part


def oxygen_meter(p,x,y,radius,label):
    """Figures 1-20 and 1-67. The quantity and the later regulator's
    expanded low-pressure scale use separate signals and separate curves.
    """
    g = p.g
    lox = label=='LOX'
    scale = 'oxygen_liters' if lox else 'oxygen_psi'
    limit,normal = (5,3.35) if lox else (500,82)
    angles = [[0,-90],[5,90]] if lox else [[0,-90],[100,0],[500,90]]
    angle = float(np.interp(normal,*zip(*angles)))
    p.seat(x,y,radius)
    # Retain the 3.2 mm shoulder. A flared inner face exposes the short
    # outer strokes at the seated angle, including the quantity gauge
    # above the aft starboard console. The pressure bezel rolls out over
    # its narrow seat on the regulator. The glass meets the same taper.
    n = 32 if lox else 24
    edge = radius+(-.28 if lox else 1.91)
    bore = edge-.94
    foot = radius-2.18
    g.turn(p.root,'Window ferrule',(x,y,0),
           [(radius,0),(edge,3.2),(bore,3.2),(foot,0)],g.DARK,n=n,bore=True)
    if not hasattr(g,'oxygen_crystal'):
        from .front_main_panel import enamel
        g.oxygen_crystal = enamel('Oxygen gauge crystal',(.024,.048,.065),.16,.12,.10)
    base = 2.43
    seat = foot+(bore-foot)*base/3.2
    vertices = [(seat*cos(i*g.tau/n),seat*sin(i*g.tau/n),base) for i in range(n)]
    lens = g.mesh_part(p.root,'Oxygen gauge crystal',(x,y,0),vertices+[(0,0,3.07)],
                       [((i-1)%n,i,n) for i in range(n)],g.oxygen_crystal,smooth=True)
    if lens.data.polygons[0].normal.z<0:
        lens.data.flip_normals()
    dist = np.hypot(p.t.x-x,p.t.z-y)
    mask = dist<radius-1.82
    p.t.color[mask] = (13,15,17)
    p.t.ao[mask] = np.clip(.52+.14*(foot-dist[mask]),.35,.96)
    if lox:
        r = radius-5.9
        p.ring(x,y,r,.68)
        for i,a in enumerate(np.linspace(-90,90,26)):
            major = i%5==0
            p.line(*point(x,y,a,r),*point(x,y,a,r-(3.4 if major else 1.84)),.72 if major else .52)
            if major:
                p.label(str(i//5),*point(x,y,a,r-6.21),3.4)
        p.label('LIQUID OXYGEN',x,y-6,2.44)
        p.label('LITERS',x,y-10,2.1)
        # The small OFF flag runs on its own signal, independent of quantity.
        wheel_flag(p,x,y-15,'oxygen_off')
        for sign in (-1,1):
            g.turn(p.root,'Dzus',(x+sign*25.9,y-sign*20.27,-.11),
                   [(3.22,0),(3.03,.69),(2.81,1.24)],g.INK,deck.twist(sign*28),
                   10,tile=p.atlas.slot)
    else:
        r = radius-3.2
        # Both regulators share one dial at instrument density. The second
        # engraved sheet owns this island and is packed after both decks.
        g.regulator_layout = (x,y,r,foot,bore,n,angles)
    p.disc(x,y,1.7,2.1,g.GRAPHITE)
    hand = g.plate(p.root,'Needle_'+scale,(x,y,1.13),
                   [(-.83,-3.6),(.83,-3.6),(.45,r-1.62),(0,r-.51),(-.45,r-1.62)],
                   .47,g.BONE,basis=deck.twist(-angle))
    retain(hand,p,dict(group='console',axis='y',sign=-1,inputs={scale:[0,limit,normal]},
                       angle=[[scale,angles]]))


def regulator_charts(atlas,scene):
    """The 32.15 mm scale is a separate plate inside the oxygen regulator.
    Preserve a continuous UV chart and the same tint and angular pitch at
    both stations. No duplicate lettering on the console below the scale.
    """
    g = atlas.g
    x,y,r,foot,bore,n,angles = g.regulator_layout
    depth = .26
    seat = foot+(bore-foot)*depth/3.2
    chart = atlas.tile('pressure',33.2,33.2,(12,14,16))
    chart.ao[:] = np.clip(.56+.155*(seat-np.hypot(chart.x,chart.z)),.45,.99)
    def line(a,b,w):
        draw_rounded_segment_mm(chart.mask,chart.x,chart.z,a,b,w,chart.density,
                                chart.width,chart.height)
    # Stagger the three-digit values inwards near the ends so that the
    # flared ferrule, the index ticks and the labels all retain clear lands.
    for value,u,v in ((0,-11.68,0),(20,-10.9,3.52),(40,-9.3,6.5),(60,-7.1,8.8),
                      (80,-3.87,10.49),(100,.18,11.28),(200,4.89,9.9),
                      (300,7.6,6.8),(400,9.6,3.78),(500,10.63,0)):
        a = np.interp(value,*zip(*angles))
        line(point(0,0,a,r),point(0,0,a,r-1.45),.48)
        chart.legend(str(value),u,v,1.51,.975)
    scale = [point(0,0,a,r-1.31) for a in np.linspace(-47,77,33)]
    for a,b in zip(scale,scale[1:]):
        line(a,b,.47)
    for j,word in enumerate(('OXYGEN','SUPPLY','PRESSURE')):
        chart.legend(word,0,-5-2.87*j,1.95)
    chart.legend('PSI',0,4,1.95)
    chart.bake(grain=0)
    for stem in ('','Rear_'):
        ring = [(seat*cos(i*g.tau/n),seat*sin(i*g.tau/n),0) for i in range(n)]
        root = scene.objects[stem+'Oxygen regulator']
        face = g.mesh_part(root,stem+'Regulator dial',(x,y,depth),ring,[tuple(range(n))],
                           g.INK,uv=lambda f,v: chart.uv(v.x,v.y))
        if face.data.polygons[0].normal.z<0:
            face.data.flip_normals()


def emergency(p,x,y,r):
    """Radiused and slightly crowned yellow cap, neither a decal nor a separate insert."""
    from .switch_hardware import turned
    from .rotary_hardware import capped
    g = p.g
    p.seat(x,y,r+1.52)
    vertices,shell,_=turned(((24,r+1.85,0),(28,r+1.21,4.12),
                              (28,r+.54,4.12),(28,r+.54,.1)))
    part=g.mesh_part(p.root,'Rolled emergency bezel',(x,y,0),vertices,shell,g.CAP)
    if part.data.polygons[0].normal.x<0:part.data.flip_normals()
    for f in part.data.polygons:f.use_smooth=abs(f.normal.z)<.5
    t = p.atlas.tile('button',2*r,2*r,(246,187,25),.42)
    for j,line in enumerate(('EMER','ALL','JETT')):
        t.legend(line,0,(1-j)*r*.419,r*(.336 if j==1 else .28),.87)
    t.bake(ink=(28,25,19),grain=0)
    points,faces,bands=turned(((28,r,0),(32,r,7.33),(32,r-.49,8.47),(24,r-1.6,8.92)))
    capped(points,faces,24,9.)
    angle=radians(28)
    def print_crown(face,pt):
        if face.index>=bands[-1]:
            return t.uv(pt.x*cos(angle)+pt.y*sin(angle),pt.y*cos(angle)-pt.x*sin(angle))
    cap=g.mesh_part(p.root,'Moulded jettison',(x,y,2.8),points,faces,g.GOLD,uv=print_crown)
    mesh=cap.data
    if mesh.polygons[0].normal.x<0:mesh.flip_normals()
    mesh.materials.append(g.INK)
    normals=[]
    for face in mesh.polygons:
        face.use_smooth=True
        face.material_index=int(face.index>=bands[-1])
        for j in face.vertices:
            u,v,z=points[j]
            offset=max(Vector((u,v)).length-r+1.76,.02)
            normals.append(Vector((u*offset/r,v*offset/r,max(0.,z-7.23))).normalized())
    mesh.normals_split_custom_set(normals)
    deck.press(cap,'emer_all_jett_btn')
    cap['ocs_legend'] = 'EMER ALL JETT'


def selective(p,x,y):
    """Small spring plunger surrounded by a dark rolled metal cup."""
    from .switch_hardware import turned
    from .rotary_hardware import capped
    g=p.g
    p.seat(x,y,11.7)
    dark=g.plain('Anodized protection cup',(.153,.009,.014),.267,.46)
    rings=((20,11.92,0),(24,11.24,1.75),(24,11.22,10.31),(24,10.94,10.61),
           (24,10.28,10.42),(24,10.26,3.73),(16,4.17,3.47),(16,4.17,.3))
    points,faces,bands=turned(rings)
    mount=g.mesh_part(p.root,'Jettison cup',(x,y,0),points,faces,dark)
    cup=mount.data
    if cup.polygons[0].normal.x<0:cup.flip_normals()
    cup.materials.append(g.DARK)
    cup.materials.append(g.SATIN)
    for face in cup.polygons:
        face.material_index=int(face.index<bands[0])+2*int(face.index>=bands[4])
        face.use_smooth=bands[0]<=face.index<bands[4]
    points,faces,bands=turned(((16,3.74,0),(18,3.74,5.91),(18,3.46,6.25)))
    capped(points,faces,18,6.36)
    button=g.mesh_part(p.root,'Selective press',(x,y,2.8),points,faces,g.RED)
    mesh=button.data
    if mesh.polygons[0].normal.x<0:mesh.flip_normals()
    normals=[]
    for f in mesh.polygons:
        f.use_smooth=True
        for i in f.vertices:
            u,v,z=points[i]
            n=Vector((u,v,.3)) if z<6. else Vector((u*.21,v*.21,1.))
            normals.append(n.normalized())
    mesh.normals_split_custom_set(normals)
    deck.press(button,'select_jett_btn')
    arc(p,x,y,122,418,13.16,.75)
    legend_stack(p,'PUSH',x+13.93,y+4.46,2.14)


def lamp_mask(p,origin,size,pitch,cols,rows):
    """Moulded stationary dividers, separate from all the luminous windows.

    Figure 1-20 has two strips and a short lower window. Figure 1-64
    and o21 have a rectangular grid. Each sloping lip starts precisely
    on its clear opening. The narrow trough between neighbours is solid
    and closes the gap down to the underlying plate.
    """
    w,h=size
    dx,dy=pitch
    half_x,half_y=w*.5-.47,h*.5-.47
    assert .42<(dx-w)*.5+.47<1.21 and .42<(dy-h)*.5+.47<1.21
    # A single returned pressing down to the mounting plate. Chamfer
    # the outside shoulder and retain an inset groove at each inner joint.
    x0,y0=-cols*dx/2,-rows*dy/2
    profile=[(i*dx+x0,j*dy+y0,1.42) for j in range(rows+1) for i in range(cols+1)]
    points=profile.copy()
    faces=[]
    def at(x,y):
        return x+y*(cols+1)
    for row in range(rows):
        for col in range(cols):
            corners=[at(col+i,row+j)for i,j in ((0,0),(1,0),(1,1),(0,1))]
            head=len(points)
            cx,cy=x0+(col+.5)*dx,y0+(row+.5)*dy
            points.extend((cx+u,cy+v,1.84) for u,v in p.g.rect(2*half_x,2*half_y))
            for a,b in ((0,1),(1,2),(2,3),(3,0)):
                faces.append([corners[a],corners[b],head+b,head+a])
    # The long base and bevel of the moulding stay planar between
    # bends. Keep every corner of the aperture grid on the top edge.
    # Split the bevel into short fans to avoid T joints and preserve
    # the straight side normals. No changes to the 21 luminous inserts.
    sides=([at(i,0) for i in range(cols+1)],
           [at(cols,j) for j in range(rows+1)],
           [at(i,rows) for i in range(cols,-1,-1)],
           [at(0,j) for j in range(rows,-1,-1)])
    rim={}
    def join(i):
        if i not in rim:
            x,y,_=points[i]
            rim[i]=len(points)
            points.extend((x*(1-.24/x0),y*(1-.24/y0),z) for z in (1.10,0))
        return rim[i]
    for side in sides:
        for j in range(0,len(side)-1,3):
            group=side[j:j+4]
            a,b=join(group[0]),join(group[-1])
            m=len(group)//2
            for k,(u,v) in enumerate(zip(group,group[1:])):
                faces.append([u,a if k<m else b,v])
            faces.append([a,b,group[m]])
            faces.append([a,a+1,b+1,b])
    obj=p.g.mesh_part(p.root,'Window matrix',(*origin,0),points,faces,p.g.CAP)
    if obj.data.polygons[0].normal.z<0:
        obj.data.flip_normals()
        obj.data.update()
    assert all(f.normal.z>.85 for f in obj.data.polygons[:4*rows*cols])
    return obj


def legend_lens(p,x,y,w,h,key,words,color,*,height=2.36,signal=None):
    """One bevelled translucent legend cap per independently driven lamp."""
    g,t = p.g,p.t
    d = np.maximum(abs(t.x-x)-w/2,abs(t.z-y)-h/2)
    t.relief_cut(abs(d)-.33)
    t.color[d<0] = (36,35,30) if color!='green' else (28,36,32)
    lines = words.split('|')
    for j,line in enumerate(lines):
        p.label(line,x,y+((len(lines)-1)/2-j)*height*1.31,height)
    t.mask[d<0] *= .61
    # The clear aperture is unchanged. Each independently switched
    # window has the same centre, +Z face, corners and UV coordinates.
    # Only non-illuminated material belongs to the stationary mask.
    face=[(u,v,.92) for u,v in g.rect(w-.94,h-.94)]
    lens=g.mesh_part(p.root,key,(x,y,.92),face,[(0,1,2,3)],g.INK,
                     uv=lambda f,v:t.uv(v.x+x,v.y+y))
    if lens.data.polygons[0].normal.z<0:
        lens.data.flip_normals()
        lens.data.update()
    assert lens.data.polygons[0].normal.z>.9999
    deck.bind(lens,key,'indicator_lamp','z',0,TWO,'silent_lamp')
    lens['ocs_legend'] = words.replace('|',' ')
    lens['ocs_legend_lens'] = 1
    lens['ocs_lens_color'] = color
    if signal:
        lens['ocs_signal'] = signal
    p.atlas.lenses.append(lens)
    return lens


# Three type sleeves share one chart. Each digit owns a full pitch, margins
# above and below its aperture and a shared, unbroken centreline.
STEP = 10.7


def digit_tile(p):
    a = p.atlas
    if hasattr(a,'digits'):
        return a.digits
    t = a.digits = a.tile('wheels',30.75,107,(19,21,20),.44)
    cream = np.logical_and(t.x>-5.3, t.x<5.3)
    # Near-neutral stock admits console light through the frequency field
    # and through the reversed numerals and X/Y marks on the dark sleeves.
    t.color[cream] = (221,218,213)
    for i in range(10):
        y = (4.5-i)*STEP
        for x in (-10.,0.):
            t.legend(str(i),x,y,5.82,.84)
        if i<2:
            t.legend('XY'[i],10,y,5.37,.83)
        if i==3:
            t.legend('OFF',10,y,2.6,.86)
    ink = np.empty_like(t.color)
    ink[:] = (230,226,222)
    ink[cream] = (24,23,22)
    # The oxygen shutter below X/Y keeps its original passive OFF ink.
    ink[(t.x>5.3) & (t.z<3*STEP)] = (230,225,196)
    t.bake(ink=ink,grain=0)
    return t


def register(p,x,y,w,h):
    """Cast counter frame with one continuous chamfer and edge returns."""
    g = p.g
    outline = lambda u,v: [(-u,-v+.8),(-u+.8,-v),(u-.8,-v),(u,-v+.8),
                           (u,v-.8),(u-.8,v),(-u+.8,v),(-u,v-.8)]
    rings = ((2,0),(1.8,3.05),(1.26,3.58),(0,3.58),(0,0))
    points = [(u,v,z) for d,z in rings for u,v in outline(w/2+d,h/2+d)]
    g.mesh_part(p.root,'Window return',(x,y,0),points,g.strip_faces(8,len(rings),True),g.GRAPHITE)
    p.t.color[np.maximum(abs(p.t.x-x)-w/2,abs(p.t.z-y)-h/2)<.3] = (8,8,9)


def sleeve(p,x,y,key,limits,*,pitch=7.8,pale=False,div=1,mod=10,letter=False,suffix=''):
    g = p.g
    tile = digit_tile(p)
    dx = 10. if letter else 0. if pale else -10.
    numeral = int(limits[2]/div)%mod
    height = 4.47
    radius = 11.3
    pts = [(side*pitch*.498,radius*sin(a),radius*cos(a))
           for a in np.linspace(-height/radius,height/radius,7) for side in (-1,1)]
    def uv(face,v):
        return tile.uv(dx+v.x, (4.5-numeral)*STEP+radius*g.atan2(v.y,v.z))
    drum = g.mesh_part(p.root,'Dial_'+key+suffix,(x,y,3.04-radius),
                       pts,[(k,k+1,k+3,k+2) for k in range(0,12,2)],g.INK,smooth=True,uv=uv)
    if drum.data.polygons[0].normal.z<0:
        drum.data.flip_normals()
    retain(drum,p,dict(group='console',inputs={key:limits},v=[key,STEP*tile.density/p.atlas.g.SIZE,div,mod]))


def wheel_flag(p,x,y,key):
    t,g = digit_tile(p),p.g
    size = (8.4,4.3)
    width,height = size
    p.line(x-width/2,y-height/2,x+width/2,y-height/2,.27)
    p.line(x-width/2,y+height/2,x+width/2,y+height/2,.27)
    for sign in (-1,1):
        p.line(x+sign*width/2,y-height/2,x+sign*width/2,y+height/2,.27)
    part = g.mesh_part(p.root,'Dial_'+key,(x,y,.095),[(u,v,0) for u,v in g.rect(width-.25,height-.25)],
                       [(0,1,2,3)],g.INK,uv=lambda f,v: t.uv(10+v.x,2.5*STEP+v.y))
    if part.data.polygons[0].normal.z<0:
        part.data.flip_normals()
    page_height = g.ATLAS.shape[1]
    retain(part,p,dict(group='console',inputs={key:[0,1,0]},v=[key,STEP*t.density/page_height,1,2]))


def set_index(knob,key,values,default):
    knob['ocs_input'] = key
    knob['ocs_input_values'] = csv(values)
    choices = [str(v) for v in values]
    stops(knob,choices,default=values.index(default))
    return [min(values),max(values),default]


def tuner(p,x,y,r,cmd,values,default,*,span=324,original=10):
    """Fluted manual tuning drum. The numeric window, not a painted index,
    indicates the current setting. Its spindle turns between adjacent stops.
    """
    g = p.g
    p.seat(x,y,r+.45)
    dark = cmd.startswith('tacan_')
    # The slot turns with its shaft. Its axis is a grip feature, not an
    # absolute scale reading. Reuse the two ink patches at all five sizes.
    if not hasattr(p.atlas,'flutes'):
        p.atlas.flutes = {}
    if dark not in p.atlas.flutes:
        t = p.atlas.tile('small',21,21,(52,55,58) if dark else (209,207,193),.41)
        inset = abs(t.x)-1.5
        rim = np.hypot(t.x,t.z)
        t.color[inset<0] = (21,22,19) if dark else (64,65,58)
        t.relief_cut(abs(inset)-.31,.49,.41)
        t.ao *= np.clip(1.12-rim**4*.000046,.4,1)
        t.bake(grain=0)
        p.atlas.flutes[dark] = t
    from .rotary_hardware import channel_wheel
    knob=channel_wheel(p,x,y,r,cmd,p.atlas.flutes[dark],dark)
    deck.bind(knob,cmd,'rotary','z',span,linear(original),'rotary_detent')
    knob['ocs_direction'] = -1
    knob['ocs_shape_rest'] = float(linear(len(values)).split(',')[values.index(default)])
    return knob


def round_lens(p,x,y,r,key,light='green'):
    g = p.g
    p.seat(x,y,r+1.22)
    g.collar(p.root,(x,y,0),r+1.44,r,3.8,g.DARK,n=16)
    mat = g.plain(key+'_LensMat',(.023,.047,.032),.23)
    mat['ocs_lens_rgb'] = list(RGB[light])
    part = g.turn(p.root,key,(x,y,0),[(r,.2),(r,3.16),(r*.68,3.71)],mat,n=16)
    deck.bind(part,key,'indicator_lamp','z',0,TWO,'silent_lamp')
    part['ocs_lens_color'] = light
    part['ocs_lens_material'] = mat.name
    return part


def push_pull(p,x,y,key,child,travel=3.5,*,momentary=False):
    """Concentric shaft. The slider is a parent of the turning knob."""
    g = p.g
    node = bearing(child,key)
    if momentary:
        deck.press(node,key,travel=travel)
    else:
        deck.bind(node,key,'toggle_2pos','x',34,TWO,'bat_toggle_snap')
        node['ocs_pull_mm'] = travel
    node['ocs_coaxial'] = child['ocs_control_id']
    child['ocs_coaxial'] = key
    if child['ocs_control_kind'].startswith('toggle_'):
        # The rod travels with the lever. Leave at least .80 mm
        # inside the lock's guide at full pull under the tilted bat.
        shaft=([(1.11,-4.17),(1.11,-.65),(1.61,-.31),(1.61,.26),(1.39,.83)]
               if g.tandem else [(1.11,-3.22),(1.11,.34)])
        g.turn(node,'Plunger',(0,0,0),shaft,g.STEEL,n=10)
    else:
        height = travel+(3.82 if key=='tacan_band_sw' else .98)
        g.turn(p.root,'Slide stem',(x,y,0),[(2.64,-.1),(2.64,height)],g.STEEL,n=12)
    return node


def radio_wings(atlas):
    """Single ARC-164 fit. See Fig 1-60 sheet 2, items 13 and 14."""
    for side,name,strip in ((-1,'Intercom','port'),(1,'Communication antenna','stbd')):
        position=(106*side,559+deck.F2_RACK_ADVANCE_MM,-523)
        p = deck.Panel(atlas,strip,name,position,0,size=(61,58),
                       tilt=76,fasteners=[(-24*side,-22),(11*side,22)])
        clipped_cheek(p,side)
        if side<0:
            p.label('INTERCOM',10.46,7.5,3.07)
            volume = rheostat(p,11,-5.87,'intercom_volume_knob',8.15,rest=.55,scale=False)
            slider = push_pull(p,11,-5.87,'intercom_sw',volume)
            slider['ocs_legend'] = 'PUSH OFF,PULL ON'
            slider['ocs_rest'] = 1.
        else:
            bat = p.toggle(-11.6,-2.8,key='comm_antenna_sw',three=True)
            bat['ocs_direction'] = -1
            stops(bat,['LOWER','AUTO','UPPER'],default=1)
            p.label('COMM ANT',-11.6,17.7,2.81)
            p.label('UPPER',-11.6,11.24,2.43)
            legend_stack(p,'AUTO',.67,4.7,2.16)
            p.label('LOWER',-10.3,-17.28,2.42)
        p.finish()


def navigation(p):
    selector(p,-20,-3.45,'nav_mode_knob',['DF','TACAN'],[-28,28],span=56,legacy=TWO,
             default=1,r=6.98,typesize=2.71,position=[(-30.5,9),(-7.6,9)])
    p.label('NAV',8.63,2.7,3.05)
    p.label('MODE',8.63,-2.7,3.05)
    p.finish()


def preset_door(p):
    """Hinged channel record card and independent SET button, Fig 1-60."""
    g = p.g
    x,y = -27,33
    # The upturned card still projects over the top of the tray when seen
    # from the eye. Keep the two words beside the exposed plunger.
    p.label('PRESET',x-16.11,28.34,2.46)
    p.label('SET',x+15.8,28.34,2.6)
    p.button(x,y,5.2,g.CAP,height=4.46,key='uhf_preset_set_btn')
    # A recessed tray seats the chart edges when the spring hinge is down.
    # Relief under the rolled lip gives a radial gap even between stops.
    p.box(x,y+15.6,3.45,57,3.2,6.9,g.DARK,.42)
    p.box(x,y-15.45,4.07,57,3.1,8.14,g.DARK,.42)
    for s in (-1,1):
        p.box(x+s*27,y,4.07,3,27.8,8.14,g.GRAPHITE,.42)
    hinge = (x,y+17.35,9.55)
    g.turn(p.root,'Door journal',hinge,[(1.62,-30.88),(1.62,30.88)],g.STEEL,g.SIDE,n=12)
    for side in (-1,1):
        # The full-width card swings between the ears on this journal.
        u = x+side*29.44
        p.box(u,y+16.89,4.09,2.61,4.42,8.18,g.GRAPHITE,.36)
        g.turn(p.root,'Hinge stop',(u,hinge[1],hinge[2]),[(2.24,-1.27),(2.24,1.27)],
               g.DARK,g.SIDE,n=12)
    door = g.pivot('Chart',p.root,hinge)
    deck.bind(door,'uhf_preset_chart_guard','guard','x',-105.,TWO,'guard_cover_flip')
    g.turn(door,'Door rolled lip',(0,0,0),[(2.33,-25.8),(2.33,25.8),(1.78,25.8),(1.78,-25.8)],
           g.GRAPHITE,g.SIDE,14,bore=True)
    # The chart is a blank service record. No station list or operational
    # frequencies are embedded in the model.
    tile = p.atlas.tile('chart',55.4,31.4,(217,212,194),.69)
    for j,first in enumerate((1,7,14)):
        u = (j-1)*17.6
        for i in range(7):
            n = first+i-(j==0)
            z = (3-i)*4.15
            if n:
                tile.legend(str(n),u-5.94,z,2.4,.78)
            else:
                tile.legend('CH',u-5.94,z,2.27,.8)
                tile.legend('FREQ',u+3.17,z,2.27,.8)
    d = np.minimum(abs(tile.z%4.15-2.075),
                   np.minimum(abs(tile.x%17.6-8.8),abs((tile.x+11.9)%17.6-8.8)))
    lines = (abs(tile.x)<26.55)&(abs(tile.z)<14.62)&(d<.145)
    tile.color[lines] = (83,77,66)
    tile.bake(ink=(30,31,27),grain=0)
    g.plate(door,'Record cover',(0,-17.44,0),g.rect(55.4,31.35),2.8,g.GRAPHITE,.47,tile=tile)
    g.block(door,'Door catch',(26.96,-25.33,2.08),(4.32,7.3,2.48),g.TUB,.55)


def arc164(p):
    """Five manual wheels, preset selector and covered SET switch, Fig. 1-60."""
    g = p.g
    preset_door(p)
    p.label('CHAN',14,47.5,2.76)
    register(p,14,36,16.5,9.1)
    knob = tuner(p,45,34,9.6,'uhf_channel_knob',range(1,21),4,span=250,original=20)
    limits = set_index(knob,'uhf_preset',range(1,21),4)
    for i,d in enumerate((10,1)):
        sleeve(p,10+8*i,36,'uhf_preset',limits,pitch=8.,div=d,suffix=str(i))
    p.label('ARC-164',45,50,2.49)
    p.line(-57,-15,57,-15)
    for j,(u,v,n) in enumerate(((-49,2,2),(-27,5,10),(-5,1,10),(17,0,10),(42,0,4))):
        key = ('uhf_100mhz','uhf_10mhz','uhf_1mhz','uhf_100khz','uhf_25khz')[j]
        values = [2,3] if n==2 else [0,25,50,75] if n==4 else list(range(n))
        pitch = 7.18 if j==4 else 8.5
        width = pitch*(2 if j==4 else 1)
        register(p,u,8.6,width+.31,9.18)
        knob = tuner(p,u,-5.8,7.44 if j in (1,3) else 5.6,f'uhf_tuning_{j+1}_knob',values,v)
        limits = set_index(knob,key,values,v)
        for i,d in enumerate((10,1) if j==4 else (1,)):
            sleeve(p,u+(i-.5)*pitch if j==4 else u,8.6,key,limits,pale=True,pitch=pitch,div=d,suffix='_'+str(i))
    p.ring(6,7.5,.67,1.19)
    p.label('MHZ',63,10,2.18)
    p.label('UHF',-55,-48,2.46)
    selector(p,-41,-37,'uhf_function_knob',['OFF','MAIN','BOTH','ADF'],[-60,-20,20,60],
             span=120,legacy='0.0,0.33,0.67,1.0',r=9.6,typesize=2.32,default=1,
             position=[(-56.7,-26),(-47.3,-19.5),(-35.1,-19.5),(-25.3,-26)])
    p.button(-19,-40,4.38,key='uhf_tone_btn')
    p.label('TONE',-19,-51,2.65)
    rheostat(p,-5,-30,'uhf_volume_knob',6.97,rest=.4,scale=False)
    p.label('VOL',3.08,-20.52,2.7)
    switch = p.toggle(11,-37,key='uhf_squelch_sw',axis='y')
    stops(switch,['OFF','ON'],default=1)
    p.label('OFF',2,-46,2.4)
    p.label('ON',20,-46,2.4)
    p.label('SQUELCH',11,-51,2.48)
    selector(p,41,-39,'uhf_freq_mode_knob',['MANUAL','PRESET','GUARD'],[-50,0,50],
             span=100,legacy=THREE,r=9.72,typesize=2.32,
             position=[(25,-24.3),(41,-19.5),(56,-24.3)])
    p.finish()


def tacan(p):
    """ARN-118, including the two-function right selector, Fig. 1-61."""
    g = p.g
    for j,char in enumerate('TACAN'):
        p.label(char,-63,8.8-j*5.6,2.79)
    x,y = -22,14.2
    p.label('CHANNEL',x,25.4,2.66)
    pitch = 7.72
    register(p,x,y,4*pitch+.46,9.19)
    for j,(u,v,count) in enumerate(((-45,8,13),(1,3,10))):
        key = 'tacan_'+('tens' if not j else 'units')
        knob = tuner(p,u,-9.8,8.2,'tacan_channel_'+('units' if j else 'tens'),range(count),v)
        limits = set_index(knob,key,range(count),v)
        if not j:
            knob['ocs_legacy_values'] = csv(knob['ocs_stops'].split(',')[:10])
        if j:
            band = push_pull(p,u,-9.8,'tacan_band_sw',knob)
            band['ocs_input'] = 'tacan_band'
            band['ocs_input_values'] = '0,1'
            band['ocs_legend'] = 'X,Y'
            p.label('X / Y',u+5.51,7.72,2.64)
            sleeve(p,x+1.5*pitch,y,'tacan_band',[0,1,0],pitch=pitch,letter=True)
        for i,d in enumerate((1,) if j else (10,1)):
            sleeve(p,x+(2*j+i-1.5)*pitch,y,key,limits,pitch=pitch,div=d,suffix='_'+str(i))
    round_lens(p,-22,1.72,3.49,'tacan_test_lamp','yellow')
    p.button(-22,-17.91,3.91,key='tacan_test_btn')
    p.label('TEST',-22,-6.99,2.69)
    rheostat(p,28,19,'tacan_volume_knob',7.25,rest=.48,scale=False)
    p.label('VOL',43,19,2.85)
    mode = selector(p,34,-15.8,'tacan_mode_knob',['OFF','REC','T/R','A/A REC','A/A T/R'],
                    [-60,-30,0,30,60],span=120,legacy='0.0,0.33,0.67,1.0',r=9.1,
                    typesize=2.25,default=2,
                    position=[(17.4,-6.4),(23.1,1.15),(33.1,4.91),(47,2.06),(55.7,-6.4)])
    mode['ocs_legacy_values'] = '0,0.25,0.5,1'
    p.finish()


def clipped_cheek(p,side):
    g = p.g
    # Transform the outboard edge of both the 5.5-mm acrylic and its
    # backing. Keep the original perimeter chamfer and metric UV pitch.
    mesh = p.face.data
    for v in mesh.vertices:
        if v.co.x*side>0:
            v.co.x -= side*.035/58*(29-v.co.y*1000)
    mesh.update()
    for face in mesh.polygons:
        if face.material_index==3:
            for loop in face.loop_indices:
                v = mesh.vertices[mesh.loops[loop].vertex_index].co*1000
                mesh.uv_layers.active.data[loop].uv = p.t.uv(v.x,v.y)
    # Formed backing. The top of the old 30 mm block crossed the switch
    # plates and the rolled edge above the knee opening when fitted.
    # Two flanges follow the taper, the inner lug engages the rack rail.
    shape = [(-30.3,-29.35),(-4.5,-29.35),(30.8,28.8),(-30.3,28.8)]
    g.plate(p.root,'Pedestal cheek',(0,0,-10.54),[(side*u,v) for u,v in shape],
            7.44,g.TUB,.67)
    fold = [(27.1,28.4),(34.5,28.4),(36.55,27.1),(2.42,-29.3),
            (-3.83,-29.3),(-3.83,-25.3)]
    g.plate(p.root,'Rolled diagonal',(0,0,-8.35),[(side*u,v) for u,v in fold],
            4.1,g.DARK,.74)
    p.box(-side*31.14,0,-10.35,6.1,44,7.0,g.DARK,.58)


def sequence(p):
    """Instructor's clockwise SOLO—NORMAL—DUAL selector, Fig. 1-28."""
    g = p.g
    clipped_cheek(p,1)
    x,y = -8,2.81
    p.seat(x,y,12.46)
    arc(p,x,y,45,145,13.4)
    arc(p,x,y,-145,-45,13.4)
    for a in (-40,0,40):
        p.line(*point(x,y,a,15.71),*point(x,y,a,17.34 if not a else 18.1),.94)
    for j,letter in enumerate('SOLO'):
        p.label(letter,-26.46,24.51-3.57*j,2.81)
    p.label('NORMAL',x,23.37,3.1)
    p.label('DUAL',11.53,16.91,3.08)
    head = deck.bind(g.pivot('Sequence paddle',p.root,(x,y,0)),'ejection_sequence',
                     'rotary','z',80.,THREE,'rotary_detent')
    stops(head,['SOLO','NORMAL','DUAL'],[-40,0,40],default=1)
    grip = push_pull(p,x,y,'ejection_sequence_pull_btn',head,2.95,momentary=True)
    grip['ocs_legend'] = 'PULL TO UNLOCK'
    grip['ocs_sound_profile'] = 'locking_toggle_pull'
    g.turn(head,'Skirt',(0,0,0),[(12.17,.17),(12.08,4.18),(10.58,5.07)],g.BONE,n=20)
    g.block(head,'Selector paddle',(0,0,10.05),(11.84,30.3,11.4),g.BONE,1.31)
    arrow = [(-.92,2.7),(.92,2.7),(.92,10.46),(2.33,10.46),
             (0,13.27),(-2.33,10.46),(-.92,10.46)]
    g.plate(head,'Index arrow',(0,0,15.79),arrow,.14,g.SATIN)
    p.finish()


def correction_cards(p):
    """Two recessed card sleeves with half-round thumb notches, Fig. 1-28."""
    g = p.g
    for cx in (-32,32):
        w,h = 47.,67.
        # The recess receives the sheet; each folded edge turns down behind it.
        p.box(cx,0,1.24,w+5,h+4,2.48,g.GRAPHITE,.63)
        pts = [(cx-w/2,-h/2),(cx+w/2,-h/2),(cx+w/2,h/2),(cx+8,h/2)]
        pts += [(cx+8*cos(a),h/2-8*sin(a)) for a in np.linspace(0,np.pi,13)[1:]]
        pts += [(cx-w/2,h/2)]
        g.plate(p.root,'Compass correction sleeve',(0,0,2.84),pts,.76,g.CAP,.23)
        for sign in (-1,1):
            p.box(cx+sign*(w/2+.24),0,3.65,2.78,h+1,2.43,g.DARK,.52)
        # The three folded edges seat separately on the backing. Allow
        # 0.22 mm at each end of the bottom fold for the two side bends.
        p.box(cx,-h/2-.28,3.65,w-2.74,2.78,2.43,g.DARK,.52)
    p.finish()


def aft(p):
    """Use the console sheet for the two larger instructor-specific inserts."""
    from . import DESIGN_EYE_REAR_M
    p.root.location += Vector(DESIGN_EYE_REAR_M)
    for obj in p.root.children_recursive:
        if 'ocs_control_id' in obj:
            obj['ocs_control_id'] = 'rear_'+obj['ocs_control_id']
            obj['ocs_seat_id'] = 1
            obj.name = 'Rear_'+obj.name
            for key in ('ocs_alias_id','ocs_alias_of','ocs_coaxial'):
                if key in obj:
                    obj[key] = 'rear_'+obj[key]


def shaft_compatibility(child,key,kind,axis,span,profile,label,*,travel=None,positions=None):
    """A second, legacy binding for the same plunger, bat or spindle."""
    pivot = alias(child,key,0,label)
    pivot['ocs_control_kind'] = kind
    pivot['ocs_axis'] = axis
    pivot['ocs_range_deg'] = float(span)
    pivot['ocs_sound_profile'] = profile
    pivot['ocs_detents'] = TWO
    if travel is not None:
        pivot['ocs_travel_mm'] = float(travel)
    elif 'ocs_travel_mm' in pivot:
        del pivot['ocs_travel_mm']
    if positions is not None:
        pivot['ocs_alias_values'] = csv(positions)
    return pivot


def caution_matrix(p):
    # Fig 1-64 supersedes the earlier twenty annotated windows. Slots retain
    # all addressing from the module. Their printed legends and actual
    # signals are explicit so old control names need not be interpreted.
    matrix = (
        ('l_gen','L GENERATOR'), ('canopy','CANOPY'), ('r_gen','R GENERATOR'),
        ('hyd_1','UTILITY HYD'), ('trim','SPARE'), ('hyd_2','FLIGHT HYD'),
        ('fuel','EXT TANKS|EMPTY'), ('cabin','IFF'), ('oxy_low','OXYGEN'),
        ('l_fuel','L FUEL LOW'), ('ice','ENGINE|ANTI ICE ON'), ('r_fuel','R FUEL LOW'),
        ('l_oil','L FUEL PRESS'), ('yaw','INS'), ('r_oil','R FUEL PRESS'),
        ('flaps','AOA / FLAPS'), ('pitch','AIR DATA|COMPUTER'), ('dir_gyro','DIR GYRO'),
        ('l_inlet','SPARE'), ('dc_bus','DC OVERLOAD'), ('r_inlet','SPARE'))
    lamp_mask(p,(0,0),(36.81,9.15),(37.76,9.88),3,7)
    for j,(address,words) in enumerate(matrix):
        x,y = (j%3-1)*37.76, (3-j//3)*9.88
        spare = words=='SPARE'
        signal = ('spare_'+str(j) if spare else words.lower().replace('|',' ').replace(' / ',' ').replace(' ','_'))
        cap = legend_lens(p,x,y,36.81,9.15,'caution_lamp_'+address,words,'yellow',
                          height=2.71 if '|' not in words else 2.37,signal='caution_'+signal)
        cap['ocs_lamp_test_only'] = int(spare)
    p.finish()


def lighting(p,rear=False):
    g = p.g
    p.label('COCKPIT',-16 if not rear else 0,77.4,3.21)
    if not rear:
        p.label('EXTERIOR',41,77.4,2.83)
        p.line(20.5,-76,20.5,78)
    # Keep the larger interior-only pitch of the instructor's four knobs.
    l,r = (-30,29) if rear else (-41,0)
    for x,y,key,txt in ((l,48,'flood','FLOOD'),(r,48,'flt_instr','FLT INSTR'),
                        (r,-2,'eng_instr','ENG INSTR'),(r,-52,'console','CONSOLE'),
                        (41,48,'nav','NAV'),(41,-2,'formation','FORMATION')):
        outside = key in ('nav','formation')
        if rear and outside:
            continue
        pivot = rheostat(p,x,y,'lighting_'+key+'_knob',10.2)
        p.label(txt,x,y+19.7,3.09)
        p.label('OFF',x-11.05,y-15.6,2.5)
        if key=='nav':
            end = 92.
            p.line(*point(x,y,end,13.8),*point(x,y,end,17.4),.83)
            pivot['ocs_brt_deg'] = end
            pivot['ocs_flash_deg'] = 125.
            p.label('BRT',x+20.4,y-3.5,2.35)
            p.label('FLASH',x+9.86,y-15.6,2.48)
        else:
            p.label('BRT',x+11.05,y-15.6,2.5)
        if outside:
            alias(pivot,'rear_lighting_'+key+'_knob',1,'Exterior light on front deck')
        if key=='flood':
            pivot['ocs_dim_inhibit_deg'] = 90.
    p.label('BRT',l,10,2.89)
    spring(p.toggle(l,-3,key='lighting_interior_sw'),['DIM','CENTER','BRT'])
    p.label('DIM',l,-16,2.89)
    p.label('TEST',l,-38,2.89)
    test = spring(p.toggle(l,-51,key='lighting_warning_sw'),['OFF','TEST'],rest=0.)
    p.label('OFF',l,-64,2.89)
    # The earlier module exposed the same TEST circuit as an independent
    # press command above the twenty windows. One physical bat operates it.
    shaft_compatibility(test,'caution_lamp_test_btn','momentary','z',0,'pushbutton_momentary',
                        'Warning lamp TEST command',travel=-1.8)
    for i,c in enumerate('WARNING'):
        p.label(c,l+12.65,-15-i*3.9,2.71)
    p.line(l+12.65,-42,l+12.65,-51)
    p.line(l+12.65,-51,l+8.7,-55)
    p.line(l+12.65,-11.5,l+12.65,-4)
    p.line(l+12.65,-4,l+8.7,1.3)
    if not rear:
        p.label('BEACON',41,-34,3.)
        beacon = p.toggle(41,-51,key='lighting_beacon_sw')
        p.label('OFF',41,-64,2.87)
        alias(beacon,'rear_lighting_beacon_sw',1,'Exterior light on front deck')
    p.finish()
    if rear:
        aft(p)


def compass_block(p):
    """F installation in Figs 1-25, 1-60 and 1-61."""
    spring(p.toggle(-25,0,key='compass_mode_sw',three=True),['FAST SLAVE','MAG','DIR GYRO'],throw=0.)
    p.label('DIR GYRO',-25,15.96,2.69)
    p.label('MAG',-10,0,2.5)
    p.label('FAST SLAVE',-25,-15,2.47)
    legend_stack(p,'COMPASS',-45.94,11.3,2.44)
    p.finish()


def sidewall(atlas,name,width,length,center,angle,*,wall=435.):
    """A machined switch box with a cantilever return let into the lining.

    Figs 1-22 and 1-25 specify the stations relative to the grip and transfer
    decks. Widths and cant angles fit the installed frames, in local mm.
    """
    g = atlas.g
    half = length*.5-6.38
    direction = 1 if center[0]>0 else -1
    p = deck.Panel(atlas,'cheek',name,center,0,size=(width,length),
                   fasteners=[(direction*3.8,half),(-direction*3.8,-half)])
    p.root.rotation_euler.y = radians(angle)
    p.box(0,0,-11.5,width-1.18,length-1.2,12.48,g.DARK,1.2)
    # The switch feet meet the vertical face tangent to each station.
    # The port switches are inside the arched cutout while the gauge
    # test shoe is on the solid inboard face of the opposite liner.
    span=length/2-2.6
    ends=[(-span,wall-.6),(-span+1.5,wall),(span-1.5,wall),(span,wall-.6)]
    def section(y,edge):
        def radius(z):
            return (edge-abs(center[0])-direction*sin(radians(angle))*z)/cos(radians(angle))
        a=width/2-2.26
        # A crowned flange makes line contact at z=-12.4. The two
        # short bevels still seat behind the toggle body at each end.
        flange = ((a,-17.11),(radius(-17.11)-1.38,-17.11),
                    (radius(-16.13)-.22,-16.13),(radius(-12.4),-12.4),
                    (radius(-8.62)-.23,-8.62),(radius(-7.62)-1.19,-7.62),(a,-7.62))
        assert min(r for r,z in flange[1:-1])>a
        for r,z in flange:
            yield direction*r,y,z
    g.mesh_part(p.root,name+' shoe',(0,0,0),[v for row in ends for v in section(*row)],
                g.strip_faces(7,len(ends)),g.TUB)
    return p


def oxygen_test(atlas):
    p = sidewall(atlas,'Gauge test',37.9,73,(407.5,360.2,-487),-16.)
    # The aft leg follows the L profile beside the transfer switch.
    p.box(18,-45.2,-10.36,13.7,31.6,12.84,p.g.DARK,1.4)
    p.disc(17.4,-54,3.55,1.08,p.g.GRAPHITE,z=-4.2,n=10)
    bat = p.toggle(0,-2.6,key='fuel_oxygen_test_sw',three=True)
    spring(bat,['QTY CHECK','CENTER','GAGE TEST'])
    p.label('FUEL & OXY',0,19,2.86)
    p.label('GAGE TEST',0,11.8,2.61)
    p.label('QTY CHECK',0,-18.6,2.62)
    shaft_compatibility(bat,'fuel_oxygen_gauge_test_btn','momentary','z',0,'pushbutton_momentary',
                        'GAGE TEST command',travel=-1.8,positions=(.5,1.))
    p.finish()


def transfer(p):
    for x,label,key in ((-31,'COMM','comm'),(2,'RADAR / RECON','radar'),(33.5,'NAV','nav')):
        toggle = p.toggle(x,-1.6,key='transfer_'+key+'_sw')
        toggle['ocs_direction'] = -1
        stops(toggle,['AFT','FWD'],default=1)
        p.label(label,x+2.2,10.8,2.45)
    p.label('FWD',-51,8.5,2.54)
    p.label('AFT',-51,-8.5,2.54)
    p.line(-51,-4.76,-51,4.76,.86)
    p.label('TRANSFER',2,-11.17,2.35)
    p.finish()


def maneuver(atlas,rear=False):
    # The port switch boxes sit back inside the two rolled returns
    # (photo 10 and owner 06). Leave their inner edges over the floor
    # of the cutout, clear of the flap housing and the sloped deck.
    port = -432.5
    if not rear:
        p = sidewall(atlas,'Nose strut',23.8,93,(port,477,-451.8),12.,wall=448.5)
        stops(p.toggle(0,1,key='nose_strut_sw'),['RETRACT','EXTEND'])
        p.label('NOSE',0,28,2.89)
        p.label('STRUT',0,22.68,2.86)
        p.label('EXTEND',0,15.7,2.57)
        p.label('RETRACT',0,-14.8,2.47)
        p.finish()
    p = sidewall(atlas,'Manoeuvre',23.8,90,(port,426 if rear else 356,-451.8),
                 12.,wall=448.5)
    sw = p.toggle(0,2.5,key='aoa_manuv_sw',three=not rear)
    spring(sw,['OFF','CENTER','ON'])
    p.label('AOA',0,28.68,2.97)
    p.label('MANUV',0,23.36,2.94)
    p.label('ON',0,16,2.76)
    p.label('OFF',0,-13,2.77)
    p.finish()


def iff(p):
    """Two pull-lock selectors, eight bats and six octal selectors, Fig 1-63."""
    g = p.g
    for x,word in ((-11,'REPLY'),(11,'TEST')):
        p.label(word,x,59.8,2.44)
        round_lens(p,x,47,5.9,'iff_'+word.lower()+'_lamp','green')
        p.disc(x,28,5.46,2.83,g.GRAPHITE)
        p.disc(x,28,4.15,1.38,g.CAP,z=2.65)
    left = selector(p,-39,37,'iff_selector_1',['ZERO','B','A','HOLD'],[0,45,90,135],span=250,
                    legacy=SEVEN,r=9.38,mat=g.CAP,default=1,typesize=2.47,tick=(11.88,14.26,18.7),
                    position=[(-39,55),(-25,51),(-21,37),(-24,24)])
    p.label('CODE',-39,61.5,2.96)
    left['ocs_spring_from'],left['ocs_spring_rest'] = 1.,.6667
    push_pull(p,-39,37,'iff_code_pull_btn',left,2.85,momentary=True)['ocs_legend'] = 'PULL FOR ZERO'
    right = selector(p,39,37,'iff_selector_3',['OFF','STBY','LOW','NORM','EMER'],
                     [0,-45,-90,-135,-180],span=250,legacy=SEVEN,r=9.38,mat=g.CAP,
                     typesize=2.39,tick=(11.88,14.26,18.7),
                     position=[(39,55),(25,51),(20.42,37),(25,23),(39,18.3)])
    p.label('MASTER',39,61.5,2.92)
    extra = alias(right,'iff_selector_2',0,'IFF master shaft')
    push_pull(p,39,37,'iff_master_pull_btn',extra,2.85,momentary=True)['ocs_legend'] = 'PULL FOR EMER'
    p.line(-42,14,42,14)
    p.label('TEST',0,18,2.47)
    for i,(key,mode) in enumerate((('m1','M-1'),('m2','M-2'),('m3','M-3/A'),('c','M-C'))):
        x = (i-1.5)*21.3
        spring(p.toggle(x,-3,key='iff_'+key+'_sw'),['OUT','ON','TEST'],throw=1.,default=0.)
        p.label(mode,x,8.51,2.28)
        p.label('OUT',x,-14.4,2.26)
    for x in (-21.3,21.3):
        legend_stack(p,'ON',x,-1.66,2.12)
    for x,upper,lower,key in ((-54,'AUDIO','LIGHT','iff_mon_sw'),(54,'RAD TEST','MON','iff_test_sw'),
                              (54,'IDENT','MIC','iff_ident_sw')):
        y = -3 if key!='iff_ident_sw' else -39
        sw = p.toggle(x,y,key=key,three=y==-39)
        if x<0:
            sw['ocs_direction'] = -1
            stops(sw,[lower,'OUT',upper],default=1)
        else:
            spring(sw,[lower,'OUT',upper],throw=1.)
        p.label(upper,x,y+12.2,2.22)
        p.label(lower,x,y-12.2,2.23)
        legend_stack(p,'OUT',42.9 if x>0 else -42.9,y+2.93,2.05)
    p.toggle(-54,-39,key='iff_mode_4_sw')
    p.label('MODE 4',-54,-22,2.43)
    p.label('ON',-54,-27,2.15)
    p.label('OUT',-54,-51,2.36)
    p.label('MODE 1',-26,-27,2.73)
    p.label('MODE 3/A',13,-27,2.73)
    p.line(-13.6,-23,-13.6,-56)
    for i,digit in enumerate((1,2,3,0,0,0)):
        u = (i-2.5)*13.6
        key = 'iff_digit_wheel_'+str(i+1)
        wheel = g.turn(p.root,key,(u+3.48,-44,5.0),[(4.7,-2.38),(4.7,2.38)],
                       g.GRAPHITE,g.SIDE,24,tooth=.73)
        deck.bind(wheel,key,'rotary','x',315,OCTAL,'rotary_detent')
        wheel['ocs_shape_rest'] = float(OCTAL.split(',')[digit])
        limits = set_index(wheel,'iff_digit_'+str(i+1),list(range(8)),digit)
        for side in (-1,1):
            p.box(u+3.48+side*2.97,-44,2.87,.63,3.49,5.74,g.DARK)
        g.turn(p.root,'Thumbwheel axle',(u+3.48,-44,5.),[(1.03,-3.1),(1.03,3.1)],
               g.STEEL,g.SIDE,n=8)
        p.t.color[(abs(p.t.x-u)<6.6)&(abs(p.t.z+44)<6.91)] = (9,10,9)
        sleeve(p,u-3.07,-44,'iff_digit_'+str(i+1),limits,pitch=6.17)
        for sign in (-1,1):
            p.line(u-6,-44+sign*5.1,u,-44+sign*5.1,.52)
    p.finish()


def radar_controls(p):
    """The two bar selectors and a fixed palm rest, Figs 1-25 and 1-26."""
    g = p.g
    p.label('RANGE',30,45.2,3.05)
    p.line(3,-47,3,47)
    for y,key,labels in ((17,'range',['5','10','20','40']),(-24,'mode',['OFF','STBY','OPER','TEST'])):
        selector(p,30,y,'radar_'+key+'_knob',labels,[-60,-20,20,60],span=120,legacy=FOUR,
                 r=10.,bar=True,typesize=2.52,tick=(14.2,16.8,21.5),default=2)
    p.label('MODE',30,-44.2,2.96)
    for i,c in enumerate('RADAR'):
        p.label(c,58,5-i*4.68,3.17)
    p.box(-29,0,2.,56,86,4.,g.RUBBER,1.2)
    p.palm_casting(g.pivot('Fixed palm rest',p.root,(-29,0,4.)))
    p.finish()


def programmer(p):
    p.label('CHAFF',-38,32,3.3)
    selector(p,-38,4,'ale40_chaff_knob',['OFF','SGL','PRGM','MULT'],[-60,-20,20,60],
             span=120,legacy=FOUR,r=8.22,typesize=2.12,tick=(12.5,14.65,19.87))
    p.line(-16,-32,-16,32)
    p.label('FLARE',3,32,3.3)
    selector(p,3,4,'ale40_flare_knob',['OFF','SGL','PRGM'],[-45,0,45],
             span=90,legacy=THREE,r=8.22,typesize=2.12,tick=(12.5,14.65,19.37))
    for x,k in ((-38,'chaff'),(3,'flare')):
        register(p,x,-21.56,15.83,9.16)
        for i,d in enumerate((10,1)):
            sleeve(p,x+(i-.5)*7.66,-21.56,k+'_count',[0,99,0],div=d,pitch=7.66,suffix=str(i))
    p.line(23,-32,23,32)
    p.label('FLARE',44,30,2.55)
    p.label('JETT',44,24,2.55)
    p.cover(44,-6,'flare_jettison_guard','flare_jettison_sw',hazard=True)
    p.finish()


def stability(p):
    g = p.g
    p.label('DAMPER',-33,23,3.52)
    p.toggle(-48,-3,key='pitch_damper_sw')
    p.toggle(-23,-3,key='yaw_damper_sw')
    for x,name in ((-48,'PITCH'),(-23,'YAW')):
        p.label(name,x,10,2.78)
        p.label('OFF',x,-17,2.58)
    p.label('RUDDER TRIM',27,31,3.12)
    node = p.knob(27,-4,0,12.25,g.CAP,key='rudder_trim_knob')
    labels = ['L'+str(abs(i)) if i<0 else 'R'+str(i) if i>0 else 'NEUTRAL' for i in range(-5,6)]
    stops(node,labels,list(range(-75,76,15)),default=5)
    arc(p,27,-4,-75,75,19.6,.65)
    for i in range(-5,6):
        p.line(*point(27,-4,i*15,19.6),*point(27,-4,i*15,22.2 if i else 24),.82)
    p.label('LEFT',.27,2,2.41)
    p.label('RIGHT',55,2,2.41)
    p.finish()



def direction(p,x,y,r,start,end):
    """Painted arc terminating in a tapered arrowhead."""
    arc(p,x,y,start,end,r,.7)
    a,b = point(x,y,end,r)
    t = end+3.68*57.2958/r*(1 if start>end else -1)
    for s in (-1,0,1):
        p.line(a,b,*point(x,y,t,r+s*1.1),.64)


def legend_stack(p,word,x,y,h=2.34):
    for j,c in enumerate(word):
        if c!=' ':
            p.label(c,x,y-1.38*h*j,h)


def locked_bat(p,x,y,key,labels,*,lateral=False):
    """A concentric retractable detent, with the stem retained at full pull."""
    sw = p.toggle(x,y,key=key,three=not lateral)
    if lateral:
        # The legacy local X axle maps to the plate's vertical direction.
        sw.rotation_euler.z = radians(90)
    sw['ocs_direction'] = 1 if lateral else -1
    stops(sw,labels,default=1)
    sleeve = push_pull(p,x,y,key[:-3]+'_pull_btn',sw,2.5,momentary=True)
    sleeve['ocs_legend'] = 'PULL TO UNLOCK'
    sleeve['ocs_sound_profile'] = 'locking_toggle_pull'
    if p.g.tandem:
        stock=p.g.STD['switches_mil_s_3950']['ms24659_pull_to_unlock_toggle']
        sw['ocs_unlock_mm']=stock['pull_unlock_travel_mm']
    return sw


def cabin_switch(p,x,y):
    """One shaft on a slotted Y gate, Fig 1-74 sheet 2.

    MAN COLD and MAN HOT share a down component, with a second, transverse
    axis on their individual branches. AUTO and neutral both center it.
    """
    bat = p.toggle(x,y,key='cabin_temp_sw',three=True)
    pivot = bearing(bat,'Cabin temperature selector')
    for field in list(bat.keys()):
        if field.startswith('ocs_'):
            pivot[field] = bat[field]
            del bat[field]
    stops(pivot,['MAN COLD','CENTER','MAN HOT','AUTO'],values=[0.,.5,.75,1.],default=3)
    pivot['ocs_gate_deg'] = '12,0,12,-17'
    pivot['ocs_branch_stops'] = '0,0.5,1,0.5'
    pivot['ocs_branch_id'] = 'cabin_temp_trim_sw'
    deck.bind(bat,pivot['ocs_branch_id'],'toggle_3pos','y',24,THREE,'bat_toggle_snap')
    bat['ocs_branch_of'] = pivot['ocs_control_id']
    bat['ocs_direction'] = 1
    stops(bat,['MAN COLD','CENTER','MAN HOT'],default=1)


def generator_switches(p):
    # Battery above the generator pair. RESET returns to the OFF detent.
    stops(p.toggle(-58.9,26.9,key='batt_master_sw'),['OFF','BATT'],default=1)
    p.label('BATT',-58.89,40.42,3.22)
    p.label('OFF',-63.29,12.43,2.59)
    for x,side in ((-50.12,'l'),(-21.59,'r')):
        text = side.upper()+' GEN'
        spring(p.toggle(x,-22.52,key='generator_'+side+'_sw',three=True),
               ['RESET','OFF',text],default=1.,throw=0.)
        p.label(text,x,-8.52,3.04)
    p.label('OFF',-62.83,-22.52,2.66)
    p.label('RESET',-27.21,-42.07,2.8)



def right_vertical(p):
    """Pressurization, anti-ice and transfer controls, Figs 1-19 and 1-74."""
    p.label('CABIN PRESS',-129,42.8,3.12)
    guard = p.cover(-121,12,'cabin_press_guard','cabin_press_ram_dump_sw',three=True)
    guard['ocs_direction'] = -1
    stops(guard,['DEFOG ONLY','NORMAL','RAM DUMP'],default=1)
    for v,word in ((24,'RAM'),(19.5,'DUMP'),(12,'NORMAL'),(3,'DEFOG'),(-1.5,'ONLY')):
        p.label(word,-143.93,v,2.53)
    p.label('CABIN TEMP',-72,42.8,3.03)
    p.line(-100,39,-96,43)
    p.line(-96,43,-88,43)
    p.line(-55,43,-46,43)
    p.line(-46,43,-42,39)
    cabin_switch(p,-96,21)
    p.label('AUTO',-96,34.9,2.71)
    for u,word in ((-104,'COLD'),(-89,'HOT')):
        p.label('MAN',u,8.3,2.34)
        p.label(word,u,4.34,2.41)
    x,y = -60,19.5
    rheostat(p,x,y,'cabin_temp_knob',11.22,rest=.5,scale=False)
    for sign in (-1,1):
        direction(p,x,y,16.5,0,sign*125)
        p.label('COLD' if sign<0 else 'HOT',x+sign*17.22,3.2,2.54)
    for a in (-71,0,71):
        p.line(*point(x,y,a,16.4),*point(x,y,a,18.49),1.27)
    rheostat(p,-137.74,-25,'canopy_defog_knob',9.1,scale=False)
    direction(p,-137.74,-25,15.72,-125,-35)
    direction(p,-137.74,-25,15.72,65,125)
    p.label('INC',-113.5,-31.7,2.48)
    p.label('OFF',-149.8,-39,2.46)
    p.label('CANOPY DEFOG',-127,-44.5,2.64)
    p.line(-35,47,-35,-40)
    for u,text in ((-89,'PITOT'),(-55,'ENGINE')):
        p.label(text,u,-11,2.84)
        bat = p.toggle(u,-24,key=text.lower()+'_heat_sw')
        stops(bat,['OFF','ON'],default=int(text=='PITOT'))
        p.label('OFF',u+6.6,-37,2.52)
    p.line(-98,-41,-93,-45)
    p.line(-93,-45,-84,-45)
    p.line(-59,-45,-50,-45)
    p.line(-50,-45,-46,-41)
    p.label('ANTI-ICE',-71,-45,2.86)

    for row,top in (('EXT',36),('INT',-6)):
        legend_stack(p,row,-29,top-2.9,2.63)
        legend_stack(p,'FUEL',-24.94,top,2.6)
    p.line(-35,7,94,7,.9)
    p.line(-35,-40,21,-40,.9)
    for x,text,key in ((-5,'CL','ext_fuel_center'),(33,'PYLONS','ext_fuel_pylons')):
        stops(p.toggle(x,28,key=key+'_sw'),['OFF',text])
        p.label(text,x,42,2.74)
        p.label('OFF',x-5.21,13.5,2.56)
    p.line(4,29,24,29)
    p.line(4,27,24,27)
    p.line(42,29,65,29)
    p.line(42,27,65,27)
    p.line(65,29,65,27)
    # F-2 has no operating TIP switch. Its wiring line ends at this blank.
    p.disc(71,28,6.17,2.45,p.g.CAP)
    p.label('AUTO',114,35.1,2.82)
    p.label('BALANCE',114,30.15,2.91)
    locked_bat(p,114,16,'fuel_auto_balance_sw',['LEFT LOW','CENTER','RIGHT LOW'],lateral=True)
    for x,word in ((96,'LEFT'),(134,'RIGHT')):
        p.label(word,x,17.85,2.56)
        p.label('LOW',x,13.34,2.67)
    p.label('BOOST PUMPS',35,2,3.02)
    for x,word,side in ((-5,'LEFT','l'),(75,'RIGHT','r')):
        p.label(word,x,-3.9,2.88)
        bat = p.toggle(x,-18,key='fuel_boost_'+side+'_sw')
        stops(bat,['OFF',word],default=1)
        p.label('OFF',x-7.7,-33.8,2.61)
    p.line(4,-19,26,-23)
    p.line(44,-23,66,-19)
    p.label('CROSSFEED',35,-8.5,2.67)
    stops(p.toggle(35,-23,key='crossfeed_sw'),['OFF','CROSSFEED'])
    p.label('OFF',28,-39.4,2.52)
    from .f2_air import release
    release(p,0)
    p.finish()



def bomb_switch(p,x,y):
    """F-2 four-way arming selector, Fig 1-19 and the armament panel macro."""
    lever = p.toggle(x,y,tip=p.g.BONE,key='bombs_arm_sw',three=True)
    pivot = bearing(lever,'Bomb arming selector')
    for field in list(lever.keys()):
        if field.startswith('ocs_'):
            pivot[field] = lever[field]
            del lever[field]
    stops(pivot,['TAIL','SAFE','NOSE & TAIL','NOSE'],values=[0.,.5,.75,1.],default=1)
    pivot['ocs_gate_deg'] = '17,0,0,-17'
    pivot['ocs_branch_stops'] = '0.5,0,1,0.5'
    pivot['ocs_branch_id'] = 'bombs_arm_lateral_sw'
    deck.bind(lever,pivot['ocs_branch_id'],'toggle_3pos','y',34,THREE,'bat_toggle_snap')
    lever['ocs_branch_of'] = pivot['ocs_control_id']
    lever['ocs_direction'] = 1
    stops(lever,['SAFE','VERTICAL','NOSE & TAIL'],default=0)


def station_strip(p):
    """Twin-engine silhouette and seven hanger positions from the F-2 panel."""
    g = p.g
    x,y = -13.24,-16.85
    for i in range(7):
        u = x+(i-3)*29
        sw = p.toggle(u,-30.36,tip=g.GOLD if i in (0,3,6) else None,key=f'armt_pos_{i+1}_sw')
        stops(sw,['OFF','SELECT'])
        p.label('OFF',u+min(14.4,10.64+i*.67),-42.09,2.34)
    # The control row shares this centre with the wing at the station marks.
    for s,word in ((-1,'LEFT'),(1,'RIGHT')):
        tip = x+s*87
        p.label(word,tip+1.6,y+6.1,2.59)
        p.ring(tip,y,2.21,.73)
        for a in (-1,1):
            p.line(tip+1.6*a,y+1.6,tip+3.22*a,y+3.22)
            p.line(tip+1.6*a,y-1.6,tip+3.22*a,y-3.22)
        for j in (1,2):
            t = x+s*29*j
            p.line(t-1.1,y-1,t-1.1,y-4.55)
            p.line(t+1.1,y-1,t+1.1,y-4.55)
            p.line(t-1.1,y-4.55,t+1.1,y-4.55)
        p.ring(x+s*3.91,y,2.49,.69)
        p.line(x,y+5.72,x+s*1.19,y+4.72)
        p.line(x+s*1.19,y+4.72,x+s*6.45,y+4.33)
        p.line(x+s*6.45,y+4.33,x+s*8.28,y+1.14)
        p.line(x+s*8.28,y+1.14,tip-s*2.34,y+.61)
        p.line(x,y-4.8,x+s*7.27,y-4.22)
        p.line(x+s*7.27,y-4.22,x+s*8.28,y-1.14)
        p.line(x+s*8.28,y-1.14,tip-s*2.34,y-.61)
    # Leave a word space beneath the projection of each down-throw bat.
    for j,line in enumerate(('ARMT','POSITION','SELECT')):
        p.label(line,-35.5+j*30,-48.24,2.66)


def shutoff(p,left,right,y,status_x):
    """The positions refer to handle movement only. Fuel logic stays external."""
    for x,side in ((left,'l'),(right,'r')):
        sw=p.cover(x,y,'fuel_shutoff_'+side+'_guard','fuel_shutoff_'+side+'_sw')
        stops(sw,['CLOSED','OPEN'],default=1)
        sw['ocs_direction']=-1
        # The three amber studs project across the inboard half of
        # LEFT from above. Tuck the name into the clear outboard land.
        shift=-6.23 if side=='l' and p.atlas.name=='Console' else 0
        p.label('LEFT' if side=='l' else 'RIGHT',x+shift,y+28.76,2.63)
    p.label('CLOSED',(left+right)*.5,y-27.34,2.65)
    legend_stack(p,'FUEL SHUTOFF',status_x,y+17.19,2.58)
    p.line(status_x+3.55,y+21.5,status_x+3.55,y-28.49)


def engine_start(p):
    g = p.g
    # Fig. 1-19, owner 16. A short pressed three-stud bar under the
    # stacked legend. Regular BAT length here carries its end across
    # LEFT on the adjacent shutoff cover. Keep the standard base.
    p.label('LDG',-38.21,49.04,2.93)
    p.label('& TAXI',-38.21,44.92,2.87)
    p.label('LIGHT',-38.21,40.93,2.79)
    p.label('ON',-38.21,37.04,2.56)
    bat = p.toggle(-38.21,27.18,key='landing_taxi_light_sw',three=True)
    stops(bat,['OFF','ON'])
    bat['ocs_direction'] = -1
    # The swaged end of the shank enters the rounded crossbar by
    # 1.18 mm. Its entire width stays between the open covers.
    points = []
    for radius,depth in ((2.28,7.2),(2.71,7.72),(2.71,11.22),(2.23,11.76)):
        for side in (1,-1):
            for a in (-90,-54,-18,18,54,90):
                points.append((side*(4.08+radius*cos(radians(a))),
                               side*radius*sin(radians(a)),depth))
    g.mesh_part(bat,'Lamp paddle',(0,0,0),points,g.strip_faces(12,4),g.GRAPHITE,
                smooth=True)
    for u in (-4.18,0,4.18):
        g.turn(bat,'Amber stud',(u,0,11.64),[(1.49,-.16),(1.47,.63),(1.1,1.18)],g.GOLD,n=8)
    # Merge these fixed constituents into the bat, never the lightplate.
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='DESELECT')
    for obj in [bat,*bat.children]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = bat
    bpy.ops.object.join()
    bat.select_set(False)
    p.label('OFF',-30.39,16.54,2.51)
    p.line(-15,49,-15,31.1)
    p.line(-15,18.9,-15,11)
    p.label('ENGINE START',21,48,2.89)
    for x,side in ((3,'l'),(39,'r')):
        p.button(x,25,8.15,key='engine_start_'+side+'_btn')
        p.label('LEFT' if side=='l' else 'RIGHT',x,39.08,2.73)
        p.label('PUSH',x+4,6.75,2.58)
    p.line(-65,13.18,-13.5,13.18)
    p.line(-13.5,13.18,-8.5,1.5)
    p.line(-8.5,1.5,54.19,1.5)
    # The paddle clears both hollow covers as either sweeps upward.
    shutoff(p,-56,-22,-20,-4.53)
    rheostat(p,30,-21,'armt_light_knob',8.64)
    p.label('ARMT LIGHT',30,-1.31,2.85)
    p.label('CONTROL',30,-5.41,2.51)
    p.label('OFF',9,-33.1,2.61)
    p.label('BRT',47,-33.1,2.61)
    p.finish()



def armament(p):
    """Pilot fitted controls, Fig 1-19. Legends follow their actual shafts."""
    g = p.g
    from .f2_emergency import alternate
    alternate(p)
    p.label('MISSILE',-136,-3.89,2.68)
    p.label('VOLUME',-136,-8.47,2.67)
    p.label('INC',-136,-13.46,2.25)
    direction(p,-136,-29,14.11,21,83)
    arc(p,-136,-29,-80,-21,14.11)
    from .rotary_hardware import missile
    msl=missile(p)
    deck.bind(msl,'missile_volume_knob','rotary','z',250.,TWO,'rotary_smooth')
    msl['ocs_direction'] = -1
    p.label('INTERVAL',-95,40,2.81)
    for x,y,label in ((-95,33,'.06'),(-82,19,'.10'),(-95,4.2,'.14')):
        p.label(label,x,y,2.39)
    interval = p.toggle(-95,19,key='armt_interval_sw',three=True)
    interval['ocs_direction'] = -1
    stops(interval,['.14','.10','.06'],default=1)
    p.line(-74,45,-74,-1)
    p.label('BOMBS ARM',-56,43,2.83)
    p.label('NOSE',-57.8,34.6,2.44)
    p.label('TAIL',-57.8,4.1,2.44)
    legend_stack(p,'SAFE',-70.42,24.56,2.21)
    legend_stack(p,'NOSE',-46.15,25,2.24)
    legend_stack(p,'TAIL',-42.05,25,2.24)
    p.label('&',-44.1,11,2.4)
    bomb_switch(p,-57.8,19)
    p.line(-35,46,-35,-1)

    arm = p.cover(-20.4,19.31,'master_arm_guard','master_arm_sw',three=True,arrow=True)
    stops(arm,['CAMR ONLY','OFF','GUNS MSL & CAMR'],default=1)
    arm['ocs_direction'] = -1
    for j,text in enumerate(('GUNS','MSL &','CAMR','OFF','CAMR','ONLY')):
        p.label(text,6,(43.1,38.3,33.5,24,13.4,8.6)[j],2.81)
    p.line(22,46,22,-1)
    p.label('EXTERNAL STORES',59,43,2.96)
    selector(p,59,13,'external_stores_knob',['RIPL','BOMB','SAFE','RKT/DISP'],
             [-98,-47,0,52],span=150,legacy=FOUR,default=2,r=11.28,
             position=[(34.22,9.1),(39,28.9),(59,35.6),(83.5,27)],typesize=2.56)
    direction(p,59,13,24.44,-58,-91)

    p.label('EMER ALL JETT',130,44,2.75)
    p.t.stripe(130,18,43,41,12,g.YELLOW)
    p.t.color[(abs(p.t.x-130)<7.13)&(abs(p.t.z-36.5)<2.58)] = g.BLACK
    emergency(p,130,18,14)
    p.label('PUSH',130,36.35,2.61)
    selective(p,113,-26)
    locked_bat(p,140.1,-26,'select_jett_sw',['ALL PYLONS','OFF','SELECT POSITION'])
    p.label('SELECT JETTISON',128,-5.97,2.44)
    p.label('SELECT',138,-10.8,2.17)
    p.label('POSITION',138,-14.02,2.14)
    # Keep OFF clear of the pedestal as seen from the left eye. Set the
    # lower two lines above the grey return on the advanced F-2 rack
    # and just to port of the lock's sweep through the full pull.
    p.label('OFF',146.74,-17.81,2.18)
    p.label('ALL',125.897,-42.008,2.27)
    p.label('PYLONS',122.607,-45.828,2.28)
    station_strip(p)
    p.finish()
