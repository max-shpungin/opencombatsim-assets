"""F-2 release and arresting controls in panel millimetres.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

T.O. 1F-5E-1 pp 1-70 and 1-71 sets the exposed grip travel and operation.
The hidden linkage is undocumented. Here a short retained first draw and
overlapping guide tubes model that travel without an exposed cut or a
through-shaft crossing the instructor's forward pressure return.
"""
from math import sin, cos, pi, asin

from .front_main_panel import BLACK, INK, rotate, F2_FLAP_CENTER, F2_HOOK_X, MAIN_ROW


def chute(panel,rear):
    x,z = (-264,-213) if rear else (-302,-213)
    pivot = (x,z,15)
    pre = 'rear_' if rear else ''
    first = pre+'drag_chute_handle'
    final = pre+'drag_chute_release'
    collar = panel.fixed
    collar.wheel(x,z,[(15.9,0),(15.9,2.6),(12.52,8.2),
                      (11.6,11),(9.6,11)],'grip',20,False)
    collar.wheel(x,z,[(9.6,10.8),(9,14.4),(8.25,15),
                      (5.32,15),(5.32,0)],'oxide',16,False)
    # Inferred return guide on the same plate as the ferrule. It
    # enters the blind centre rod when stowed. The cam is already
    # clear of this pin before the grip starts its quarter turn.
    collar.wheel(x,z,[(1.51,0),(1.51,14.83)],'shadow',10,'front')
    sleeve = panel.control('drag_chute_handle',pivot,'momentary','canopy_latch_heavy',
                            name='DragChute_T_Handle',travel=-12.)
    sleeve.extras.update(ocs_chute_stage=1,ocs_grip_mm=82.55)
    turn = panel.control('drag_chute_twist',pivot,'axis_lever','canopy_latch_heavy',
                         name='DragChute_Cam',span=90.)
    turn.extras.update(ocs_chute_stage=2,ocs_shape_rest=0.,ocs_rest=0.)
    grip = panel.control('drag_chute_release',pivot,'momentary','canopy_latch_heavy',
                         name='DragChute_Release',travel=-82.55)
    grip.extras.update(ocs_chute_stage=3)
    tubes = [sleeve]
    for stage,driver,stroke,end in ((1,first,70.55,turn),(2,final,82.55,grip)):
        for i in range(1,4):
            body = panel.part(f'Chute_Guide_{stage}_{i}',pivot) if i<3 else end
            if body is not grip:
                body.extras.update(ocs_slide_driver=driver,ocs_draw_mm=i*stroke/3)
            tubes.append(body)
    # Thin wall chromated guides, dark concentric seals and polished
    # return lips. Individually rigid parts slide without scaling any UVs.
    for j,p in enumerate(tubes):
        r = 5-.46*j
        a = .5+.13*j
        b = 31.22+.52*j
        if j==6:
            p.wheel(x,z,[(1.89,15.81),(1.89,a),(r,a),(r,37.3)],'steel',16)
        else:
            # The flared end folds straight down into the darker seal.
            # The inside diameter stays constant along its full length.
            p.wheel(x,z,[(r,a),(r,b-.18),(r-.31,b)],'steel',16,False)
            p.wheel(x,z,[(r-.31,b),(r-.31,a)],'oxide',16,False)
    grip.wheel(x,z,[(4.2,35.85),(5.23,36.41),(6.3,37.8),(9.35,40.36)],
               'ivory',16,'front')
    # The molded wings taper into a radial nose, with a broad return
    # under the fingers and the forward crown just above the ink.
    angle = -23.8
    edge = [(0,-10.42),(13,-10.13),(29,-9.47),(39,-8.06),(43.3,-6.44),
            (45.5,-3.99),(46.12,-1.38),(45.68,1.17),(44.01,3.37),
            (40.5,5.42),(32,7.84),(15,10.08),(0,10.82)]
    edge += [(-u,v) for u,v in edge[-2:0:-1]]
    last = None
    for sx,sy,depth in ((.928,.63,37.7),(.989,.917,39.48),(1,1,43.1),
                        (.991,.98,48.9),(.962,.89,51.9)):
        pts = [rotate(u*sx,v*sy,angle) for u,v in edge]
        ring = grip.points((x+u,z+v,depth) for u,v in pts)
        if last is None:
            grip.face(ring[::-1],'white')
        else:
            grip.bridge(last,ring,'white',True)
        last = ring
    grip.face(last,'white')
    for sign,word in ((-1,'DRAG'),(1,'CHUTE')):
        u,v = rotate(25*sign,-.53,angle)
        panel.label(grip,word,x+u,z+v,27.2,9.5,51.98,5.25,INK,BLACK,angle)
    # Carry the shallow finger scallops up the skirt and fade them into
    # the smooth crown. A small land surrounds the axis at the tip.
    last = None
    for r,h,k in ((10.46,51.8,.68),(10.15,54.4,.54),(8.83,57.03,.28),
                  (6.72,59.02,.13),(3.55,60.12,0)):
        ring = grip.points((x+(r-(i%2)*k)*cos(i*pi/14),z+(r-(i%2)*k)*sin(i*pi/14),h)
                           for i in range(28))
        if last is not None:
            grip.bridge(last,ring,'white',True)
        last = ring
    grip.face(last,'white',True)


def rig_chute(root):
    """Parent the two controls and each pair of intermediate guides.

    The ferrule, cam and grip have coincident local axes by construction.
    Only the plain intermediate tubes use the secondary translation input.
    """
    pieces = {o.name.removeprefix('Rear_'):o for o in root.children}
    for j,owner,child in ((1,'DragChute_T_Handle','DragChute_Cam'),
                          (2,'DragChute_Cam','DragChute_Release')):
        for name in (child,f'Chute_Guide_{j}_1',f'Chute_Guide_{j}_2'):
            pieces[name].parent = pieces[owner]
            pieces[name].location = (0,0,0)


def arresting(panel,rear):
    from .annunciators import lens
    x,z = (F2_FLAP_CENTER[0],-356) if rear else (F2_HOOK_X,MAIN_ROW)
    p = panel.part('HookGuard')
    p.block(x,z-4,22,69,0,5,'flat',2)
    for dz in (-34,25):
        panel.screw(x,z+dz,5,2.32)
    # Two curved retaining wings. The near wing rakes away from the
    # inscription. Put the white arc in the face of each wing. A stripe
    # floating 0.05 mm in front can flicker against the underlying crown.
    spans=7
    for sign in (-1,1):
        def arch(w,inside,outside,depth):
            half=asin(w/23.2)
            assert 23.2*(1-cos(half/spans))<.055
            row = []
            for i in range(spans+1):
                a=half*(2*i/spans-1)
                dx=sign*23.2*sin(a)
                inset=23.2*(1-cos(a))
                row.extend([(x+dx,z+sign*(r-inset),depth) for r in (inside,outside)])
            return p.points(row)
        far = 18.8 if sign>0 else 14.45
        bottom = arch(10.65,11.48,18.72,4.93)
        crown = arch(10.51,11.48,16.34,far-.65)
        face = arch(10.17,12.16,15.78,far)
        for a,b in ((bottom,crown),(crown,face)):
            for j in range(0,2*spans,2):
                p.face([a[j],a[j+2],b[j+2],b[j]],'rim',True)
                p.face([a[j+3],a[j+1],b[j+1],b[j+3]],'rim',True)
            p.face([a[1],a[0],b[0],b[1]],'rim')
            p.face([a[-2],a[-1],b[-1],b[-2]],'rim')
        stripe = arch(9.35,13.38,14.44,far)
        for j in range(0,2*spans,2):
            a,b,c,d=face[j:j+4]
            e,f,g,h=stripe[j:j+4]
            p.face([a,c,g,e],'rim')
            p.face([e,g,h,f],'white')
            p.face([f,h,d,b],'rim')
        p.face([face[0],stripe[0],stripe[1],face[1]],'rim')
        p.face([stripe[-2],face[-2],face[-1],stripe[-1]],'rim')
    p.wheel(x,z,[(9.27,5),(9.19,9.37),(8.76,10.15),
                 (7.94,10.15),(7.94,5)],'oxide',20,False)
    btn = panel.button('arresting_hook_btn',(x,z,9),4.,'ArrestingHook_Plunger')
    btn.wheel(x,z,[(7.45,9.25),(7.45,14.21),(7.14,15.41),
                   (6.36,16.01),(4.88,16.01),(4.47,15.65),(4.47,14.68)],'red',24,False)
    # A dark moulded warning filter sits below the lip. Keep the lamp ID
    # and yellow drive independent of the red mechanical retainer.
    mat = panel.m['arresting_hook_btn'] = panel.m['amber'].copy()
    mat.name = 'Hook warning pushlight'
    shader = mat.node_tree.nodes['Principled BSDF'].inputs
    shader['Base Color'].default_value = (.186,.037,.008,1.)
    shader['Roughness'].default_value = .212
    shader['Emission Strength'].default_value = 0
    btn.wheel(x,z,[(4.5,14.55),(4.41,15.02),(3.44,15.32),(2.06,15.43)],
              'arresting_hook_btn',20,'front')
    lens(panel,btn,'yellow',printed=False)
    # Bring the rear legend block out toward the guard. The approach
    # below the instructor flap well is steeper than the pilot's.
    depth=10.51 if rear else 7.64
    p.block(x,z-26.03,20.5,11.22,4.94,depth-.08,'flat',.85,.52)
    panel.label(p,'HOOK|PUSH',x,z-26.03,18.6,10,depth,3.66)


def _shell(g,owner,name,centre,profile,mat,n=20,top=False):
    pts = [(r*cos(2*pi*i/n),r*sin(2*pi*i/n),z) for r,z in profile for i in range(n)]
    faces = g.strip_faces(n,len(profile))
    out = g.mesh_part(owner,name,centre,pts,faces[:-2]+(faces[-1:] if top else []),mat,smooth=True)
    for f in out.data.polygons:
        if abs(f.normal.z)>.91:
            f.use_smooth = False
    return out


def _bar(g,parent,title,origin,rings,tile,angle):
    from .front_consoles_pedestal import twist
    points = [(x,y,z) for row,z in rings for x,y in row]
    n = len(rings[0][0])
    def uv(f,v):
        return tile.uv(v.x,v.y) if f.normal.z>.999 else None
    bar = g.mesh_part(parent,title,origin,points,g.strip_faces(n,len(rings)),g.GOLD,
                      smooth=True,uv=uv)
    bar.data.materials.append(g.INK)
    for f in bar.data.polygons:
        if f.normal.z>.999:
            f.material_index = 1
    bar.rotation_euler = twist(angle).to_euler()


def guided(p,handle,centre,pin,bore,outer,*,n=10):
    """A stationary spring guide running inside a blind sliding shaft.

    Dimensions of the concealed guide are inferred. The pin seats on
    the actual back of the well. The bore floor and the opposite end
    of the sleeve both remain clear of fixed metal at full travel.
    """
    from .switch_hardware import turned
    g=p.g
    r,lo,hi=pin
    _shell(g,p.root,'Spring guide',centre,[(r,lo),(r,hi)],g.STEEL,n=n,top=True)
    inner,end=bore
    pts,faces,ends=turned(((n,inner,end),(n,inner,outer[0][-1]),*outer))
    faces.extend([list(range(n)),list(range(len(pts)-outer[-1][0],len(pts)))])
    part=g.mesh_part(handle,'Guided shank',g.ZERO,pts,faces,g.STEEL,smooth=True)
    for f in part.data.polygons:
        f.use_smooth=f.index<ends[0] or ends[1]<=f.index<ends[-1]


def gear_seat(casting):
    """Counterbore in the exposed portion of the left carrier."""
    from .f2_gear import perforate
    land,=[f for f in casting.data.polygons if f.normal.y<-.999 and len(f.vertices)>5]
    ring=[(-415+3.98*cos(i*pi/6),-11,-34+3.98*sin(i*pi/6)) for i in range(12)]
    perforate(casting,land.index,[ring])


def pedal_adjuster(p,pull,backing,v):
    """Bench-mounted adjustment pull with one continuous barrel.

    A clearance window goes through both layers of the MS lightplate.
    The circular sleeve extends into a blind seat in the pedestal.
    Rear units inherit the same open stock and stop geometry.
    """
    from .f2_gear import perforate,pierced
    g=p.g
    plate=p.face
    # Punch all four surfaces, including the back of the acrylic.
    # The 12 mm pocket stays entirely under the 78 x 22 presswork.
    for z,sign in ((5.5,1),(0,-1),(0,1),(-1.6,-1)):
        land,=[f for f in plate.data.polygons if f.normal.z*sign>.999
               and len(f.vertices)==4 and abs(f.center.z*1000-z)<.001]
        perforate(plate,land.index,[[(x,y-2,z) for x,y in g.rect(12,12)]],axis=2)
    ring=[(5.02*cos(i*pi/6),5.02*sin(i*pi/6)) for i in range(12)]
    land,=[f for f in backing.data.polygons if f.normal.z>.999]
    perforate(backing,land.index,[[(x,y+v,47.9) for x,y in ring]],axis=2)
    def level(w,h,r,z):
        return [(x,y,z) for x,y in [(-w+r,-h),(w-r,-h),(w,-h+r),(w,h-r),
                                     (w-r,h),(-w+r,h),(-w,h-r),(-w,-h+r)]]
    pts=(level(39,11,.78,0)+level(39,11,.86,1.23)+level(38,10,.89,2.2)
         +level(36.5,9,.48,2.2)+level(36.32,8.82,.39,2.5))
    faces=g.strip_faces(8,5)[:-2]
    border=len(faces)-8
    opening=list(range(len(pts),len(pts)+len(ring)))
    pts.extend((x,y,z) for z in (2.5,-9.82) for x,y in ring)
    faces.extend(pierced(pts,list(range(32,40)),[opening],axis=2))
    faces.extend(tuple(j+40 for j in f) for f in g.strip_faces(12,2)[:-2])
    faces.append(list(range(52,64)))
    part=g.mesh_part(p.root,'Pedal pull liner',(0,-2,0),pts,faces,g.DARK)
    if part.data.polygons[-1].normal.z<0:part.data.flip_normals()
    part.data.materials.append(g.VOID)
    for f in part.data.polygons:
        if f.index>=border:f.material_index=1
    guided(p,pull,(0,-2,0),(1.89,-9.82,2.5),(2.33,3.4),
           [(12,4.6,-9),(12,4.6,12),(12,7,15)],n=8)


def alternate(p):
    """Fig 1-19. Returned fingers along the inside of the D bow and a
    fixed stepped yellow boss under the sliding centre post.
    """
    from .front_consoles_pedestal import press,twist
    g = p.g
    # The housing indexes to the exposed casting outboard of the
    # lightplate, 5 mm behind the front of the missile volume plate.
    # The pull axis follows its bearing. There is no seat on the ink.
    x,y,z = -176,21,-5
    _shell(g,p.root,'Release foot',(x,y,z),[(10.8,0),(10.48,2.2),(9.75,2.68)],g.GRAPHITE)
    _shell(g,p.root,'Stepped release mount',(x,y,z),[(9.75,2.68),(9.51,5.55),
        (8.78,6.12),(7.78,6.12),(7.78,9),(7.25,9.4)],g.GOLD)
    from .switch_hardware import turned
    points,faces,steps=turned(((20,7.25,9.4),(16,6.85,10),(12,3.98,10),(12,3.98,-4.41)))
    faces.append(list(range(len(points)-12,len(points))))
    seal=g.mesh_part(p.root,'LG seal',(x,y,z),points,faces,g.DARK)
    if seal.data.polygons[-1].normal.z<0:seal.data.flip_normals()
    for f in seal.data.polygons:
        f.use_smooth=f.index<steps[0] or steps[1]<=f.index<steps[-1]
    release = press(g.pivot('Alternate gear pull',p.root,(x,y,z+10)),
                    'alternate_gear_handle','gear_handle_clunk',10)
    guided(p,release,(x,y,z),(1.62,-4.41,10),(2.04,1.),
           [(12,3.6,-13.57),(12,3.6,7.4)],n=8)
    _shell(g,release,'Flared heel',g.ZERO,[(5.45,4.84),(6.74,7.6),(7.02,8.3)],g.GOLD,16,True)
    # A bowed return in profile on each side, with an open hand clearance
    # underneath the cantilevered land. The two surfaces meet at the root.
    section = [(-16.76,21.62),(-15.6,16.21),(-13.9,12.44),(-11.58,9.84),
               (-7.1,7.65),(-3.94,6.83),(3.94,6.83),(7.1,7.65),(11.58,9.84),
               (13.9,12.44),(15.6,16.21),(16.76,21.62),(13.72,21.62),
               (12.38,16.96),(10.76,13.77),(8.51,11.7),(5.75,10.45),
               (3.68,10.16),(-3.68,10.16),(-5.75,10.45),(-8.51,11.7),
               (-10.76,13.77),(-12.38,16.96),(-13.72,21.62)]
    arch=g.mesh_part(release,'Return bow',g.ZERO,
        [(u,v,w) for u in (-3.71,3.71) for v,w in section],g.strip_faces(len(section),2),
        g.GOLD,smooth=True)
    arch.rotation_euler=twist(-14).to_euler()
    tile=p.atlas.tile('button',35.6,12,(237,174,27),.39)
    for c,dy in zip('LGDOWN',(13.3,8.36,2.45,-2.33,-7.11,-11.89)):
        g.draw_ms33558_text(tile.mask[::-1].T,tile.z[::-1].T,-tile.x[::-1].T,
            c,0,dy,3.54,tile.density,tile.height,tile.width)
    tile.bake(ink=(25,23,18),grain=0)
    original=tile.uv
    tile.uv=lambda u,v:original(-v,u)
    def row(w,h,c):
        return [(-w+c,-h),(w-c,-h),(w,-h+c),(w,h-c),(w-c,h),(-w+c,h),(-w,h-c),(-w,-h+c)]
    _bar(g,release,'LG DOWN',g.ZERO,[(row(5.3,17.43,1.23),20.67),
         (row(6.46,18.56,1.54),22.16),(row(6.35,18.56,1.46),25.69),
         (row(5.83,18.11,1.11),26.76)],tile,-14)


def canopy(p,atlas,x,y,key):
    """T-handle after removal of the external red safety pin. The bowed
    spring seated inside the mouth remains in both cockpits (p 1-121).
    The visible leaves are fixed at their anchors. The hidden detent and
    its elastic deformation are not a second hand-operated control.
    """
    from .front_consoles_pedestal import press
    import numpy as np
    g = p.g
    p.seat(x,y,12.5)
    _shell(g,p.root,'Release socket',(x,y,0),
          [(12.5,0),(12.31,3.1),(10.26,4.8),(8.74,4.8)],g.DARK)
    _shell(g,p.root,'Collet',(x,y,0),
          [(8.74,4.8),(8.57,8.24),(8.28,8.64),(5.67,8.64),(5.67,.1)],g.GRAPHITE)
    # Twin bent spring leaves turn back around the neck, retained by
    # the outer flange. Keep the turned-under tail inside its housing.
    outline = [(10.94,3.43),(10.94,6.27),(9.47,9.21),(6.03,10.18),
               (5.55,9.25),(5.55,8.95),(6.31,9.55),(9.01,8.73),
               (10.31,6.09),(10.31,3.41)]
    for side in (-1,1):
        g.mesh_part(p.root,'Spring retainer',(x,y,0),
          [(u,side*v,w) for u in (-1.65,1.65) for v,w in outline],
          g.strip_faces(len(outline),2),g.NICKEL)
    handle=press(g.pivot('Canopy pull',p.root,(x,y,4.8)),key,'canopy_latch_heavy',9)
    # The hidden concentric spring guide is inferred. Seat its foot on
    # the actual 687 mm backing, 7 mm behind the pierced 680 mm apron.
    # Its tip runs inside a blind bore in the sliding shank. At full
    # pull the guide retains 3.91 mm and the collet retains 5.75 mm.
    guided(p,handle,(x,y,0),(1.94,-7.,6.8),(2.36,3.),
           [(20,5.35,-10.91),(20,5.35,11.95),(20,6.21,14.46),(20,6.21,18.78)])
    # Rounded yellow handle with the warning striped along the rolled
    # edge, outside the letter strokes. Both grips use the same section.
    stripe = atlas.tile('right' if atlas.name=='Instructor' else 'lower',49,18,g.YELLOW,.41)
    slashes=np.mod(stripe.x-.97*stripe.z+3.7,8.2)
    stripe.color[(abs(stripe.z)>2.18)&(slashes<2.34)] = (28,27,25)
    stripe.legend('CANOPY JETTISON',0,0,2.94,.915)
    stripe.bake(ink=(26,22,16),grain=0)
    def row(w,r):
        return [(s*(w-r+r*cos(a)),s*r*sin(a)) for s in (1,-1) for a in np.linspace(-pi/2,pi/2,9)]
    _bar(g,handle,'Jettison crossbar',(0,0,20),[(row(20.7,3.49),-5.04),(row(22.5,5.76),-3.38),
          (row(23.42,6.65),.52),(row(23.33,6.49),3.94),(row(22.83,5.92),5.28)],stripe,-13)
