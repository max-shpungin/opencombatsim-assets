"""Installed AJ5 fasteners and milled edge seats in panel-local millimetres.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from math import cos,sin,tau

import numpy as np
from mathutils import Vector

from . import hardware_finish as finish


def occupied(g,units,studs):
    """Populate real 3/8 inch rail notches. Short plates have one pair
    of fasteners, long panels share a centre support. Clear adjacent
    ends by leaving an unoccupied notch each side of a lightplate seam.
    """
    standard=g.STD['panels_dzus_ms25212']['ms25212_type_i']
    pitch=standard['dzus_vertical_pitch_mm']
    top=studs[0][1]
    assert abs(top-(units*pitch*.5-standard['first_notch_offset_mm']))<.001
    slots=([units//2] if units<=5 else
           [1,units//2,units-2] if units>=12 else [1,units-2])
    return [(x,top-i*pitch) for i in slots for x,_ in studs[:2]]


def edge(g,root,x,y,w,h,diameter):
    """The pressed ear at a console side reaches past the chamfer.
    A folded lip backs the outermost edge of the grommet. Clip each
    ear at the standard shoulder, clear of its neighbours.
    """
    side=1 if x>0 else -1
    r=diameter*.5
    q=w/2-abs(x)-1.95
    if q>=r or abs(y)+r>h/2:
        return
    pts=[(q-.11,-4.98,-.16),(4.62,-3.78,-.16),(r,-1.91,-.16),
         (r,1.91,-.16),(4.62,3.78,-.16),(q-.11,4.98,-.16)]
    verts=[(a*side,b,c) for a,b,c in pts]+[(side*r,-1.91,-5.5),(side*r,1.91,-5.5)]
    g.mesh_part(root,'Grommet tab',(x,y,0),verts,
                [[0,1,2,3,4,5],[2,6,7,3]],g.DARK)


def crown(g,parent,name,center,radius,height,basis):
    """Stamped, countersunk cap with a true central peak. Eliminate the
    old bright vertical wall. Curve the normals to the radius of a
    spherical segment. The pressed groove remains in the +Y map.
    """
    dzus=name=='Dzus' and radius>=4.74
    if dzus:
        d=g.STD['panels_dzus_ms25212']['dzus_stud_aj5']
        assert abs(radius*2-d['head_diameter_mm'])<1.e-6
        height=d['head_crown_height_mm']
        center=(*center[:2],0.)
    # Keep the specified head circle, rise and raised spherical normals.
    # The farthest point of the pressed groove is inside the new rim.
    count=12 if dzus else 10
    # Leave the retaining heads on the moving throttle and wheel
    # controls exactly as built, even through their rigid children.
    support=parent
    while support and 'ocs_control_id' not in support:
        support=support.parent
    if g.tandem and not support:
        count-=2
        assert radius*(1-cos(tau/(2*count)))<.33
    rim=[(cos(tau*i/count),sin(tau*i/count)) for i in range(count)]
    points=[basis@Vector((radius*u,radius*v,0)) for u,v in rim]+[
            basis@Vector((0,0,height))]
    faces=[[(i-1)%count,i,count] for i in range(count)]
    key='aj5' if name=='Dzus' else 'cross'
    def uv(f,pt):
        a,b,_=basis.transposed()@pt
        return finish.uv(key,.5+4.75*a/(radius*12.),.5+4.75*b/(radius*12.))
    obj=g.mesh_part(parent,name,center,points,faces,g.HARDWARE,uv=uv)
    mesh=obj.data
    if mesh.polygons[0].normal.dot(basis.col[2])<0:
        mesh.flip_normals()
    for f in mesh.polygons:
        f.use_smooth=True
    radius_sphere=(radius*radius+height*height)/(2*height)
    origin=(height-radius_sphere)*basis.col[2]
    mesh.normals_split_custom_set_from_vertices([(pt-origin).normalized() for pt in points])
    return obj


def grommet(p,x,y):
    t=p.t
    r=p.g.STD['panels_dzus_ms25212']['dzus_stud_aj5']['grommet_outer_diameter_mm']*.5
    stamp=y
    if hasattr(p,'stock'):
        from .f2_console import chart_y
        stamp=chart_y(p,y)
    p.seat(x,stamp,r)
    dx,dy=t.x-x,t.z-stamp
    area=(abs(dx)<r+.5)&(abs(dy)<r+.5)
    d=np.hypot(dx[area],dy[area])
    sel=(d<r)&(d>4.36)
    t.color[area]=np.where(sel[:,None],(86,91,96),t.color[area])
    t.relief[area]+=.096*np.clip(1.-4.*abs(d-(r-.28)),0.,1.)
    t.ao[area]*=np.where(sel,.92,.98)
    edge(p.g,p.root,x,y,p.w,p.h,2*r)
