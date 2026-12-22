# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Source refinements in metric right, forward, up coordinates."""
import math
from types import SimpleNamespace

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import installation
from f5e_exterior import F5E
from f5e_exterior.fuselage_empennage import Surface, turn, arch_dims, ease, HIGH, SKIN
from f5e_exterior.paint import LABEL_ART, SERVICE_LABELS
from f5e_exterior.wing_paint import PANEL_FIELDS, plan
from f5e_exterior.wings_gear_stores import Part, fair_z, door_uv

X, Y, Z = Vector((1,0,0)), Vector((0,1,0)), Vector((0,0,1))


def bleed(s, side, a, b):
    """Recess the two-by-five banks, keeping the outer D return welded."""
    corners = [s.verts[i] for i,_ in (a[-1],a[0],b[0],b[-1])]
    def pt(u,v,drop=0.):
        p = corners[0].lerp(corners[1],v).lerp(corners[3].lerp(corners[2],v),u)
        p.x -= side*drop
        return s.vertex(p,((4030-250*u)/4096,1-(2836+558*v)/4096))
    # Atlas u runs forward to aft. Each stamped bed has a machined land
    # and a short chamfer. The fine punched pattern occupies its own UVs.
    u = [(4030-k)/250 for k in (3986,3901.5,3817)]
    v = [(2884+90*k-2836)/558 for k in range(6)]
    edges = [[pt(u[0],y) for y in v], [pt(x,v[-1]) for x in u],
             [pt(u[-1],y) for y in v[::-1]], [pt(x,v[0]) for x in u[::-1]]]
    border = [pt(0,0),pt(0,1),pt(1,1),pt(1,0)]
    for i,edge in enumerate(edges):
        s.face([border[i],border[(i+1)%4]]+edge[::-1],SKIN,side<0)
    for left,right in zip(u,u[1:]):
        for top,bottom in zip(v,v[1:]):
            def ring(t,z):
                return [pt(x,y,z) for x,y in ((left+t,top+t*.45),(left+t,bottom-t*.45),
                                              (right-t,bottom-t*.45),(right-t,top+t*.45))]
            rows = [ring(0,0),ring(.012,0),ring(.019,.001),ring(.023,.0032)]
            s.strips(rows,[SKIN,"Frame","Titanium"],side<0,True)
            s.face(rows[-1],SKIN,side<0)


def join(target, part):
    """Append detail authored in local coordinates to its original moving mesh."""
    if not part.faces:
        return
    obj = part.emit()
    mesh = target.data
    indices = []
    for mat in obj.data.materials:
        if mat.name not in mesh.materials:
            mesh.materials.append(mat)
        indices.append(mesh.materials.find(mat.name))
    for p in obj.data.polygons:
        p.material_index = indices[p.material_index]
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.from_mesh(obj.data)
    bm.to_mesh(mesh)
    bm.free()
    bpy.data.objects.remove(obj, do_unlink=True)
    mesh.update()


def aft_equipment(objects, model, closure=None):
    # Fig. 1-2, 26 and 27. Locked and flush service state. Take each mounting
    # surface from the actual tessellated keel, including the lateral camber.
    mesh = objects["Airframe"].data
    tree = BVHTree.FromPolygons([v.co for v in mesh.vertices],
                               [t.vertices[:] for t in mesh.loop_triangles], all_triangles=True)

    def foot(x, d, drop):
        hit = tree.ray_cast(F5E.point(x,d,0), Z)[0]
        return hit - Z*drop

    hook = Part(model, "Fittings_Hook")
    pivot = foot(0,10.66,.058)
    jaw = foot(0,12.31,.062)
    axis = (jaw-pivot).normalized()
    span = (jaw-pivot).length
    # Torsion housing, two cheeks and the bushes at the root.
    for side in (-1,1):
        hook.slab([foot(x*side,d,.006) for x,d in
                   ((.039,10.51),(.124,10.51),(.113,10.79),(.057,10.91),(.039,10.91))],
                  Z*.015,"aluminium","dark")
        hook.slab([pivot+X*(side*.053)+Y*f+Z*h for f,h in
                   ((.11,.055),(.03,-.036),(-.019,-.041),(-.126,.054))],
                  X*(side*.024),"grey","rim")
        turn(hook,pivot,X*side,[(.047,.038),(.079,.038),(.081,.03),(.086,.029),(.087,.017),
             (.095,.016)],12,["dark","steel","rim","dark","steel"],"steel")
        for d in (10.55,10.745):
            turn(hook,foot(side*.096,d,.005),-Z,[(0,.009),(.006,.008)],6,"dark","steel")
    hook.rod(pivot-X*.052,pivot+X*.052,.033,"dark",16)
    turn(hook,pivot,axis,[(.005,.031),(.054,.043),(.12,.044),(.132,.04),(.32,.031),
         (.353,.031),(.362,.027),(span-.174,.021),(span-.16,.024),(span-.089,.024),
           (span-.078,.027),(span-(.068 if closure else .012),.026)],20 if closure else 14,
         ["dark","grey","steel","grey","aluminium","dark","grey","steel","rim","dark","steel"],"dark")
    # Uplock and saddle bridge the small gap above the shank.
    lock = pivot.lerp(jaw,.862)
    installation.block(hook,foot(0,7.3405-lock.y,.008),(.146,.14,.028),"dark",.009)
    for side in (-1,1):
        hook.slab([lock+X*side*.023+Y*y+Z*z for y,z in
                   ((-.049,.073),(.044,.073),(.021,-.009),(-.027,-.009))],
                   X*side*.014,"aluminium","steel")
    hook.rod(lock-X*.044,lock+X*.044,.009,"steel",10,caps=True)
    if closure:
        closure.hook_end(hook,jaw,axis,lock)
    else:
        original_jaw(hook,jaw)
    hook.emit()
    starter_door(model,foot)


def original_jaw(hook,jaw):
    # Forged forward-facing throat and broad replaceable wear shoe.
    profile = [(.072,.023),(-.019,.026),(-.052,.011),(-.066,-.021),(-.056,-.053),
               (-.025,-.069),(.039,-.069),(.093,-.048),(.104,-.029),(.041,-.042),
               (.007,-.037),(-.006,-.022),(.004,-.012),(.071,-.019)]
    hook.slab([jaw+Y*y+Z*z-X*.036 for y,z in profile],X*.072,"dark","steel")
    hook.slab([jaw+Y*y+Z*z-X*.04 for y,z in
               ((-.046,-.058),(-.024,-.074),(.043,-.074),(.089,-.052),
                (.066,-.052),(.032,-.064),(-.024,-.064))],X*.08,"steel","rim")
    hook.rod(jaw+Y*.029-X*.041,jaw+Y*.029+X*.041,.011,"rim",10,caps=True)


def starter_door(model,foot):
    door = Part(model,"Fittings_StarterDoor")
    # The starter supply attaches behind a closed door (Fig. 1-81).
    # Follow the local underside through the hinge line and latch.
    def plate(x,d,w,l,drop,finish):
        def ring(shrink,h):
            a,b = w/2-shrink,l/2-shrink
            k = min(a,b)*.14
            return [door.vertex(foot(x+u,d+v,h)) for u,v in
                    ((-a+k,-b),(a-k,-b),(a,-b+k),(a,b-k),(a-k,b),(-a+k,b),(-a,b-k),(-a,-b+k))]
        door.strips([ring(0,-.005),ring(0,drop-.002),ring(.003,drop)],["dark",finish],
                    loop=True,caps=finish)
    plate(-.309,12.042,.276,.482,.0025,"seal")
    plate(-.309,12.042,.27,.476,.0045,"grey")
    plate(-.276,12.118,.117,.138,.006,"rim")
    for d in (11.88,12.04,12.2):
        door.rod(foot(-.437,d-.044,.007),foot(-.437,d+.044,.007),.005,"steel",8,caps=True)
    for d in (11.85,12.225):
        turn(door,foot(-.207,d,.006),-Z,[(0,.012),(.004,.011)],10,"steel","dark")
    door.emit()


def bay_detail(objects, model, joins=None):
    # The fixed dash is seen through both the open and closed hood. Keep
    # the protected coaming, optical centre and three sight rays intact.
    dash = Part(model,"DashTrim")
    eye = Vector(F5E.eye)
    for side in (-1,1):
        p = eye+Vector((side*.071,.685,-.025))
        turn(dash,p+Z*.026,X*side,[(.003,.019),(.012,.019),(.015,.016),(.019,.009)],
             12,["Gunmetal","Steel","Graphite"],"Steel")
        installation.block(dash,p-Z*.029,(.029,.075,.023),"Graphite")
        for i in range(3):
            centre = eye+Vector((side*(.133+.092*i),.69,-.168))
            turn(dash,centre,-Y,[(-.012,.043),(.004,.043),(.009,.04),(.01,.035),(.005,.034)],
                 16,["Seal","Graphite","Gunmetal","Seal"],"Well")
            dash.rod(centre-Y*.006,centre+X*.018+Z*.016-Y*.006,.0016,"Ivory",5)
        for i in range(4):
            installation.block(dash,eye+Vector((side*(.137+.042*i),.705,-.095)),
                               (.034,.042,.024),"Graphite")
    join(objects["PressureBay"],dash)
    for side, suffix in ((-1,"L"),(1,"R")):
        stay = Part(model,"Gland")
        for z in (.045,.454,.512):
            turn(stay,Vector(),Z,[(z,.014),(z+.002,.017),(z+.009,.017),(z+.011,.014)],
                 12,["Gunmetal","Steel","Gunmetal"])
        join(objects["Stay_"+suffix],stay)
        # Captured fasteners and an inner return along the rolled lower rail.
        lid = objects["Canopy"]
        trim = Part(model,"Skirt")
        def rail(d):
            width,z,_ = arch_dims(d)
            return Vector(F5E.point(side*width,d-.255*ease(5.41,6.32,d),z+.029))-lid.location
        studs = (5.19,5.32,5.45,5.58,5.71,5.84,6.,6.19)
        for d in (studs[:-1] if getattr(joins,"formed_heel",False) else studs):
            turn(trim,rail(d),X*side,[(0,.006),(.005,.006),(.006,.0045)],8,
                 ["Gunmetal","Steel"],"Gunmetal")
        # Follow the pane's angular sampling. Form the skirt against the
        # original aft bead before applying any shared sweep to the joint.
        def band(station,h):
            row = []
            for j in range(HIGH+1):
                a = math.pi*j/(2*HIGH)
                d = joins.skirt(station,a) if joins else station
                width,z,crown = arch_dims(d)
                at = d-.255*math.cos(a)**2*ease(5.41,6.32,d)
                pos = Vector(F5E.point(side*(width+h)*math.cos(a),at,
                                     z+(crown-z+h)*math.sin(a)+.03*(1-ease(0,2,j))))
                row.append(trim.vertex(pos-lid.location))
            return row
        spans = 5 if joins else 1
        skin = [(6.12+.128*i/spans,.006) for i in range(spans+1)]
        hoop = [band(d,h) for d,h in [(6.106,-.013),(6.106,.002),(6.11,.005),
                    *skin,(6.262,.002),(6.262,-.012),(6.245,-.015)]]
        trim.strips(hoop+[hoop[0]],["Seal","Steel"]+["Frame"]*(spans+2)+
                    ["Steel","Gunmetal","Seal"],side<0)
        trim.face([r[0] for r in hoop],"Gunmetal",side>0)
        # A substantial folded flange, shoulder gusset and pin boss.
        path = [rail(5.16+i*.0465) for i in range(24)]
        rows = [[trim.vertex(p+Vector((side*x,0,z))) for x,z in
                 ((-.021,.001),(-.009,-.003),(.002,.012),(.002,.026),
                  (-.004,.031),(-.019,.031),(-.022,.027))] for p in path]
        trim.strips(rows,lambda j: ("Seal","Frame","Frame","Steel","Frame","Gunmetal","Gunmetal")[j],
                    side<0,True,"Seal")
        p = Vector((side*.417,1.49,2.061))-lid.location
        trim.slab([p+Y*y+Z*z for y,z in ((-.09,-.002),(.07,-.003),(.049,.015),
                  (-.026,.024),(-.09,.058))],X*side*.016,"Gunmetal","Steel")
        turn(trim,p,X*side,[(-.008,.01),(.016,.01),(.02,.009)],12,["Gunmetal","Steel"],"Steel")
        join(lid,trim)

def wells(objects, model):
    # Rolled lands follow the actual machined edges. Keep them outside
    # the door sweep. Short cross-section returns catch the grazing light.
    bearing = Part(model,"DoorClevis")
    for d in (3.097,3.951,4.341):
        for offset in (-.029,.029):
            centre = Vector(F5E.point(-.147,d+offset,1.01))
            bearing.slab([centre+X*x+Z*z for x,z in
                         ((-.009,-.01),(.014,-.012),(.02,.005),(.015,.04),(-.008,.047))],
                         Y*.009,"rim","dark")
            turn(bearing,centre,Y,[(-.003,.016),(.012,.016),(.015,.011)],
                 10,["steel","dark"],"steel")
    join(objects["NoseBearing"],bearing)
    for side, suffix in ((-1,"L"),(1,"R")):
        trim = Part(model,"WellEdge")
        for end, d in ((-1,9.055),(1,9.745)):
            stations = (.274,.46,.61,.76,.96,1.26,1.57,1.74)
            rows = []
            for x in stations:
                rows.append([trim.pt(x*side,d+end*a,fair_z(x)+b) for a,b in
                             ((.001,.006),(.001,-.001),(.004,-.003),(.01,-.003),
                              (.014,0),(.015,.006))])
            trim.strips(rows,lambda j: ("dark","rim","aluminium","rim","grey","grey")[j],
                        side*end>0,True,"dark")
        join(objects["MainWell_"+suffix],trim)
    for obj in list(objects):
        if not obj.name.startswith(("MainDoor_", "NoseDoor_")):
            continue
        # A pressed return has a narrow rolled land and a rounder foot.
        # Soften the facets within the original relief without moving the skin,
        # hinge, knee or bearing. The door patch uses a dedicated gradient.
        mesh = obj.data
        layer = mesh.uv_layers.active.data
        for loop in mesh.loops:
            u,v = layer[loop.index].uv
            a,b = u*2048,(1-v)*2048
            if 1099 < a < 1965 and 1743 < b < 1787:
                layer[loop.index].uv.y = 1-(1744+(b-1744)*1.075)/2048
        mesh.set_sharp_from_angle(angle=.89)


def brake_web(obj):
    # Some narrow triangles crossed a break in the barrel curvature. Form
    # each pressed cell on the four original corners instead. Both skins
    # move together so the wall remains 9 mm and the hole centres stay put.
    mesh = obj.data
    layer = mesh.uv_layers.active.data
    def skin(face):
        return all(586 < layer[i].uv.x*2048 < 2004 and
                   1411 < (1-layer[i].uv.y)*2048 < 1732 for i in face.loop_indices)
    faces = [p for p in mesh.polygons if p.normal.z < -.84 and skin(p)]
    assert len(faces) == 512, len(faces)
    indices = {i for p in faces for i in p.vertices}
    pts = [mesh.vertices[i].co for i in indices]
    left,top = min(p.x for p in pts),max(p.y for p in pts)
    dx,dy = (max(p.x for p in pts)-left)/4,(top-min(p.y for p in pts))/8
    def cell(p):
        return (p.x-left)/dx,(top-p.y)/dy
    grid = {(round(x),round(y)):p.z for p in pts for x,y in [cell(p)]
            if abs(round(x)-x)+abs(round(y)-y)<1e-4}
    assert len(grid)==45
    back = {tuple(round(a,6) for a in v.co.xy):v for v in mesh.vertices
            if v.index not in indices}
    shifts = []
    for p in pts:
        x,y = cell(p)
        i,j = min(3,int(x)),min(7,int(y))
        u,v = x-i,y-j
        z = ((1-u)*((1-v)*grid[i,j]+v*grid[i,j+1])
             + u*((1-v)*grid[i+1,j]+v*grid[i+1,j+1]))
        if abs(z-p.z)<1e-7:
            continue
        mate = back[tuple(round(a,6) for a in p.xy)]
        assert abs(mate.co.z-p.z-.009)<1e-6
        shifts.append(abs(z-p.z))
        p.z, mate.co.z = z,z+.009
    print(obj.name,"maximum bore relief",max(shifts))
    mesh.update()
    mesh.set_sharp_from_angle(angle=.31)
    values = [(0,0,0)]*len(mesh.loops)
    for face in faces:
        for k in face.loop_indices:
            u,v = layer[k].uv
            # A continuous pressed field, clear of the door latch.
            layer[k].uv = door_uv((u*2048-587)/1416,((1-v)*2048-1412)/319)
    # Average the two cell gradients at the shared boundaries. Exclude
    # cylinder walls and the perimeter hem from this normal field.
    sums = {i:Vector() for i in indices}
    for face in faces:
        for i in face.vertices:
            sums[i] += face.normal*face.area
    for face in faces:
        for k in face.loop_indices:
            values[k] = sums[mesh.loops[k].vertex_index].normalized()
    mesh.normals_split_custom_set(values)


def clip(poly, axis, mid, limit):
    for sign in (-1,1):
        out = []
        for a,b in zip(poly,poly[1:]+poly[:1]):
            l,r = [(p[axis]-mid)*sign-limit for p in (a,b)]
            if l <= 0:
                out.append(a)
            if l*r < 0:
                f = l/(l-r)
                out.append((a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f,a[2].lerp(b[2],f)))
        poly = out
    return poly


def lettering(objects, model):
    # Intersect each tiny stencil with its parent triangles in the original
    # mirrored UV field. Restore handedness from the signed UV Jacobian.
    # The cards move with their host, including the outer flap.
    marks = {"Weathered alloy": [(x+24,y+4.5,t,9.) for x,y,t in SERVICE_LABELS],
             "Wing": [(*plan(x,d),"LIFT" if x>2 else "FUEL",11.) for x,d,_,_ in PANEL_FIELDS]}
    for obj in list(objects):
        if obj.type != "MESH" or not obj.name.startswith(("Airframe","WingBox_","TrailingEdgeFlap_")):
            continue
        mesh = obj.data
        slots = {m.name:i for i,m in enumerate(mesh.materials) if m.name in marks}
        if not slots:
            continue
        cards = Surface(model,"ServiceLetters")
        uv = mesh.uv_layers.active.data
        for tri in mesh.loop_triangles:
            name = mesh.materials[tri.material_index].name
            if name not in slots:
                continue
            points = [(uv[i].uv.x*4096,(1-uv[i].uv.y)*4096,mesh.vertices[j].co)
                      for i,j in zip(tri.loops,tri.vertices)]
            xs,ys,_ = zip(*points)
            for x,y,label,h in marks[name]:
                if max(xs)<x-4*h or min(xs)>x+4*h or max(ys)<y-h or min(ys)>y+h:
                    continue
                u,v,w,l = LABEL_ART[label]
                a,b = .5*h*w/(.76*l), .5*h/.76
                poly = clip(clip(points,0,x,a),1,y,b)
                if len(poly)<3:
                    continue
                det = (xs[1]-xs[0])*(ys[2]-ys[0])-(ys[1]-ys[0])*(xs[2]-xs[0])
                if abs(det)<.01:
                    continue
                sign = 1 if det<0 else -1
                axis = max(range(3),key=lambda i:abs(tri.normal[i]))
                offset = Vector()
                offset[axis] = math.copysign(.00084,tri.normal[axis])
                cards.face([cards.vertex(p+offset,((u+w*(.5+sign*(i-x)/(2*a)))/2048,
                       1-(v+l*(.5+(j-y)/(2*b)))/2048)) for i,j,p in poly],"Transfers")
        if cards.faces:
            print(obj.name,"transfer facets",len(cards.faces))
            join(obj,cards)


def refine(objects, joins=None):
    model = SimpleNamespace(root=objects["TigerII"],mats=bpy.data.materials,frame=F5E)
    aft_equipment(objects,model,getattr(joins,"closure",None))
    bay_detail(objects,model,joins)
    wells(objects,model)
    if not getattr(joins,"formed_brakes",False):
        for side in "LR":
            brake_web(objects["SpeedBrake_"+side])
    lettering(objects,model)
    # Preserve a visible seat through the hood. Darken only the optical
    # surround and give the acrylic a slight neutral transmission.
    bs = bpy.data.materials["Optical"].node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (.077,.153,.17,1.)
    bs.inputs["Metallic"].default_value = .065
    bs.inputs["Roughness"].default_value = .09
    bs.inputs["Alpha"].default_value = .36
