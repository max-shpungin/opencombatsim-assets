"""F-5E hull, transparencies, inlet ducts, and tail group. All dimensions in metres.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Use build_fuselage_empennage(map_dir, airframe=F5E). P-12c can omit the
temporary bay liner and replace the short nozzle blanks with P-12b hardware.
"""
import json
from math import pi, tau, sin, cos, sqrt, copysign
from pathlib import Path
import subprocess

import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from ocs_loft import loft_station_profiles
from ocs_mil_std import load_mil_std_specs
from ocs_mil_std.controls import stamp_ocs_control_extras
from f5e_cockpit import tub_canopy_pedals as tub
from . import (HULL, FIN, STAB, F5E, BOW_D, BAY_END_D, EYE_Z, RUDDER_AXIS_D,
               STAB_AXIS_D, NOZZLE_D, NOZZLE_X, NOZZLE_Z, NOZZLE_EXIT_RADIUS)
from .paint import ART, NUMBERS


def mix(a,b,t):
    return a+(b-a)*t


def ease(a,b,x):
    u = min(1.,max(0.,(x-a)/(b-a)))
    return u*u*(3-2*u)


def sample(table, x, column=1):
    """Shape-preserving cubic station interpolation, with flat extrema."""
    for i,(a,b) in enumerate(zip(table,table[1:])):
        if x <= b[0]:
            def slope(j):
                p,q = table[j:j+2]
                return (q[column]-p[column])/(q[0]-p[0])
            def tangent(j):
                if j in (0,len(table)-1):
                    return slope(i)
                l,r = slope(j-1),slope(j)
                return 2*l*r/(l+r) if l*r>0 else 0.
            h = b[0]-a[0]
            t = max(0.,(x-a[0])/h)
            return (mix(a[column],b[column],t*t*(3-2*t)) +
                    h*t*(1-t)*((1-t)*tangent(i)-t*tangent(i+1)))
    return table[-1][column]


def radome(d, column):
    """Signed quadratic radii. Rounded station measurements at 1.00 and
    1.40 are inconsistent with concavity, so constrain both end stations
    and the rear derivative instead of interpolating rounding noise.
    """
    a,b = HULL[1],HULL[4]
    length = b[0]-a[0]
    sec = (b[column]-a[column])/length
    end_slope = {2:.207, 3:-.122, 4:.2}[column]
    t = d-a[0]
    return a[column]+t*(sec+(sec-end_slope)*(1-t/length))


def nose(d):
    if d <= 1.8:
        return radome(d,4)
    # Blend a 0.20 gun-deck rake to the windscreen rake. Continue this
    # tangent only on the shoulders, up to their own elliptical trim line.
    a,b = 2.57,3.43
    t = min(b-a,max(0.,d-a))
    rake = (.47-.2*(3.-1.8))/(4.30-3.)
    return 1.49+.2*(d-1.8)+(rake-.2)*(.5*t*t/(b-a)+max(0.,d-b))


def nose_section(d):
    if d<=1.80:
        return radome(d,2),radome(d,3),nose(d)
    w = sample(HULL[1:],min(d,4.30),2)
    if d<2.2:
        # Match the ogive tangent, then flatten the keel without undershoot.
        t = (d-1.8)/.4
        tangent = 2/(1/.2125+1/.1725)
        w += (.207-tangent)*.4*t*(1-t)**2
        b = 1.0+.01*(1-t)**4.88
    else:
        b = 1.
    return w,b,nose(d)


def materials(folder, rebake):
    folder = Path(folder)
    maps = ("Alloy.jpg","ORM.jpg","Normal.png","Transfers.png","Numbers.png")
    if rebake or any(not (folder/file).exists() for file in maps):
        subprocess.run(["python",str(Path(__file__).with_name("paint.py")),str(folder)],check=True)
    finishes = load_mil_std_specs()["finishes_ams_std_595"]["finishes"]
    result = {}

    def make(name, rgb, rough=.47, metal=.25, alpha=1):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bs = m.node_tree.nodes.get("Principled BSDF")
        bs.inputs["Base Color"].default_value = (*rgb,1)
        bs.inputs["Metallic"].default_value = metal
        bs.inputs["Roughness"].default_value = rough
        bs.inputs["Alpha"].default_value = alpha
        if alpha < 1 or name in ("Transfers","Numbers"):
            m.surface_render_method = "BLENDED"
        if alpha < 1:
            m.use_backface_culling = True
        result[name] = m
        return m.node_tree,bs

    def image(tree, name, linear=False):
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(str(folder/name),check_existing=True)
        if linear:
            node.image.colorspace_settings.name = "Non-Color"
        return node

    for key,code in [("Boot","FS_37038_INSIGNIA_FLAT_BLACK"),("Tub","FS_36231_DARK_GULL_GRAY")]:
        f = finishes[code]
        make(key,f["linear_rgb"],f["roughness"],f["metallic"])
    make("Optical",(.14,.32,.42),.095,.13,.235)
    make("Frame",(.46,.51,.55),.34,.52)
    make("Steel",(.28,.315,.34),.28,.84)
    make("Seal",(.021,.028,.032),.65,.03)
    make("Depth",(.003,.005,.007),.9,.01)
    make("Titanium",(.12,.114,.104),.38,.72)
    make("Red",(.62,.009,.015),.14,.21)
    make("Ruby",(.59,.003,.011),.065,.13,.73)
    make("Emerald",(.002,.36,.107),.065,.13,.72)
    make("Well",(.024,.032,.041),.84,.02)
    make("Ivory",(.47,.50,.53),.47,.16)
    for name in ("Transfers","Numbers"):
        tree,bs = make(name,(1,1,1),.50,.03)
        art = image(tree,name+".png")
        tree.links.new(art.outputs["Color"],bs.inputs["Base Color"])
        tree.links.new(art.outputs["Alpha"],bs.inputs["Alpha"])
    tree,bs = make("Weathered alloy",(1,1,1),1,1)
    link = tree.links.new
    link(image(tree,"Alloy.jpg").outputs[0],bs.inputs["Base Color"])
    norm = tree.nodes.new("ShaderNodeNormalMap")
    link(image(tree,"Normal.png",True).outputs[0],norm.inputs["Color"])
    link(norm.outputs[0],bs.inputs["Normal"])
    split = tree.nodes.new("ShaderNodeSeparateColor")
    link(image(tree,"ORM.jpg",True).outputs[0],split.inputs[0])
    link(split.outputs[1],bs.inputs["Roughness"])
    link(split.outputs[2],bs.inputs["Metallic"])
    output = tree.nodes.new("ShaderNodeGroup")
    group = bpy.data.node_groups.get("glTF Material Output")
    if not group:
        group = bpy.data.node_groups.new("glTF Material Output","ShaderNodeTree")
        group.interface.new_socket(name="Occlusion",in_out="INPUT",socket_type="NodeSocketFloat")
    output.node_tree = group
    link(split.outputs[0],output.inputs["Occlusion"])
    return result


SKIN = "Weathered alloy"


def skin(d,q,aft=False):
    if aft:
        return ((18+555*(d-7.2))/4096,1-(2770-1400*q)/4096)
    return ((18+610*(d-.55))/4096,1-(1302-1280*q)/4096)


class Surface:
    """Indexed loft strips. Retain common vertices across material boundaries."""
    def __init__(self, model, name):
        self.model,self.name = model,name
        self.verts,self.faces,self.shaders,self.uv = [],[],[],[]
        self.indices = {}

    def vertex(self,xyz,uv=(0.,0.)):
        key = tuple(round(float(a),7) for a in xyz)
        if key not in self.indices:
            self.indices[key] = len(self.verts)
            self.verts.append(Vector(xyz))
        return self.indices[key],uv

    def pt(self,x,d,z,uv=(0.,0.)):
        return self.vertex(self.model.frame.point(x,d,z),uv)

    def face(self,points,mat,flip=False):
        pairs = dict(reversed(points) if flip else points)
        if len(pairs)<3:
            return
        self.faces.append(list(pairs))
        self.uv.extend(pairs.values())
        self.shaders.append(mat)

    def bridge(self,a,b,mat,flip=False,loop=False):
        assert len(a)==len(b)
        for i in range(len(a) if loop else len(a)-1):
            j = (i+1)%len(a)
            self.face([a[i],a[j],b[j],b[i]],mat(i) if callable(mat) else mat,flip)

    def strips(self,rows,mat,flip=False,loop=False,caps=False):
        rows = list(rows)
        for i,(a,b) in enumerate(zip(rows,rows[1:])):
            self.bridge(a,b,mat[i] if isinstance(mat,list) else mat,flip,loop)
        if caps:
            self.face(rows[0],caps,not flip)
            self.face(rows[-1],caps,flip)

    def emit(self,pivot=(0,0,0),parent=None):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata([v-Vector(pivot) for v in self.verts],[],self.faces)
        assert not mesh.validate(verbose=True), self.name
        keys = list(dict.fromkeys(self.shaders))
        for key in keys:
            mesh.materials.append(self.model.mats[key])
        for face,shader in zip(mesh.polygons,self.shaders):
            face.material_index = keys.index(shader)
            face.use_smooth = True
        mesh.set_sharp_from_angle(angle=.68)
        layer = mesh.uv_layers.new()
        layer.uv.foreach_set("vector",[c for uv in self.uv for c in uv])
        # Blender cannot calculate MikkTSpace tangents on meshes with n-gons.
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>4])
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(self.name,mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent = parent or self.model.root
        obj.location = pivot
        return obj


def empty(name,parent,loc=(0,0,0)):
    obj = bpy.data.objects.new(name,None)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.location = loc
    obj.empty_display_size = .09
    return obj


def turn(s,centre,axis,profile,n,mat,close=False):
    """Surface of revolution about a local Blender axis, increasing along axis."""
    axis = Vector(axis).normalized()
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    rows = [[s.vertex(Vector(centre)+axis*l+r*(u*cos(tau*j/n)+v*sin(tau*j/n)))
             for j in range(n)] for l,r in profile]
    s.strips(rows,mat,loop=True,caps=close)


class Model:
    def __init__(self,frame,mats,parent):
        self.frame,self.mats = frame,mats
        self.rims = {}
        self.root = empty("TigerII",parent)
        empty("PilotSocket_Front",self.root,frame.h_point)
        self.hull = Surface(self,"Airframe")
        self.panes = Surface(self,"Glazing")
        self.trim = Surface(self,"Fittings")
        self.cards = Surface(self,"Markings")
        self.fin = Surface(self,"VerticalFin")
        self.bearings = Surface(self,"Bearings")


def sweep(ds,spacing):
    for a,b in zip(ds,ds[1:]):
        count = max(1,round((b-a)/spacing))
        for i in range(count):
            yield mix(a,b,i/count)
    yield ds[-1]


# Half-sections follow the keel around the chine to the dorsal centreline.
LOW, HIGH = 22, 26
SILL = EYE_Z+tub.SILL*.001
FOOT = tub.HALF_SPAN*.001
FLANGE = FOOT+.018
FORE_END = 3.90


def forward(d,j):
    """Single field for both sides of the gun deck and swept sill patch.
    A quarter ellipse above a rolled shoulder has a vertical join tangent.
    Its depth at the screen is exactly run * rake, so the entire elliptical
    footprint lies at the same height without an extra flat deck.
    """
    w,b,h = nose_section(d)
    a = j/LOW*1.92 if j<=LOW else 1.92+(pi-1.92)*(j-LOW)/HIGH
    x,z = w*sin(a),mix(b,h,.5-.5*cos(a))
    t = ease(2.58,4.292,d)
    rail = w*FLANGE/.475
    foot = BOW_D-(tub.RUN+18)*.001
    shoulder = h-(nose(BOW_D)-nose(foot))
    if j<=LOW:
        u = j/LOW
        xx = w*sin(min(1.,u/.69)*pi/2)+(rail-w)*ease(.69,1.,u)
        zz = b+(shoulder-b)*(1-cos(u*pi/2))
    else:
        theta = pi/2*(j-LOW)/HIGH
        xx = rail*cos(theta)
        zz = mix(shoulder,h,sin(theta))
    return mix(x,xx,t),mix(z,zz,t)


def fore_uv(d,j):
    # Give the side and upper deck their own arc lengths. Keep stations
    # vertical even where the mesh rows turn to meet the collar.
    if j<=LOW:
        u = j/LOW
        q = .70*(.45*u+.55*(1-cos(u*pi/2)))
    else:
        a = pi/2*(j-LOW)/HIGH
        q = .70+.30*(.35*a*2/pi+.65*(1-cos(a)))
    return skin(d,q)


def trough(d,j):
    # Fit the perimeter to two rounded ends. Group j=24..32 lies entirely
    # inside the stainless liner. The neighbouring rows relax to the loft.
    t = (d-1.85)/.72
    u = (j-28)/4
    if not 0<=t<=1.00001 or abs(u)>1:
        return d,j,0
    radius = .32+.68*ease(0,.78,t)
    u = sin(u*pi/2)
    du = 1-sqrt(max(0,1-u*u))
    d += du*mix(.038,-.084,t)
    # Redistribute the end points around the rounded rim.
    j = 28+3.8*u*radius
    depth = ease(.01,.80,t)*(1-ease(.865,1,t))*(1-u*u)**1.25
    return d,j,depth


def forebody(m,side):
    s = m.hull
    gun = not m.frame.tandem or side<0
    last = None
    ds = [r[0] for r in HULL[1:9]]+[1.85,1.86,1.885,2.31,2.38,2.43,2.48,2.50,2.515,2.535,2.555,2.57,2.62]
    for d in sweep(sorted(ds),.11):
        row = []
        fine = gun and 1.8<=d<=2.62
        js = list(range(LOW+HIGH+1))
        if fine:
            js[24:33] = [24+i/3 for i in range(25)]
        for j in js:
            at,k,e = trough(d,j) if gun else (d,j,0.)
            x,z = forward(at,k)
            row.append(s.pt(side*(x-.031*e),at,z-.054*e,fore_uv(at,k)))
        if not last:
            # Return the elliptical apex under the round probe ferrule.
            socket = [s.pt(side*.017*sin(pi*j/(LOW+HIGH)),.59,
                           1.2-.017*cos(pi*j/(LOW+HIGH))) for j in js]
            s.bridge(socket,row,"Boot",side<0)
        else:
            def alloy(i):
                if d<=1.8:
                    return "Boot"
                if gun and 1.85<d<=2.57 and 24<=i<48:
                    return "Titanium" if 27<=i<=44 and 1.86<d<=2.555 else "Steel"
                return SKIN
            if len(last)==len(row):
                s.bridge(last,row,alloy,side<0)
            else:
                # Transition the M39 sampling locally without a T-junction.
                a,b = (last,row) if fine else (row,last)
                rev = (side<0)==fine
                mat = "Boot" if d<=1.8 else SKIN
                s.bridge(a[:25],b[:25],mat,rev)
                for j in range(8):
                    k = 24+3*j
                    s.face(a[24+j:26+j]+b[k:k+4][::-1],mat,rev)
                s.bridge(a[32:],b[48:],mat,rev)
        last = row
    if gun:
        x,z = forward(2.43,28)
        centre = m.frame.point(side*(x-.020),2.43,z-.034)
        turn(m.trim,centre,(0,1,0),[(-.095,.021),(-.012,.024),(0,.023),(.002,.021),
             (.002,.014),(0,.012),(-.047,.012),(-.048,0)],24,
             ["Titanium","Steel","Steel","Steel","Boot","Depth","Depth"])
    return last


def windscreen(m,side,last):
    """Intersect the same curved station field with the P-10a sill ellipse."""
    s,g = m.hull,m.panes
    flip = side<0
    prev = last
    for i in range(1,15):
        row = []
        for j in range(LOW+HIGH+1):
            a = pi/2*max(0,j-LOW)/HIGH
            _,y = tub.footprint(sin(a),18)
            end = BOW_D-(y-tub.BOW)*.001
            d = mix(FORE_END,end,i/14)
            x,z = forward(d,j)
            row.append(s.pt(side*x,d,z,fore_uv(d,j)))
        if i==(8 if side<0 else 14):
            # Replace the panel cell above the yellow release placard.
            s.bridge(prev[:20],row[:20],SKIN,flip)
            s.bridge(prev[20:],row[20:],SKIN,flip)
            release(m,side,[prev[19],prev[20],row[20],row[19]])
        else:
            s.bridge(prev,row,SKIN,flip)
        prev = row
    lower = prev[:LOW+1]
    rail = [prev[LOW:]]
    for off,dz in [(17,3),(12,6),(7,5),(5,6),(0,0)]:
        ring = []
        for j in range(HIGH+1):
            u = sin(pi/2*j/HIGH)
            x,y = tub.footprint(u,off)
            d = BOW_D-(y-tub.BOW)*.001
            z = min(SILL+.001*dz,nose(d)) if d<=4.30 else SILL+.001*dz
            ring.append(s.pt(side*x*.001,d,z))
        rail.append(ring)
    s.strips(rail,["Frame","Frame","Frame","Seal","Seal"],flip)
    m.rims[side] = [s.verts[i] for i,_ in rail[-1][::-1]]
    # Concentric elliptic sections at the footprint turn smoothly into
    # the upright bow, without a central triangle fan.
    for i in range(17):
        t = i/16
        new = []
        for j in range(HIGH+1):
            u = sin(pi/2*j/HIGH)
            x,y = tub.footprint(u)
            d = BOW_D-(y-tub.BOW)*.001*(1-t)
            z = SILL+u*tub.RISE*.001*t+.067*t*(1-t)*u
            new.append(g.pt(side*x*.001,d,z))
        if i:
            g.bridge(prev,new,"Optical",flip)
        prev = new
    # Rolled inner channel with a black seal on the aft edge. Attach a
    # line of flush fasteners to the outer pressure band.
    bow = m.trim
    channel = []
    for d,off in [(BOW_D,0),(BOW_D,.008),(BOW_D+.004,.029),(BOW_D+.012,.033),
                  (BOW_D+.048,.033),(BOW_D+.059,.029),(BOW_D+.060,0)]:
        w,z,h = arch_dims(d)
        channel.append([bow.pt(side*(w-off)*cos(a),d,z+(h-z-off)*sin(a))
                        for a in [pi/2*i/HIGH for i in range(HIGH+1)]])
    bow.strips(channel,["Seal","Frame","Seal","Boot","Seal","Seal"],not flip)
    d = BOW_D+.029
    w,z,h = arch_dims(d)
    for i in range(1,HIGH,3):
        a = pi/2*i/HIGH
        p = m.frame.point(side*w*cos(a),d,z+(h-z)*sin(a))
        turn(bow,p,(side*cos(a),.52*sin(a),sin(a)),[(-.002,.004),(.0008,.004),(.001,.0027),(.001,0)],
             10,["Steel","Steel","Seal"])
    return lower, [ring[0] for ring in rail]


def arch_dims(d):
    # One station field carries the aft glass, retaining bands and spine.
    w = sample([(BOW_D,FOOT),(5.74,.445),(6.4,.434),(7.2,.358),(8.2,.297),
                (10.2,.196),(11.2,.16),(13,.125),(14.3,.095)],d)
    base = sample([(BOW_D,SILL),(6.4,2.035),(7.2,2.015),(9.4,1.995),
                   (11.2,1.976),(13,1.944),(14.3,1.914)],d)
    crown = sample([(BOW_D,SILL+.397)]+[(r[0],r[4]) for r in HULL if r[0]>=5.16],d)
    return w,base,crown


def arch(m,side,d,glass,aft):
    s = m.panes if glass else m.hull
    w,z,h = arch_dims(d)
    row = []
    for j in range(HIGH+1):
        a = j*pi/(2*HIGH)
        # Inclined rear bow, easing out the sweep over the next frames.
        station = d-.255*cos(a)**2*ease(5.41,6.32,d)*(1-ease(6.4,7.2,d))
        top = z+(h-z)*sin(a)
        row.append(s.pt(side*w*cos(a),station,top,skin(d,.77+.23*j/HIGH,aft)))
    return row


def aft_side(d,t):
    """Inlet shoulder to boat-tail, t from keel to crown rail."""
    w,z0 = sample(HULL,d,2),sample(HULL,d,3)
    rail,base,_ = arch_dims(d)
    # Flatten the mounting cheeks over the swept chord. The lower turn
    # tightens near the foremost point of the -20 degree pitch envelope.
    blend = ease(11.45,12.18,d)*(1-ease(13.62,14.27,d))
    if blend:
        blend_x,blend_z = mount_cheek(d,t,w,z0,rail,base)
        x,z = barrel_section(w,z0,rail,base,t)
        return mix(x,blend_x,blend),mix(z,blend_z,blend)
    return barrel_section(w,z0,rail,base,t)


def mount_cheek(d,t,w,z0,rail,base):
    j = LOW*t
    radius = .010+.075*ease(12.27,12.86,d)
    if j<=6:
        a = pi*j/12
        return (w-.002)*sin(a),z0+radius*(1-cos(a))
    if j<=14:
        u = (j-6)/8
        return w-.002*(1-2*u)**2,mix(z0+radius,1.735,u)
    a = pi*(j-14)/16
    return rail+(w-.002-rail)*cos(a),1.735+(base-1.735)*sin(a)


def barrel_section(w,z0,rail,base,t):
    # D-shaped barrel arch on the sides of the narrower dorsal fairing.
    if t<=.25:
        a = t*2*pi
        return .61*w*sin(a), z0+.058*(1-cos(a))
    if t<=.80:
        a = pi*(t-.25)/.55
        top = base-.096
        return w*(.61+.39*sin(a)**.63), mix(z0+.058,top,.5-.5*cos(a))
    a = (t-.8)/.2
    return mix(.61*w,rail,a),mix(base-.096,base,a*a)


def barrel(m,side,lower,foot):
    s = m.hull
    flip = side<0
    # The upper rail sweep gives the glass its sloped rear edge. The hull
    # stations below the sill follow the same longitudinal displacement.
    ds = [BOW_D,5.067,5.111,5.12,5.16,5.65,6.10,6.295,6.31,6.38,6.40,6.78,7.20]
    for i,d in enumerate(sweep(ds,.066)):
        w,base,_ = arch_dims(d)
        at = d-.255*ease(5.41,6.32,d)*(1-ease(6.4,7.2,d))
        outer = w+.018
        ring = [s.pt(side*(w+dx*.001),at,base+dz*.001,skin(d,.77-.008*dx/18)) for dx,dz in
                [(18,-1.4154),(17,3),(12,6),(7,5),(5,6),(0,0)]]
        if i:
            window = prev>=5.12 and d<=6.295
            surf = m.panes if window else s
            band = ("Optical" if window else "Seal" if d<=5.067 or 5.111<d<=5.12 or
                    6.295<d<=6.31 or 6.38<d<=6.4 else "Frame" if d<=6.4 else SKIN)
            surf.bridge(arch(m,side,prev,window,False),arch(m,side,d,window,False),band,flip)
            # Taper the external flange down to the common spine edge.
            if d>6.4:
                k = ease(6.4,7.2,d)
                ring = [s.pt(side*(w+dx*.001*(1-k)),at,base+dz*.001*(1-k),
                             skin(d,.77-.008*dx/18)) for dx,dz in
                        [(18,-6),(17,3),(12,6),(7,5),(5,6),(0,0)]]
            s.bridge(foot,ring,(lambda j:"Frame" if j<3 else "Seal") if d<=6.4 else SKIN,flip)
            foot = ring
            if d<=6.4:
                m.rims[side].append(s.verts[ring[-1][0]])
            row = []
            for j in range(LOW+1):
                u = j/LOW
                x,z = forward(BOW_D,j)
                # Keep the underlying waist inboard of the duct throat.
                k = ease(6.78,7.20,d)
                x += (outer-FLANGE)*ease(.69,1,u)+.005*ease(5.06,5.65,d)*sin(pi*u)
                z += (base-SILL)*(1-cos(u*pi/2))
                xx,zz = aft_side(7.2,u)
                row.append(s.pt(side*mix(x,xx,k),mix(d,at,u**3),mix(z,zz,k),
                                skin(mix(d,at,u**3),mix(.70*(.45*u+.55*(1-cos(u*pi/2))),.77*u,k))))
            row[-1] = ring[0][0],skin(at,mix(.70,.77,k))
            s.bridge(lower,row,SKIN,flip)
            lower = row
        prev = d
    # The fairing and crown share the same edge and hence vertex normals.
    stations = [r[0] for r in HULL if 7.2<=r[0]<=NOZZLE_D]+[12.16,12.28,13.60]
    for d in sweep(sorted(stations+[10.69,10.714,11.076,11.10]),.162):
        row = [s.pt(side*x,d,z,skin(d,.77*j/LOW,True))
               for j in range(LOW) for x,z in [aft_side(d,j/LOW)]]
        if 10.714<=d<=11.076:
            for j in range(9,17):
                x,z = aft_side(d,j/LOW)
                row[j] = s.pt(side*(x-.073),d,z,skin(d,.77*j/LOW,True))
        row += arch(m,side,d,False,True)
        if d>7.2:
            s.bridge(last,row,SKIN,flip)
        last = row
    return last


def bay(m):
    """Removable bowl with rolled lower longerons and a flat central floor.
    Start at the exact glazing footprint on both sides, including every
    elliptical sill station and the complete back edge of the clamshell.
    """
    s = Surface(m,"RecessLiner")
    crown = arch(m,1,BAY_END_D,False,False)+arch(m,-1,BAY_END_D,False,False)[-2::-1]
    dome = [m.hull.verts[i] for i,_ in crown]
    left,right = m.rims[-1],m.rims[1]
    transom = [Vector((v.x,v.y,right[-1].z)) for v in dome]
    # The pressure bulkhead shares the full lower edge with the upper lip.
    m.hull.bridge(crown,[m.hull.vertex(v) for v in transom],"Well",True)
    path = right+transom[1:-1]+left[:0:-1]
    centre = Vector(m.frame.point(0,5.31,0))
    def layer(f,h):
        return [s.vertex((v.x*f,mix(centre.y,v.y,f),mix(v.z,1.155,h))) for v in path]
    # Overhang of the rubber gasket closes the head of the removable liner.
    gasket = [[m.hull.vertex((v.x*f,mix(centre.y,v.y,1-(1-f)*.33),v.z-drop)) for v in path]
              for f,drop in [(1,0),(.982,.002),(.974,.01),(.974,.027)]]
    m.hull.strips(gasket,"Seal",True,True)
    rows = [layer(.997,.009),layer(.968,.16),layer(.933,.51),layer(.895,.73)]
    for i in range(1,8):
        a = pi*i/14
        rows.append(layer(.895-.32*(1-cos(a)),.73+.27*sin(a)))
    s.strips(rows,"Well",True,True)
    s.face(rows[-1],"Well",True)
    return s.emit()


def sealed(surface):
    """Reject a missing return face, a hanging edge or a T-junction."""
    from collections import Counter
    directed = Counter((a,b) for face in surface.faces for a,b in zip(face,face[1:]+face[:1]))
    wrong = [(a,b) for (a,b),n in directed.items() if n!=1 or directed[b,a]!=1]
    assert not wrong,(surface.name,len(wrong),wrong[:4])
    return surface.emit()


def inlet(m,side):
    """Loft complete D loops, including the inboard return at every station.
    Both end caps are buried. The intake and the connecting ramp are each
    closed solids, independent of the curvature of the central waist.
    """
    s = Surface(m,"Duct_"+("L" if side<0 else "R"))
    flip = side<0
    count = 32

    def section(fwd,scale,wall,run=0,shade=None):
        row = []
        for j in range(count+1):
            u = j/count
            a = u*pi
            sn = max(0.,sin(a))**.68
            cs = cos(a)
            station = 6.043+.049*cs+.32*sn**2.55+fwd
            x = wall+(.88-wall)*scale*sn
            z = 1.495-.386*scale*mix(cs,1.5*cs-.5*cs**3,.37)
            q = .25+.55*u
            xx,zz = aft_side(7.2,q)
            d = mix(station,7.224,run)
            k = ease(.12,1.,run)
            x = mix(x,xx-.009,k)
            z = mix(z,1.50+(zz-1.50)*.964,k)
            uv = skin(d,.77*q) if shade is None else duct_uv(shade,u)
            row.append(s.pt(side*x,d,z,uv))
        return row

    # The reserved part of the PBR sheet grades from daylight to shadow
    # around the full return. Avoid discrete stripes across the duct floor.
    inner = [section(f,k,w,shade=v) for f,k,w,v in
             [(.49,.51,.538,1),(.405,.68,.526,.985),(.315,.802,.52,.87),
              (.055,.941,.52,.30),(.021,.965,.52,.12),(.005,.976,.519,.05),
              (0,.984,.516,0),(.001,.993,.512,0),(.006,.998,.508,0)]]
    outer = [section(.015,1,.506,i/9) for i in range(10)]
    rows = inner+outer
    # Wind the arc and its inboard face consistently. The third interval
    # receives the recessed bleed panel in place of the long flat face.
    for i,(a,b) in enumerate(zip(rows,rows[1:])):
        material = SKIN if i<5 or i>=9 else "Frame"
        s.bridge(a,b,material,flip)
        if i!=2:
            s.face([a[-1],a[0],b[0],b[-1]],material if i<5 else "Frame",flip)
    s.face(rows[0],"Depth",not flip)
    s.face(rows[-1],"Tub",flip)
    bleed_panel(s,side,rows[2],rows[3])
    sealed(s)
    diverter(m,side)
    navigation(m,side)


def duct_uv(shade,u):
    return ((3596+420*shade)/4096,1-(3490+510*u)/4096)


def bleed_panel(s,side,a,b):
    # Slits are cut into the wall itself. A taper to zero depth at either
    # end leaves a fine continuous web between the two banks.
    flip = side<0
    def point(f,z,depth=0.):
        return s.pt(side*(.520-depth),6.0675+f-.049*(z-1.495)/.344,z)
    # Join the slits to the exact corners of the swept wall. Use a perimeter
    # polygon on each jamb so even the tiny slot edges have two neighbours.
    banks = []
    for left,right in ((.075,.154),(.17,.249)):
        rows = []
        for j in range(48):
            z = 1.243+.0105*j
            for h,depth in ((0,0),(.002,.0038),(.004,.0038),(.005,0)):
                rows.append([point(f,z+h,depth) for f in (left,right)])
        rows.append([point(f,1.747) for f in (left,right)])
        s.strips(rows,[("Steel","Depth","Tub","Frame")[i%4] for i in range(len(rows)-1)],not flip)
        banks.append(rows)
    first,second = banks
    for bank in banks:
        for col in (0,1):
            # Cover the stepped cut ends, with a narrow land for the jamb.
            edge = [p[col] for p in bank]
            offset = (-1 if col==0 else 1)*.002
            anchors = []
            for idx in (0,-1):
                v = s.verts[edge[idx][0]]
                anchors.append(s.vertex(v+Vector((0,-offset,0))))
            for i in range(0,len(edge)-1,4):
                s.face(edge[i:i+4],"Seal",flip!=(col==0))
            flat = [p for i,p in enumerate(edge) if i%4 in (0,3)]
            s.face(flat+anchors[::-1],"Frame",flip!=(col==0))
            for i,idx in enumerate((0,-1)):
                bank[idx][col] = (edge[idx],anchors[i])
    # Use all intermediate corner vertices in the perimeter faces.
    for idx,lo,hi in [(0,b[0],a[0]),(-1,b[-1],a[-1])]:
        strip = [lo]
        for bank in banks:
            l,r = bank[idx]
            strip.extend([l[1],l[0],r[0],r[1]])
        s.face(strip+[hi], "Frame",flip if idx==0 else not flip)
    for near,far in [([b[0],b[-1]],[first[i][0][1] for i in (0,-1)]),
                     ([first[i][1][1] for i in (0,-1)],[second[i][0][1] for i in (0,-1)]),
                     ([second[i][1][1] for i in (0,-1)],[a[0],a[-1]])]:
        s.face(near+far[::-1],"Frame",flip)


def diverter(m,side):
    s = Surface(m,"Diverter_"+("L" if side<0 else "R"))
    rows = []
    # Inboard edge penetrates the waist, outboard edge seats in the splitter.
    # A swept concave face forms the visible recess behind the plate.
    for i in range(11):
        u = i/10
        lower = 1.133-.032*ease(0,1,u)
        upper = 1.862+.038*ease(0,1,u)
        outline = [(.281,lower),(.464,lower),(.487,lower+.008),(.501,lower+.019),
                   (.514,lower+.022),(.514,upper-.02),(.504,upper-.017),
                   (.49,upper-.007),(.472,upper),(.384,upper)]
        row = []
        for x,z in outline:
            backset = .014+.023*ease(.47,.51,x)
            d = mix(6.0675-.049*(z-1.495)/.386+backset,7.18,u)
            x += .042*ease(6.45,7.10,d)*ease(.47,.514,x)
            row.append(s.pt(side*x,d,z,skin(d,.23+.55*(z-1.1)/.8)))
        row[-1] = s.pt(side*(.442-.08*ease(.1,.60,u)),mix(6.064,7.18,u),upper,skin(6.064+1.116*u,.76))
        row.append(s.pt(side*.441,mix(6.095,7.18,u),1.35,skin(6.095+1.085*u,.4)))
        rows.append(row)
    s.strips(rows,lambda i: "Tub" if i in (2,3,4,5,6) else SKIN,side<0,True,"Seal")
    sealed(s)


def navigation(m,side):
    s = m.trim
    # Conformal tear drop with a recessed silver reflector behind tinted
    # optical glass. Its long axis follows the narrowing inlet shoulder.
    c = m.frame.point(side*.875,6.58,1.495)
    axis = (-side*.038,-1,0)
    turn(s,c,axis,[(-.088,0),(-.080,.014),(-.068,.023),(-.059,.025),(-.056,.020),
                   (.021,.020),(.025,.026),(.04,.026),(.084,.022),(.167,.012),(.234,.001),(.24,0)],
         20,["Steel","Frame","Steel","Seal","Steel","Seal","Steel","Frame","Frame","Frame","Frame"])
    turn(s,c,axis,[(-.058,.021),(-.053,.026),(-.040,.029),(-.018,.03),(.002,.029),
                   (.015,.027),(.022,.022)],24,"Ruby" if side<0 else "Emerald")


def auxiliary(m,side):
    """Auxiliary intake door and overlapping curved vanes behind the wing."""
    s = m.trim
    # Each jamb follows the same actual facets as the outer barrel.
    def vertex(d,j,offset):
        i = int(j)
        a,b = [aft_side(d,k/LOW) for k in (i,i+1)]
        return s.pt(side*(mix(a[0],b[0],j-i)+offset),d,mix(a[1],b[1],j-i))
    for i in range(8):
        profile = [(-.035,0),(.002,0),(.004,.12),(.005,.22),(.002,.39),
                   (-.022,.84),(-.036,.99),(-.035,1)]
        row = [[vertex(d,9+(i+h)*7/8,v) for v,h in profile] for d in (10.714,11.076)]
        s.bridge(*row,lambda j: ["Seal","Steel","Frame","Frame","Tub","Depth","Depth"][j],side<0)
    for d in (10.706,11.084):
        s.strips([[vertex(d+delta,j,offset) for delta,offset in
                   [(-.014,-.065),(-.014,.006),(-.007,.01),(.007,.01),(.014,.006),(.014,-.065)]]
                  for j in range(9,17)],"Frame",side<0,True,"Frame")
    for j,sign in [(9,-1),(16,1)]:
        s.strips([[vertex(d,j+sign*u,v) for u,v in
                   [(0,-.045),(0,.005),(.10,.008),(.30,.003),(.98,0)]]
                  for d in (10.708,11.082)],"Frame",side*sign<0)


def antenna(m,d,up,l,w,h):
    """Seat blade and ferrule against the triangulated skin, including rake."""
    def base(x,at):
        p = m.frame.point(x,at,3 if up>0 else 0)
        hit = m.skin_tree.ray_cast(p,(0,0,-up))[0]
        assert hit is not None
        return hit.z

    rings = []
    for t,chord in [(-.087,1.02),(.012,1.02),(.12,.83),(.78,.59),(.955,.50),(.995,.43),(1,.32)]:
        row = []
        for i in range(20):
            a = i*tau/20
            x = w*sin(a)*(1+.42*cos(a))*(1-.47*max(0,t))
            q = d+l*(.47*max(0,t)**1.4-.5*chord*cos(a))
            row.append(m.frame.point(x,q,base(x,q)+up*t*h))
        rings.append(row if up>0 else row[::-1])
    blade = loft_station_profiles("Blade_Aerial",rings,subd_levels=0,material=m.mats["Ivory"],parent=m.root)
    blade.data.uv_layers.new()
    bm = bmesh.new()
    bm.from_mesh(blade.data)
    bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>4])
    bm.to_mesh(blade.data)
    bm.free()
    blade["root_count"] = 20
    blade["root_up"] = up
    blade.data.set_sharp_from_angle(angle=.9)
    rows = []
    for scale,offset in [(1,-.006),(1,.0004),(.988,.0014),(.94,.0028),(.86,.0031)]:
        row = []
        for j in range(28):
            a = tau*j/28
            x = w*2.34*scale*sin(a)
            q = d-.67*l*scale*cos(a)
            row.append(m.trim.pt(x,q,base(x,q)+up*offset))
        rows.append(row)
    # Annular flange with a contoured socket. Its return is buried inside
    # the swept blade. Avoid a planar cap spanning the curved dorsal crown.
    for offset in (.0033,-.004):
        rows.append([m.trim.pt(x,q,base(x,q)+up*offset) for i in range(28)
                     for x,q in [(.42*w*sin(tau*i/28),d-.34*l*cos(tau*i/28))]])
    m.trim.strips(rows,["Seal","Steel","Frame","Frame","Steel","Seal"],up>0,True)


def shroud(m,ends):
    """Roll each outer half of the afterbody into its own annular socket.
    The two halves share a central web and the actual last fuselage ring.
    """
    s = m.hull
    for side,half in zip((-1,1),ends):
        rim = half+[s.pt(0,NOZZLE_D,mix(1.96,1.39,i/11)) for i in range(1,11)]
        pts = [s.verts[i] for i,_ in rim]
        lengths = [0.]
        for a,b in zip(pts,pts[1:]+pts[:1]):
            lengths.append(lengths[-1]+(b-a).length)
        rows = [rim]
        for t,depth,r in [(.13,.016,.255),(.61,.042,.246),(.87,.048,.231),
                          (1,.044,.224),(1,.032,.222),(1,-.019,.222)]:
            row = []
            for p,l in zip(pts,lengths):
                angle = -2.26+tau*l/lengths[-1]
                # Narrow between the two engines without intersecting the
                # opposite shroud. Sink the web behind the exhaust lips.
                x = mix(abs(p.x),NOZZLE_X+min(r,.2215)*cos(angle),t)
                z = mix(p.z,NOZZLE_Z+r*sin(angle),t)
                d = NOZZLE_D+depth-.031*ease(.07,0.,x)
                row.append(s.pt(side*x,d,z))
            rows.append(row)
        s.strips(rows,["Steel","Titanium","Titanium","Steel","Titanium","Seal"],side<0,True)
        s.face(rows[-1],"Depth",side<0)


def release(m,side,cell):
    """Recess with a rolled lip and a captive emergency release grip."""
    s = m.hull
    a,b,c,d = [s.verts[k] for k,_ in cell]
    def position(u,v,inset):
        return a.lerp(b,v).lerp(d.lerp(c,v),u)-Vector((inset*side,0,0))
    rings = []
    for scale,sink in [(.96,0),(.86,0),(.82,.001),(.8,.004),(.75,.016),(.67,.019)]:
        loop = []
        for i in range(24):
            t = tau*i/24+pi*.75
            u,v = [(.5+.5*scale*copysign(abs(k)**.45,k)) for k in (cos(t),-sin(t))]
            p = position(u,v,sink)
            loop.append(s.vertex(p,skin(m.frame.length/2-p.y,.555+(p.z-1.65)*.40)))
        rings.append(loop)
    # Bridge the four sides independently so the outer patch is welded.
    outer = rings[0]
    for i in range(4):
        arc = [outer[(6*i+j)%24] for j in range(7)]
        s.face([cell[i],cell[(i+1)%4]]+arc[::-1],"Frame",side<0)
    s.strips(rings,["Frame","Steel","Titanium","Seal","Well"],side<0,True)
    s.face(rings[-1],"Seal",side<0)
    p,q = position(.23,.50,.005),position(.77,.50,.005)
    turn(m.trim,p,q-p,[(0,.003),(.003,.005),((q-p).length-.003,.005),((q-p).length,.003)],
         12,"Boot","Titanium")
    for u in (.23,.77):
        turn(m.trim,position(u,.5,.019),(side,0,0),[(0,.006),(.014,.0045)],12,"Steel","Boot")


def instruments(m,side):
    """Project the static port, AoA vane socket and flush cam locks onto skin."""
    s = m.trim
    def hit(d,z):
        origin = m.frame.point(side,d,z)
        point,normal,_,_ = m.skin_tree.ray_cast(origin,(-side,0,0))
        assert point and normal.x*side>.5
        return point,normal

    def base(d,z,w,h,power):
        rows = []
        for k,lift in [(1,-.002),(1,.0006),(.95,.0014),(.75,.0018),(.38,.0018),(.0,.0018)]:
            loop = []
            for i in range(20):
                t = tau*i/20
                u,v = [copysign(abs(q)**power,q) for q in (cos(t),sin(t))]
                p,n = hit(d+w*u*k,z+h*v*k)
                loop.append(s.vertex(p+n*lift))
            rows.append(loop)
        s.strips(rows,["Seal","Steel","Frame","Frame","Frame"],side>0,True)

    base(3.935,1.31,.072,.051,.42)
    for dx,dz in ((-.057,.036),(.057,.036),(-.057,-.036),(.057,-.036)):
        p,n = hit(3.935+dx,1.31+dz)
        turn(s,p,n,[(.001,.003),(.0022,.0028),(.0023,0)],10,"Steel")
    p,n = hit(3.935,1.31)
    turn(s,p,n,[(.001,.018),(.003,.016),(.003,.003),(.002,.002),(.002,0)],24,
         ["Steel","Titanium","Seal","Depth"])
    base(3.975,1.536,.044,.042,1.)
    p,n = hit(3.975,1.536)
    turn(s,p,n,[(.001,.027),(.006,.026),(.01,.017),(.014,.017),(.016,.009),(.049,.006),(.051,0)],
         20,["Steel","Steel","Seal","Steel","Titanium","Steel"])
    # A thin asymmetric paddle on the spindle.
    rows = []
    for t,k in ((.033,.77),(.034,1),(.046,1),(.047,.79)):
        rows.append([s.vertex(p+n*t+Vector((0,dy*k,dz*k))) for dy,dz in
                     ((.019,0),(.016,.003),(-.006,.007),(-.062,.013),(-.067,.011),
                      (-.067,-.008),(-.063,-.01),(-.006,-.006),(.016,-.003))])
    s.strips(rows,"Titanium",side<0,True,"Steel")
    for d in (3.82,4.08,4.287,5.73):
        z = 1.692 if d<4 else 1.756
        base(d,z,.012,.044,.45)
        p,n = hit(d,z)
        turn(s,p,n,[(0,.006),(.0025,.005),(.003,0)],12,["Seal","Steel"])
        for delta in (-.033,.033):
            p,n = hit(d,z+delta)
            turn(s,p,n,[(.001,.003),(.0022,.0028),(.0023,0)],10,"Titanium")


def fittings(m,blanks):
    s = m.trim
    # Probe and dielectric nose cap with separate ferrule and recessed bore.
    turn(s,m.frame.point(0,0,1.2),(0,1,0),[(-.615,.018),(-.59,.021),(-.557,.018),(-.548,.014),
         (-.47,.014),(-.465,.012),(-.104,.009),(-.098,.008),(0,.007),(0,.003),(-.014,.003),(-.014,0)],
         24,["Boot","Boot","Steel","Titanium","Steel","Steel","Steel","Steel","Steel","Depth","Depth"])
    antenna(m,2.91,-1,.158,.014,.167)
    antenna(m,3.46,-1,.123,.012,.121)
    antenna(m,6.85,1,.131,.012,.124)
    for side in (-1,1):
        instruments(m,side)
    # Small service dorsal beacon.
    turn(s,m.frame.point(0,8.3,sample(HULL,8.3,4)),(0,0,1),
         [(-.009,.052),(.006,.051),(.009,.044),(.010,.035),(.021,.034),(.028,.026),(.031,0)],24,
         ["Frame","Steel","Seal","Red","Red","Red"])
    if blanks:
        end = Surface(m,"NozzleBlanks")
        for side in (-1,1):
            turn(end,m.frame.point(side*NOZZLE_X,NOZZLE_D,NOZZLE_Z),(0,-1,0),
                 [(0,.218),(.035,.220),(.092,.219),(.103,.215),(.11,.220),(.355,.218),
                  (.375,.218),(.381,NOZZLE_EXIT_RADIUS),(.381,.205),(.365,.20),(.08,.186),(.06,0)],40,
                 ["Titanium","Steel","Seal","Steel","Titanium","Titanium","Steel","Steel","Tub","Seal","Depth"])
        end.emit()


def foil(u):
    # Symmetric section with finite trailing edge and rounded leading edge.
    return 10*(.2969*sqrt(u)-.126*u-.3516*u*u+.2843*u**3-.1015*u**4)


def motion(obj,cid,group,axis,travel):
    stamp_ocs_control_extras(obj,cid,"axis_lever",axis="x" if group=="Pitch" else "y",
                             range_deg=abs(travel[1]-travel[0]),sound_profile="axis_mechanical")
    obj["ocs_motion"] = json.dumps(dict(group=group,axis=axis,travel=travel))


def tailplanes(m):
    pivot = m.frame.point(0,STAB_AXIS_D,STAB[0][3])
    group = empty("TailplanePivot",m.root,pivot)
    motion(group,"ext_all_movable_stabilators_lr","Pitch",[1,0,0],[5,-20])
    for side,mark in [(-1,"L"),(1,"R")]:
        s = Surface(m,"Stabilator_"+mark)
        rows = []
        # Extend the measured inboard section as a constant-chord root.
        # Index zero of each rail is the innermost pressure/suction edge.
        for inset,k in [(0,.80),(.002,.97),(.007,1)]:
            loop = []
            for i in range(49):
                u = (1+cos(pi*i/24))/2
                d = mix(STAB[0][1],STAB[0][2],u)
                x = sample(HULL[1:],d,2)+.009+inset
                h = (1 if i<=24 else -1)*foil(u)*STAB[0][4]*(STAB[0][2]-STAB[0][1])*.5*k
                loop.append(s.pt(side*x,d,STAB[0][3]+h,
                                 ((2160+900*(d-12))/4096,1-(3990+390*(.75-x))/4096)))
            rows.append(loop)
        for v,k in [(0,1),(.18,1),(.46,1),(.71,1),(.94,1),(.994,1),(.999,.91),(1,.63)]:
            x,le,te,z,th = (mix(a,b,v) for a,b in zip(STAB[0][:5],STAB[1][:5]))
            loop = []
            for i in range(49):
                a = pi*i/24
                u = (1+cos(a))/2
                d = mix(le,te,u)
                height = (1 if i<=24 else -1)*foil(u)*th*(te-le)*.5*k
                loop.append(s.pt(side*x,d,z+height,((2160+900*(d-12))/4096,1-(3990-1040*v)/4096)))
            rows.append(loop)
        s.strips(rows,SKIN,side>0,True,"Frame")
        # Geometry is local to the common trunnion, not to a second pivot.
        obj = s.emit(pivot,group)
        obj.location = (0,0,0)
        root = sample(HULL[1:],STAB_AXIS_D,2)
        turn(m.bearings,pivot,(side,0,0),[(root+dx,r) for dx,r in
             [(-.018,.067),(-.004,.055),(.002,.043),(.004,.037),(.005,.026),
              (.006,.022),(.014,.022)]],24,["Frame","Frame","Steel","Seal","Titanium","Steel"],"Steel")


def fin_uv(d,z):
    return ((42+605*(d-10.8))/4096,1-(4055-570*(z-2))/4096)


def vertical(m):
    s = m.fin
    hinge = RUDDER_AXIS_D
    gap = .003
    top = FIN[3][4]-(.044 if m.frame.tandem else 0)
    divide = 3.49
    # Bring the root up through the crown on a shallow, increasing rake.
    # The two small rolls on the tip leave the central cap dead level.
    def edges(z):
        front = [(2.04,10.52),(2.182,10.59),(2.201,10.72),(2.212,10.87),
                 (2.232,10.99),(2.27,11.096),(2.34,11.20),(3.45,12.20),
                 (top-.042,12.647),(top,FIN[3][0])]
        le = sample(front,z)
        te = mix(FIN[-1][0],FIN[4][0],(z-2.04)/(top-2.04))
        roll = 1-sqrt(max(0.,1-max(0.,1-(top-z)/.042)**2))
        return le+.025*roll,te-.032*roll

    def radius(z):
        return .030*mix(1,.72,max(0,min(1,(z-2.10)/1.39)))

    def edge_d(z):
        return hinge-radius(z)-.0025

    def skin_point(z,d,sign,scale=1):
        le,te = edges(z)
        u = max(0,min(1,(d-le)/(te-le)))
        thick = mix(.055,.032,ease(2.27,top,z))
        # Feather the first 350 mm of the fillet laterally into the skin.
        thick *= .21+.79*ease(10.72,11.32,d)
        return s.pt(sign*thick*foil(u)*scale,d,z,fin_uv(d,z))

    for sign in (-1,1):
        last = None
        cap_z = [divide,divide+.006,3.60,3.755,top-.17,top-.16,
                 top-.042,top-.024,top-.012,top-.005,top-.001,top]
        for z in [2.04,2.15,2.182,2.201,2.212,2.222,2.232,2.25,2.27,2.305,2.34,2.38,
                  2.48,2.63,2.87,3.1,3.32,3.45]+cap_z:
            le,te = edges(z)
            end = edge_d(z)
            row = [skin_point(z,mix(le,end,(1-cos(pi*i/22))*.5),sign,1-.27*ease(top-.012,top,z))
                   for i in range(23)]
            if last:
                s.bridge(last,row,"Ivory" if z>top-.16 else SKIN,sign>0)
            if sign==1 and last and z<=divide:
                s.face([row[-1],skin_point(z,end,-1),skin_point(before,edge_d(before),-1),last[-1]],
                       "Tub")
            last,before = row,z
        if sign<0:
            cap = last
        else:
            s.face(cap+last[::-1],"Ivory")
        # Fixed continuation above the rudder, with a horizontal seal.
        rows = []
        for z in cap_z:
            te = edges(z)[1]
            rows.append([skin_point(z,mix(edge_d(z),te,i/9),sign,1-.27*ease(top-.012,top,z))
                         for i in range(10)])
        s.strips(rows,[SKIN]*5+["Ivory"]*(len(cap_z)-6),sign>0)
        if sign<0:
            other = rows
        else:
            s.face(other[0]+rows[0][::-1],"Seal",True)
            s.face(other[-1]+rows[-1][::-1],"Ivory")
            s.bridge([r[-1] for r in rows],[r[-1] for r in other],"Ivory")
    # Rolled rudder nose with a cylindrical hinge line and tapered trailing edge.
    rudder = Surface(m,"Rudder")
    rows = []
    for z,k in [(2.099,.94),(2.104,.99),(2.16,1),(2.32,1),(2.65,1),(3.1,1),(3.35,1),
                (divide-.018,1),(divide-.008,.99),(divide-gap,.94)]:
        te = edges(z)[1]
        r = radius(z)*k
        outline = []
        for i in range(17):
            a = pi*i/16
            outline.append((-r*cos(a),hinge-r*sin(a)))
        for sign,seq in [(1,range(1,15)),(-1,range(14,0,-1))]:
            for i in seq:
                u = i/14
                outline.append((sign*(r*(1-u**1.38)+.002*u),mix(hinge,te,u)))
        rows.append([rudder.pt(x,d,z-.008*ease(hinge,13.48,d)*(1-ease(2.16,2.32,z)),fin_uv(d,z))
                     for x,d in outline])
    rudder.strips(rows,SKIN,True,True,"Frame")
    obj = rudder.emit(m.frame.point(0,hinge,2.099))
    motion(obj,"ext_rudder","Yaw",[0,1,0],[-30,30])
    # Concealed hinge line. A narrow flexible seal closes the daylight
    # behind the circular nose and the journal stays inside the envelope.
    for z in (2.18,2.72,3.398):
        turn(m.bearings,m.frame.point(0,hinge,z),(0,0,1),
             [(-.04,.011),(.04,.011)],12,"Titanium","Titanium")
    for sign in (-1,1):
        m.bearings.strips([[m.bearings.pt(sign*x,d,z) for x,d in
                          [(0,edge_d(z)-.004),(.009,hinge-radius(z)+.004)]]
                          for z in (2.103,2.2,3.477)],"Seal",sign>0)
    # A fixed, narrow rubbing strip over the chute closes the heel seam
    # under the centred rudder without entering the yaw envelope.
    m.trim.strips([[m.trim.pt(x,d,z+lift) for x,lift in
                    [(-.018,-.038),(-.011,-.003),(-.007,0),(.007,0),(.011,-.003),(.018,-.038)]]
                   for d,z in [(hinge-.015,2.097),(hinge+.035,2.096),(13.42,2.09),
                               (13.55,2.089),(13.90,2.089)]],"Seal",True,False,"Seal")
    turn(m.trim,m.frame.point(0,13.94,1.986),(0,-1,0),
         [(-.84,.051),(-.72,.085),(-.53,.093),(-.28,.097),(-.02,.098),(.017,.098),
          (.027,.095),(.033,.098),(.183,.093),(.271,.079),(.34,.047),(.37,.024),(.38,0)],32,
         ["Frame"]*4+["Steel","Seal","Steel","Frame","Frame","Frame","Steel","Steel"])


def decal(m,obj,key,d,z,width,height,side,offset=.0012):
    """Clip transfer cards to the rendered triangles. Offset laterally so
    even across changing curvature each piece tracks its own skin exactly.
    """
    atlas_x,atlas_y,w,h = ART[key]
    y = m.frame.y(d)
    s = m.cards
    for tri in obj.data.loop_triangles:
        if tri.normal.x*side<.26:
            continue
        points = [obj.data.vertices[i].co for i in tri.vertices]
        if any(all((v[axis]-mid)*sign>=span*.5 for v in points)
               for axis,mid,span in [(1,y,width),(2,z,height)] for sign in (-1,1)):
            continue
        for axis,mid,span in [(1,y,width),(2,z,height)]:
            for sign in (-1,1):
                clipped = []
                for a,b in zip(points,points[1:]+points[:1]):
                    l,r = [(v[axis]-mid)*sign-span*.5 for v in (a,b)]
                    if l<=0:
                        clipped.append(a)
                    if l*r<0:
                        clipped.append(a.lerp(b,l/(l-r)))
                points = clipped
        face = []
        for v in points:
            u = side*(v.y-y)/width+.5
            uv = ((atlas_x+w*u)/2048,1-(atlas_y+h*(.5-(v.z-z)/height))/2048)
            face.append(s.vertex(v+Vector((side*offset,0,0)),uv))
        s.face(face,"Numbers" if key in NUMBERS else "Transfers")


def markings(m,hull,fin):
    for side in (-1,1):
        for item in [("49",3.24,1.396,.82,.458),("E",5.44,1.812,.175,.152),
                     ("PULL",4.50 if side<0 else 5.056,1.558,.114,.118),
                     ("RESCUE",4.782,1.558,.425,.102),("data",4.80,1.756,.274,.113),
                     ("service",8.49,1.535,1.442,.187),("star",9.91,1.526,.765,.362),
                     ("intake",7.048,1.405,.285,.048)]:
            decal(m,hull,*item,side)
        for item in [("USAF",12.48,2.95,.60,.162),("01549",12.48,2.694,.671,.16)]:
            decal(m,fin,*item,side)
    m.cards.emit()


def build_fuselage_empennage(map_dir, airframe=F5E, *, parent=None, liner=True,
                             nozzle_blanks=True, rebake=True):
    m = Model(airframe,materials(map_dir,rebake),parent)
    ends = []
    for side in (-1,1):
        nose_row = forebody(m,side)
        lower,lip = windscreen(m,side,nose_row)
        ends.append(barrel(m,side,lower,lip))
        inlet(m,side)
        auxiliary(m,side)
    shroud(m,ends)
    if liner:
        bay(m)
    vertical(m)
    tailplanes(m)
    hull = m.hull.emit()
    m.skin_tree = BVHTree.FromPolygons([v.co for v in hull.data.vertices],
                                       [tri.vertices[:] for tri in hull.data.loop_triangles],all_triangles=True)
    fittings(m,nozzle_blanks)
    fin = m.fin.emit()
    m.panes.emit()
    m.trim.emit()
    m.bearings.emit()
    markings(m,hull,fin)
    bpy.context.view_layer.update()
    return m.root

