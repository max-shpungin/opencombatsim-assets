"""Tiger II lifting surfaces, running gear, exhausts and seven bare hardpoints.

SPDX-License-Identifier: LGPL-3.0-only — Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors (https://github.com/max-shpungin/opencombatsim-assets).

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
TIP = PROFILE["wingspan_with_rails_m"]/2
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


def close_feather(leaf, rows, centre, inner):
    """Add the reverse skin and narrow folded edges for backface culling."""
    # The outside plate already turns under at the exit. Carry that return
    # forward over the darker inner seal without duplicating the rolled edge.
    outer = rows if inner else rows[:4]
    back = []
    for row in outer:
        strip = []
        for idx,tex in row:
            p = leaf.verts[idx]
            radial = p-centre
            radial.y = 0
            strip.append(leaf.vertex(p+radial.normalized()*(.0008 if inner else -.0012),tex))
        back.append(strip)
    leaf.strips(back,"Equipment" if inner else "burnt",not inner)
    if not inner:
        leaf.bridge(back[-1],rows[-1],"burnt",True)
    leaf.bridge(outer[0],back[0],"rim",not inner)
    if inner:
        leaf.bridge(outer[-1],back[-1],"rim",inner)
    for k in (0,-1):
        for a,b,c,d in zip(outer,outer[1:],back,back[1:]):
            leaf.face([a[k],b[k],d[k],c[k]],"dark",inner^(k<0))
        if not inner:
            leaf.face([rows[3][k],rows[4][k],rows[5][k],rows[6][k],back[-1][k]],"rim",k<0)


def nozzle(m,side,label,formed=False):
    centre = Vector(m.frame.point(side*NOZZLE_X,NOZZLE_D,NOZZLE_Z))
    s = Part(m,"J85"+label)
    def pt(a,l,r):
        return centre+Vector((r*cos(a),-l,r*sin(a)))

    # Socket, sliding collar and the aft bearing race.
    turn(s,centre,AFT,[(-.025,.216),(.044,.219),(.051,.22),(.055,.213),(.066,.213),
         (.069,.219),(.084,.219),(.087,.216),(.116,.214),(.118,.211),(.118,.209),
         (.102,.208),(.101,.189),(.128,.186),(.128,.183),(.056,.182)],48,
         ["dark","steel","rim","black","piston","hot","dark","burnt","steel","rim","seal",
          "dark","ceramic","burnt","ceramic"])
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
        s.rod(pt(a,-.374,.052),pt(a,-.374,.186),.006,"steel",7)
        s.rod(pt(a,-.372,.053),pt(a,-.391,.186),.003,"hot",5)
        if j%2==0:
            s.rod(pt(a,-.592,.051),pt(a,-.375,.072),.004,"burnt",6)
    liner_end = len(s.verts)
    for i in range(16):
        a = tau*i/16
        step = tau/16
        # Hinge pin, ram, actuator fork and plunger.
        axis = Vector((-sin(a),0,cos(a)))
        hinge = pt(a,.108,.202)
        s.rod(hinge-axis*.021,hinge+axis*.021,.010,"steel",8,caps=True)
        for da in (-.058,.058):
            s.rod(pt(a+da,.048,.215),pt(a+da,.097,.211),.006,"dark")
            s.rod(pt(a+da,.085,.213),pt(a+da*.44,.123,.211),.004,"piston",6)
        # Independent tangent axes keep the seals centred on the moving
        # gaps. The sleeve overlaps both roots axially. Neither leaf has
        # a forward extension that can swing through the liner.
        for inner in (False,True):
            angle = a+(.5*step if inner else 0)
            pivot = pt(angle,.108,.193) if inner else hinge
            tangent = Vector((-sin(angle),0,cos(angle)))
            leaf = Part(m,"J85_Feather"+label+"_%02d"%(2*i+int(inner)))
            profile = ([(.108,.193),(.15,.197),(.30,.202),(.377,.201),(.379,.2015)] if inner else
                       [(.108,.201),(.127,.205),(.215,.207),(.358,.216),(.381,NOZZLE_EXIT_RADIUS),
                        (.381,.210),(.37,.207)])
            rows = []
            for l,r in profile:
                row = []
                t = (l-.108)/.273
                width = mix(.414,.38,t) if inner else mix(.458,.396,t)
                for k,offset in ([(-1,-.002),(-.48,0),(.48,0),(1,-.002)] if inner else
                                 [(-1,-.002),(-.84,0),(.43,0),(.85,.001),(1,-.002)]):
                    end = l-(.006*abs(k)**4 if l>=.37 else 0)
                    row.append(leaf.vertex(pt(angle+step*width*k,end,r+offset),
                               uv(38+1960*(l-.075)/.306,12+124*(3 if inner else i%3)+60+56*k)))
                rows.append(row)
            leaf.strips(rows,"Equipment",inner)
            if formed:
                close_feather(leaf,rows,centre,inner)
            if not inner:
                leaf.rod(pt(a,.121,.211),pt(a,.206,.211),.006,"steel",6,.003)
                leaf.rod(pt(a,.196,.207),pt(a,.196,.215),.005,"rim",8,caps=True)
            leaf.rig(pivot,"Nozzles",tangent,[0,-7.5])
    obj = s.emit()
    # Verification includes the socket and fixed heat shield and excludes
    # only the pivot hardware that intentionally captures the outer roots.
    obj.vertex_groups.new(name="Liner").add(list(range(liner_end)),1.,'REPLACE')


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
    def line(s,x,a,b,front_round,back_round,dense=False,cap=1.):
        # Sample the rolled leading edge more finely than the flat chord.
        top,bot = [],[]
        fractions = [0,.002,.008,.025,.06,.125,.21,.31,.43,.57,.71,.84,.94,1]
        if dense:
            fractions = list(sweep(fractions,.036))
        if m.hardware and front_round:
            fractions[-1:-1] = [1-.013/(b-a),1-.002/(b-a)]
            assert all(u<v for u,v in zip(fractions,fractions[1:]))
        for f in fractions:
            d = mix(a,b,f)
            h = height(x,d)
            if m.hardware and front_round:
                # Fold the thin edge around a narrow machined land. The
                # original section remains unchanged ahead of the return.
                h = mix(.0016 if f==1 else .00255,h,min(1.,(b-d)/.055))
            h *= cap
            top.append(point(s,x,d,h))
            bot.append(point(s,x,d,-h))
        def arc(d,sign):
            h = height(x,d)*cap
            return [point(s,x,d+sign*h*sin(j*pi/10),sign*h*cos(j*pi/10)) for j in range(1,10)]
        return top+(arc(b,1) if back_round else [])+bot[::-1]+(arc(a,-1) if front_round else [])

    s = Part(m,"WingBox"+label)
    tip = WING[-1][0]
    def bounds(x):
        a = le_axis(x)
        return (a+height(x,a)*1.18+.002,TE-height(x,TE)-.002)
    # Separate the leading fillet and inboard fixed cuff at square end ribs.
    for a,b in [(ROOT,.905),(.905,1.421),(1.421,tip)]:
        xs = list(sweep([a]+[u for u in (.87,1.2,1.32,1.4,1.55,1.75,2.5,3.52) if a<u<b]+[b],.18 if a>=1.421 else .13))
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
        for x in sweep([1.421 if leading else .905,tip],.17):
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
        stations = [lo,lo+.003,lo+.008,hi-.008,hi-.003,hi] if m.hardware else [lo,hi]
        for x in sweep(stations,.29):
            cap = min(1.,.91+min(x-lo,hi-x)*14) if m.hardware else 1.
            rows.append(line(s,x,front(x) if le else TE,le_axis(x) if le else span(x,2),not le,le,cap=cap))
        if m.hardware:
            # Avoid a collapsed UV triangle where upper and lower skins
            # previously shared the same projected coordinates.
            edge = len(rows[0])-1 if le else (len(rows[0])-9)//2-1
            s.strips(rows,lambda j: "rim" if j==edge else "Wing",side<0,True)
            for row,normal in ((rows[0],-side),(rows[-1],side)):
                m.hardware.end_rib(s,row,normal,z)
        else:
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
            # Remove the vertical cap between the inboard wing panels
            # as well. Its top half otherwise hangs through the bay roof.
            buried_cap = obj.name.startswith("WingBox") and abs(f.normal.x)>.99 and z<1.397
            if lo<x<hi and y0<y<y1 and (z<limit or buried_cap):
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
        tiers.append([s.vertex((x,y,z+level),uv(586+1415*a,1411+320*b)) for (x,y,z),a,b in outline])
    p = [Vector(v) for v,_,_ in outline]
    flip = (p[1]-p[0]).cross(p[2]-p[0]).z<0
    s.face(tiers[0],"Equipment",not flip)
    for j in (0,2,*([1] if last else []),*([3] if first else [])):
        k = (j+1)%4
        s.face([tiers[0][j],tiers[0][k],tiers[1][k],tiers[1][j]],"steel",flip)
    s.face([(v,door_uv(a,b)) for (v,_),(_,a,b) in zip(tiers[1],outline)],"Equipment",flip)


def door_uv(a,b):
    # The recessed stiffeners use an unlettered panel field.
    return uv(22+980*a,895+230*b)


def bay_uv(a,b):
    return uv(22+980*a,1153+212*b)


def well(s,points,ceiling,flip):
    rows = [[s.vertex((x,y,z+h)) for x,y,z in points] for h in (-.001,.012)]
    rows.append([s.vertex((x,y,ceiling(x))) for x,y,z in points])
    s.bridge(*rows[:2],"dark",flip,True)
    xmin,ymin = [min(p[i] for p in points) for i in (0,1)]
    dx,dy = [max(p[i] for p in points)-lo for i,lo in enumerate((xmin,ymin))]
    for i,(x,y,z) in enumerate(points):
        j = (i+1)%len(points)
        use_x = abs(points[j][0]-x)>abs(points[j][1]-y)
        def wall(k,v):
            x,y,_ = points[k]
            atlas = (bay_uv((x-xmin)/dx,v) if use_x else
                     bay_uv((y-ymin)/dy if x<0 else 1-(y-ymin)/dy,1-v))
            return rows[v+1][k][0],atlas
        s.face([wall(i,0),wall(j,0),wall(j,1),wall(i,1)],"Equipment",flip)
    s.face([(k,bay_uv((x-xmin)/dx,(y-ymin)/dy)) for (k,_),(x,y,z) in zip(rows[2],points)],
           "Equipment",flip)


def former(s,a,b,normal,width=.022,holes=0):
    """Folded hat section with a punched web and turned-in hole rims."""
    v = Vector(normal)
    axis = Vector(b)-Vector(a)
    u = axis.normalized().cross(v).normalized()
    def point(t,x,z):
        return s.vertex(Vector(a)+t*axis+x*width*u+z*v)
    height = .018 if holes else .013
    edges = [(-1.36,-.002),(-.99,.004),(-.86,height),(.86,height),(.99,.004),(1.36,-.002)]
    for section in (edges[:3],edges[-3:]):
        s.bridge(*[[point(t,x,z) for x,z in section] for t in (0,1)],
                 lambda j:"white" if j==(section[0][0]>0) else "rim")
    if not holes:
        s.bridge(*[[point(t,x,height) for x in (-.86,.86)] for t in (0,1)],"white")
        return
    for i in range(holes):
        quad = [point((i+y)/holes,x,.018) for x,y in [(-.86,0),(.86,0),(.86,1),(-.86,1)]]
        def ring(r,z):
            return [point((i+.5)/holes+sin(q)*width*r/axis.length,cos(q)*r,z)
                    for q in ((j-2.5)*pi/4 for j in range(8))]
        lip = ring(.62,.018)
        for j in range(4):
            s.face([quad[j],quad[(j+1)%4],lip[2*j+1],lip[2*j]],"white")
            s.face([quad[j],lip[2*j],lip[2*j-1]],"white")
        s.bridge(lip,ring(.51,.006),"rim",loop=True)


def press(s,corner,nx,ny,depth,skin,*,tyre_relief=False):
    """Return a continuous grid of raised webs to the underlying door skin."""
    def sample(a,b,h):
        a,b = .025+.95*a,.034+.932*b
        x,y,z = corner(a,b)
        if tyre_relief:
            # Shallow web under the tyre shoulder, full depth by the brace.
            h = skin+(h-skin)*min(1, .5+max(0,abs(abs(x)-.85)-.10)*7)
        return s.vertex((x,y,z+h),door_uv(a,b))
    def vertex(u,v,h):
        return sample((i+u)/nx,(j+v)/ny,h)
    for i in range(nx):
        for j in range(ny):
            outside = [vertex(x,y,depth) for x,y in [(0,0),(1,0),(1,1),(0,1)]]
            flip = (s.verts[outside[1][0]]-s.verts[outside[0][0]]).cross(
                     s.verts[outside[2][0]]-s.verts[outside[1][0]]).z<0
            border = [(.17,.06),(.83,.06),(.94,.17),(.94,.83),(.83,.94),(.17,.94),(.06,.83),(.06,.17)]
            lip = [vertex(u,v,depth) for u,v in border]
            for k in range(4):
                s.face([outside[k],outside[(k+1)%4],lip[2*k+1],lip[2*k]],"Equipment",flip)
                s.face([outside[k],lip[2*k],lip[2*k-1]],"Equipment",flip)
            # Unwrap the chamfer and steep return by perimeter length.
            # The narrow highlight rolls over into the occluded foot.
            def ring(scale,height,y):
                row = []
                for k,(u,v) in enumerate(border+[border[0]]):
                    idx,_ = vertex(.5+(u-.5)*scale,.5+(v-.5)*scale,height)
                    row.append((idx,uv(1100+108*k,y)))
                return row
            s.strips([ring(1,depth,1744),ring(.94,depth-.003,1753),
                      ring(.89,skin-.0015,1786)],"Equipment",flip)
    for side in (0,1):
        for along,count in enumerate((nx,ny)):
            def rail(t,h):
                a,b = (side,t) if along else (t,side)
                return sample(a,b,h)
            s.bridge(*[[rail(i/count,h) for i in range(count+1)] for h in (skin-.001,depth)],
                     "aluminium",flip^bool(side^along))


def hinge_arm(s,pivot,foot,reach):
    """Gooseneck, bushed clevis and a captured link in door coordinates."""
    start,finish = Vector(pivot),Vector(foot)
    axis = (finish-start).normalized()
    y,z = Vector(Y),Vector(Z)
    def p(t,h):
        return start.lerp(finish,t)+z*h
    # Two cheeks straddle the link at the knee and land inside the box.
    knee = p(.42,reach)
    for k in (-1,1):
        s.slab([p(t,h)+y*(k*.006) for t,h in
                [(.026,.001),(.026,.009),(.12,reach*.78),(.36,reach+.008),
                 (.55,reach+.006),(.79,reach*.5),(.91,-.004),(.64,-.004),
                 (.46,reach-.011),(.25,reach-.014),(.16,-.006)]],k*y*.006,"steel","aluminium")
    end = p(1,.005)
    for pin in (knee,end):
        s.rod(pin-y*.016,pin+y*.016,.006,"brass",8,caps=True)
    s.rod(knee,end,.005,"piston",8)
    s.rod(knee,knee.lerp(end,.42),.008,"dark",6)
    s.slab([end+axis*t+z*h-y*.010 for t,h in
            [(-.013,-.018),(-.007,.001),(.007,.001),(.015,-.018)]],y*.02,"rim","steel")


def service_unit(s,x,d,roof,side):
    """Roof-mounted accumulator, valve chest, clipped return and loom."""
    def p(u,v,h):
        return Vector(s.model.frame.point(side*(x+u),d+v,roof-h))
    def block(u,v,w,length,top,bottom,mat,cap):
        s.slab([p(u+a*w,v+b*length,top) for a,b in
                [(-1,-1),(1,-1),(1,1),(-1,1)]],(0,0,top-bottom),mat,mat,cap)
    # Rounded bottle cradled on two saddles at the valve block.
    block(0,-.152,.078,.039,0,.062,"rim","navy")
    block(-.014,.163,.068,.022,0,.054,"steel","dark")
    turn(s,p(0,0,.043),AFT,[(v,r) for v,r in
         [(-.12,.011),(-.093,.011),(-.086,.022),(-.067,.029),
          (.067,.029),(.086,.022),(.095,.009),(.15,.009)]],
         10,["brass","steel","rim","blue","rim","steel","dark"])
    for v in (-.051,.051):
        block(0,v,.025,.010,0,.033,"rim","rim")
        s.rod(p(0,v-.008,.043),p(0,v+.008,.043),.031,"aluminium",10)
    for u in (-.046,0,.046):
        s.rod(p(u,-.152,.061),p(u,-.152,.073),.012,"brass",6,caps=True)
    for k,mat in enumerate(("seal","steel","navy")):
        u = (-.061,-.043,.052)[k]
        path = [p(u,v,h) for v,h in [(-.115,.039),(-.071,.039),(-.048,.045),
                (.081,.045),(.114,.033),(.146,.033)]]
        s.pipe(path,.007 if not k else .005,mat,6)
        for a,b in ((0,1),(-1,-2)):
            s.rod(path[a],path[a].lerp(path[b],.57),.009,"blue" if k==1 else "brass",6)
    block(-.052,.017,.019,.008,0,.054,"steel","rim")
    block(.052,.017,.010,.008,0,.054,"steel","rim")


def lock_hook(s,x,d,roof,side,sign):
    """Forked bracket and stepped latch under a structural frame."""
    def p(u,v,h):
        return Vector(s.model.frame.point(side*(x+u),d+v*sign,roof-h))
    for k in (-1,1):
        s.slab([p(k*.008,v,h) for v,h in
                [(-.038,0),(.04,0),(.011,.049),(-.011,.049)]],
               (k*side*.008,0,0),"steel","rim")
    s.slab([p(-.007,v,h) for v,h in
            [(-.013,.024),(.015,.028),(.01,.055),(-.006,.067),(-.004,.076),
             (.021,.079),(.012,.093),(-.018,.092),(-.027,.070),(-.015,.049)]],
           (side*.014,0,0),"dark","steel")
    s.rod(p(-.021,0,.037),p(.021,0,.037),.009,"brass",8,caps=True)


def lines(s,path,across,spacing=.019):
    for end,near in [(path[0],path[1]),(path[-1],path[-2])]:
        u = (Vector(near)-Vector(end)).normalized()
        v = Vector(across)
        w = u.cross(v)
        s.slab([Vector(end)+u*.012+w*x+v*y for x,y in
                [(-.016,-.014),(.016,-.014),(.016,2*spacing+.014),(-.016,2*spacing+.014)]],
               -u*.016,"rim","aluminium")
    # Saddle clamps bear on the sidewall rather than hovering on the run.
    if s.name.startswith(("MainWell","NoseWell")):
        nose = s.name=="NoseWell"
        for a,b in ((2,3),) if nose else ((0,1),(3,4)):
            l,r = Vector(path[a]),Vector(path[b])
            axis = (r-l).normalized()
            normal = Vector(X) if nose else Vector((0,-1 if l.y<-2 else 1,0))
            for t in ((.21,.68) if nose else (.5,)):
                c = l.lerp(r,t)
                s.slab([c+axis*.008+Vector(across)*h+normal*w for w,h in
                        [(-.010,-.011),(.037,-.011),(.037,.049),(-.010,.049)]],
                       -axis*.016,"aluminium","steel")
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
    if m.hardware:
        s = m.hardware.brake(m,side,label,base,pivot)
        return brake_actuator(m,side,label,s,f,pt,base,pivot,(x0+x1)/2)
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
        return s.pt(side*x,d,base(x,d)+h,uv(587+(d-start)/(end-start)*1416,1412+(x-l)/(r-l)*319))
    for i in range(nx):
        for j in range(ny):
            cx,cd = l+(i+.5)*dx,start+(j+.5)*dy
            rings = []
            for outer,h in [(True,0),(False,0),(False,.009),(True,.009)]:
                row = []
                for k in range(12):
                    if outer and k%3!=1:
                        row.append(None)
                        continue
                    u,v = cos(tau*(k+.5)/12),sin(tau*(k+.5)/12)
                    t = .5/max(abs(u),abs(v))
                    row.append(node(cx+(dx*t if outer else .024)*u,cd+(dy*t if outer else .024)*v,h))
                rings.append(row)
            # Only the four corners are needed on the outer rectangle.
            # The bore retains its complete 12-sample smooth cylinder.
            s.bridge(rings[1],rings[2],"steel",side<0,True)
            for face,hole,mat,flip in [(rings[0],rings[1],"Equipment",side<0),
                                       (rings[3],rings[2],"white",side>0)]:
                for k in (1,4,7,10):
                    start_pt,end_pt = face[k],face[(k+3)%12]
                    h0,h1,h2,h3 = [hole[(k+t)%12] for t in range(4)]
                    for tri in ((start_pt,end_pt,h2),(start_pt,h2,h1),
                                (start_pt,h1,h0),(end_pt,h3,h2)):
                        s.face(tri,mat,flip)
    path = [(l,start),(r,start),(r,end),(l,end)]
    s.bridge(*[[node(x,d,h) for x,d in path] for h in (0,.009)],"steel",side>0,True)
    for x in [l+.005,(l+r)*.5,r-.005]:
        s.slab([pt(x,d,base(x,d)+h) for d,h in [(start,.007),(start,.024),(end-.03,.018),(end,.008)]],
               (side*.006,0,0),"grey","white")
    mid = (l+r)/2
    brake_actuator(m,side,label,s,f,pt,base,pivot,mid)


def brake_actuator(m,side,label,s,f,pt,base,pivot,mid):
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
    for d in (a+.02,a+.26,a+.69,b-.4,b-.18):
        for side,_ in SIDES:
            x = side*w
            former(f,pt(x,d,1.054),pt(x,d,1.566),(-side,0,0),holes=3)
        former(f,pt(-w,d,1.566),pt(w,d,1.566),(0,0,-1),holes=3)
    for x in (-.058,.058):
        former(f,pt(x,a,1.567),pt(x,b-.145,1.567),(0,0,-1),.016)
    for k in (-1,1):
        former(f,pt(k*w,a,1.076),pt(k*w,b,1.076),(-k,0,0),.014)
    # Cranked pressure bulkhead under the forward end of the tub.
    # Carry the roof down in front of the liner, then aft over the bearing.
    knees = [(b-.145,1.567),(b-.145,1.388),(b-.092,1.264),(b,1.25)]
    f.strips([[f.pt(x,d,z,bay_uv(u,.96-.27*i)) for u,x in enumerate((-w,w))]
              for i,(d,z) in enumerate(knees)],"Equipment",True)
    for d,z in knees[1:3]:
        former(f,pt(-w,d,z),pt(w,d,z),Y,.017)
    ram(f,Vector(pt(-.107,b-.145,1.474)),Vector(pt(-.107,m.axle,1.289)),.021)
    f.rod(pt(-w,m.axle,1.289),pt(-.091,m.axle,1.289),.016,"steel",10,caps=True)
    lines(f,[pt(.127,d,z) for d,z in [(a,1.362),(a+.08,1.362),(a+.126,1.38),
          (b-.25,1.38),(b-.204,1.41),(b-.145,1.41)]],Z)
    service_unit(f,0,3.79,1.567,1)
    lock_hook(f,-.099,3.515,1.567,1,1)
    lock_hook(f,.098,4.105,1.567,1,-1)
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
        press(s,lambda u,v:pt(.285*(v-.5),mix(lo,hi,u),m.belly(.285*(v-.5),mix(lo,hi,u))-.003),
              5 if not i else 2,2,.030,.007)
        if m.hardware:
            m.hardware.nose_return(s,pt,m,lo,hi,w-.003)
        for d in ((a+.14,b-.51) if not i else (b-.12,)):
            hinge_arm(s,pt(-w+.006,d,1.005),pt(-.044,d,1.027),.042)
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
        return sample([(.274,1.504),(.61,1.504),(.76,1.37),(.96,1.349),(1.26,1.321),(1.74,1.317)],abs(x))
    xs = [left,.46,.61,.76,.96,1.26,1.57,right]
    for x,y in zip(xs,xs[1:]):
        s.face([s.pt(side*t,d,roof(t),bay_uv((t-left)/(right-left) if side<0 else (right-t)/(right-left),(d-a)/(b-a)))
                for t,d in [(x,a),(y,a),(y,b),(x,b)]],"Equipment",side<0)
    for d,sg in ((a,-1),(b,1)):
        s.strips([[s.pt(side*x,d,z,bay_uv((x-left)/(right-left) if side*sg<0 else (right-x)/(right-left),1-v))
                   for v,z in enumerate((fair_z(x),roof(x)))] for x in xs],"Equipment",side*sg<0)
        # Blend the stepped opening back into the belly and the lower foil.
        rows = []
        for x in xs:
            dd = d+sg*(.018+.134*min(1,(x-left)/.68))
            outer = m.belly(x,dd) if x<ROOT else 1.33-height(x,dd)
            rows.append([s.pt(side*x,d,fair_z(x)),s.pt(side*x,mix(d,dd,.4),mix(fair_z(x),outer,.26)),
                         s.pt(side*x,dd,outer+.006)])
        # On the revised surround, face the ramp out into the airstream.
        if getattr(m.hardware,"well_return",None):
            m.hardware.well_return(s,rows,side*sg>0)
        else:
            s.strips(rows,"grey",side*sg<0)
        for x in (.38,.64,.79,.99,1.24,1.52,1.69):
            former(s,pt(x,d,fair_z(x)+.022),pt(x,d,roof(x)),(0,sg,0),
                   holes=2 if x<.70 else 0)
        for x,y in zip(xs,xs[1:]):
            former(s,pt(x,d,roof(x)-.023),pt(y,d,roof(y)-.023),(0,sg,0),.014)
        lines(s,[pt(x,d-sg*.037,z) for x,z in [(left,1.181),(.648,1.181),(.724,1.209),
                (.806,1.232),(1.64,1.232),(right,1.247)]],Z)
    for x in (left,right):
        s.face([s.pt(side*x,d,z,bay_uv((d-a)/(b-a),v)) for d,z,v in
                [(a,fair_z(x),0),(b,fair_z(x),0),(b,roof(x),1),(a,roof(x),1)]],"Equipment", (x==left)==(side>0))
    for x in (.42,.58,.905,1.12,1.38):
        former(s,pt(x,a,roof(x)),pt(x,b,roof(x)),(0,0,-1),holes=3 if x<1.3 else 0)
    for d in (9.22,9.58):
        for x,y in zip(xs,xs[1:]):
            former(s,pt(x,d,roof(x)),pt(y,d,roof(y)),(0,0,-1),.013)
    for x,z in ((.292,1.475),(.687,1.416)):
        s.rod(pt(x,9.655,z),pt(x,9.655,roof(x)+.006),.021,"rim",10)
        s.rod(pt(x,9.629,z),pt(x,9.683,z),.015,"steel",10,caps=True)
    ram(s,Vector(pt(.292,9.655,1.475)),Vector(pt(.687,9.655,1.416)),.019)
    s.strips([[s.pt(side*x,d,z) for x,z in [(right,fair_z(right)),(1.81,1.241),
               (1.87,1.337-height(1.87,d))]] for d in (a,b)],"grey",side>0)
    service_unit(s,.497,9.377,1.504,side)
    lock_hook(s,.357,9.32,1.504,side,1)
    lock_hook(s,1.24,9.181,roof(1.24),side,-1)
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
            rim(door,[corner(x,-1),corner(y,-1),corner(y,1),corner(x,1)],.006,first=x==start,last=y==stop)
            if not inner and y>.94:
                for k in (-1,1):
                    shell = Part(m,"FixedCuff")
                    def filler(t,l):
                        return pt(t,MAIN_AXLE_D+k*(.345 if l else edge(t)+.002),fair_z(t))
                    shell.slab([filler(x,0),filler(y,0),filler(y,1),filler(x,1)],(0,0,.009),"grey")
                    shell.emit()
        def panel(u,v):
            if inner:
                x = mix(start,stop,u)
            else:
                # Follow the two shoulder breaks exactly at cell boundaries.
                knots = (start+.02,.764,.94,1.13,1.354,stop-.02)
                t = min(5,max(0,(u-.025)*5/.95))
                i = min(4,int(t))
                x = mix(knots[i],knots[i+1],t-i)
            return pt(x,MAIN_AXLE_D+(2*v-1)*edge(x),fair_z(x))
        press(door,panel,2 if inner else 5,3 if inner else 2,.034 if inner else .018,.006,tyre_relief=not inner)
        if m.hardware:
            m.hardware.main_return(door,pt,xx,edge,side,inner)
        if inner:
            for d in (9.301,9.499):
                # Relieve the clevis knee where the tyre passes at 77% retraction.
                reach = .031 if getattr(m,'installed',False) else .048
                hinge_arm(door,pt(left,d,1.058),pt(.414,d,1.088),reach)
            door.rig(pt(left,MAIN_AXLE_D,1.058),"NoseDoors",Y,[0,-side*78],rest=side*78)
        else:
            for d in (9.252,9.548):
                hinge_arm(door,pt(PIVOT,d,LEG_Z),pt(1.478,d,1.17),.032)
            door.rig(pt(PIVOT,MAIN_AXLE_D,LEG_Z),"Gear",Y,[0,side*FOLD],rest=-side*FOLD)
    end = Part(m,"TrunnionCuff"+label)
    for lo,hi,inside in ((a,9.231,1.604),(9.231,9.569,1.733),(9.569,b,1.604)):
        end.slab([pt(x,d,fair_z(x)) for x,d in [(inside,lo),(right,lo),(right,hi),(inside,hi)]],
                 (0,0,.008),"grey")
    end.emit()
    cuff = Part(m,"TrunnionDoor"+label)
    if m.hardware:
        m.hardware.cuff(cuff,pt,side)
    else:
        cuff.slab([pt(x,d,fair_z(x)) for x,d in [(1.605,9.235),(1.731,9.235),(1.731,9.565),(1.605,9.565)]],
                  (0,0,.006),"grey","steel")
    cuff.rig(pt(1.731,9.4,fair_z(1.731)),"NoseDoors",Y,[0,side*112],rest=-side*112)


def wheel(s,hub,side,r):
    # Continuous shoulder radii and four recessed circumferential tread cuts.
    section = [(-.197,.50),(-.287,.67),(-.295,.77),(-.27,.89),(-.195,.989)]
    tread = list(section)
    for x in (-.147,-.049,.049,.147):
        tread.extend([(x-.017,1),(x,.957),(x+.017,1)])
    tread.extend([(-x,y) for x,y in section[::-1]])
    # Unwrap the two sidewalls by profile index rather than axial
    # distance so the raised lettering follows the changing shoulder.
    rows = []
    n = 48 if s.model.hardware else 32
    for j,(x,y) in enumerate(tread):
        v = min(j,len(tread)-1-j,5)/5
        rows.append([s.vertex(hub+r*Vector((side*x,y*cos(tau*k/n),side*y*sin(tau*k/n))),
                              uv(23+1000*((n-k) if j>10 else k)/n,1785-40*v)) for k in range(n+1)])
    s.strips(rows,["Equipment" if i<5 or i>=16 else "tread" if (i-5)%3!=2 else "rubber"
                   for i in range(len(tread)-1)])
    rubber_end = len(s.verts)
    for sign in (-1,1):
        axis = Vector((side*sign,0,0))
        def dish(profile,mats,n=24):
            turn(s,hub,axis,[(x*r,y*r) for x,y in profile],n,mats)
        if s.model.hardware:
            s.model.hardware.rim(s,hub,axis,r,20 if sign<0 and r>.25 else 24)
        else:
            dish([(0,.506),(.228,.536),(.25,.522),(.247,.468),(.121,.442),(.108,.413)],
                 ["dark","aluminium","white","rim","white"])
        if sign<0 and r>.25:
            # Alternating heat sinks, vent channels and floating friction
            # plates. Caliper bridges the exposed inboard edge of the pack.
            profile = [(.108,.413),(.133,.405),(.144,.371),(.160,.366),(.168,.383),
                  (.181,.383),(.188,.366),(.20,.366),(.209,.383),(.228,.382),
                  (.232,.263),(.243,.245),(.244,.12),(.257,.10),(.258,0)]
            mats = ["rim","dark","black","dark","steel","dark","black","dark",
                    "steel","burnt","dark","rim","steel","seal"]
            if s.model.hardware:
                dish(profile[:10],mats[:9],20)
                s.model.hardware.vents(s,hub,axis,r)
                dish(profile[10:],mats[10:],20)
            else:
                dish(profile,mats,20)
                for j in range(20):
                    angle = tau*j/20
                    s.face([s.vertex(hub+r*(axis*.2318+Vector((0,cos(angle+a),sin(angle+a)))*b))
                            for a,b in [(-.025,.298),(.026,.293),(.096,.35),(.047,.354)]],
                           "black",side<0)
            for j in (-1,0,1):
                angle = pi+j*.43
                radial = Vector((0,cos(angle),sin(angle)))
                p = hub+radial*r*.329
                s.rod(p+axis*.06,p+axis*.080,.024,"dark",10,.021,True)
                s.rod(p+axis*.079,p+axis*.084,.013,"steel",8,caps=True)
            s.slab([hub+axis*.057+Vector((0,y,z)) for y,z in
                    [(-.083,-.066),(-.111,-.047),(-.123,0),(-.111,.047),(-.083,.066),
                     (-.05,.042),(-.066,0),(-.05,-.042)]],axis*.016,"steel","rim","aluminium")
            continue
        # Eight recessed oval vents with a rolled casting lip. The web
        # bridges both turned rings and has no face behind the recess.
        dish([(.116,.224),(.143,.191),(.21,.175),(.221,.158),(.222,.123),
              (.25,.099),(.251,.073),(.26,0)],["white","rim","white","steel","dark","steel","aluminium"])
        def spoke(angle,rad,depth):
            return s.vertex(hub+r*(Vector((0,cos(angle),sin(angle)))*rad+axis*depth))
        for j in range(8):
            a = tau*(j+.5)/8
            # Sample the two concentric rims on the same 24-sided boundary.
            outer = [spoke(a+i*pi/12,y,x) for y,x,indices in
                     [(.413,.108,(-1.5,-.5,.5,1.5)),(.224,.116,(1.5,.5,-.5,-1.5))] for i in indices]
            rows = [outer]
            for depth,width in ((.125,1),(.092,.79)):
                rows.append([spoke(a+k*.165*width,.315+h*.070*width,depth)
                             for k,h in [(-1,.4),(-.41,1),(.41,1),(1,.4),
                                         (1,-.42),(.41,-1),(-.41,-1),(-1,-.42)]])
            s.strips(rows,["white","rim"],side*sign<0,True)
            s.face(rows[-1],"seal",side*sign<0)
            v = Vector((0,cos(a+pi/8),sin(a+pi/8)))
            p = hub+r*(.32*v+.108*axis)
            turn(s,p,axis,[(0,.033*r),(.008,.026*r),(.008,0)],8,["dark","steel"])
    return rubber_end


def forging(s,a,b,width,height,normal,ratio=.64):
    """Tapered drop forging with bevelled arrises and inset web faces."""
    u = Vector(normal).normalized()
    v = (b-a).normalized().cross(u).normalized()
    u = v.cross((b-a).normalized())
    shape = [(-.69,-1),(.69,-1),(1,-.65),(1,.65),(.69,1),(-.69,1),(-1,.65),(-1,-.65)]
    rings = [[s.vertex(p+k*(x*width*u+y*height*v)) for x,y in shape] for p,k in ((a,1),(b,ratio))]
    for j in (0,1,3,4,5,7):
        s.bridge(*[[row[j],row[(j+1)%8]] for row in rings],"white" if j%2==0 else "aluminium")
    s.face(rings[0],"rim",True)
    s.face(rings[1],"rim")
    for sign in (-1,1):
        loop = [s.vertex(a.lerp(b,t)+mix(1,ratio,t)*(width*sign*u+height*y*v))
                for t,y in ((.13,-.55),(.85,-.50),(.92,0),(.85,.50),(.13,.55),(.07,0))]
        edges = (2,3) if sign>0 else (6,7)
        outside = [rings[i][j] for i,j in [(0,edges[0]),(1,edges[0]),(1,edges[1]),(0,edges[1])]]
        if sign<0:
            loop = [loop[j] for j in (4,3,2,1,0,5)]
        for j,k in enumerate((0,1,3,4)):
            s.face([outside[(j+1)%4],outside[j],loop[k],loop[(k+1)%6]],"white")
            if j%2:
                s.face([outside[(j+1)%4],loop[(k+1)%6],loop[(k+2)%6]],"white")
        inset = [s.vertex(s.verts[i]-sign*width*.27*u) for i,_ in loop]
        s.bridge(loop,inset,"rim",True,True)
        s.face(inset,"grey",True)


def ram(s,a,b,r):
    v = b-a
    turn(s,a,v,[(u*v.length,k*r) for u,k in [(0,.79),(.08,1),(.58,1),(.61,1.13),
         (.68,1.13),(.68,.56),(1,.56)]],10,["rim","white","brass","steel","seal","piston"])


def leg(m,side=1,label="_Nose"):
    nose = label=="_Nose"
    s = Part(m,"LandingGear"+("_Nose" if nose else "_Main"+label))
    d = m.axle if nose else MAIN_AXLE_D
    r = .205 if nose else .29
    p = lambda x,q,z:Vector(m.frame.point(side*x,d+q,z))
    pivot = p(0 if nose else PIVOT,0,NOSE_Z if nose else LEG_Z)
    axle = p(0 if nose else TREAD,0,r)
    fork = p(0 if nose else 1.779,0,.45 if nose else .64)
    rubber_end = wheel(s,axle,side,r)
    wheel_end = len(s.verts)
    axis = (fork-pivot).normalized()
    length = (fork-pivot).length
    profile = [(0,.057),(.073,.057),(.084,.047),(.132,.047),(.132,.042),(.41,.042),
               (.416,.052),(.454,.052),(.464,.043),(.49,.043),(.49,.032),(.72,.032),
               (.72,.045),(.765,.045),(.784,.039),(.903,.039),(.913,.042),(.970,.042),(1,.034)]
    turn(s,pivot,axis,[(u*length,w*(.89 if nose else 1)) for u,w in profile],16,
         ["rim","steel","white","steel","white","grey","rim","dark","white","steel","piston",
          "dark","white","rim","grey","steel","white","rim"],"steel")
    def loc(t,offset=0,shift=0):
        return pivot.lerp(fork,t)+Vector((side*shift,-offset,0))
    wrap(s,pivot,axis,[(.141*length,.038 if nose else .043),(.405*length,.038 if nose else .043)],
         16,(71,1411,656,1730))
    for t in (.18,.376,.81,.896):
        rad = (.038 if nose else .043) if t<.4 else (.035 if nose else .039)
        turn(s,loc(t),axis,[(0,rad-.001),(.002,rad+.003),(.010,rad+.003),(.012,rad-.001)],
             12,["dark","steel","rim"])
    # A forged castering fork and a floating, twin-bracket lamp bowl.
    if nose:
        for k in (-1,1):
            forging(s,p(k*.076,0,.432),p(k*.076,0,r),.012,.037,X,.57)
            s.rod(p(k*.076,0,.431),p(k*.043,0,.459),.026,"white",12,.032)
            s.rod(p(k*.062,0,r),p(k*.091,0,r),.025,"aluminium",12,caps=True)
        s.rod(p(-.066,0,.458),p(.066,0,.458),.032,"white",14,caps=True)
        s.rod(p(-.094,0,r),p(.094,0,r),.015,"steel",12,caps=True)
        s.rod(p(-.11,0,NOSE_Z),p(.11,0,NOSE_Z),.047,"rim",16)
        turn(s,loc(.31),axis,[(0,.04),(.008,.052),(.046,.052),(.051,.045),
             (.056,.05),(.076,.05),(.084,.038)],16,["steel","white","dark","steel","rim","steel"])
        ram(s,loc(.136,.016,-.045),loc(.395,.041,-.045),.017)
        s.rod(loc(.395,.041,-.055),loc(.395,.02,-.011),.012,"brass",10,caps=True)
        lamp = loc(.257,-.087)
        for k in (-1,1):
            s.slab([lamp+Vector((k*.047,y,z)) for y,z in
                    [(-.018,.017),(-.084,.04),(-.084,-.04),(-.018,-.017)]],
                   (-k*.016,0,0),"white","steel")
        turn(s,lamp,Y,[(-.045,0),(-.039,.031),(-.02,.046),(.011,.049),(.018,.046),
             (.018,.041),(.012,.039),(.004,.032),(-.011,.016),(.001,.009),(.009,0)],20,
             ["dark","rim","white","steel","aluminium","seal","piston","steel","piston","chalk"])
        turn(s,lamp,Y,[(.012,.04),(.015,.024),(.016,0)],20,"Dome")
    else:
        turn(s,fork,(0,0,-1),[(0,.033),(.024,.035),(.278,.031),(.31,.037),(.351,.037)],
             14,["steel","white","rim","white"],"steel")
        s.rod(p(1.736,0,r),p(1.943,0,r),.034,"steel",16,caps=True)
        turn(s,pivot,Y,[(-.119,.033),(-.116,.047),(-.07,.047),(-.055,.059),(.055,.059),
             (.07,.047),(.116,.047),(.119,.033)],14,["steel","rim","white","white","white","rim","steel"])
        turn(s,loc(.105),axis,[(0,.046),(.017,.054),(.061,.054),(.07,.048),(.09,.048),
             (.096,.042)],16,["white","aluminium","rim","steel","white"])
    # Clevis cheeks straddle the two knees. Captive pins pass through
    # the forged eyes and recessed bronze bushes on the outboard faces.
    for t,o in ((.444,.032),(.587,.112),(.761,.031)):
        s.rod(loc(t,o,-.041),loc(t,o,.041),.016,"rim",12,caps=True)
        s.rod(loc(t,o,-.046),loc(t,o,.046),.009,"brass",10,caps=True)
    for k in (-1,1):
        for t,x in ((.444,.028),(.761,.012)):
            forging(s,loc(t,.032,k*x),loc(.587,.112,k*x),.008,.015,X,.78)
    turn(s,loc(.475),axis,[(0,.042),(.013,.045),(.023,.045),(.025,.034),(.031,.034)],16,
         ["rim","aluminium","dark","seal"])
    # A restrained service loop follows the oleo back to the brake union.
    hose = [loc(t,q,x) for t,q,x in [(.06,-.016,.017),(.106,-.042,.034),(.23,-.049,.03),
            (.405,-.049,.03),(.514,-.067,.027),(.585,-.079,.029),(.65,-.075,.023),(.76,-.052,.023)]]
    hose.extend([p(.073,-.049,.381),p(.083,-.033,.264),p(.08,0,.21)] if nose else
                [loc(.915,-.047,.011),p(1.773,-.044,.576),p(1.772,-.046,.47),
                 p(1.779,-.068,.395),p(1.796,-.087,.357),p(1.831,-.101,.33)])
    s.pipe(hose,.006,"seal",8)
    for t in (.225,.391,.768):
        x = .023 if t>.7 else .030
        s.rod(loc(t,-.056,x),loc(t,-.018,.012),.009,"brass",8)
        s.rod(loc(t-.008,-.05,x),loc(t+.008,-.05,x),.009,"aluminium",8)
    if m.hardware:
        m.hardware.oleo(s,p,loc,axis,side,nose)
        if not nose:
            m.hardware.brace.build(s,pivot,side)
    if nose:
        for k in (-1,1):
            s.rod(loc(.071,.12,k*.068),loc(.325,.018,k*.021),.019,"rim",10,.013)
            s.rod(loc(.071,.12,k*.068),loc(.071,0,k*.03),.015,"steel")
        gear = s.rig(pivot,"Gear",X,[0,94],"ext_tricycle_gear_and_speedbrakes")
    else:
        # Two load paths from the trunnion to the lug and a shorter
        # over-centre downlock. Keep the ram inside the folded cuff.
        for k in (-1,1):
            forging(s,loc(.01,k*.109),loc(.30,k*.036),.016,.020,X,.65)
        ram(s,loc(.016,-.119,-.021),loc(.367,-.029,-.021),.016)
        s.rod(loc(.302,.033,-.035),loc(.302,.033,.035),.013,"steel",10,caps=True)
        forging(s,loc(.139,.082,.01),loc(.302,.033,.018),.009,.014,X,.75)
        s.rod(p(1.775,-.045,.47),p(1.777,-.024,.47),.011,"steel",8)
        s.rod(p(1.831,-.106,.331),p(1.831,-.077,.326),.010,"brass",8)
        gear = s.rig(pivot,"Gear",Y,[0,side*FOLD],"ext_main_gear"+label.lower())
    gear.vertex_groups.new(name="Tyre").add(list(range(rubber_end)),1.,'REPLACE')
    gear.vertex_groups.new(name="Leg").add(list(range(wheel_end,len(s.verts))),1.,'REPLACE')


def connector(s,base,axis,r):
    # Turned socket with a recessed dielectric face and a keyed centre.
    turn(s,base,axis,[(r*t,r*w) for t,w in
         [(0,1),(.62,1),(.78,.88),(.78,.71),(.4,.71),(.4,.20),(.64,.20),(.64,0)]],
         8,["dark","steel","aluminium","seal","navy","brass","brass"])


def tip_station(m,side,label):
    s = Part(m,"Station_Tip"+label)
    pt = lambda x,d,h:Vector(m.frame.point(side*x,d,WING[-1][3]+h))
    # Thin wing adapter, separate from the full-length extrusion. Stop
    # short of the round noses of both controls at their closest point.
    rows = []
    for d,f in [(9.593,.48),(9.655,1),(9.952,1),(10.005,.56)]:
        rows.append([s.vertex(pt(x,d,h*f)) for x,h in
                     [(3.878,-.010),(3.944,-.038),(3.96,-.038),(3.96,.038),
                      (3.944,.038),(3.878,.010)]])
    s.strips(rows,"grey",side<0,True,"steel")
    # Undercut dovetail. Both lips surround a deep open channel, with
    # shorter polished lands on the shoulders of the extrusion.
    rows = []
    profile = [(3.945,-.038),(3.966,-.059),(4.036,-.059),(4.056,-.047),
               (4.056,-.025),(TIP,-.021),(TIP,-.015),(4.039,-.025),
               (4.033,-.020),(4.033,.020)]
    profile += [(x,-h) for x,h in profile[-3::-1]]
    for d,f in [(8.56,.44),(8.603,.78),(8.693,1),(10.38,1),(10.47,.76),(10.5,.46)]:
        rows.append([s.vertex(pt(x,d,h*f),uv(1051+961*(d-8.56)/1.94,
                     1210+142*(x-3.966)/.070 if abs(h)==.059 else 1281-70*h/.059))
                     for x,h in profile])
    mats = ["grey","Equipment","steel","Equipment","dark","aluminium","steel","dark","seal"]
    # Map a single bolt run to each face flanking the dovetail.
    for row in rows:
        for j in (3,4,-4,-5):
            idx,(u,_) = row[j]
            row[j] = idx,(u,1-(1211 if j in (3,-4) else 1255)/2048)
    faces = mats+mats[-2::-1]+["Equipment"]
    s.strips(rows,faces.__getitem__,side<0,True,"dark")
    for d,sign in [(8.723,1),(10.31,-1)]:
        s.slab([pt(x,d+sign*t,-.013) for x,t in
                [(4.032,-.035),(4.05,-.035),(4.063,-.009),(4.063,.018),(4.032,.018)]],
               (0,0,.026),"steel","rim","aluminium")
        for k in (-1,1):
            h = .038*k
            turn(s,pt(4.055,d,h),(side,0,0),[(0,.010),(.006,.010),(.006,.007),(.008,.007),(.008,0)],
                 6,["dark","steel","dark","aluminium"])
    for d in (9.04,9.61,10.08):
        for k in (-1,1):
            s.slab([pt(x,d+t,k*.029) for x,t in
                    [(4.055,-.049),(4.063,-.037),(4.063,.037),(4.055,.049)]],
                   (0,0,k*.015),"seal","dark")
    s.slab([pt(x,d,-.014) for x,d in [(4.032,9.78),(4.049,9.8),(4.049,9.88),(4.032,9.89)]],
           (0,0,.028),"dark","steel")
    connector(s,pt(4.048,9.84,0),(side,0,0),.013)
    s.rig(pt(TIP,9.86,0),"Stations",X,[0,0],"ext_seven_hardpoint_stations" if side<0 else None)


def station(m,side,label,inboard):
    cl = not side
    x = side*(2.405 if inboard else 3.135)
    s = Part(m,"Station_CL" if cl else ("Station_Inbd" if inboard else "Station_Outbd")+label)
    pt = lambda dx,d,z:Vector(m.frame.point(x+dx,d,z))
    a,b,low = (6.67,9.36,.84) if cl else (le_axis(abs(x))+.091,9.944,1.01 if inboard else 1.06)
    # Seat the flared fairing against the local underside on both sides.
    # Bridge around the re-entrant rack cavity, leaving the bottom open.
    rows = []
    for t,h,w in [(0,.19,.007),(.044,.65,.027),(.13,1,.041),(.19,1,.044),
                  (.725,1,.044),(.79,1,.041),(.91,.59,.025),(1,.14,.005)]:
        d = mix(a,b,t)
        ends = []
        for k in (-1,1):
            z = (m.belly(k*w,d) if cl else 1.33-height(abs(x+k*w),d))+.003
            foot = mix(z,low,h)
            shape = [(1.24,z),(1.18,z-.012),(1,z-.023),(.98,foot+.009*h),
                     (.82,foot),(.52,foot),(.45,foot+.006*h),(.45,foot+.045*h)]
            ends.append([s.vertex(pt(k*w*u,d,v),uv(1052+(t if k<0 else 1-t)*960,
                         900+266*(z-v)/(z-foot))) for u,v in shape])
        rows.append(ends[0]+ends[1][::-1])
    mats = ["dark","aluminium","Equipment","grey","steel","dark","inner","seal"]
    faces = mats+mats[-2::-1]+["grey"]
    s.strips(rows,faces.__getitem__,loop=True,caps="grey")
    for sign in (-1,1):
        d = mix(a,b,.45+sign*.205)
        for k in (-1,1):
            # Splayed brace with a locking nut, adjuster and swivel shoe.
            if m.hardware:
                m.hardware.shoe(s,pt,k,d,low)
                continue
            s.slab([pt(k*u,d-.016,low+v) for u,v in
                    [(.041,.091),(.058,.084),(.108,.019),(.096,.004),(.042,.032)]],
                   (0,.032,0),"steel","rim")
            toe = pt(k*.107,d,low-.028)
            axis = Vector((-k*.26,0,1)).normalized()
            turn(s,toe,axis,[(0,0),(0,.024),(.009,.024),(.013,.01),(.031,.01),
                 (.031,.016),(.044,.016),(.044,.009),(.064,.009),(.064,0)],6,
                 ["seal","dark","steel","piston","rim","brass","rim","steel","dark"])
        # Captive paired hooks swing from cross pins inside the recess.
        d = mix(a,b,.45+sign*.143)
        if m.hardware:
            m.hardware.hook(s,pt,d,sign,low)
            continue
        s.slab([pt(-.01,d+sign*u,low+v) for u,v in
                [(-.014,.046),(.014,.046),(.013,-.011),(.001,-.026),
                 (-.026,-.026),(-.029,-.015),(-.009,-.009)]],(.020,0,0),"steel","dark")
        s.rod(pt(-.047,d,low+.026),pt(.047,d,low+.026),.009,"dark",8,caps=True)
    connector(s,pt(0,mix(a,b,.45),low+.046),(0,0,-1),.019)
    s.rig(pt(0,mix(a,b,.45),low),"Stations",X,[0,0])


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
                            (side*.274,side*.786,9.055,9.745,1.388)])
        open_skin(skin,airframe,windows)

    def belly(self,x,d):
        hit = self.tree.ray_cast(self.frame.point(x,d,0),Z)[0]
        assert hit is not None,(x,d)
        return hit.z


def build_wings_gear_stores(map_dir,airframe=F5E,*,fuselage,parent=None,rebake=True,installed=False,
                            formed_petals=False,hardware=None):
    assert not any(o.name=="NozzleBlanks" for o in fuselage.children)
    m = Installation(airframe,parent,materials(map_dir,rebake),fuselage)
    m.installed = installed
    m.hardware = hardware
    for side,label in SIDES:
        nozzle(m,side,label,formed_petals)
        wing(m,side,label)
        main_bay(m,side,label)
        leg(m,side,label)
        brake(m,side,label)
        tip_station(m,side,label)
        for inboard in (False,True):
            station(m,side,label,inboard)
    nose_bay(m)
    leg(m)
    station(m,0,"",True)
    bpy.context.view_layer.update()
    return m.root
