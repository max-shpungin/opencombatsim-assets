"""Tiger II lifting surfaces, running gear, exhausts and removable stores.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Build the hull first with nozzle_blanks=False and ventral_offset=VENTRAL.
Pass its root as fuselage to cut the wells in the actual triangulated skin.
All dimensions before frame.point are span, station aft of probe, height.
"""
import json
from math import radians, sin, cos, sqrt, pi, tau, atan2
from pathlib import Path
import subprocess

import bpy
import bmesh
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree

from ocs_mil_std.controls import stamp_ocs_control_extras
from . import F5E, PROFILE, WING, NOZZLE_D, NOZZLE_Z, NOZZLE_X, NOZZLE_EXIT_RADIUS, MAIN_AXLE_D
from .fuselage_empennage import Surface, empty, foil, mix, sweep, turn, sample
from .wing_paint import chip, plan
from .paint import ART

VENTRAL = .217
X, Y, Z = (1,0,0), (0,1,0), (0,0,1)
AFT = (0,-1,0)
SIDES = ((-1,"_L"),(1,"_R"))
TREAD = PROFILE["main_gear_tread_m"]/2
TIP = PROFILE["aim9_tip_centerline_half_span_m"]
PIVOT = 1.61
LEG_Z = 1.247
FOLD = 107
NOSE_Z = 1.211


def materials(folder,rebake):
    folder = Path(folder)
    if rebake or not (folder/"EquipmentNormal.png").is_file():
        subprocess.run(["python",str(Path(__file__).with_name("wing_paint.py")),str(folder)],check=True)
    if not (folder/"Transfers.png").exists():
        subprocess.run(["python",str(Path(__file__).with_name("paint.py")),str(folder)],check=True)

    def make(name):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        tree = mat.node_tree
        bs = tree.nodes.get("Principled BSDF")
        bs.inputs["Metallic"].default_value = 1.
        bs.inputs["Roughness"].default_value = 1.
        def image(file,linear=False):
            node = tree.nodes.new("ShaderNodeTexImage")
            node.image = bpy.data.images.load(str(folder/file),check_existing=True)
            if linear:
                node.image.colorspace_settings.name = "Non-Color"
            return node.outputs
        if name=="Dome":
            bs.inputs["Base Color"].default_value = (.025,.12,.15,1)
            bs.inputs["Alpha"].default_value = .58
            bs.inputs["Roughness"].default_value = .085
            bs.inputs["Metallic"].default_value = .22
            mat.surface_render_method = "BLENDED"
            mat.use_backface_culling = True
        elif name=="Insignia":
            art = image("Transfers.png")
            tree.links.new(art[0],bs.inputs["Base Color"])
            tree.links.new(art[1],bs.inputs["Alpha"])
            bs.inputs["Metallic"].default_value = .04
            bs.inputs["Roughness"].default_value = .51
            mat.surface_render_method = "BLENDED"
        else:
            target = bpy.data.node_groups.get("glTF Material Output")
            if target is None:
                target = bpy.data.node_groups.new("glTF Material Output","ShaderNodeTree")
                target.interface.new_socket(name="Occlusion",in_out="INPUT",socket_type="NodeSocketFloat")
            out = tree.nodes.new("ShaderNodeGroup")
            out.node_tree = target
            split = tree.nodes.new("ShaderNodeSeparateColor")
            norm = tree.nodes.new("ShaderNodeNormalMap")
            link = tree.links.new
            link(image(name+"Color.jpg")[0],bs.inputs["Base Color"])
            link(image(name+"Normal.png",True)[0],norm.inputs[1])
            link(norm.outputs[0],bs.inputs["Normal"])
            link(image(name+"ORM.jpg",True)[0],split.inputs[0])
            for port,socket in zip(split.outputs,[out.inputs[0],bs.inputs["Roughness"],bs.inputs["Metallic"]]):
                link(port,socket)
        return mat
    return {name:make(name) for name in ("Wing","Equipment","Insignia","Dome")}


def uv(u,v,n=2048):
    return u/n,1-v/n


def gl(v):
    return (v[0],v[2],-v[1])


class Part(Surface):
    """Small fittings share pigment patches on the equipment atlas."""
    def face(self,points,mat,flip=False):
        if mat not in self.model.mats:
            a,b = chip(mat)
            # Local planar projection keeps the hardware tangent basis finite.
            vs = [self.verts[i] for i,_ in points]
            n = (vs[1]-vs[0]).cross(vs[2]-vs[0])
            j = max(range(3),key=lambda k:abs(n[k]))
            points = [(i,uv(a+32*sin(v[(j+1)%3]*5),b+32*sin(v[(j+2)%3]*5)))
                      for v,(i,_) in zip(vs,points)]
            mat = "Equipment"
        super().face(points,mat,flip)

    def rod(self,a,b,r,mat,n=8,r2=None,caps=False):
        vec = Vector(b)-Vector(a)
        turn(self,a,vec,[(0,r),(vec.length,r if r2 is None else r2)],n,mat,mat if caps else False)

    def slab(self,outline,delta,mat,edge=None,back=None):
        a = [self.vertex(p) for p in outline]
        b = [self.vertex(Vector(p)+Vector(delta)) for p in outline]
        n = (Vector(outline[1])-Vector(outline[0])).cross(Vector(outline[2])-Vector(outline[0]))
        flip = n.dot(Vector(delta))<0
        self.bridge(a,b,edge or mat,flip,True)
        self.face(a,mat,not flip)
        self.face(b,back or mat,flip)

    def pipe(self,path,r,mat,n=6):
        pts = list(map(Vector,path))
        rows = []
        for i,p in enumerate(pts):
            axis = (pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
            u = axis.orthogonal().normalized() if not i else (u-axis*axis.dot(u)).normalized()
            v = axis.cross(u)
            rows.append([self.vertex(p+r*(u*cos(j*tau/n)+v*sin(j*tau/n))) for j in range(n)])
        self.strips(rows,mat,loop=True)

    def rig(self,pivot,group,axis,travel,cid=None,rest=0,**kwargs):
        obj = self.emit(pivot)
        axis = Vector(axis).normalized()
        if rest:
            obj.rotation_mode = "QUATERNION"
            obj.rotation_quaternion = Quaternion(axis,radians(rest))
        if cid:
            stamp_ocs_control_extras(obj,cid,"axis_lever",axis="xyz"[max(range(3),key=lambda i:abs(gl(axis)[i]))],
                                     range_deg=abs(travel[1]-travel[0]),sound_profile="axis_mechanical")
        obj["ocs_motion"] = json.dumps(dict(group=group,axis=gl(axis),travel=travel,**kwargs),separators=(",",":"))
        return obj


def wrap(s,centre,axis,profile,n,rect,repeat=1):
    """Turned equipment skin with a UV seam along a generator."""
    axis = Vector(axis).normalized()
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    left,top,right,bottom = rect
    rows = []
    for q,r in profile:
        x = mix(left,right,(q-profile[0][0])/(profile[-1][0]-profile[0][0]))
        rows.append([s.vertex(Vector(centre)+axis*q+r*(cos(tau*i/n)*u+sin(tau*i/n)*v),
                              uv(x,mix(top,bottom,i/n))) for i in range(n+1)])
    if repeat!=1:
        # Repeat at equal axial and circumferential texel density.
        stride = n//repeat
        for i in range(0,n,stride):
            sector = [[(row[i+j][0],(row[i+j][1][0],1-mix(top,bottom,j/stride)/2048))
                       for j in range(stride+1)] for row in rows]
            s.strips(sector,"Equipment")
    else:
        s.strips(rows,"Equipment")


def nozzle(m,side,label):
    centre = Vector(m.frame.point(side*NOZZLE_X,NOZZLE_D,NOZZLE_Z))
    s = Part(m,"J85"+label)
    def pt(a,l,r):
        return centre+Vector((r*cos(a),-l,r*sin(a)))

    # Socket, sliding collar and the aft bearing race.
    turn(s,centre,AFT,[(-.025,.216),(.044,.219),(.051,.22),(.055,.213),(.066,.213),
         (.069,.219),(.084,.219),(.087,.210),(.112,.204),(.117,.194),(.088,.181),(.056,.182)],
         48,["dark","steel","rim","black","piston","hot","dark","burnt","steel","seal","ceramic"])
    # Annular tiles, raised cooling ribs and axial expansion joints.
    rings = [(.06,.183)]
    for i in range(9):
        q = .056-i*.078
        rings.extend([(q,.185),(q-.046,.188),(q-.070,.182)])
    rings.append((-.662,.182))
    wrap(s,centre,AFT,rings,32,(2018,535,24,855),repeat=8)
    for i in range(12):
        a = tau*i/12
        s.rod(pt(a,-.654,.183),pt(a,.067,.183),.0035,"burnt",5)
    # Stator blades in front of the recessed turbine case, spinner and
    # three V-section flame gutters held off the ceramic by spray bars.
    turn(s,centre,AFT,[(-.65,.195),(-.69,.189),(-.696,.065),(-.65,.064),(-.596,.059),
         (-.523,.044),(-.463,.022),(-.451,.009),(-.45,0)], 40,
         ["burnt","black","dark","burnt","dark","hot","burnt","dark"])
    for j in range(36):
        a = tau*j/36
        s.face([s.vertex(pt(a+da,l,r)) for da,l,r in
                [(0,-.674,.061),(.113,-.647,.064),(.21,-.644,.186),(.125,-.675,.186)]],
               "dark" if j%3 else "burnt")
    for r in (.077,.121,.16):
        turn(s,centre,AFT,[(-.371,r),(-.344,r+.010),(-.341,r+.008),(-.354,r),
             (-.341,r-.008),(-.344,r-.010),(-.371,r)],36,["burnt","hot","dark","dark","hot","burnt"])
    for j in range(12):
        a = j*tau/12
        s.rod(pt(a,-.374,.052),pt(a,-.374,.186),.006,"steel",7,caps=True)
        s.rod(pt(a,-.372,.053),pt(a,-.391,.186),.003,"hot",5)
        if j%2==0:
            s.rod(pt(a,-.592,.051),pt(a,-.375,.072),.004,"burnt",6)
    for i in range(16):
        a = tau*i/16
        step = tau/16
        # Hinge pin, ram, actuator fork and plunger.
        axis = Vector((-sin(a),0,cos(a)))
        hinge = pt(a,.112,.202)
        s.rod(hinge-axis*.021,hinge+axis*.021,.010,"steel",10,caps=True)
        for da in (-.058,.058):
            s.rod(pt(a+da,.048,.215),pt(a+da,.097,.211),.006,"dark")
            s.rod(pt(a+da,.085,.213),pt(a+da,.114,.207),.004,"piston",6)
        leaf = Part(m,"J85_Feather"+label+"_%02d"%i)
        # Lapped outer skin, folded bead and return flange. The recessed
        # floating seal covers the seam between adjacent actuated leaves.
        for inner in (False,True):
            rows = []
            profile = ([(.075,.18),(.15,.18),(.30,.19),(.377,.201),(.379,.204)] if inner else
                       [(.107,.20),(.127,.208),(.215,.207),(.358,.216),(.381,NOZZLE_EXIT_RADIUS),
                        (.381,.210),(.37,.207)])
            for l,r in profile:
                row = []
                for f,offset in ([(-.54,-.002),(-.41,0),(.4,0),(.54,.002)] if inner else
                                  [(-.53,-.006),(-.45,0),(.26,0),(.45,.001),(.53,.004)]):
                    q = a+step*(f+(.5 if inner else 0))
                    end = l-(.009*max(0,abs(f)-.4)/.13 if l>=.37 else 0)
                    row.append(leaf.vertex(pt(q,end,r+offset),
                               uv(38+1960*(l-.075)/.306,12+124*(3 if inner else i%3)+60+108*f)))
                rows.append(row)
            leaf.strips(rows,"Equipment",inner)
        leaf.rod(pt(a,.116,.209),pt(a,.206,.208),.006,"steel",6,.003,caps=True)
        leaf.rod(pt(a,.196,.205),pt(a,.196,.213),.005,"rim",6,caps=True)
        leaf.rig(hinge,"Nozzles",axis,[0,-7.5])
    s.emit()


def span(x,column):
    for a,b in zip(WING,WING[1:]):
        if x<=b[0]:
            return mix(a[column],b[column],(x-a[0])/(b[0]-a[0]))
    return WING[-1][column]


def front(x):
    # The virtual station at .720 lies inside the lip. Clip the concealed
    # apex to the outside of the intake so the throat stays unobstructed.
    d = span(x,1)
    return max(6.405,d)


def height(x,d):
    a,b = front(x),span(x,2)
    t = min(1,max(0,(d-a)/(b-a)))
    return max(.002,foil(t)*.5*span(x,4)*(b-a))


def le_axis(x):
    return 8.386+.516*(x-1.4)


TE = 10.02
ROOT = .762
LE_ROOT = 1.441
DIV = 2.55


def wing(m,side,label):
    # Hinge knuckles are semicircular in section. The fixed lips skirt
    # the knuckles, with a dark channel at the bottom of each reveal.
    z = WING[0][3]
    def point(s,x,d,h):
        if x==ROOT:
            # Meet the outside of the D lip rather than extending a root
            # endplate through the inner wall of the induction duct.
            tree = m.cowl[side] if d<7.2 else m.tree
            hit = tree.ray_cast(m.frame.point(side*1.12,d,z+h),(-side,0,0))[0]
            assert hit is not None,(side,d,z+h)
            x = abs(hit.x)-(.003 if d<7.2 else .006)
        return s.pt(side*x,d,z+h,uv(*plan(x,d),4096))
    def line(s,x,a,b,front_round,back_round,dense=False):
        # Sample the rolled leading edge more finely than the flat chord.
        top,bot = [],[]
        fractions = [0,.002,.008,.025,.06,.125,.21,.31,.43,.57,.71,.84,.94,1]
        if dense:
            fractions = list(sweep(fractions,.014))
        for f in fractions:
            d = mix(a,b,f)
            h = height(x,d)
            top.append(point(s,x,d,h))
            bot.append(point(s,x,d,-h))
        def arc(d,sign):
            h = height(x,d)
            return [point(s,x,d+sign*h*sin(j*pi/10),sign*h*cos(j*pi/10)) for j in range(1,10)]
        return top+(arc(b,1) if back_round else [])+bot[::-1]+(arc(a,-1) if front_round else [])

    s = Part(m,"WingBox"+label)
    tip = WING[-1][0]
    def bounds(x):
        a = le_axis(x)
        return (a+height(x,a)*1.18+.002,TE-height(x,TE)-.002)
    # Separate the leading fillet and inboard fixed cuff at square end ribs.
    for a,b in [(ROOT,.905),(.905,1.421),(1.421,tip)]:
        xs = list(sweep([a]+[u for u in (.87,1.2,1.32,1.4,1.55,1.75,2.5,3.52) if a<u<b]+[b],.13))
        def section(x):
            p,q = bounds(x)
            return line(s,x,front(x) if a<1.421 else p,span(x,2) if b==.905 else q,False,False,a==ROOT)
        rows = [section(x) for x in xs]
        # Upper run is aft then outboard, giving +Z on the right wing.
        s.strips(rows,lambda i:"grey" if i in (len(rows[0])//2-1,len(rows[0])-1) else "Wing",side<0,True)
        if a!=ROOT:
            s.face(rows[0],"grey",side>0)
        s.face(rows[-1],"grey",side<0)
    # Spanwise hinge seals, tucked behind the rolled metal nose.
    for leading in (True,False):
        rows = []
        for x in sweep([1.421 if leading else .905,tip],.12):
            d = le_axis(x) if leading else TE
            f = 1 if leading else -1
            h = height(x,d)
            outer = bounds(x)[int(not leading)]
            lip = d+f*h*.74
            rows.append([point(s,x,dd,hh) for dd,hh in
                         [(outer,height(x,outer)),(lip,h*.99),(lip,h*.935),
                          (outer,h*.91),(outer,-h*.91),(lip,-h*.935),(lip,-h*.99),(outer,-height(x,outer))]])
        s.strips(rows,lambda j:"Wing" if j in (0,6) else "seal",(side>0)==leading)
    # Captive hinge pins bridge the short end clearances.
    pins = Part(m,"WingBearing"+label)
    for x,d,slope in [(1.431,le_axis(1.431),.516),(3.87,le_axis(3.87),.516),(.907,TE,0),(DIV,TE,0)]:
        pins.rod(m.frame.point(side*(x-.018),d-.018*slope,z),
                 m.frame.point(side*(x+.018),d+.018*slope,z),.007,"steel",10)
    pins.emit()
    shell = s.emit()
    # Real apertures through the lower wing skin, continuing into the keel.
    open_skin(shell,m.frame,[(side*.70,side*1.74,9.055,9.745,1.329)])
    for key,group,lo,hi,travel,cid in [
        ("LeadingEdgeFlap","Slats",LE_ROOT,3.865,[0,-24],"ext_leading_edge_flaps_lr"),
        ("TrailingEdgeFlap","Flaps",.909,DIV-.002,[0,20],"ext_trailing_edge_flaps_lr"),
        ("Aileron","Roll",DIV+.002,3.876,[-35,25] if side<0 else [25,-35],"ext_ailerons_lr")]:
        le = group=="Slats"
        s = Part(m,key+label)
        rows = []
        for x in sweep([lo,hi],.22):
            rows.append(line(s,x,front(x) if le else TE,le_axis(x) if le else span(x,2),not le,le))
        s.strips(rows,"Wing",side<0,True,"grey")
        pivot = m.frame.point(side*lo,le_axis(lo) if le else TE,z)
        s.rig(pivot,group,(1,-side*.516 if le else 0,0),travel,cid if side<0 else cid+"_right")
    # Conformal national insignia on opposite faces of opposite wings.
    s = Part(m,"WingTransfers"+label)
    for up in (1,-1):
        key = "star" if side*up<0 else "USAF"
        u,v,w,h = ART[key]
        rows = []
        for i in range(13):
            a = i/12
            x = 2.0+a*1.01
            row = []
            for j in range(7):
                b = j/6
                d = 9.542+(b-.5)*1.01*h/w
                row.append(s.pt(side*x,d,z+up*(height(x,d)+.0014),
                            uv(u+(a if side*up>0 else 1-a)*w,v+b*h)))
            rows.append(row)
        s.strips(rows,"Insignia",side*up<0)
    s.emit()


def open_skin(obj,frame,windows):
    """Bisect local skin facets at the well boundaries, preserving loop UVs."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for a,b,start,end,limit in windows:
        lo,hi = sorted((a,b))
        y0,y1 = frame.y(end),frame.y(start)
        def near(f):
            p = f.calc_center_median()
            return lo-.41<p.x<hi+.41 and y0-.6<p.y<y1+.6 and p.z<limit+.18
        for axis,value in [(1,y0),(1,y1),(0,lo),(0,hi),(2,limit)]:
            faces = [f for f in bm.faces if near(f) and
                     min(v.co[axis] for v in f.verts)<value<max(v.co[axis] for v in f.verts)]
            if not faces:
                continue
            normal = Vector((X,Y,Z)[axis])
            geom = set(faces)
            for f in faces:
                geom.update(f.edges)
                geom.update(f.verts)
            bmesh.ops.bisect_plane(bm,geom=list(geom),dist=1e-6,plane_co=normal*value,plane_no=normal)
        removed = []
        for f in bm.faces:
            x,y,z = f.calc_center_median()
            if lo<x<hi and y0<y<y1 and z<limit:
                removed.append(f)
        assert removed,(obj.name,a,b)
        bmesh.ops.delete(bm,geom=removed,context="FACES")
    bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>4])
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def rim(s,outline,thickness=.009,first=True,last=True):
    """Form a pressed panel with a hem and a recessed field on its inside."""
    tiers = []
    for level in (0,thickness):
        tiers.append([s.vertex((x,y,z+level),uv(37+1970*a,1411+341*b)) for (x,y,z),a,b in outline])
    p = [Vector(v) for v,_,_ in outline]
    flip = (p[1]-p[0]).cross(p[2]-p[0]).z<0
    s.face(tiers[0],"Equipment",not flip)
    for j in (0,2,*([1] if last else []),*([3] if first else [])):
        k = (j+1)%4
        s.face([tiers[0][j],tiers[0][k],tiers[1][k],tiers[1][j]],"steel",flip)
    s.face(tiers[1],"white",flip)


def well(s,points,ceiling,flip):
    rows = [[s.vertex((x,y,z+h)) for x,y,z in points] for h in (-.001,.012)]
    rows.append([s.vertex((x,y,ceiling(x))) for x,y,z in points])
    s.strips(rows,["dark","well"],flip,True)
    s.face(rows[-1],"inner",flip)


def lines(s,path,across,spacing=.019):
    for i,mat in enumerate(("seal","steel","dark")):
        tube = [Vector(p)+Vector(across)*spacing*i for p in path]
        s.pipe(tube,.006,mat)
        for a,b in ((tube[0],tube[1]),(tube[-1],tube[-2])):
            direction = (b-a).normalized()
            s.rod(a,a+.019*direction,.009,"brass" if i!=1 else "blue",6)


def brake(m,side,label):
    x0,x1 = .283,.622
    a,b = 8.217,8.942
    pt = lambda x,d,z:m.frame.point(side*x,d,z)
    def base(x,d):
        return m.belly(x,d)-.003
    f = Part(m,"BrakeWell"+label)
    xs = list(sweep([x0,.45,.535,x1],.026))
    well(f,[pt(x,d,base(x,d)) for d,row in [(a,xs),(b,xs[::-1])] for x in row],
         lambda x:1.237,side<0)
    for d in (8.28,8.43,8.73,8.88):
        f.slab([pt(x,d,z) for x,z in [(x0,1.237),(x0,1.216),(x1,1.216),(x1,1.237)]],
               (0,-.011,0),"well", "steel")
    lines(f,[pt(.333,d,z) for d,z in [(a,1.159),(8.242,1.159),(8.269,1.19),(8.83,1.19),
          (8.87,1.179),(b,1.179)]],(side,0,0))
    z0 = base(x0,a)+.004
    pivot = pt(.45,a+.016,z0)
    hinge = Part(m,"BrakeBearing"+label)
    hinge.rod(pt(x0,a+.016,z0),pt(x1,a+.016,z0),.012,"steel",12)
    for x in (.32,.45,.59):
        hinge.rod(pt(x,a+.016,z0),pt(x,a+.016,base(x,a)+.025),.012,"dark")
    hinge.emit()
    s = Part(m,"SpeedBrake"+label)
    # Each aperture has a continuous circular bore through both skins.
    # The annular strips share a rectangular outer boundary with neighbours.
    l,r = x0+.006,x1-.006
    start,end = a+.019,b-.014
    nx,ny = 4,8
    dx,dy = (r-l)/nx,(end-start)/ny
    def node(x,d,h):
        return s.pt(side*x,d,base(x,d)+h,uv(48+(d-start)/(end-start)*1950,1412+(x-l)/(r-l)*336))
    for i in range(nx):
        for j in range(ny):
            cx,cd = l+(i+.5)*dx,start+(j+.5)*dy
            rings = []
            for outer,h in [(True,0),(False,0),(False,.009),(True,.009)]:
                row = []
                for k in range(16):
                    u,v = cos(tau*k/16),sin(tau*k/16)
                    t = .5/max(abs(u),abs(v))
                    row.append(node(cx+(dx*t if outer else .024)*u,cd+(dy*t if outer else .024)*v,h))
                rings.append(row)
            s.strips(rings,["Equipment","steel","white"],side<0,True)
    path = [(l,start),(r,start),(r,end),(l,end)]
    s.bridge(*[[node(x,d,h) for x,d in path] for h in (0,.009)],"steel",side>0,True)
    for x in [l+.005,(l+r)*.5,r-.005]:
        s.slab([pt(x,d,base(x,d)+h) for d,h in [(start,.007),(start,.024),(end-.03,.018),(end,.008)]],
               (side*.006,0,0),"grey","white")
    mid = (l+r)/2
    base_d,pin_d = 8.36,8.655
    pin_z = base(mid,pin_d)+.036
    for x in [mid-.009,mid+.009]:
        s.slab([pt(x,pin_d+d,pin_z+z) for d,z in [(-.04,-.026),(-.011,.008),(.011,.008),(.046,-.026)]],
               (side*.004,0,0),"dark")
    s.rod(pt(mid-.022,pin_d,pin_z),pt(mid+.022,pin_d,pin_z),.008,"piston",8,caps=True)
    s.rig(pivot,"Brakes",X,[0,48],"ext_speedbrake"+label.lower())
    mount = pt(mid,base_d,1.2)
    f.emit()
    f = Part(m,"JackBearing"+label)
    f.rod(pt(mid-.025,base_d,1.24),pt(mid-.025,base_d,1.19),.012,"steel")
    f.rod(pt(mid+.025,base_d,1.24),pt(mid+.025,base_d,1.19),.012,"steel")
    f.rod(pt(mid-.031,base_d,1.2),pt(mid+.031,base_d,1.2),.01,"steel",caps=True)
    f.emit()
    # The barrel turns about a fixed clevis. Pin-to-pin separation sets
    # extension of the bright ram, sharing the same computed direction.
    p = Part(m,"BrakeJack"+label)
    turn(p,mount,AFT,[(0,.016),(.027,.018),(.183,.018),(.19,.02),(.205,.02),(.205,.011)],
         12,["dark","white","brass","steel","dark"])
    spec = dict(origin=gl(Vector(pivot)-Vector(mount)),pin=gl(Vector(pt(mid,pin_d,pin_z))-Vector(pivot)))
    y,z = spec["origin"][1]+spec["pin"][1],spec["origin"][2]+spec["pin"][2]
    rest = -atan2(y,z)*180/pi
    p.rig(mount,"Brakes",X,[0,48],rest=rest,jack=spec)
    p = Part(m,"BrakeRod"+label)
    p.rod(Vector(mount)+Vector(AFT)*.097,Vector(mount)+Vector(AFT)*sqrt(y*y+z*z),.010,"piston",12)
    p.rig(mount,"Brakes",X,[0,48],rest=rest,jack=spec,extend=True)


def nose_bay(m):
    a,b = m.nose_range
    w = .153
    f = Part(m,"NoseWell")
    pt = m.frame.point
    xs = list(sweep([-w,w],.024))
    well(f,[pt(x,d,m.belly(x,d)) for d,row in [(a,xs),(b,xs[::-1])] for x in row],
         lambda x:1.567,False)
    for d in (a+.02,a+.26,a+.69,b-.4,b-.09):
        for side,_ in SIDES:
            x = side*w
            f.slab([pt(xx,d,z) for xx,z in [(x,1.55),(x,1.054),(x*.916,1.054),(x*.916,1.55)]],
                   (0,-.019,0),"white","rim")
        f.rod(pt(-w,d,1.545),pt(w,d,1.545),.013,"white")
    lines(f,[pt(.127,d,z) for d,z in [(a,1.362),(a+.08,1.362),(a+.126,1.38),
          (b-.20,1.38),(b-.151,1.36),(b,1.36)]],Z)
    bearing = Part(m,"NoseBearing")
    bearing.rod(pt(-w,m.axle,NOSE_Z),pt(w,m.axle,NOSE_Z),.042,"steel",16)
    for d in (a+.14,b-.51,b-.12):
        bearing.rod(pt(-w,d-.043,1.01),pt(-w,d+.043,1.01),.014,"dark",10)
    bearing.emit()
    f.emit()
    for i,(lo,hi) in enumerate(((a+.006,m.axle-.188),(m.axle-.183,b-.006))):
        s = Part(m,"NoseDoor_"+("Aft" if i else "Forward"))
        for j in range(8):
            def coord(k,t):
                x,d = mix(-w+.003,w-.003,k/8),mix(lo,hi,t)
                return pt(x,d,m.belly(x,d)-.003),t,k/8
            rim(s,[coord(j,0),coord(j+1,0),coord(j+1,1),coord(j,1)],.007,j==0,j==7)
        for d in (lo+.054,mix(lo,hi,.55),hi-.054):
            s.pipe([pt(x,d,m.belly(x,d)+.009) for x in xs[1:-1]],.008,"rim")
        for x in (-.113,.115):
            s.rod(pt(x,lo+.02,1.025),pt(x,hi-.02,1.023),.008,"grey",6)
        for d in ((a+.14,b-.51) if not i else (b-.12,)):
            s.rod(pt(-.145,d,1.006),pt(-.115,d,m.belly(.115,d)+.003),.007,"steel",8)
        s.rig(pt(-w+.006,lo,1.005),"NoseDoors",Y,[0,-91],rest=91)


def fair_z(x):
    return sample([(.26,1.057),(.55,1.06),(.955,1.094),(1.42,1.148),(1.61,1.175),(1.74,1.207)],x)


def main_bay(m,side,label):
    s = Part(m,"MainWell"+label)
    pt = lambda x,d,z:m.frame.point(side*x,d,z)
    left,right = .274,1.74
    a,b = 9.055,9.745
    # Deep wheel pocket steps up into the thin wing over the trunnion.
    def roof(x):
        return 1.504-.187*min(1,max(0,(abs(x)-.61)/.15))
    xs = [left,.46,.61,.76,.96,1.26,1.57,right]
    for x,y in zip(xs,xs[1:]):
        s.face([s.pt(side*t,d,roof(t)) for t,d in [(x,a),(y,a),(y,b),(x,b)]],"inner",side<0)
    for d,sg in ((a,-1),(b,1)):
        s.strips([[s.pt(side*x,d,z) for z in (fair_z(x),roof(x))] for x in xs],"well",side*sg<0)
        # Blend the stepped opening back into the belly and the lower foil.
        rows = []
        for x in xs:
            dd = d+sg*(.018+.134*min(1,(x-left)/.68))
            outer = m.belly(x,dd) if x<ROOT else 1.33-height(x,dd)
            rows.append([s.pt(side*x,d,fair_z(x)),s.pt(side*x,mix(d,dd,.4),mix(fair_z(x),outer,.26)),
                         s.pt(side*x,dd,outer+.006)])
        s.strips(rows,"grey",side*sg<0)
        for x in (.38,.64,.79,.99,1.24,1.52,1.69):
            s.slab([pt(u,d,z) for u,z in [(x-.012,fair_z(x)+.028),(x+.012,fair_z(x)+.028),
                   (x+.012,roof(x)),(x-.012,roof(x))]],(0,sg*.021,0),"rim","white")
        lines(s,[pt(x,d-sg*.037,z) for x,z in [(left,1.181),(.648,1.181),(.724,1.209),
                (.806,1.232),(1.64,1.232),(right,1.247)]],Z)
    for x in (left,right):
        s.face([s.pt(side*x,d,z) for d,z in [(a,fair_z(x)),(b,fair_z(x)),(b,roof(x)),(a,roof(x))]],
               "well", (x==left)==(side>0))
    s.strips([[s.pt(side*x,d,z) for x,z in [(right,fair_z(right)),(1.81,1.241),
               (1.87,1.337-height(1.87,d))]] for d in (a,b)],"grey",side>0)
    bearing = Part(m,"MainBearing"+label)
    bearing.rod(pt(PIVOT,9.188,LEG_Z),pt(PIVOT,9.612,LEG_Z),.038,"dark",16)
    for d in (9.21,9.59):
        bearing.rod(pt(PIVOT,d,LEG_Z),pt(PIVOT,d,1.32),.044,"steel",12)
    bearing.emit()
    s.emit()
    for name,x,z in [("Inboard",left,1.058),("Cuff",1.731,fair_z(1.731))]:
        pin = Part(m,name+"Bearing"+label)
        for d in (9.301,9.499):
            pin.rod(pt(x,d-.039,z),pt(x,d+.039,z),.007 if name=="Cuff" else .011,"steel",10,caps=True)
        pin.emit()
    # Two nested doors, each thin enough to expose the folded perimeter.
    for inner in (True,False):
        door = Part(m,("MainDoor_Inboard" if inner else "MainDoor_Strut")+label)
        start,stop = (left+.005,.583) if inner else (.589,1.601)
        def edge(x):
            return mix(.337,.165,min(1,max(0,(x-.94)/.19)))
        xx = list(sweep([start]+[t for t in (.94,1.13) if start<t<stop]+[stop],.10))
        for x,y in zip(xx,xx[1:]):
            def corner(t,k):
                return pt(t,MAIN_AXLE_D+k*edge(t),fair_z(t)),(t-start)/(stop-start),(k+1)/2
            rim(door,[corner(x,-1),corner(y,-1),corner(y,1),corner(x,1)],first=x==start,last=y==stop)
            if not inner and y>.94:
                for k in (-1,1):
                    shell = Part(m,"FixedCuff")
                    def filler(t,l):
                        return pt(t,MAIN_AXLE_D+k*(.345 if l else edge(t)+.002),fair_z(t))
                    shell.slab([filler(x,0),filler(y,0),filler(y,1),filler(x,1)],(0,0,.009),"grey")
                    shell.emit()
        for d in (9.285,9.515):
            door.pipe([pt(x,d,fair_z(x)+.012) for x in xx[:-1]+[stop-.012]],.006,"rim")
        if inner:
            door.rig(pt(left,MAIN_AXLE_D,1.058),"NoseDoors",Y,[0,-side*78],rest=side*78)
        else:
            for d in (9.26,9.54):
                door.rod(pt(1.56,d,1.17),pt(PIVOT,d,LEG_Z),.013,"steel")
            door.rig(pt(PIVOT,MAIN_AXLE_D,LEG_Z),"Gear",Y,[0,side*FOLD],rest=-side*FOLD)
    end = Part(m,"TrunnionCuff"+label)
    for lo,hi,inside in ((a,9.231,1.604),(9.231,9.569,1.733),(9.569,b,1.604)):
        end.slab([pt(x,d,fair_z(x)) for x,d in [(inside,lo),(right,lo),(right,hi),(inside,hi)]],
                 (0,0,.008),"grey")
    end.emit()
    cuff = Part(m,"TrunnionDoor"+label)
    cuff.slab([pt(x,d,fair_z(x)) for x,d in [(1.605,9.235),(1.731,9.235),(1.731,9.565),(1.605,9.565)]],
              (0,0,.006),"grey","steel")
    cuff.rig(pt(1.731,9.4,fair_z(1.731)),"NoseDoors",Y,[0,side*112],rest=-side*112)


def wheel(s,hub,side,r):
    # Continuous shoulder radii and four recessed circumferential tread cuts.
    a = (side,0,0)
    section = [(-.197,.50),(-.248,.55),(-.284,.67),(-.295,.765),(-.273,.871),
               (-.236,.953),(-.196,.989)]
    tread = list(section)
    for x in (-.147,-.049,.049,.147):
        tread.extend([(x-.018,1),(x-.012,.961),(x+.012,.961),(x+.018,1)])
    tread.extend([(-x,y) for x,y in section[::-1]])
    def tyre(i):
        return "tread" if 6<=i<22 and i%4!=2 else "rubber"
    turn(s,hub,a,[(x*r,y*r) for x,y in tread],40,[tyre(i) for i in range(len(tread)-1)])
    for sign in (-1,1):
        axis = (side*sign,0,0)
        turn(s,hub,axis,[(r*x,r*y) for x,y in [(0,.506),(.229,.535),(.247,.512),(.242,.458),
            (.166,.438),(.151,.404),(.147,.23),(.213,.191),(.23,.118),(.25,.093),(.25,0)]],
            24,["dark","steel","white","rim","steel","white","rim","white","dark","steel"])
        for j in range(10):
            theta = tau*j/10
            radial = Vector((0,cos(theta),sin(theta)))
            p = Vector(hub)+r*(radial*.344+Vector(axis)*.15)
            s.rod(p,p+Vector(axis)*.006,.054*r,"dark",6,caps=True)
            # Brake cooling ports alternate with the fasteners.
            q = Vector(hub)+r*(Vector((0,cos(theta+.314),sin(theta+.314)))*.32+Vector(axis)*.158)
            s.face([s.vertex(q+Vector((0,cos(i*pi/4),sin(i*pi/4)))*r*.068)
                    for i in range(8)],"seal",side*sign<0)


def leg(m,side=1,label="_Nose"):
    nose = label=="_Nose"
    s = Part(m,"LandingGear"+("_Nose" if nose else "_Main"+label))
    d = m.axle if nose else MAIN_AXLE_D
    r = .205 if nose else .29
    p = lambda x,q,z:Vector(m.frame.point(side*x,d+q,z))
    pivot = p(0 if nose else PIVOT,0,NOSE_Z if nose else LEG_Z)
    axle = p(0 if nose else TREAD,0,r)
    fork = p(0 if nose else 2.021,0,.45 if nose else r)
    wheel(s,axle,side,r)
    axis = (fork-pivot).normalized()
    length = (fork-pivot).length
    profile = [(0,.057),(.073,.057),(.084,.047),(.132,.047),(.132,.042),(.41,.042),
               (.416,.052),(.454,.052),(.464,.043),(.49,.043),(.49,.032),(.72,.032),
               (.72,.045),(.765,.045),(.784,.039),(.903,.039),(.913,.045),(.970,.045),(1,.034)]
    turn(s,pivot,axis,[(u*length,w*(.89 if nose else 1)) for u,w in profile],16,
         ["rim","steel","white","steel","white","grey","rim","dark","white","steel","piston",
          "dark","white","rim","grey","steel","white","rim"],"steel")
    def loc(t,offset=0,shift=0):
        return pivot.lerp(fork,t)+Vector((side*shift,-offset,0))
    wrap(s,pivot,axis,[(.141*length,.038 if nose else .043),(.405*length,.038 if nose else .043)],
         16,(41,1411,1963,1753))
    for t in (.18,.376,.81,.896):
        s.rod(loc(t),loc(t+.012),.046,"steel",14)
    # Fork, axle, dual scissors and cross-pins.
    if nose:
        for k in (-1,1):
            s.slab([p(k*.068,q,z) for q,z in [(-.017,.205),(-.045,.384),(-.022,.461),
                   (.021,.461),(.037,.394),(.023,.205)]],(k*.018,0,0),"white","rim")
        s.rod(p(-.086,0,.452),p(.086,0,.452),.028,"white",12,caps=True)
        s.rod(p(-.094,0,r),p(.094,0,r),.023,"steel",12,caps=True)
        s.rod(p(-.11,0,NOSE_Z),p(.11,0,NOSE_Z),.047,"rim",16)
    else:
        s.rod(p(1.81,0,r),p(2.043,0,r),.035,"steel",16,caps=True)
        s.rod(loc(.018,-.115),loc(.018,.115),.044,"rim",14,caps=True)
    for t,o in ((.444,.032),(.587,.112),(.761,.031)):
        s.rod(loc(t,o,-.037),loc(t,o,.037),.014,"dark",10,caps=True)
    for k in (-1,1):
        for t in (.444,.761):
            s.rod(loc(t,.032,k*.022),loc(.587,.112,k*.022),.014,"rim",6,.011)
    # Locknut and washer on the outside of the knee pin.
    for k in (-1,1):
        s.rod(loc(.587,.112,k*.036),loc(.587,.112,k*.046),.01,"steel",6,caps=True)
    # A restrained service loop follows the oleo back to the brake union.
    hose = [loc(t,q,x) for t,q,x in [(.06,-.016,.017),(.106,-.042,.034),(.23,-.049,.03),
            (.405,-.049,.03),(.514,-.067,.027),(.585,-.079,.029),(.65,-.075,.023),(.76,-.052,.023)]]
    hose.extend([p(.073,-.049,.381),p(.083,-.033,.264),p(.08,0,.21)] if nose else
                [loc(.873,-.049,.022),loc(.957,-.036,.019),loc(.99,-.012,.01)])
    s.pipe(hose,.006,"seal",8)
    for t in (.225,.391,.768):
        s.rod(loc(t,-.058,.03),loc(t,-.014,.016),.009,"brass",6)
    if nose:
        for k in (-1,1):
            s.rod(loc(.071,.12,k*.068),loc(.325,.018,k*.021),.019,"rim",10,.013)
            s.rod(loc(.071,.12,k*.068),loc(.071,0,k*.03),.015,"steel")
        s.rig(pivot,"Gear",X,[0,94],"ext_tricycle_gear_and_speedbrakes")
    else:
        # Triangulated drag link and a captive bearing on the aft spar.
        for k in (-1,1):
            s.rod(loc(.01,k*.107),loc(.273,k*.044),.017,"white",8,.013)
            s.rod(loc(.02,k*.094),loc(.116,k*.079),.021,"steel",8,.018)
        s.rig(pivot,"Gear",Y,[0,side*FOLD],"ext_main_gear"+label.lower())


def fins(s,centre,shape,width,roller=False,phase=pi/4):
    for j in range(4):
        a = phase+j*pi/2
        normal = Vector((-sin(a),0,cos(a)))
        def point(l,r):
            return Vector(centre)+Vector((r*cos(a),-l,r*sin(a)))
        s.slab([point(l,r)-width*.5*normal for l,r in shape],normal*width,
               "white" if roller else "grey","steel")
        if roller:
            # Rolleron, fork and serrated rim at the outboard trailing corner.
            p = point(2.81,.278)
            s.rod(p-.012*normal,p+.012*normal,.039,"dark",16,caps=True)
            # Offset the cheeks to clear both sides of the knurled wheel.
            # Each heel lands inside the fin, each toe captures the pin.
            for k in (-1,1):
                cheek = [point(l,r)+k*t*normal for l,r,t in
                         [(2.704,.291,.002),(2.749,.291,.013),(2.816,.288,.014),
                          (2.821,.269,.014),(2.748,.256,.013),(2.704,.256,.002)]]
                s.slab(cheek,k*.004*normal,"rim","steel")
            s.rod(p-.021*normal,p+.021*normal,.011,"piston",8,caps=True)
            for k in range(8):
                t = tau*k/8
                q = point(2.81+.034*cos(t),.278+.034*sin(t))
                s.rod(q-.014*normal,q+.014*normal,.005,"steel",4)


def tip_station(m,side,label):
    s = Part(m,"Station_Tip"+label)
    pt = lambda x,d,z:Vector(m.frame.point(side*x,d,z))
    z = WING[-1][3]
    # LAU shoe and dovetail, including the two captive suspension stops.
    rows = []
    for d,f in [(8.56,.34),(8.64,.84),(8.77,1),(9.48,1),(10.34,1),(10.43,.85),(10.5,.33)]:
        rows.append([s.vertex(pt(x,d,z+h*f)) for x,h in
                     [(3.88,-.019),(3.892,-.043),(3.924,-.043),(3.94,-.031),(3.94,-.022),
                      (3.927,-.018),(3.927,.018),(3.94,.022),(3.94,.031),(3.924,.043),(3.892,.043),(3.88,.019)]])
    s.strips(rows,lambda j:"dark" if j in (4,5,6) else "grey",side<0,True,"steel")
    for d in (8.865,9.358,9.923,10.242):
        s.rod(pt(3.916,d,z),pt(3.956,d,z),.021,"steel",8)
        s.rod(pt(3.879,d,z),pt(3.888,d,z),.01,"dark",6,caps=True)
    c = pt(TIP,8.18,z)
    turn(s,c,AFT,[(.041,.039),(.057,.045),(.071,.046),(.122,.051),(.227,.061),(.354,.064),
         (.37,.064),(.51,.064),(.524,.064),(.58,.064),(.624,.064),(.866,.064),(.90,.064),
         (1.009,.064),(1.042,.064),(1.717,.064),(1.733,.064),(2.198,.064),(2.21,.064),
         (2.386,.064),(2.43,.064),(2.801,.064),(2.823,.064),(2.823,.052),(2.765,.044),(2.753,0)],
         24,["steel","brass","navy","navy","navy","steel","dark","rim","white","amber","white",
             "steel","white","brown","white","grey","white","rim","white","steel","white","steel",
             "dark","burnt","black"])
    turn(s,c,AFT,[(.072,.037),(.04,.037),(.028,.028),(.022,.016),(.018,0)],20,
         ["black","steel","blue","piston"])
    turn(s,c,AFT,[(0,0),(.003,.014),(.008,.024),(.016,.032),(.031,.039),(.05,.041)],32,"Dome")
    for a in (pi/4,3*pi/4,5*pi/4,7*pi/4):
        def pos(q,r):
            return pt(TIP+r*cos(a),8.18+q,z+r*sin(a))
        s.slab([pos(q,r) for q,r in [(.264,.058),(.339,.089),(.382,.082),(.523,.175),(.526,.058)]],
               Vector((-side*sin(a),0,cos(a)))*.006,"white","steel")
        s.rod(pos(.36,.064),pos(.52,.064),.011,"steel",8)
    fins(s,c,[(2.345,.06),(2.54,.302),(2.754,.314),(2.754,.227),(2.835,.222),(2.835,.06)],.008,True)
    s.rig(pt(3.88,9.86,z),"Stores",X,[0,0],"ext_seven_hardpoint_stations" if side<0 else None)


def pylon(m,s,x,a,b,top,low,r,body):
    pt = lambda dx,d,z:Vector(m.frame.point(x+dx,d,z))
    # Taper the web into the local underside, keeping both feet on fixed skin.
    rows = []
    for t,h,w in [(0,.22,.012),(.067,.84,.036),(.14,1,.043),(.7,1,.044),(.845,.76,.032),(1,.23,.009)]:
        d = mix(a,b,t)
        z = top(d)
        foot = mix(z,low,h)
        rows.append([s.vertex(pt(k*w,d,u),uv(51+1930*t,1412+338*v)) for k,u,v in
                     [(-1,z,0),(-1,foot+.009,1),(-.8,foot,1),(.8,foot,1),(1,foot+.009,1),(1,z,0)]])
    s.strips(rows,lambda i:"Equipment" if i in (0,4) else "steel",loop=True,caps="grey")
    for t in (.23,.655):
        d = mix(a,b,t)
        s.rod(pt(-.091,d,low+.037),pt(.091,d,low+.037),.018,"dark",8,caps=True)
        radius = body(d)
        s.rod(pt(0,d,low+.03),pt(0,d,low-.05+radius-r),.023,"steel",8)
        for k in (-1,1):
            y = k*min(.086,radius*.5)
            heel = low-.036-r+sqrt(radius*radius-y*y)
            s.rod(pt(k*.036,d,low+.077),pt(y,d,heel),.013,"steel",8)
            s.rod(pt(y,d,heel+.01),pt(y,d,heel-.019),.022,"dark",8)
        for dx in (-.043,.043):
            for dd in (-.058,.058):
                s.rod(pt(dx*.9,d+dd,low+.036),pt(dx*1.058,d+dd,low+.036),.008,"dark",6,caps=True)


def station(m,side,label,tank):
    cl = not side
    x = side*(2.405 if tank else 3.135)
    s = Part(m,"Station_CL" if cl else ("Station_Inbd" if tank else "Station_Outbd")+label)
    pt = lambda d,z:Vector(m.frame.point(x,d,z))
    if cl:
        r,z,d,l,a,b = .289,.515,5.53,5.17,6.67,9.36
        def top(q):
            return m.belly(0,q)+.008
    else:
        r,z,d,l = (.235,.739,6.70,4.04) if tank else (.137,.886,8.064,2.235)
        a,b = le_axis(abs(x))+.083,9.944
        def top(q):
            return 1.337-height(abs(x),q)
    low = z+r+.036
    c = pt(d,z)
    if tank:
        profile = [(0,0),(.004,.174),(.011,.301),(.029,.531),(.053,.735),(.091,.899),
                   (.141,.978),(.222,1),(.566,1),(.645,.982),(.71,.918),(.791,.797),(.886,.525),
                   (.968,.198),(.995,.083),(1,0)]
        wrap(s,c,AFT,[(t*l,h*r) for t,h in profile],28,(24,890,2021,1371))
        for t in (.22,.565):
            turn(s,c,AFT,[(t*l-.009,r),(t*l-.005,r+.002),(t*l+.005,r+.002),(t*l+.009,r)],24,"steel")
        for k in (-1,1):
            outline = [(t*l,u*r) for t,u in [(.761,.53),(.825,1.63),(.948,1.63),(.928,.314)]]
            s.slab([pt(d+q,z+k*h)-Vector((.005,0,0)) for q,h in outline],(.01,0,0),"grey","steel")
        turn(s,c,AFT,[(.016,.021),(.027,r*.251)],16,"red")
    else:
        turn(s,c,AFT,[(0,0),(.008,.025),(.075,.027),(.08,.048),(.146,.074),(.252,.106),
             (.284,.115),(.328,.122),(.437,r),(.777,r),(1.286,r),(1.376,r),(1.51,.12),
             (1.79,.079),(2.201,.064),(l,.058),(l,0)],28,
             ["steel","dark","steel","olive","olive","amber","olive","olive","olive","olive",
              "olive","rim","olive","olive","dark","seal"])
        for j in range(4):
            angle = pi/4+j*pi/2
            outline = [c+Vector((h*cos(angle),-q,h*sin(angle))) for q,h in
                       [(1.658,.081),(1.862,.219),(2.22,.219),(2.22,.053)]]
            s.slab(outline,Vector((-sin(angle),0,cos(angle)))*.006,"olive","dark")
    def body(q):
        profile_m = ([(l*u,r*v) for u,v in profile] if tank else
                     [(0,r),(1.376,r),(1.51,.12),(1.79,.079),(2.201,.064)])
        for (q0,r0),(q1,r1) in zip(profile_m,profile_m[1:]):
            if q-d<=q1:
                return mix(r0,r1,(q-d-q0)/(q1-q0))
        raise ValueError(q)
    pylon(m,s,x,a,b,top,low,r,body)
    s.rig(pt(a,top(a)),"Stores",X,[0,0])


class Installation:
    def __init__(self,airframe,parent,mats,fuselage):
        self.frame,self.mats = airframe,mats
        self.root = empty("WingsGearStores",parent)
        self.cowl = {}
        for side,label in SIDES:
            duct = next(o for o in fuselage.children if o.name=="Duct"+label)
            self.cowl[side] = BVHTree.FromPolygons([v.co for v in duct.data.vertices],
                                  [f.vertices[:] for f in duct.data.loop_triangles],all_triangles=True)
        self.axle = airframe.nose_axle_d
        self.nose_range = (self.axle-1.287,self.axle+.217)
        skin = next(o for o in fuselage.children if o.name=="Airframe")
        self.tree = BVHTree.FromPolygons([v.co for v in skin.data.vertices],
                                         [f.vertices[:] for f in skin.data.loop_triangles],all_triangles=True)
        windows = [(-.153,.153,*self.nose_range,1.18)]
        for side,_ in SIDES:
            windows.extend([(side*.283,side*.622,8.217,8.942,1.22),
                            (side*.274,side*.786,9.055,9.745,1.329)])
        open_skin(skin,airframe,windows)

    def belly(self,x,d):
        hit = self.tree.ray_cast(self.frame.point(x,d,0),Z)[0]
        assert hit is not None,(x,d)
        return hit.z


def build_wings_gear_stores(map_dir,airframe=F5E,*,fuselage,parent=None,rebake=True):
    assert not any(o.name=="NozzleBlanks" for o in fuselage.children)
    m = Installation(airframe,parent,materials(map_dir,rebake),fuselage)
    for side,label in SIDES:
        nozzle(m,side,label)
        wing(m,side,label)
        main_bay(m,side,label)
        leg(m,side,label)
        brake(m,side,label)
        tip_station(m,side,label)
        for tank in (False,True):
            station(m,side,label,tank)
    nose_bay(m)
    leg(m)
    station(m,0,"",True)
    bpy.context.view_layer.update()
    return m.root
