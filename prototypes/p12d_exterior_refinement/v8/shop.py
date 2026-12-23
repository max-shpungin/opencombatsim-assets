# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""P-12d mechanical shop. Coordinates in right, forward, up metres."""
import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Quaternion
from types import SimpleNamespace
from f5e_exterior import F5E
from f5e_exterior.fuselage_empennage import turn, empty, ease, arch_dims
from f5e_exterior.wings_gear_stores import Part
from installation import block, motion
from finish import join

X,Y,Z = (Vector(v) for v in [(1,0,0),(0,1,0),(0,0,1)])
SIDES=((-1,'L'),(1,'R'))


def paint(name,color,rough=.5,metal=.1,alpha=1.):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    bs=mat.node_tree.nodes['Principled BSDF']
    for k,v in [('Base Color',(*color,1)),('Roughness',rough),('Metallic',metal),('Alpha',alpha)]:
        bs.inputs[k].default_value=v
    if alpha<1:
        mat.surface_render_method='BLENDED'
    return mat


def kit(name,parent='TigerII'):
    return Part(SimpleNamespace(root=bpy.data.objects[parent] if isinstance(parent,str) else parent,
                                mats=bpy.data.materials,frame=F5E),name)


def groups(bm):
    for v in bm.verts:
        v.tag=False
    for v in bm.verts:
        if v.tag:
            continue
        v.tag=True
        vs=[v]
        for u in vs:
            for e in u.link_edges:
                w=e.other_vert(u)
                if not w.tag:
                    w.tag=True
                    vs.append(w)
        lo,hi=[Vector(fn(coord) for coord in zip(*(v.co for v in vs))) for fn in (min,max)]
        yield vs,lo,hi


def omit(obj,predicate):
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    drop=[v for vs,a,b in groups(bm) if predicate(a,b,vs) for v in vs]
    if drop:
        bmesh.ops.delete(bm,geom=drop,context='VERTS')
        bm.to_mesh(obj.data)
        obj.data.update()
    bm.free()
    return len(drop)


def move_parts(obj,name,pivot,predicate,parent=None):
    """Extract whole connected pieces and rebase on their actual bearing."""
    child=bpy.data.objects.new(name,obj.data.copy())
    bpy.context.collection.objects.link(child)
    child.parent=parent or obj.parent
    child.location=pivot
    omit(child,lambda a,b,v:not predicate(a,b,v))
    assert child.data.polygons and omit(obj,predicate),name
    child.data.transform(Matrix.Translation(obj.location-Vector(pivot)))
    return child


def split_sleeve(s,center,axis,radii,stations,n,materials):
    """Closed annular bearing without any metal through the bore."""
    axis=Vector(axis).normalized()
    u=axis.orthogonal().normalized()
    v=axis.cross(u)
    a,b=stations
    inner,outer=radii
    edge=min((outer-inner)*.24,(b-a)*.2)
    profile=[(a,inner),(a,outer-edge),(a+edge,outer),(b-edge,outer),
             (b,outer-edge),(b,inner),(a,inner)]
    turn(s,center,axis,profile,n,materials)


def bolt(s,p,normal,r=.005,mat='Steel'):
    turn(s,p,normal,[(-.002,r),(.0007,r),(.0013,r*.76)],10,mat,'Gunmetal')
    turn(s,p,normal,[(.00131,r*.38),(.00143,r*.34)],6,'Gunmetal','Seal')


def fillet(path,r=.022,n=5):
    """G1 corner rounds for hardlines, retaining both terminal tangents."""
    pts=[Vector(p) for p in path]
    yield pts[0]
    for a,b,c in zip(pts,pts[1:],pts[2:]):
        left,right=a-b,c-b
        q=b+left.normalized()*min(.46*left.length,r)
        t=b+right.normalized()*min(.46*right.length,r)
        for j in range(n+1):
            f=j/n
            yield q.lerp(b,f).lerp(b.lerp(t,f),f)
    yield pts[-1]


def cable(s,path,r,mat,segments=8,radius=.025):
    s.pipe(list(fillet(path,radius)),r,mat,segments)


def eye_plate(s,center,axis,u,dim,radius,thick,mat='Parkerizing',inner='Anodized'):
    """Radiused through-hole plate in local U,V with a rolled edge."""
    axis=Vector(axis).normalized()
    u=Vector(u).normalized()
    v=axis.cross(u)
    rad=[]
    for j in range(32):
        a=math.tau*j/32
        x,y=math.cos(a),math.sin(a)
        m,n=dim
        # rounded rectangle
        rad.append((u*x+v*y,((x/m)**5 if x>0 else (-x/m)**5)+abs(y/n)**5))
    rows=[[s.vertex(center+axis*t+d*(f**(-.2) if value is None else value))
              for d,f in rad] for t,value in ((0,radius+.002),(0,None),(thick,None),
                    (thick,radius+.002),(thick-.001,radius),(.001,radius),(0,radius+.002))]
    s.strips(rows,[mat,mat,mat,inner,inner,inner],loop=True)

def pad(s,centre,size,mat,bevel=.004):
    # Two nested 45-degree bevels consume a pair of chamfer widths
    # at each end of the top face. Keep a land on thin retaining plates.
    block(s,centre,size,mat,min(bevel,.216*min(size[:2])))
