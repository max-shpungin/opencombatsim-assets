"""USAF F-2 two-engine power controls.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Fig 1-31 fixes the hand controls and the pilot-only lifts. Fig 1-52
identifies the instructor's unmarked centre. Cast sections, cheek offsets,
radii, gate depths and clearances are original estimates from those plates
and local close-ups 05, 06 and 25. The fore/aft pitch change of the thumb
rail follows the preserved P-02 grip pivot and 8.4 mm stroke.
"""
from math import radians, sin, cos, sqrt, pi, tan
import bpy
import numpy as np
from mathutils import Matrix, Vector
from ocs_loft.subd_cage import loft_station_profiles
from ocs_mil_std.controls import stamp_ocs_control_extras


MM = .001
LIFT = (0,16,39)
SLIDE = Vector((22,-5,65))
TRACK = Matrix.Rotation(radians(-16),3,'X')


def legends(g):
    """Reserve the right-cheek chart at its full 16 samples/mm. The small
    uninterrupted legend well accepts two different neutral inserts.
    """
    t = g.GRIP = g.Tile(960,0,1024,1152,16,g.LIGHT,.405,.09)
    # Cast lip around a contrasting lacquered working face. Leave a
    # narrow silver edge on the brushed insert and clear space under the
    # mic plunger for the lettering which belongs to the FORWARD switch.
    def box(x,z,w,h,r):
        a,b = abs(t.x-x)-w/2+r,abs(t.z-z)-h/2+r
        return np.hypot(np.maximum(a,0),np.maximum(b,0))+np.minimum(np.maximum(a,b),0)-r
    cheeks = np.minimum(box(-5,-7.8,38,34,3.8),box(10.5,-2.8,21.6,26.1,2.4))
    top = np.maximum(np.hypot(t.x+4.2,t.z-15.4)-17.2,9.2-t.z)
    distance = np.minimum(cheeks,top)
    land = np.clip(.5-distance*11,0,1)
    t.color += (np.array([90,96,99])-t.color)*land[...,None]
    t.roughness = .44-.13*land
    t.metal = .07+.08*land
    t.relief_cut(abs(distance)-.16,.14,.26)
    t.color[(distance>.18)&(distance<.39)] = (204,202,189)
    # This hidden allocation supplies the rear neutral without altering
    # the original texel pitch, position, or colour of the remaining ink.
    spare = (t.x>20.8)&(t.z>23)
    t.color[spare] = (90,96,99)
    t.roughness[spare],t.metal[spare] = .31,.15
    for j,ch in enumerate('SPEED'):
        t.legend(ch,-4.2+(j-2)*2.35,30.2-.22*(j-2)**2,2.34)
    t.legend('BRAKE',-4.2,26.35,2.29)
    t.legend('MIC',2.05,5.98,2.23)
    t.legend('SIGHT',16.23,-6.4,1.94)
    t.legend('CAGE',16.23,-9.52,1.94)
    for x,h,name in ((-15.9,-14.5,'AUTO'),(-5,-16.4,'FXD'),(7.24,-19.64,'UP')):
        t.legend(name,x,h,2.36)
    for j,ch in enumerate('FLAPS'):
        t.legend(ch,-5+(j-2)*3.6,-23.1+.49*(j-2)**2,2.35)
    for x,d in ((-15.9,-1),(7.24,1)):
        z = (t.z + (18.35 if d<0 else 22.81))*d
        t.mask[(abs(z)<1.55)&(abs(t.x-x)<(1.55-z)*.55)] = 1
    t.mask[np.hypot(t.x+5,t.z+19.38)<1.06] = 1
    t.seat(12.5,4,5.6)
    rail = np.hypot(np.maximum(abs(t.x+5)-10,0),t.z+3+tan(radians(16))*(t.x+5))
    t.ao *= 1-.31*np.exp(-np.maximum(rail-4,0)/1.22)
    glide=np.clip(1.-np.abs(rail-4.36)/.64,0,1)
    polish=glide*np.clip(1.-((t.x+5)/10.4)**2,0,1)
    t.color+=np.rint(19*polish)[...,None]
    t.roughness-=.021*np.round(4*polish)
    t.metal+=.053*np.round(4*polish)
    brake = np.maximum(abs(t.x+4)-13.1,abs(t.z-17.3)-6.3)
    t.ao *= 1-.42*np.exp(-np.maximum(brake,0)/1.04)
    # The two fine lines point at different controls. Keep them separate
    # from the vertical strokes of I, H and T.
    t.mask[(t.x>5.48)&(t.x<7.31)&(abs(t.z-6.35)<.22)] = 1
    t.mask[(t.x>18.1)&(t.x<20.56)&(abs(t.z+4.06-.61*(t.x-18.1))<.244)] = 1
    t.bake(ink=(241,239,224),grain=.8)
    # Use the empty strip *beside* the gear lamp knurl. The cast
    # saddle sees the pad of the hooked index finger at the pull.
    t=g.SADDLE=g.Tile(1984,592,64,112,2.92,g.LIGHT,.46,.07)
    palm=np.maximum(0.,1-((t.x-.7)/5.7)**2-(t.z/12.)**2)
    t.roughness=.46-.148*palm
    t.color-=np.rint(9*palm)[...,None]
    t.relief-=.018*palm
    t.bake(grain=0.)
    # Two further unused lanes between the old gate and scale carry
    # the outside flange and the four darker slot shoulders. Longitudinal
    # pitch is 2.5/mm. Unfold the narrow edges at higher transverse pitch.
    t=g.RETURN=g.Tile(1600,1152,64,896,2.5,(37,40,43),.51,.055)
    shell=t.x<0
    crest=np.where(shell,-6.,6.)
    d=t.x-crest
    arc=np.clip(1-((t.z+9)/138)**2,0.,1.)
    # Fine burnish on the groove shoulders, narrow rim on the painted
    # outer cheek. Only two short handling marks reach the primer.
    shine=np.clip(1.-abs(d)/np.where(shell,1.56,3.4),0.,1.)*(.48+.47*arc)
    strike=np.clip(1.-((d+.72)/.68)**2-((t.z+38.)/5.5)**2,0.,1.)
    strike+=np.clip(1.-((d+.48)/.84)**2-((t.z-28.)/8.4)**2,0.,1.)
    primer=(.42*strike*shell)[...,None]
    t.color+=np.rint(shine*np.where(shell,91.,46.))[...,None]
    t.color+=(np.array((165,151,88))-t.color)*primer
    t.roughness=.51-.208*shine
    t.metal=.079+.475*shine
    t.bake(grain=0.)


def axial(g,parent,name,profile,a,b,mat,basis=None,smooth=False):
    """Extrude one designed outline, including each crest and return."""
    basis = basis if basis is not None else g.TOP
    verts = [basis @ Vector((u,v,d)) for d in (a,b) for u,v in profile]
    return g.mesh_part(parent,name,g.ZERO,verts,g.strip_faces(len(profile),2),
                       mat,smooth=smooth)


def stations(g,parent,name,rings,mat,cap=True):
    pts = [[Vector(p)*MM for p in row] for row in rings]
    body = loft_station_profiles(name,pts,cap_ends=cap,subd_levels=0,material=mat,parent=parent)
    for f in body.data.polygons:
        f.use_smooth = len(f.vertices)==4
    return g.project(body)


def _stamp(g,owner,name,id,point,kind,axis,angle,sound,rear=False,travel=None):
    node = g.pivot(('Rear_' if rear else '')+name,owner,point)
    stops = '0.0,0.5,1.0' if kind=='toggle_3pos' else '0.0,1.0'
    if id.startswith('front_throttle_'):
        stops = '0.78'
    cid = 'rear_'+id.removeprefix('front_') if rear else id
    stamp_ocs_control_extras(node,cid,kind,int(rear),axis,angle,stops,sound)
    if travel is not None:
        node['ocs_travel_mm'] = travel
    return node


def quadrant(g,root):
    """Roll a continuous drum skin into two working slots.

    At each end, flanges turn down to the mounting tray. Each trough has
    two full-depth returns, a shadow pan and a recessed cross shaft at the
    existing pivot. Only the machined shoulders meet the power levers.
    """
    w,length,studs = g.ms25212_panel_dimensions_mm(23)
    from .f2_console import mount_power, tray_height, gate_riser
    mount_power(g,root,w,length,studs)
    # In a radial section the outside lands are part of the same roll.
    # Start each interval with the material used on its right.
    a,b,c,d,e = g.SATIN,g.DARK,g.RUBBER,g.INK,g.TUB
    profile = [(-35.4,116.1,e),(-34.6,117.8,a)]
    # The two continuous slots are coined into the crown. In 06 and
    # Fig 1-31 a narrow, bright rolled return rises directly from the
    # broad shoulder. Keep its strip width, high point, working depth
    # and full arc, with a single drawn face right up to the inner rim.
    for x in (-10,31):
        profile.extend(((x-9.0,117.8,b),(x-6.45,119.21,b),
                        (x-6.45,89,c),(x+6.45,89,b),(x+6.45,119.21,b),
                        (x+9.0,117.8,a)))
    profile.extend(((45,117.8,d),(70,117.8,a),(72,117.8,e),(72.7,116.1,e)))
    # Fig 1-31 and owner 04. The drum returns to a small lip at EACH
    # end of the inclined tray. The former level arc stranded the nose
    # almost 82 mm above the front end of that tray. Roll a half ellipse
    # relative to its rake, keeping both cross shafts in aircraft space.
    rake = tray_height(0)-tray_height(1)
    half = 91.4
    crown = -4.6
    rise = -6.9-tray_height(crown)
    end = 1.457

    def curve(t):
        y = crown+half*sin(t)
        z = tray_height(y)+rise*cos(t)
        a = g.atan2(rake*half*cos(t)+rise*sin(t),half*cos(t))
        return y,z,a

    def pressed(x,t,r=117.8):
        y,z,a = curve(t)
        depth = r-117.8
        # Turn the pan up under each end bridge. Close the ends on a
        # single transverse plane with a full-width foot under each lip.
        if abs(t)>=end-1.e-6:
            return x,y,z+max(-7.,depth)
        return x,y+depth*sin(a),z+depth*cos(a)

    angles = np.linspace(-end,end,31)
    n = len(profile)
    verts = [pressed(x,t,r) for t in angles for x,r,_ in profile]
    assert min(z-tray_height(y) for x,y,z in verts)>2.
    # Preserve the complete -54 to +53 mm legend strip. Measure its
    # width along the developed skin on either side of the crown.
    distance = np.r_[0., np.cumsum(np.linalg.norm(
        np.diff([pressed(0,t) for t in angles],axis=0),axis=1))]
    distance -= distance[len(angles)//2]
    assert max(abs(distance[8]),abs(distance[21]))<69.
    assert min(abs(distance[8]),abs(distance[21]))>57.
    faces,materials,smooth = [],[],[]
    def put(f,m,s=False):
        faces.append(f)
        materials.append(m)
        smooth.append(s)
    # Only the middle of this flat carries the calibrated scale. The
    # two border lines terminate together on the blank land at each
    # end. Keep all of the ellipse stations, slot sides and shoulders.
    scale,=[i for i,(_,_,m) in enumerate(profile) if m==d]
    assert all(r==117.8 for x,r,m in profile[scale-1:scale+3])
    columns=[]
    for j in range(len(angles)-1):
        for i,(_,_,m) in enumerate(profile[:-1]):
            k=j*n+i
            if scale-1<=i<=scale+1 and not 8<=j<21:
                if i!=scale-1:
                    continue
                lower,upper=k,k+n
                if j==7:
                    for f in ((lower,upper+1,upper),(lower,lower+3,upper+2,upper+1),
                              (lower+3,upper+3,upper+2)):
                        put(f,a,True)
                        columns.append(i)
                elif j==21:
                    for f in ((lower,lower+1,upper),(lower+1,lower+2,upper+3,upper),
                              (lower+2,lower+3,upper+3)):
                        put(f,a,True)
                        columns.append(i)
                else:
                    put((lower,lower+3,upper+3,upper),a,True)
                    columns.append(i)
                continue
            put((k,k+1,k+n+1,k+n),m,profile[i][0]!=profile[i+1][0])
            columns.append(i)
    def heel(x,sign):
        y = curve(sign*end)[0]
        return x,y,tray_height(y)

    for i in (0,n-1):
        x = profile[i][0]
        k = len(verts)
        verts.extend([heel(x,sign) for sign in (1,-1)])
        put([j*n+i for j in range(len(angles))]+[k,k+1],e)
    for j,sign in ((0,-1),(len(angles)-1,1)):
        # The land below the lowest rail pan remains uninterrupted.
        k = len(verts)
        verts.extend([heel(profile[i][0],sign) for i in (n-1,0)])
        put([j*n+i for i in range(n) if i not in (scale,scale+1)]+[k,k+1],b)
    source=sorted({i for face in faces for i in face})
    lookup={q:k for k,q in enumerate(source)}
    compact=[[lookup[i] for i in f] for f in faces]
    shell = g.mesh_part(root,'Rolled quadrant',g.ZERO,[verts[i] for i in source],compact,a)
    bands = [a,b,c,d,e]
    for m in bands[1:]:
        shell.data.materials.append(m)
    for f,m,s in zip(shell.data.polygons,materials,smooth):
        f.material_index = bands.index(m)
        f.use_smooth = s
        if m==d:
            for j in f.loop_indices:
                v = shell.data.vertices[shell.data.loops[j].vertex_index].co / MM
                row = source[shell.data.loops[j].vertex_index]//n
                shell.data.uv_layers.active.data[j].uv = g.SCALE.uv(v.x-57.5,distance[row])
        elif f.index<len(columns):
            # Keep the return, the horizontal paint and the vertical
            # slot walls in separate regions. Don't stretch a wear patch
            # over the exposed side or around the whole circumference.
            i=columns[f.index]
            flank=(i in (0,n-2))
            raised=(abs(profile[i][1]-profile[i+1][1]-1.41)<.001 or
                    abs(profile[i][1]-profile[i+1][1]+1.41)<.001)
            if not (flank or raised):
                continue
            f.material_index=bands.index(d)
            for j in f.loop_indices:
                k=source[shell.data.loops[j].vertex_index]
                row=k//n
                assert abs(distance[row])<172
                u=(-6. if flank else 6.)+(-3.6 if k%n==i else 3.6)
                v=distance[row] if i%2 else -distance[row]
                shell.data.uv_layers.active.data[j].uv=g.RETURN.uv(u,v)
    shell.data.update()
    if shell.data.polygons[0].normal.y>0:
        shell.data.flip_normals()
    # Radius the four pressed lips with a progressively steeper
    # generating normal on the same measured arc as the rest of the case.
    normals=[]
    for f in shell.data.polygons:
        for k in f.vertices:
            if f.index<len(columns) and f.use_smooth:
                k=source[k]
                i=columns[f.index]
                u,p,_=profile[i]
                v,q,_=profile[i+1]
                t=curve(angles[k//n])[2]
                if max(p,q)==119.21:
                    slope=.35 if profile[k%n][1]==117.8 else 1.12
                else:
                    slope=1.
                normals.append(Vector(((p-q)*slope,(v-u)*sin(t),(v-u)*cos(t))).normalized())
            else:
                normals.append(f.normal.copy())
    shell.data.normals_split_custom_set(normals)
    for x in (-10,31):
        g.turn(root,'Cross shaft',(x,0,-22),[(3.05,-6.8),(3.05,6.8)],g.STEEL,g.SIDE,10)
        # Riveted bridge over each return at the ends of the slot.
        for direction in (-1,1):
            t = angles[15+direction*10]
            basis = Matrix.Rotation(-curve(t)[2],3,'X')
            base = Vector(pressed(x,t,118.32))
            g.block(root,'Gate bridge',base,(21.8,9.4,3.22),g.DARK,.7,basis)
            for offset in (-8,8):
                g.screw(root,base+basis@Vector((offset,0,1.59)),basis,x+offset,1.94)
    for angle in (-63,-32,0,32,63):
        g.screw(root,pressed(72.7,radians(angle),105),g.SIDE,angle+14,2.9)
    for sign in (-1,1):
        t = angles[15+sign*8]
        g.screw(root,pressed(57,t,117.55),Matrix.Rotation(-curve(t)[2],3,'X'),sign*38)
    g.flap_gate(root,-99)
    gate_riser(g,root)
    # Capture the two ends of the existing shutter between the walls of
    # its 8.04 mm slot. The mounting faces sit flush with the housing.
    # Each 5.5 mm journal runs clear inside the 5.8 mm bore.
    for s in (-1,1):
        p = [(6.89,4.02*s),(6.89,2.81*s),(5.8,2.81*s),(5.8,4.02*s)]
        g.turn(root,'Flap trunnion',(-49.5,-68,-34),p,g.DARK,g.SIDE,16,True)


def bush(g,part,x,r,n):
    """True through-journal in a cast side. The bearing shares its
    perimeter with both pierced faces. Only the pin is independent.
    """
    from .f2_gear import perforate
    points=[]
    for s in (-1,1):
        poly,=[f for f in part.data.polygons if s*f.normal.x>.9999 and len(f.vertices)>5]
        row=[(s*x,r*cos(i*2*pi/n),r*sin(i*2*pi/n)) for i in range(n)]
        perforate(part,poly.index,[row],0)
        points.extend(row)
    sleeve=g.mesh_part(part.parent,'Journal sleeve',g.ZERO,points,g.strip_faces(n,2)[:-2],
                       g.DARK,smooth=True)
    if sleeve.data.polygons[0].normal.y>0:sleeve.data.flip_normals()


def stem(g,power,side,rear):
    """Separate forked pilot and plain instructor lever spines."""
    lever = _stamp(g,power,'ThrottleLever_'+side.upper(),'front_throttle_'+side,
        (-10 if side=='l' else 31,0,-22),'axis_lever','x',58,'throttle_detent',rear)
    lever['ocs_lift_id'] = 'front_finger_lift_'+side
    lever['ocs_idle_stop'] = .15
    lever['ocs_throw_labels'] = 'OFF,IDLE,MIL,MAX'
    section = [(-6,-5.3),(-2,-7),(3,-7),(7.2,-4.8),(7.2,19),(9.8,29),
               (10.2,41),(6,59),(-9,62),(-13,45),(-10.9,28),(-7,18)]
    shank=g.plate(lever,'Cast shank',g.ZERO,section,9.2,g.CAST,.65,g.SIDE)
    bush(g,shank,4.6,3.52,10)
    # Shoulder reinforcement below the hand and a bright wear land at
    # the forward corner of the lever's passage through the gate.
    axial(g,lever,'Web relief',[(-6.3,22),(4.9,21),(5.9,34),(-7,38)],
          4.45,4.94,g.DARK,g.SIDE)
    for y,z in ((-5,39),(2,48)):
        g.screw(lever,(4.6,y,z),g.SIDE,z,2.55)
    if rear:
        return lever
    for s in (-1,1):
        cheek = [(3,32),(16.8,33),(20.8,35.2),(22.3,39),
                 (20.5,43.1),(16.4,45),(5,47)]
        g.plate(lever,'Fork ear',(s*5.1,0,0),cheek,2.1,g.CAST,.48,g.SIDE)
    g.turn(lever,'Pivot pin',LIFT,[(3.3,-6.65),(3.3,6.65)],g.STEEL,g.SIDE,12)
    g.screw(lever,(6.65,16,39),g.SIDE,36,2.5)
    alias = _stamp(g,lever,'ThrottleFingerLift_'+side.upper(),'front_finger_lift_'+side,
                   LIFT,'axis_lever','x',20,'axis_mechanical',True)
    alias['ocs_alias_of'] = 'front_finger_lift_'+side
    alias['ocs_legend'] = 'Forward cockpit lift'
    lift = _stamp(g,alias,'ThrottleFingerLift_'+side.upper(),'front_finger_lift_'+side,
                  g.ZERO,'axis_lever','x',20,'axis_mechanical')
    lift['ocs_alias_id'] = 'rear_finger_lift_'+side
    lift['ocs_shape_rest'] = lift['ocs_spring_rest'] = 0.
    lift['ocs_spring_from'] = 1.
    # Thumb-side root is a rolled clevis ear on a through pin. The upper
    # face is hollowed to take a fingertip just below the cast barrel.
    blade = [(-4,-2.8),(-1,-4.4),(7,-4),(21,-2.8),(24,-1),
             (22,1.7),(9,2.4),(1,4.33),(-3.4,3.3),(-4.6,.6)]
    arm=axial(g,lift,'Lift cheek',blade,-3.72,3.72,g.NICKEL,g.SIDE)
    bush(g,arm,3.72,3.66,12)
    width = 14.5 if side=='l' else 12
    section = [(15,-1),(16.6,2.25),(19.7,2.8),(24.2,1.81),(28.2,1.3),(31,2.8),
               (32.5,1.35),(32.68,-1.2),(30.4,-2.65),(21,-3.5),(16,-3.1)]
    saddle=stations(g,lift,'Finger saddle',[[(s*width,23+(y-23)*k,z*k-.6*s*s)
              for y,z in section] for s,k in ((-1,.6),(-.93,.94),(-.82,1),(.81,1),(.93,.95),(1,.59))],g.CAST)
    mesh=saddle.data
    mesh.materials.append(g.INK)
    for f in mesh.polygons:
        if abs(f.normal.z)>.72 and f.center.z>MM:
            f.material_index=1
            for j in f.loop_indices:
                v=mesh.vertices[mesh.loops[j].vertex_index].co/MM
                mesh.uv_layers.active.data[j].uv=g.SADDLE.uv(v.y-24.1,v.x)
    assert sum(f.material_index for f in mesh.polygons)>4
    return lever


def left_hand(g,lever,rear):
    # A progressive rear palm radius, a flattened nose and a relieved
    # underside around the post. Fit between the right palm and gate.
    contour = [(-18.55,-20.3),(-20.65,-15.5),(-20,1.4),(-18.5,8.5),
               (-15.3,13.3),(-10.3,16.9),(-4,19),(2.8,19.35),(8.7,18),
               (14,14.9),(18,10.25),(20.35,4.6),(20.54,-8),(19.3,-17.1),
               (16.5,-19.9),(9,-20.8),(-9,-22)]
    course = [(-23,.86),(-22,.965),(-20.5,1),(-11,1.035),(.5,1.03),(11,1),(14.6,.96),(15.5,.88)]
    rings = []
    for x,k in course:
        u = (x+23)/38.5
        rings.append([(x,y*k-1.4*u,82+z*k+.8*u-3.85*sin(pi*u)*max(0,-z/22)**2)
                      for y,z in contour])
    palm=stations(g,lever,'Left palm return',rings,g.CAST)
    from .f2_gear import perforate
    n=16
    end,=[f for f in palm.data.polygons if len(f.vertices)==len(contour)
          and f.center.x<-.0229]
    # Leave a full running land under the rounded nose at maximum
    # press. The tapered portion stays outside the precision sleeve.
    cup=[(x,6.85*cos(i*2*pi/n),82+6.85*sin(i*2*pi/n))
         for x in (-23.,-18.09) for i in range(n)]
    perforate(palm,end.index,[cup[:n]],0)
    socket=g.mesh_part(lever,'Uncage socket',g.ZERO,cup,
                       g.strip_faces(n,2)[:-2]+[list(range(n,2*n))],g.DARK)
    if socket.data.polygons[-1].normal.x>0:socket.data.flip_normals()
    axis = g.SIDE @ Matrix.Rotation(pi,3,'Y')
    g.collar(lever,(-23,0,82),9.4,6.85,2.42,g.NICKEL,axis)
    end = _stamp(g,lever,'ThrottleLeft_MissileUncageSw','missile_uncage_switch',
                 (-23,0,82),'momentary','x',0.,'pushbutton_momentary',rear,1.8)
    g.turn(end,'Uncage cap',g.ZERO,[(6.53,-2.75),(6.53,3.26),(6,4.1),(4.6,4.65)],g.CAP,axis,16)


def right_hand(g,lever,rear):
    """Drawn from the narrow inboard knuckle out to the broad switch cheek."""
    course = [(-20,-2.95,8,.906),(-19.4,-2.92,8.4,.981),(-17.85,-3,10,1),
              (-12,-3.4,18,1.015),(-5.5,-3.8,22.1,1.015),(4.5,-4.1,24,1.01),
              (14,-4.5,26.2,1),(20.2,-4.7,27,1),(21.68,-4.7,27,.99),(22,-4.7,27,.966)]
    contours = []
    for x,c,depth,k in course:
        t = (depth-8)/19
        arch = [(c-18.5*cos(a)-1.15*sin(a),15.1+20.2*sin(a)) for a in np.linspace(0,pi,19)]
        shoulder = c+18.5
        edge = 17+5.6*t
        outline = [(-22-2.95*t,-depth+2.3),(-23-1.5*t,5),*arch,
                   (shoulder,13.3),(shoulder+1.65,12.5),(edge-1.3,12.35),
                   (edge,11.08),(edge,-1.5-t*7),(edge-2,-depth+4),
                   (edge-4,-depth+1),(2,-depth),(-19,-depth)]
        contours.append([(x,y*k,68+z*k) for y,z in outline])
    part = stations(g,lever,'Switch cheek',contours,g.CAST,False)
    n = len(contours[0])
    # The lower neutral marking is a window in the same face, so there
    # is exactly one surface. Map the aft window to the bare upper corner.
    from .f2_gear import pierced
    ring = [(y,z-68) for _,y,z in contours[-1]]
    inset = [(-9.2,-20.56),(-.8,-20.56),(-.8,-13.65),(-9.2,-13.65)]
    socket=[(y-4,z+17.3) for y,z in g.rect(28.9,11.76)]
    points=[(0,y,z) for y,z in ring+inset+socket]
    blank=list(range(n,n+4))
    faces=pierced(points,list(range(n)),[blank,list(range(n+4,n+8))],axis=0)
    faces.append(blank)
    cap = g.mesh_part(lever,'Switch plate',(22,0,68),points,faces,g.INK,
                      uv=lambda f,p:g.GRIP.uv(p.y+31,p.z+46) if rear and f.index==len(faces)-1
                                        else g.GRIP.uv(p.y,p.z))
    if cap.data.polygons[0].normal.x<0:
        cap.data.flip_normals()
    inner = g.mesh_part(lever,'Root of cheek',g.ZERO,contours[0],[list(range(n))],g.CAST)
    if inner.data.polygons[0].normal.x>0:
        inner.data.flip_normals()
    # Confirm the boundary faces out even though the cast shell has
    # another finish and the flat end cheeks have independent UVs.
    if max(part.data.polygons,key=lambda f:f.center.z).normal.z<0:
        part.data.flip_normals()


def chaff(g,lever,rear):
    """Bored boss angled out toward the palm. Press along the actual bore."""
    turn = Matrix.Rotation(radians(-32),3,'Z')
    basis = turn @ g.SIDE
    origin = Vector((-7,-23,68))
    # The rolled lip and the casting share the same bore and seating
    # plane. Extending the barrel into the lip puts two finishes on the
    # same 0.12 mm strip around the moving cap.
    seat,outer,bore = 16.,8.91,6.72
    base = origin+basis.col[2]*seat
    g.turn(lever,'Rear barrel',origin,[(9.62,-5),(10,2),(9.48,14.8),(outer,seat),
                (bore,seat),(bore,13.64)],g.CAST,basis,20)
    g.collar(lever,base,outer,bore,2.22,g.DARK,basis)
    cap = _stamp(g,lever,'ThrottleRight_ChaffFlareBtn','chaff_flare_release_button',
                 base,'momentary','x',0.,'pushbutton_momentary',rear,-1.8)
    cap.rotation_euler.z = radians(-32)
    g.turn(cap,'Ferrule',g.ZERO,[(6.38,-.25),(6.38,3.81),(5.98,4.32)],g.NICKEL,g.SIDE,20)
    # Milled vertical flutes, shortened along each chord of the cap.
    for i in range(-4,5):
        edge = sqrt(5.98**2-(abs(i)*1.24+.38)**2)
        y = i*1.24
        axial(g,cap,'Press rib',[(4.17,y-.5),(5.08,y-.23),(5.08,y+.23),(4.17,y+.5)],
              -edge,edge,g.CAST)


def milled_contact(g,parent,name,profile,frame,mat):
    """Uninterrupted central flute lands with a runout on each shoulder.

    Every tooth keeps its two flanks, eased edges and broad gripping
    plane. Terminate the grooves in the rolled edge before the ends of
    the pad. Each exposed end then carries a shallow scalloped outline.
    """
    from mathutils.bvhtree import BVHTree
    n=len(profile[1])
    cuts=(n-4)//6
    assert cuts in (7,9) and n==6*cuts+4
    points=[Vector(p) for row in profile[1:3] for p in row]
    faces=g.strip_faces(n,2)[:-2]
    transitions=[0,1]+[2+i*3 for i in range(2*cuts)]+[n-3,n-2,n-1]
    for side,end in enumerate((profile[0],profile[3])):
        offset=len(points)
        body=side*n
        for k in transitions:
            p=Vector(end[k])
            if 2<=k<n-3:
                # A cutter travelling out of the end radius leaves a
                # partial trough. Ease it into the next full-depth land.
                j=k+1 if (k-2)%6==0 else k-1
                p.x=.74*p.x+.26*end[j][0]
            points.append(p)
        for i,a in enumerate(transitions):
            b=transitions[(i+1)%len(transitions)] or n
            u,v=offset+i,offset+(i+1)%len(transitions)
            if b-a<=2:
                if b-a==2:
                    faces.append([body+a,body+a+1,u])
                    a+=1
                faces.append([body+a,body+b%n,v,u])
            else:
                assert b-a==3
                faces.extend(([body+a,body+a+1,u],
                              [body+a+1,body+a+2,v,u],
                              [body+a+2,body+b,v]))
        faces.append(list(range(offset,len(points))))
    part=g.mesh_part(parent,name,g.ZERO,points,faces,mat)
    mesh=part.data
    mesh.materials.append(g.GRAPHITE if cuts==9 else g.DARK)
    for f in mesh.polygons:
        f.use_smooth=f.index>=n and len(f.vertices)<=4
        # Only the tiny flats at the top of each flute polish through.
        # Keep a continuous black-oxide fillet and the cutter's runout.
        if 2<=f.index<n-2 and (f.index-2)%6==2:
            f.material_index=1
    mesh.set_sharp_from_angle(angle=.89)
    tris=[t.vertices[:] for t in mesh.loop_triangles]
    surface=BVHTree.FromPolygons(points,tris,all_triangles=True)
    overlaps=[(a,b) for a,b in surface.overlap(surface)
              if a<b and set(tris[a]).isdisjoint(tris[b])]
    assert not overlaps,(name,overlaps[:4])
    for f in mesh.polygons:
        if len(f.vertices)>4:assert abs(f.normal.dot(frame))>.9999
    assert len(tris)==2*len(points)-4


def brake(g,lever,rear):
    """A single corrugated bow on a ribbed rocker, centred on its pin."""
    wall=[(x,y,z) for x,w,h in [(22.,28.9,11.76),(22.83,28.9,11.76),
          (23.07,28.52,11.43),(23.07,28.16,10.58),(19.26,28.16,10.58)]
          for y,z in g.rect(w,h)]
    aperture=g.strip_faces(4,5)[:-2]+[[16,17,18,19]]
    recess=g.mesh_part(lever,'Rocker recess',(0,-4,85.3),wall,aperture,g.DARK)
    if recess.data.polygons[-1].normal.x<0:recess.data.flip_normals()
    pin = Vector((4,-4,85.3))
    rocker = _stamp(g,lever,'speed_brake_switch','speed_brake_switch',pin,
                    'toggle_3pos','y',12,'bat_toggle_snap',rear)
    rocker['ocs_axis_frame'] = 'glTF'
    rocker['ocs_legend'] = 'OUT,OFF,IN'
    if rear:
        rocker['ocs_spring_rest'] = .5
    # Seven broad chisel lands with narrower root flutes. The root is a
    # swept segment seated in the dark recess throughout both throws.
    points = [(17.05,-10.4),(19.85,-11.52)]
    for j in range(7):
        for a,r in ((.02,23.7),(.18,25.43),(.32,25.79),(.67,25.77),(.82,25.43),(.97,23.7)):
            angle = (j+a-3.5)*.136
            points.append((r*cos(angle),r*sin(angle)))
    points += [(19.85,11.52),(17.05,10.4)]
    profile = [[(22+(x-22)*k,y*k,z) for x,y in points]
               for z,k in ((-4.88,.88),(-4.19,1),(4.19,1),(4.88,.88))]
    milled_contact(g,rocker,'Concave brake bow',profile,Vector((0.,0.,1.)),g.CAP)


def slider(g,lever,rear):
    """Two hooked ways retain the wide foot beneath the narrow neck.

    y in this section runs along the oblique slot. The quoted 8.4 mm
    travel is the fore/aft component, so the guide is slightly longer.
    """
    def way(parent,name,offset,profile,width,material):
        points = [offset+TRACK@Vector((x,y,z)) for y in (-width/2,width/2)
                  for x,z in profile]
        g.mesh_part(parent,name,g.ZERO,points,g.strip_faces(len(profile),2),material)
    way(lever,'Slot bed',SLIDE,[(-.45,-4.54),(.49,-4.54),(.49,4.54),(-.45,4.54)],27.36,g.DARK)
    for side in (-1,1):
        lip = [(.18,3.54),(1.91,3.54),(1.91,2.8),(2.37,2.8),
               (2.64,3.15),(2.64,4.06),(2.39,4.31),(.18,4.31)]
        way(lever,'Rolled guide',SLIDE,[(x,z*side) for x,z in lip],27.35,g.STEEL)
    for y in (-13.18,13.18):
        g.block(lever,'Track stop',SLIDE+TRACK@Vector((1.12,y,0)),(1.86,.73,7.1),g.DARK,0,TRACK)
    node = _stamp(g,lever,'flap_thumb_switch','flap_thumb_switch',SLIDE,
                  'toggle_3pos','x',0.,'flap_lever_detent',rear,8.4)
    node['ocs_rail_deg'] = -16.
    node['ocs_legend'] = 'AUTO,Center,UP' if rear else 'AUTO,FXD,UP'
    if rear:
        node['ocs_spring_rest'] = .5
    foot = [(.57,-3.38),(1.74,-3.38),(1.74,-2.61),(3.4,-2.61),(3.4,2.61),
            (1.74,2.61),(1.74,3.38),(.57,3.38)]
    way(node,'Captured slide',Vector(),foot,15.8,g.DARK)
    profile = [(2.94,-7.94),(4.3,-8.06)]
    for i in range(-4,5):
        y = 1.69*i
        x = 9.92-.036*y*y
        profile.extend([(x-1.26,y-.81),(x-.21,y-.53),(x+.13,y-.32),
                        (x+.13,y+.33),(x-.21,y+.57),(x-1.26,y+.78)])
    profile.extend(((4.3,8.06),(2.94,7.94)))
    # The pitched face is deepest at the thumb pad. Roll back the lower
    # flutes, leaving the complete UP and FXD legend at both end stops.
    rings = [[TRACK@Vector((3+(x-3)*k*depth,y*k,z)) for x,y in profile]
             for z,k,depth in ((-4.11,.818,.42),(-3.29,1,.56),(2.95,1,.91),(3.98,.76,.91))]
    milled_contact(g,node,'Fluted thumb contact',rings,TRACK.col[2],g.DARK)


def mic_cage(g,lever,rear):
    g.collar(lever,(22,12.5,72),5.74,4.28,2.5,g.DARK,g.SIDE)
    mic = _stamp(g,lever,'microphone_button','microphone_button',(22,12.5,72),
                 'momentary','x',0.,'pushbutton_momentary',rear,-1.8)
    g.turn(mic,'Microphone cap',g.ZERO,[(4,1.93),(4,5.45),(3.69,5.94),
           (2.7,6.21)],g.CAP,g.SIDE,16)
    # Cast cheeks on either side of the narrower rectangular pushbutton.
    for x in (10.8,19.8):
        axial(g,lever,'Rocker wing',[(18.2,61.7),(26.8,61.7),(28.9,63.7),
              (28.9,74.5),(27.6,76.3),(18.2,77.8)],x-1.1,x+1.1,g.CAST,g.SIDE)
    pin = Vector((15.3,24.5,69))
    face = _stamp(g,lever,'ThrottleRight_SightCageSw','sight_cage_button',pin,
                  'momentary','y',0.,'pushbutton_momentary',rear,-1.8)
    axial(g,face,'Cage key',[(-.01,-6.7),(2.88,-6.7),(5.3,-5.28),(5.95,-1.2),
          (5.59,5.11),(3.12,6.91),(-.01,6.91)],-3.04,3.04,g.CAP,g.SIDE)


def grips(g,power):
    """The two pilot lifts carry aliases of the former instructor IDs.

    Keep the rear lever castings separate while the same original chart
    is active. They attach to the rear tray when the aft decks are fitted.
    """
    for rear in (False,True):
        parent = None if rear else power
        left = stem(g,parent,'l',rear)
        left_hand(g,left,rear)
        right = stem(g,parent,'r',rear)
        right_hand(g,right,rear)
        chaff(g,right,rear)
        brake(g,right,rear)
        slider(g,right,rear)
        mic_cage(g,right,rear)
