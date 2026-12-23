# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Mark locations estimated from the starboard profile of 49. No photo pixels."""
from f5e_exterior.fuselage_empennage import decal, Surface, ART
import math
from shop import paint
from types import SimpleNamespace
import bpy


def outline(m,d,z,w,h,power=.42):
    def f(v):
        return math.copysign(abs(v)**power,v)
    return [(m.frame.y(d)+w*f(math.cos(math.tau*i/20)),z+h*f(math.sin(math.tau*i/20)))
            for i in range(20)]


def subtract(poly,loop):
    # Convex plate in the side projection. Keep the outside of each
    # successive half-plane and discard only their common interior.
    def signed(p,edge):
        (y,z),(u,v)=edge
        return (u-y)*(p.z-z)-(v-z)*(p.y-y)
    cuts=list(zip(loop,loop[1:]+loop[:1]))
    for edge in cuts:
        if max(signed(p,edge) for p in poly)<=0:return [poly]
    kept=[]
    for edge in cuts:
        inside=[]
        out=[]
        for a,b in zip(poly,poly[1:]+poly[:1]):
            l,r=signed(a,edge),signed(b,edge)
            if l<=0:out.append(a)
            if l>=0:inside.append(a)
            if l*r<0:
                q=a.lerp(b,l/(l-r))
                out.append(q)
                inside.append(q)
        if len(out)>2:kept.append(out)
        if len(inside)<3:break
        poly=inside
    return kept


def stencil(m,hull,side):
    # Starboard only is resolved on the Alconbury photograph. Keep the
    # other number ahead of its live vane, both with one stencil size.
    d=3.673 if side>0 else 3.395
    fields=('49',d,1.458,.928,.534,side)
    if side<0:
        decal(m,hull,*fields,offset=.00085)
        return
    # Clip the paint around the static-port surround and one cam lock.
    # Preserve the dark edge of the metal under a grazing light.
    surface=Surface(m,'Stencil')
    decal(SimpleNamespace(frame=m.frame,cards=surface),hull,*fields,offset=.00091)
    loops=[outline(m,3.935,1.31,.07205,.05105),outline(m,3.82,1.692,.0121,.0441,.45)]
    x,y,w,h=ART['49']
    def tex(p):
        return ((x+w*(.5+(p.y-m.frame.y(d))/fields[3]))/2048,
                1-(y+h*(.5-(p.z-fields[2])/fields[4]))/2048)
    for face in surface.faces:
        pieces=[[surface.verts[i] for i in face]]
        for boundary in loops:
            pieces=[f for poly in pieces for f in subtract(poly,boundary)]
        for f in pieces:
            m.cards.face([m.cards.vertex(p,tex(p)) for p in f],'Numbers')
    # Carry the paint over the flush inspection plate and cam escutcheon.
    # Only their painted lands receive ink. The bore and fastening hardware
    # stay bare and stand proud of the print.
    mesh=bpy.data.objects['Fittings'].data
    mesh.calc_loop_triangles()
    selected=[]
    for tr in mesh.loop_triangles:
        if mesh.materials[tr.material_index].name!='Frame':continue
        p=tr.center
        if p.x<0:continue
        if ((abs(p.y-m.frame.y(3.935))<.076 and abs(p.z-1.31)<.054) or
            (abs(p.y-m.frame.y(3.82))<.015 and abs(p.z-1.692)<.048)):
            selected.append(tr)
    assert selected
    patch=SimpleNamespace(data=SimpleNamespace(loop_triangles=selected,vertices=mesh.vertices))
    decal(m,patch,*fields,offset=.00021)


def transfers(m,hull,fin):
    for side in (-1,1):
        stencil(m,hull,side)
        for item in [('E',5.35,1.836,.193,.169),
                     ('PULL',4.534 if side<0 else 5.042,1.565,.108,.112),
                     ('RESCUE',4.786,1.565,.376,.093),('data',4.821,1.694,.366,.093),
                     ('service',9.024,1.52,1.503,.174),('star',10.304,1.515,.636,.301)]:
            decal(m,hull,*item,side,offset=.00085)
        for item in [('USAF',12.698,2.698,.57,.155),('01549',12.698,2.475,.635,.165)]:
            decal(m,fin,*item,side,offset=.00085)
    m.cards.emit()


def finishes(objs):
    air=objs['Airframe'].data
    boot=air.materials.find('Boot')
    assert boot>=0
    air.materials.append(paint('Radome_Laminate',(.0114,.0127,.0161),.396,.021))
    for face in air.polygons:
        if face.material_index==boot and face.center.y>5.53:
            face.material_index=len(air.materials)-1
    for side in 'LR':
        mesh=objs['WingBox_'+side].data
        layer=mesh.uv_layers.active.data
        count=0
        for f in mesh.polygons:
            if mesh.materials[f.material_index].name!='Wing':continue
            pts=[layer[i].uv for i in f.loop_indices]
            height=max(1-v for u,v in pts)*4096
            if side=='R' and f.normal.z>.36 and height<1040:
                # The port walk and the starboard maintenance area have
                # different service patterns. Keep the spar lines coincident.
                for i in f.loop_indices:
                    u,v=layer[i].uv
                    layer[i].uv=(16/4096+u*.50,v-1560/4096)
                continue
            if f.normal.z>=-.36 or height>=1230:continue
            for i in f.loop_indices:
                u,v=layer[i].uv
                layer[i].uv=(12/4096+u*1760/4096,v-2770/4096)
            count+=1
        assert count>20,count
