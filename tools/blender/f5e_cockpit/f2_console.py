"""Tandem F-2 console carriers and stowage. Figs 1-7/8 and 1-25/26.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

The eye and throttle casting datums, the console top through the reference
section and the MS25212 pitch are fixed. The installed lengths, riser,
rakes and corners are inferred to meet the two lower vertical panels.
All lengths below are in local millimetres. Local +Y points forward.
"""
from math import cos, sin, radians, tan

import bmesh
from mathutils import Matrix, Vector
import numpy as np

from ocs_mil_std.panels import ms25212_panel_dimensions_mm
from ocs_mil_std.typography import draw_ms33558_text
from . import fasteners
from . import (CONSOLE_TOP_Z_M, CONSOLE_RAIL_WIDTH_M, DESIGN_EYE_REAR_M,
               THROTTLE_QUADRANT_ORIGIN_M)

MM = .001
PITCH = 9.525
STAR = radians(8.5)
PORT = radians(15.25)
ADDED = 16
RAIL = CONSOLE_TOP_Z_M/MM
WIDTH = CONSOLE_RAIL_WIDTH_M/MM
FACE = RAIL+4.6
BREAK = THROTTLE_QUADRANT_ORIGIN_M[1]/MM-12*PITCH
STOW = 21
POWER = 23
STBD_END = 685.275
AFT = -343.425


def roll(angle):
    return Matrix.Rotation(-angle,3,'X')


def forward(u,depth=0):
    return (BREAK+u*cos(PORT)+depth*sin(PORT),
            FACE-u*sin(PORT)+depth*cos(PORT))


def grade(y):
    """Elevation of the two angled console faces at a given station."""
    return FACE-max(0,y-BREAK)*tan(PORT), RAIL+(FACE-RAIL)/cos(STAR)-y*tan(STAR)


def instal_starboard(scene,blank):
    """Tilt the entire rail once, with the working wells, levers and
    pressure gauge in place. The upper surface of its rim goes through
    Y = 0, Z = -515 relative to each design eye. All X offsets survive.
    """
    root=scene.objects
    both=('Console_right','Oxygen regulator','Caution lights','Lighting',
          'Map case','Right breakers')
    front=(*both,'IFF SIF','Compass','Transfer')
    aft=('Rear_Console_right','Rear_Oxygen regulator','Rear_Caution lights',
         'Rear_Lighting','Rear_Map case','Rear_Right breakers',blank)
    r=roll(STAR)
    for names,datum in ((front,Vector()),(aft,Vector(DESIGN_EYE_REAR_M))):
        hinge=datum+Vector((0,0,CONSOLE_TOP_Z_M))
        for name in names:
            obj=root[name]
            assert not obj.parent,name
            obj.location = hinge+r@(obj.location-hinge)
            obj.rotation_euler = (r@obj.rotation_euler.to_matrix()).to_euler()


def mitre(plate,front):
    """Bisect the planar joint under the two opposing acrylic bevels."""
    mesh=plate.data
    half=max(abs(v.co.y) for v in mesh.vertices)
    for v in mesh.vertices:
        if abs(v.co.y-front*half)<1.e-7:
            v.co.y -= front*((.0055-v.co.z)*tan(PORT/2)+.00006)
    mesh.update()


def port_carrier(g,base):
    """Sweep the pressed channel and both continuous rail returns.
    Each corner has a true mitre through the shared bend. The edge rail
    and the mounting tray meet at the inner shoulder of the rim.
    """
    half=WIDTH/2
    side=[(half-12,-80.6),(half,-61.6),(half,-39.1),
          (half+.8,-39.1),(half+.8,-24.1),(half,-24.1),
          (half,-14.6),(half+1.45,-13.6),(half+1.45,-5.6),
          (half+.91,-4.6),(half+.06,-4.6),(half+.06,-7.1)]
    shape=side+[(-x,d) for x,d in side[::-1]]
    points=[]
    for x,d in shape:
        points.append((x,AFT,FACE+d))
    for x,d in shape:
        points.append((x,BREAK+d*tan(PORT/2),FACE+d))
    for x,d in shape:
        points.append((x,*forward((POWER+STOW)*PITCH,d)))
    n=len(shape)
    obj=g.mesh_part(base,'Pressed rail',g.ZERO,points,g.strip_faces(n,3),g.TUB)
    obj.data.materials.append(g.DARK)
    for f in list(obj.data.polygons)[:n*2]:
        if f.index%n in (6,7,8,9,10,n-8,n-9,n-10,n-11,n-12):
            f.material_index=1
    return obj


def tray_height(y):
    return -75.4-(y+12*PITCH)*tan(PORT)


def mount_power(g,root,w,length,studs):
    """Keep both J85 pivots fixed. Form the tray under the rolling drum."""
    r=roll(PORT)
    aft=Vector((0,-12*PITCH,-75.4))
    top=length/2
    plate=g.build_mil_dtl_7788_lightplate('Quadrant mounting tray',w,length,
        tuple((aft+r@Vector((0,top,-5.5)))*MM),face_material=g.SATIN,
        backplate_material=g.TUB,parent=root)
    plate.rotation_euler.x=-PORT
    mitre(plate,-1)
    g.project(plate)
    for x,y in studs[:4]:
        g.screw(root,aft+r@Vector((x,y+top,0)),r,angle=x+y,r=3.35)
    for fore in (False,True):
        for x in (-27,9,51):
            g.screw(root,aft+r@Vector((x,length-5.34 if fore else 10.8,0)),
                    r,angle=22*x,r=3.2)


def gate_riser(g,root):
    """Carry the outboard flap box to the pitched MS25212 tray.
    The sector, lever and bearing positions are unchanged.
    Keep the fastening strip behind the gate. In front of the bearings
    roll the return into a low mounting shoe (owner 03 and 06).
    """
    import bpy
    shoe=tray_height(75)+5.4
    profile=[(-99,-75.4),(-68,-75.4),(75,shoe),(75,tray_height(75)),(-99,tray_height(-99))]
    g.plate(root,'Flap base',(-53.45,0,0),profile,31.1,g.TUB,basis=g.SIDE)
    # Reuse the installed P-02 controls, placard, shutter and foot. Only
    # the outer housing depends on the height of the F-2 carrier.
    old,=[o for o in root.children if o.name.split('.')[0]=='Flap housing']
    bpy.data.objects.remove(old,do_unlink=True)
    angles=np.linspace(0.,np.pi/2,12)
    # Give the front wall a small draw angle. A vertical tangent here
    # makes the last strip of the bend read as a second upright lip.
    nose=[(8+57*sin(a)+10*(1-cos(a)),shoe+(-20.5-shoe)*cos(a)) for a in angles]
    # Increase the backing under the aft rim of each seated sleeve.
    section=[(-99,-72.2),(-67.6,-19),*nose,(-68,-75.4),(-68,-72.2)]
    # Outboard flange against the legend at x=-69.65. The other
    # cheek stays at -35.7, clear of the quadrant. Machine the two
    # inner lands level with the 4.02 mm trunnion ends.
    body=g.plate(root,'Flap housing',(-52.675,0,0),section,33.95,g.SATIN,basis=g.SIDE)
    slot=g.block(root,'Flap pocket',(-49.5,-77,-42.5),(8.04,66,41),g.VOID)
    cut=body.modifiers.new('Paddle clearance','BOOLEAN')
    cut.operation='DIFFERENCE'
    cut.material_mode='TRANSFER'
    cut.object=slot
    bpy.context.view_layer.objects.active=body
    bpy.ops.object.modifier_apply(modifier=cut.name)
    bpy.data.objects.remove(slot,do_unlink=True)
    rim=body.modifiers.new('Formed rim','BEVEL')
    rim.width=.38*MM
    rim.segments=2
    rim.limit_method='ANGLE'
    rim.angle_limit=radians(20)
    bpy.ops.object.modifier_apply(modifier=rim.name)
    for face in body.data.polygons:
        if face.center.y>.006 and face.normal.z>0 and abs(face.normal.x)<.005:
            face.use_smooth=True
    body.data.uv_layers.remove(body.data.uv_layers.active)
    g.project(body)


def stowage(g,atlas,x):
    """Inert loose-items lid. Hinge outboard, sprung hasp at the aisle.
    The long return underneath the fuel shutoffs is part of the same lid
    support. The old blank tray and inspection well are absent.
    """
    w,h,studs=ms25212_panel_dimensions_mm(STOW)
    y,z=forward((POWER+.5*STOW)*PITCH)
    body=g.pivot('Forward stowage',None,(x,y,z))
    body.rotation_euler.x=-PORT
    plate=g.build_mil_dtl_7788_lightplate('Box mounting pan',w,h,(0,0,-.0055),
          face_material=g.TUB,backplate_material=g.TUB,parent=body)
    g.project(plate)
    for u,v in fasteners.occupied(g,STOW,studs):
        g.turn(body,'Dzus',(u,v,0),[(4.75,0),(4.72,1.15)],g.STEEL,
               Matrix.Rotation(radians(7*u-3*v),3,'Z'))
        ring=[(r*cos(g.tau*j/10),r*sin(g.tau*j/10),height)
              for r,height in ((5.06,-.33),(4.74,0)) for j in range(10)]
        g.mesh_part(body,'Box ferrule',(u,v,0),ring,g.strip_faces(10,2)[:-2],g.DARK)
        fasteners.edge(g,body,u,v,w,h,10.12)
    # A thin continuous rolled margin, two shallow pressings and the
    # transverse marking. Owner 04 for the proportions and latch finish.
    mid=-17.45
    t=atlas.tile('left',108.,123.,(119,124,123))
    d=np.maximum(abs(t.x)-52.04,abs(t.z)-59.52)
    t.relief_cut(abs(d)-.31,.23,.5)
    t.ao*=np.clip(.84-.1*d,.49,1.)
    for s in (-1,1):
        # The lands flatten below the stencil in the centre.
        span=np.maximum(np.abs(t.x+2.25)-29.57,0)
        lines=np.hypot(span,t.z-s*28.16)
        height=1.-np.minimum(1.,lines/5.62)**2
        ramp=np.clip((abs(t.x+1.56)-11.3)/4.,0.,1.)
        t.relief+=1.56*height**2*ramp
        t.ao*=1.-.2*np.maximum(0,1-abs(lines-5.)/1.5)*ramp
    strip=np.maximum(abs(t.x+1.56)-9.8,abs(t.z)-33.9)
    t.color[strip<0]=(191,190,175)
    t.relief+=.13*np.clip(-strip,0,1)
    for dx,word in ((-5.27,'LOOSE ITEMS'),(2.14,'STOWAGE BOX')):
        draw_ms33558_text(np.rot90(t.mask,-1),np.rot90(t.z,-1),-np.rot90(t.x,-1),
                          word,0,-dx,4.91,t.density,t.height,t.width,.93)
    for q in (-47.22,0,47.22):
        t.seat(-46.46,q,2.4)
    t.bake(ink=(26,29,31),grain=.54)

    def outline(a,b):
        return [(s*(a-i),r*(b-j)) for s,r,d in
                ((1,-1,0),(1,1,1),(-1,1,0),(-1,-1,1))
                for i,j in (((2,0),(0,2)) if d==0 else ((0,2),(2,0)))]
    rings=[(54.6,62.3,0),(54.3,61.97,.92),(54.,61.5,1.12),
           (54.,61.5,2.77),(53.54,61.04,3.18)]
    coords=[(u,v,h) for a,b,h in rings for u,v in outline(a,b)]
    def uv(f,v):
        return t.uv(v.x,v.y) if f.normal.z>.999 else None
    obj=g.mesh_part(body,'Lid',(0,mid,0),coords,
                    g.strip_faces(8,len(rings))[:-2]+[list(range(32,40))],g.TUB,uv=uv)
    mesh=obj.data
    if mesh.polygons[-1].normal.z<0:
        mesh.flip_normals()
    mesh.materials.append(g.INK)
    atlas.passive.append((obj,1))
    mesh.materials.append(g.DARK)
    mesh.polygons[-1].material_index=1
    for f in mesh.polygons[:16]:
        f.material_index=2
    for q in (-47.22,0,47.22):
        g.screw(body,(-46.46,mid+q,3.18),angle=q,r=2.4)

    # Model the fixed hinge barrel once. The alternate knuckles share
    # its outer roll. The lower and inner tangents meet leaf and lid.
    g.block(body,'Piano hinge leaf',(-57.1,mid,.285),(4.96,117.,.57),g.TUB)
    spans=[(1.27,59.4),(1.27,58.8),(2.10,58.8)]
    spans.extend((2.10,41.99-j*16.796) for j in range(7))
    spans.extend(((1.27,-58.786),(1.27,-59.4)))
    barrel=g.turn(body,'Knuckles',(-56.10,mid,2.67),spans,g.STEEL,g.FRONT,12)
    barrel.data.materials.append(g.TUB)
    for f in barrel.data.polygons:
        row=f.index//12
        if 2<=row<9 and not row%2:
            f.material_index=1
        if row not in (0,2,3,4,5,6,7,8,10):
            f.use_smooth=False
    # Shoulder, pivot, over-centre claw and folded keeper on the pan.
    g.block(body,'Catch base',(38.3,mid,3.96),(21.8,33.1,1.56),g.DARK,.59)
    for s in (-1,1):
        g.turn(body,'Cap',(39.55,mid+11.42*s,7.86),
               [(2.04,0),(1.97,.8)],g.STEEL,g.FRONT@Matrix.Rotation(radians(180 if s>0 else 0),3,'X'),10)
    g.block(body,'Keeper',(57.2,mid,2.32),(5.1,17.8,4.64),g.GRAPHITE,.46)
    profile=[(34,4.74),(40.8,4.74),(47.2,7.85),(54.2,7.85),(54.7,4.64),
             (59.6,4.64),(59.6,6.19),(56.53,6.19),(55.8,9.77),(47.2,9.77),
             (41.93,14.51),(38.14,14.51),(38.14,10.68)]
    # Form in XZ, depth towards the seat. Barrel projects at both ends.
    g.plate(body,'Folded catch',(0,mid,0),profile,22.84,g.NICKEL,.41,g.FRONT)
    for v in (-11.26,11.26):
        g.screw(body,(30.84,mid+v,4.74),r=1.95)
    return body


def stock(p,units):
    """Use separate full-density non-repeating zones for both end
    pressings and the stencil. Only the parallel, unlettered straight
    runs between these zones reuse a neutral portion of the same sheet.
    """
    p.stock=(20 if units==32 else 26)*PITCH
    extra=(p.h-p.stock)*.5
    count=9 if units==32 else 3
    p.extend=(63.05,extra/count,count)
    return p.stock


def press_chart(p):
    """Split the large flat face only. Keep UV directions continuous
    and never rescale the engraved letters, rivet seats or corner radii.
    """
    a,step,count = p.extend
    mesh=p.face.data
    bm=bmesh.new()
    bm.from_mesh(mesh)
    f,=[f for f in bm.faces if f.material_index==3]
    outer=list(f.verts)
    left,right=sorted(outer,key=lambda v:v.co.x)[:2],sorted(outer,key=lambda v:v.co.x)[2:]
    left.sort(key=lambda v:v.co.y)
    right.sort(key=lambda v:v.co.y)
    bm.faces.remove(f)
    cuts=[s*(a+i*step) for s in (-1,1) for i in range(count+1)]
    seams=[(left[0],right[0])]
    for y in sorted(cuts):
        ends=[]
        for side in (left,right):
            u,v=side
            pct=(y*MM-u.co.y)/(v.co.y-u.co.y)
            e=bm.edges.get((u,v))
            _,corner=bmesh.utils.edge_split(e,u,pct)
            side[0]=corner
            ends.append(corner)
        seams.append(ends)
    seams.append((left[1],right[1]))
    for (l,r),(a0,b0) in zip(seams,seams[1:]):
        f=bm.faces.new((l,r,b0,a0))
        f.material_index=3
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    def project(face,point):
        if face.material_index!=3:
            return None
        centre=face.center.y/MM
        i=min(count,max(0,int((abs(centre)-a)/step)))
        return p.t.uv(point.x,point.y-(-1 if centre<0 else 1)*step*i)
    p.g.project(p.face,project)


def chart_y(p,y):
    return y if abs(y)<PITCH else y-np.sign(y)*(p.h-p.stock)/2


def ceiling(sign,y):
    if sign>0:
        return RAIL-76/cos(STAR)-y*tan(STAR)
    return min(RAIL-76,FACE-(y-BREAK)*tan(PORT)-80.6/cos(PORT))


def frames(shell,sign):
    """Support the carrier continuously under the long, sloped runs.
    Each removable access skin sits between its own two uprights.
    """
    from .tub_canopy_pedals import cover, flush_head, GRAY, TRIM
    inner=355-WIDTH/2
    web=inner+5.5
    end=654 if sign<0 else 662
    stations=[-211.5,end]
    if sign<0:
        stations.insert(1,BREAK-80.6*tan(PORT/2))
    shell.group='console seat'
    sections=[]
    for y in stations:
        z=ceiling(sign,y)
        sections.append([(sign*x,y,h) for x,h in (
            (web,-839),(web,z),(inner+13,z),(413,z),(413,-744),
            (inner+14,-744),(inner+14,-839))])
    shell.loft(sections,GRAY,buried=(3,))
    shell.group='console flange'
    shell.loft([[(sign*(inner+u),y,ceiling(sign,y)+d)
                 for u,d in ((0,0),(5.5,0),(5.5,4.5),(1,4.5),(0,3.5))]
                for y in stations],TRIM)
    shell.group='fixed'
    shell.block((sign*286,(end-211.5)/2,-848),(22,end+211.5,18),GRAY,3,2)
    for y,z,h in ((-78,-714,170),(155,-724,164),(392,-748,128)):
        cover(shell,sign,web,y,z,175,h,17)
        if y==392:
            from .f2_air import floor_air
            floor_air(shell,sign,web,y,z)
        for dy in (-73,73):
            for dz in (-h/2+15,h/2-15):
                flush_head(shell,sign,web-1.6,y+dy,z+dz,3.6)
    for y in (-187,38.5,273.5,506):
        profile=[(5.5,-9),(2.5,-9),(1.2,-8.4),(.6,-7),
                 (.6,7),(1.2,8.4),(2.5,9),(5.5,9)]
        shell.group='rib'
        shell.loft([[(sign*(inner+u),y+v,ceiling(sign,y+v) if high else -839)
                     for u,v in profile] for high in (False,True)],
                   GRAY,cap=False,closed=False)
    shell.group='fixed'


def forward_returns(b):
    """Close the front edge directly onto the two lower wing castings."""
    from .tub_canopy_pedals import GRAY, TRIM, SHADOW
    for i,sign in enumerate((-1,1)):
        b.group='console returns'
        # Keep the four aperture backings. Below the horizontal flange
        # continue the liner into a folded channel at the console edge.
        # The liner supplies the horizontal surface along this whole run,
        # including the black lands under the scallops. End the web at
        # x=435. A second top between the flanges would face the opposite
        # way and flash through those lands on double-sided materials.
        start=276 if sign<0 else 0
        for u,v in ((start,527),(527,672)):
            b.loft([[(sign*x,y,z) for x,z in (
                (435,-511),(435,grade(y)[i]-5),(429.7,grade(y)[i]-5),
                (429.7,grade(y)[i]-9),(439,grade(y)[i]-9),(439,-511))]
                for y in (u,v)],GRAY,cap=False,buried=(0,))
        # The vertical board has its own 18 mm step. The metal heel is
        # visible between the last rail station and the mounting studs.
        end=(forward((POWER+STOW)*PITCH)[0] if sign<0 else
             STBD_END*cos(STAR)+(FACE-RAIL)*sin(STAR))
        z=grade(end)[i]
        b.plate(0,sign*282,sign*435,
                [(end,z-1.2),(684,z-1.2),(690,z-7),(690,-707),
                 (end-22,-707),(end-22,z-88)],TRIM)
        b.group='fixed'
