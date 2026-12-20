"""Later pressure-demand regulator. Both stations use the same hardware.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

T.O. 1F-5E-1, Fig 1-67 and the corresponding F-2 console plates.
The two fittings have no crew action in the table. Their heights, the
tether path and the concealed part of each drum are visual estimates.
"""
from math import acos,cos,sin,radians,tau

from mathutils import Vector
import numpy as np

from . import front_consoles_pedestal as deck,hardware_finish as finish
from .switch_hardware import turned


def retainer(p):
    """Alternating links wrapped around a small curved metal tether."""
    p.coat((49,47,39),.49,.71)
    phase=p.u*6
    a=p.v*tau
    wire=abs(np.cos(a)*np.cos(tau*phase*.5)+np.sin(a)*np.sin(tau*phase*.5))
    joint=1.-abs(np.sin(tau*phase))
    p.mix(wire,(114,103,82),.34,.74,.18)
    p.mix(joint*.71,(181,159,115),.28,.76,.09)
    p.mix((joint-.74)*3.51*(.91-wire),(41,39,34),.56,.55,-.12)


def tether(p):
    g=p.g
    start=Vector((57.7,15.67,23.36))
    end=Vector((46.6,35.1,1.94))
    guide=Vector((61.9,35.68,15.8))
    rows,around=13,5
    points,faces=[],[]
    for j in range(rows):
        t=j/(rows-1)
        mid=(1-t)**2*start+2*t*(1-t)*guide+t*t*end
        v=((1-t)*(guide-start)+t*(end-guide)).normalized()
        x=Vector((1,0,0))
        u=(x-v*v.dot(x)).normalized()
        w=v.cross(u)
        for i in range(around):
            a=tau*i/around
            points.append(mid+(.69 if j%2 else .88)*(cos(a)*u+sin(a)*w))
            if j:
                q=j*around
                m=q+i
                k=q+(i+1)%around
                faces.append([m-around,k-around,k,m])
    body=g.mesh_part(p.root,'Oxygen tether',(0,0,0),points,faces,g.HARDWARE)
    mesh=body.data
    if mesh.polygons[0].normal.dot(points[0]-start)<0:mesh.flip_normals()
    uv=mesh.uv_layers.active.data
    for j,f in enumerate(mesh.polygons):
        f.use_smooth=True
        for i in f.loop_indices:
            row,col=divmod(mesh.loops[i].vertex_index,around)
            if col==0 and j%around==around-1:col=around
            uv[i].uv=finish.uv('tether',row/(rows-1),col/around)


def fittings(p):
    g=p.g
    def ferrule(name,x,y,profile,materials,finish_ids):
        a,b,k=turned(profile)
        b.append(list(range(len(a)-profile[-1][0],len(a))))
        obj=g.mesh_part(p.root,name,(x,y,0),a,b,materials[0])
        mesh=obj.data
        if mesh.polygons[0].normal.x<0:mesh.flip_normals()
        for mat in materials[1:]:
            mesh.materials.append(mat)
        normals=[]
        for j,face in enumerate(mesh.polygons):
            section=sum(j>=m for m in k)
            face.material_index=finish_ids[section]
            face.use_smooth=True
            for index in face.vertices:
                pos=a[index]
                n=face.normal
                if section<len(profile)-1 and profile[section][0]>6:
                    x0,z0=profile[section][1:]
                    x1,z1=profile[section+1][1:]
                    radial=Vector((pos.x,pos.y,0)).normalized()
                    n=radial*(z1-z0)+Vector((0,0,x0-x1))
                normals.append(n.normalized())
        mesh.normals_split_custom_set(normals)
        p.seat(x,y,profile[0][1])
    ferrule('Centre fitting',-4.4,9.99,
        [(16,8.88,0),(16,8.36,1.82),(12,6.8,2.13),(12,6.38,5.2),
         (12,3.94,7.76),(12,3.83,15.37),(12,3.25,16.05)],
        (g.CAP,g.DARK,g.NICKEL),[0,1,0,0,1,2,1])
    ferrule('Oxygen union',57.7,15.67,
        [(6,8.43,0),(6,8.43,4.01),(12,5.66,5.51),(12,5.66,13.7),
         (16,7.12,14.62),(16,6.96,17.62),(16,6.54,18.71),(12,4.96,19.85),
         (10,2.86,19.85),(10,2.63,23.97),(10,2.02,24.54)],
        (g.DARK,g.STEEL,g.GRAPHITE),[0,2,1,0,2,1,2,2,0,1,2])
    ferrule('Chain anchor',46.6,35.1,
        [(8,3.04,0),(8,2.93,1.2),(8,1.36,2.84)],
        (g.DARK,g.NICKEL),[0,1,0])
    tether(p)
    for x,y in ((-24.73,-36.98),(24.69,-37.15),(-4.7,23.17)):
        p.seat(x,y,3.04)
        g.turn(p.root,'Dzus',(x,y,0),[(2.92,0),(2.82,.68),(2.71,1.19)],
               g.INK,deck.twist(51+3*x),12,tile=p.atlas.slot)


def blinker(p):
    g=p.g
    x,y=-42,11
    flow=deck.bind(g.pivot('Flow blinker',p.root,(x,y,0)),'oxygen_flow_indicator',
                   'indicator_lamp','z',0,'0.0,1.0','silent_lamp')
    p.label('FLOW',-24.75,4.18,3.18)
    shutter=g.plain('Flow shutter',(.001,.001,.0015),.76,.95)
    shutter['ocs_lens_rgb']=[.92,.94,.90]
    def stadium(r,z):
        return [(s*(4.92+r*cos(a)),s*r*sin(a),z) for s in (1,-1)
                for a in np.linspace(-tau/4,tau/4,8)]
    edges=stadium(6.23,-.08)+stadium(5.72,2.41)+stadium(4.92,2.74)+stadium(4.61,.41)
    faces=g.strip_faces(16,4)[:-2]+[list(range(48,64))]
    case=g.mesh_part(flow,'Flow window',(0,0,0),edges,faces,g.DARK)
    m=case.data
    if m.polygons[-1].normal.z<0:m.flip_normals()
    m.materials.append(shutter)
    m.polygons[-1].material_index=1
    for face in m.polygons:
        face.use_smooth=len(face.vertices)==4
    d=np.hypot(np.maximum(abs(p.t.x-x)-4.92,0),p.t.z-y)-6.23
    p.t.ao*=1-.79*np.exp(-np.maximum(d,0)/1.53)


def blade(p,point,width,thickness,length,mat,role,tip):
    """Compound lever and trunnion. Taper the stem above the drum,
    then roll each of the four edges into a slightly wider finger pad.
    """
    r=deck.ROCKER_RADIUS
    g=p.g
    w=width/2
    edge=.49
    shoulder=thickness/2+3.77
    a=acos(shoulder/(r+3.77))
    rise=(r+3.77)*sin(a)
    line=length-3.41
    def outline(d):
        path=[((r-d)*cos(t),(r-d)*sin(t)) for t in
              (radians(-8),*np.linspace(radians(7),a,6))]
        path.extend((shoulder-(3.77+d)*cos(t),rise-(3.77+d)*sin(t))
                    for t in (a*.52,0))
        path.extend(((.45*thickness-d,line-2.5),(.5*thickness-d,line),
                     (.505*thickness-d,length-.96),(.408*thickness-.68*d,length-.235-.4*d),
                     (.31*thickness,length-d)))
        return path+[(-y,z) for y,z in reversed(path)]
    vertices=[]
    for side,d in ((-1,edge),(-1,0),(1,0),(1,edge)):
        for y,z in outline(d):
            wt=np.interp(z,(11.,rise,line-2.5,line,length),(1.,.89,.84,1.02,1.05))
            vertices.append(Vector((side*(w*wt-edge+d),y,z)))
    n=len(outline(0))
    faces=g.strip_faces(n,4)
    for cheek in faces[-2:]:
        i=next(j for j,q in enumerate(cheek) if vertices[q].z>line-.02)
        faces.append(cheek[i:-i])
        del cheek[i+1:-i-1]
    piece=g.mesh_part(p.root,'Pressure lever',(*point,-deck.ROCKER_INSET),vertices,faces,mat)
    mesh=piece.data
    mesh.materials.append(tip)
    # On the red and green levers the original moulding has a pale end.
    # Keep a quieter, polished ivory edge on the white moulding.
    normals=[]
    for f in mesh.polygons:
        f.use_smooth=True
        if all(vertices[k].z>line-.02 for k in f.vertices):f.material_index=1
        for j in f.vertices:
            row,k=divmod(j,n)
            left,right=vertices[n*row+(k-1)%n],vertices[n*row+(k+1)%n]
            ny,nz=right.z-left.z,left.y-right.y
            axis=Vector((0,ny,nz)).normalized()
            if abs(f.normal.x)>.98:
                axis=f.normal
            else:
                axis.x=(-1,1)[row>=2]*(1.97 if row in (0,3) else .12)
                if axis.dot(f.normal)<.28:axis=f.normal
            normals.append(axis.normalized())
    mesh.normals_split_custom_set(normals)
    three=role=='emergency'
    deck.bind(piece,'oxygen_'+role+'_lever','toggle_3pos' if three else 'toggle_2pos','x',
              44. if three else 36.,'0.0,0.5,1.0' if three else '0.0,1.0','bat_toggle_snap')
    piece['ocs_legend']={'supply':'OFF,ON','emergency':'EMERGENCY,NORMAL,TEST MASK',
                         'diluter':'NORMAL OXYGEN,100% OXYGEN'}[role]
    if role=='diluter':piece['ocs_rest']=1.


def panel(p,console):
    g=p.g
    p.label('OXYGEN REGULATOR',-31.3,35.87,3.91)
    p.label('PRESSURE DEMAND',-31.5,29.16,2.81)
    p.gauge(29.25,18.65,18,'PSI')
    blinker(p)
    fittings(p)
    ivory=g.plain('Ivory tip',(.827,.801,.756),.29,.008)
    green=g.plain('Oxygen supply green',(.008,.079,.063),.32,.05)
    levers=(((-56.6,-19),8.55,4.9,28.3,g.RED,'emergency'),
            ((-14.56,-25.37),8.9,5.3,30.2,g.BONE,'diluter'),
            ((53,-19),9.2,6.1,29.4,green,'supply'))
    deck.rocker_wells(p,console,[(xy,w) for xy,w,*_ in levers])
    for args in levers:blade(p,*args,ivory)
    for y,word in ((-15.68,'EMERGENCY'),(-22.38,'NORMAL'),(-30,'TEST')):
        p.ring(-45.4,y,.39,.8)
        p.label(word,-43.13+len(word)*1.32,y,2.75)
    p.label('MASK',-37.85,-34.18,2.75)
    p.label('100',12.08,-13.32,2.92)
    p.line(16.69,-14.81,18.98,-11.87,.43)
    p.ring(16.87,-12.40,.45,.41)
    p.ring(18.85,-14.26,.45,.41)
    p.label('OXYGEN',14.01,-17.36,2.69)
    for word,level in (('NORMAL',-30.),('OXYGEN',-34.11)):
        p.label(word,12.84,level,2.69)
    p.label('ON',40,-8,3)
    p.label('OFF',40,-30,3)
    p.label('SUPPLY',30.67,-21.63,2.98)
    for x in (3.59,40.):
        p.line(x,-18.2,x,-24.88,.56)
        for s in (-1,1):
            tip,start=-21.56+5.96*s,-21.56+2.8*s
            p.line(x-1.36,start,x+1.36,start,.61)
            for dx in (-1.36,1.36):p.line(x+dx,start,x,tip,.61)
    p.finish()
