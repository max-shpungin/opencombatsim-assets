"""F-5E hull, transparencies, inlet ducts, and tail group. All dimensions in metres.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Use build_fuselage_empennage(map_dir, airframe=F5E). P-12c can omit the
temporary bay liner and replace the short nozzle blanks with P-12b hardware.
"""
import json
from math import pi, tau, sin, cos, sqrt
from pathlib import Path
import subprocess

import bpy
import bmesh
from mathutils import Vector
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


def nose(d):
    # No cubic extrapolation through the abrupt change to glazing rake.
    for a,b in zip(HULL[1:],HULL[2:]):
        if d <= b[0]:
            return mix(a[4],b[4],(d-a[0])/(b[0]-a[0]))
    raise ValueError(d)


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
    make("Green",(.009,.34,.16),.14,.21)
    make("Ivory",(.64,.68,.69),.4,.16)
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
    w,b,h = sample(HULL,d,2),sample(HULL,d,3),nose(d)
    a = j/LOW*1.92 if j<=LOW else 1.92+(pi-1.92)*(j-LOW)/HIGH
    x,z = w*sin(a),mix(b,h,.5-.5*cos(a))
    # Broaden the upper shoulders under the windscreen flange. The axial
    # crown remains pinned to the measured polyline throughout.
    t = ease(2.65,4.30,d)
    if j<=LOW:
        u = j/LOW
        xx = w*min(1,1.04*sin(min(1,u*1.72)*pi/2))*(1-.034*ease(.88,1,u))
        zz = b+(h-b)*(.933*u**1.52)
    else:
        theta = pi/2*(j-LOW)/HIGH
        xx = w*.966*cos(theta)
        zz = h-(h-b)*.067*cos(theta)**6
    return mix(x,xx,t),mix(z,zz,t)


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
    for d in sweep(sorted(ds),.091):
        row = []
        for j in range(LOW+HIGH+1):
            at,k,e = trough(d,j) if gun else (d,j,0.)
            x,z = forward(at,k)
            row.append(s.pt(side*(x-.031*e),at,z-.054*e,skin(at,k/(LOW+HIGH))))
        if last:
            def alloy(j):
                if d<=1.8:
                    return "Boot"
                if gun and 1.85<d<=2.57 and 24<=j<32:
                    return "Titanium" if 25<=j<=30 and 1.86<d<=2.555 else "Steel"
                return SKIN
            s.bridge(last,row,alloy,side<0)
        last = row
    if gun:
        x,z = forward(2.43,28)
        centre = m.frame.point(side*(x-.020),2.43,z-.034)
        turn(m.trim,centre,(0,1,0),[(-.095,.021),(-.012,.024),(0,.023),(.002,.021),
             (.002,.014),(0,.012),(-.047,.012),(-.048,0)],24,
             ["Titanium","Steel","Steel","Steel","Boot","Depth","Depth"])
    return last

def windscreen(m,side,last):
    """Warp the last gun-deck strips to the actual P-10a flange ellipse.
    Ruled pane strips run tangent to the nose of the ellipse. This avoids a
    fan of long skinny triangles converging on the front centre of the glass.
    """
    s,g = m.hull,m.panes
    flip = side<0
    shoulder = []
    for i in range(13):
        t = i/12
        row = []
        for j in range(HIGH+1):
            a = pi/2*j/HIGH
            x0,z0 = forward(FORE_END,LOW+j)
            x,y = tub.footprint(sin(a),18)
            end = BOW_D-(y-tub.BOW)*.001
            d = mix(FORE_END,end,t)
            x = mix(x0,x*.001,t)
            # The outer metal lip is faired down into the glare deck.
            z = mix(z0,SILL-.006,t)
            if j==HIGH:
                z = nose(d)
            else:
                z += (nose(mix(FORE_END,4.292,t))-mix(nose(FORE_END),1.954,t))*sin(a)**8
            row.append(s.pt(side*x,d,z,skin(d,(LOW+j)/(LOW+HIGH))))
        shoulder.append((row[0],mix(FORE_END,BOW_D,t)))
        if i:
            s.bridge(prev,row,SKIN,flip)
        prev = row
    rail = [prev]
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
    lower = last[:LOW+1]
    for lip,d in shoulder[1:]:
        top = s.verts[lip[0]]
        new = []
        for j in range(LOW+1):
            x,z = forward(FORE_END,j)
            xx,zz = forward(4.30,j)
            u = j/LOW
            k = ease(FORE_END,4.41,d)
            w = mix(x,xx,k)
            h = mix(z,zz,k)
            w += (abs(top.x)-mix(forward(FORE_END,LOW)[0],forward(4.30,LOW)[0],k))*u**3
            h += (top.z-mix(forward(FORE_END,LOW)[1],forward(4.30,LOW)[1],k))*u**2
            new.append(s.pt(side*w,d,h,skin(d,j/(LOW+HIGH))))
        new[-1] = lip
        s.bridge(lower,new,SKIN,flip)
        lower = new
    for i in range(25):
        t = i/24
        new = []
        for j in range(HIGH+1):
            a = pi/2*j/HIGH
            u = sin(a)
            x,y = tub.footprint(u)
            d = BOW_D-(y-tub.BOW)*.001*(1-t)
            z = SILL+u*tub.RISE*.001*t
            # Slightly flatter centre field and continuously rounded quarters.
            z += .067*t*(1-t)*u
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
        ring = [s.pt(side*(w+dx*.001),at,base+dz*.001) for dx,dz in
                [(18,-6),(17,3),(12,6),(7,5),(5,6),(0,0)]]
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
                # Black inner sill face. The socket volume stays empty.
                s.bridge([lip,s.pt(side*(old_w-.01),old_at,old_z-.043)],
                         [ring[-1],s.pt(side*(w-.01),at,base-.043)],"Seal",flip)
            row = []
            for j in range(LOW+1):
                u = j/LOW
                x,z = forward(4.30,j)
                # Keep the underlying waist inboard of the duct throat.
                k = ease(6.78,7.20,d)
                x += (outer-forward(4.3,LOW)[0])*u**4+.006*ease(5.06,5.65,d)*sin(pi*u)
                z += (base-.006-forward(4.3,LOW)[1])*u**2
                xx,zz = aft_side(7.2,u)
                row.append(s.pt(side*mix(x,xx,k),mix(d,at,u**3),mix(z,zz,k),
                                skin(d,mix(j/(LOW+HIGH),.77*u,k))))
            row[-1] = ring[0]
            s.bridge(lower,row,SKIN,flip)
            lower = row
        prev,old_at,old_w,old_z,lip = d,at,w,base,ring[-1]
    # The fairing and crown share the same edge and hence vertex normals.
    stations = [r[0] for r in HULL if 7.2<=r[0]<=NOZZLE_D]
    for d in sweep(sorted(stations+[10.69,10.714,11.076,11.10]),.145):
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
    """Removable inner shadow liner. No top face across the opening."""
    s = Surface(m,"RecessLiner")
    rows = []
    for d,w,z in [(4.305,.012,1.948),(4.58,.35,1.93),(5.06,.431,1.934),
                  (5.72,.435,1.962),(6.145,.424,1.992),(6.399,.411,1.94)]:
        rows.append([s.pt(x,d,h) for x,h in [(-w,z),(-w*.94,1.38),(-w*.62,1.155),
                     (w*.62,1.155),(w*.94,1.38),(w,z)]])
    s.strips(rows,"Tub",True,caps="Seal")
    # Sloping pressure bulkhead below the fixed rear arch.
    a = arch(m,-1,BAY_END_D,False,False)[::-1]
    b = arch(m,1,BAY_END_D,False,False)
    rim = b + a[1:]
    top = [s.vertex(m.hull.verts[i]) for i,_ in rim]
    bottom = [s.pt(m.hull.verts[i].x,6.145,1.947) for i,_ in rim]
    s.bridge(top,bottom,"Seal",True)
    return s.emit()


def inlet(m,side):
    """Roll the return lip into a deep duct and mill the inner splitter face."""
    s = m.hull
    flip = side<0
    count = 32

    def section(fwd,scale,run=0):
        row = []
        for j in range(count+1):
            u = j/count
            a = u*pi
            # Rounded D with a nearly straight outboard cheek.
            sn = max(0.,sin(a))**.68
            cs = cos(a)
            station = 6.05+.335*sn**2.7+fwd
            x = .514+.366*scale*sn
            z = 1.495-.386*scale*mix(cs,1.5*cs-.5*cs**3,.37)
            q = .25+.55*u
            xx,zz = aft_side(7.2,q)
            d = mix(station,7.2,run)
            k = ease(0.,1.,run)
            row.append(s.pt(side*mix(x,xx,k),d,mix(z,zz,k),skin(d,.77*q)))
        return row

    rows = [section(*p) for p in ((.324,.70),(.232,.81),(.135,.884),(.042,.933),
                                  (.008,.958),(0,.974),(.002,.987),(.011,.997))]
    rows += [section(.024,1,i/9) for i in range(10)]
    s.strips(rows,["Depth","Tub","Tub","Frame","Frame","Frame","Frame","Frame"]+[SKIN]*9,flip)
    s.face(rows[0],"Depth",flip)
    # Stepped blade profiles run into true cavities with dark back walls.
    # Edge strips remain solid between the two vertical columns.
    t = m.trim
    def slot(x,d,z):
        return t.pt(side*x,d,z)

    def edge(d,z):
        return slot(.514,d,z)
    def slab(l,r,b,h,mat):
        t.face([edge(l,b),edge(l,h),edge(r,h),edge(r,b)],mat,flip)

    for l,r in [(6.05,6.096),(6.096,6.20),(6.20,6.222),(6.222,6.326),(6.326,6.85)]:
        if l not in (6.096,6.222):
            slab(l,r,1.114,1.875,"Frame" if l<6.4 else "Tub")
            continue
        slab(l,r,1.114,1.21,"Frame")
        slab(l,r,1.78,1.875,"Frame")
        for j in range(20):
            z = 1.21+.0285*j
            path = [(0,0),(.002,.004),(.011,.010),(.014,.010),(.014,.022),(.005,.022),(0,.024),(0,.0285)]
            a,b = [[slot(.514-w,d,z+h) for w,h in path] for d in (l,r)]
            t.bridge(a,b,lambda i:("Frame","Steel","Tub","Depth","Seal","Steel","Frame")[i],flip)
            t.face(a[:-1],"Tub",not flip)
            t.face(b[:-1],"Tub",flip)
    # Thin rolled leading edge and the inboard face of the splitter.
    t.strips([[slot(x,d,z) for z in (1.114,1.875)] for x,d in
              [(.514,6.05),(.511,6.044),(.503,6.044),(.496,6.052),(.495,6.84)]],
             ["Frame","Steel","Frame","Tub"],not flip)
    # Navigation lamp with polished bezel, curved glass and tapered fairing.
    c = m.frame.point(side*.866,6.58,1.494)
    turn(t,c,(0,-1,0),[(-.095,0),(-.091,.014),(-.081,.025),(-.065,.029),(-.061,.029),
         (-.046,.032),(-.021,.033),(.004,.032),(.016,.029),(.020,.029),(.023,.032),
         (.048,.032),(.12,.024),(.205,.012),(.247,.003),(.249,0)],24,
         ["Frame"]*3+["Steel"]+["Red" if side<0 else "Green"]*4+["Seal","Steel"]+["Frame"]*5)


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


def antenna(m,d,z,up,l,w,h):
    # Thin airfoil sections with a radiused tip and a swept trailing edge.
    rings = []
    for t,chord in [(0,1.02),(.035,1.02),(.11,.83),(.78,.59),(.955,.50),(.995,.43),(1,.32)]:
        row = []
        for i in range(16):
            a = i*tau/16
            x = w*sin(a)*(1+.42*cos(a))*(1-.47*t)
            q = d+l*(.47*t**1.4-.5*chord*cos(a))
            row.append(m.frame.point(x,q,z+up*t*h))
        rings.append(row)
    blade = loft_station_profiles("Blade_Aerial",rings,subd_levels=1,material=m.mats["Ivory"],parent=m.root)
    blade.data.uv_layers.new()
    turn(m.trim,m.frame.point(0,d,z),(0,0,up),[(-.008,.029),(.003,.029),(.01,.022)],16,"Steel","Steel")


def fittings(m,blanks):
    s = m.trim
    # Probe and dielectric nose cap with separate ferrule and recessed bore.
    turn(s,m.frame.point(0,0,1.2),(0,1,0),[(-.615,.018),(-.59,.021),(-.557,.018),(-.548,.014),
         (-.47,.014),(-.465,.012),(-.104,.009),(-.098,.008),(0,.007),(0,.003),(-.014,.003),(-.014,0)],
         24,["Boot","Boot","Steel","Titanium","Steel","Steel","Steel","Steel","Steel","Depth","Depth"])
    antenna(m,2.91,1.006,-1,.158,.014,.167)
    antenna(m,3.46,1.005,-1,.123,.012,.121)
    antenna(m,6.85,sample(HULL,6.85,4)-.009,1,.131,.012,.124)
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
        for v,k in [(0,.80),(.002,.97),(.008,1),(.18,1),(.46,1),(.71,1),(.94,1),(.994,1),(.999,.91),(1,.63)]:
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
        turn(m.bearings,pivot,(side,0,0),[(.49,.055),(.678,.055),(.703,.051),(.714,.047),
             (.716,.034),(.742,.034),(.745,.029),(.766,.029)],24,
             ["Frame","Frame","Steel","Seal","Titanium","Seal","Steel"],"Steel")


def fin_uv(d,z):
    return ((42+605*(d-10.8))/4096,1-(4055-570*(z-2))/4096)


def vertical(m):
    s = m.fin
    hinge = RUDDER_AXIS_D
    gap = .003
    top = FIN[3][4]-(.044 if m.frame.tandem else 0)
    divide = 3.49
    # Three planform lines exact at their datum heights. Interpolate the
    # leading fillet separately so the aft chord never bows between stations.
    def edges(z):
        front = [(2.04,10.85)]+[(p[4],p[0]) for p in FIN[:3]]+[(top,FIN[3][0])]
        le = sample(front,z)
        te = mix(FIN[-1][0],FIN[4][0],(z-2.04)/(top-2.04))
        return le,te

    def skin_point(z,d,sign,scale=1):
        le,te = edges(z)
        u = max(0,min(1,(d-le)/(te-le)))
        thick = mix(.055,.032,ease(2.27,top,z))
        return s.pt(sign*thick*foil(u)*scale,d,z,fin_uv(d,z))

    for sign in (-1,1):
        last = None
        for z in [2.04,2.15,2.198,2.211,2.225,2.25,2.275,2.316,2.34,2.38,2.48,2.63,2.87,3.1,
                  3.32,3.45,divide,divide+.006,3.60,3.755,top-.17,top-.16,top-.01,top-.003,top]:
            le,te = edges(z)
            end = hinge-.037
            row = [skin_point(z,mix(le,end,(1-cos(pi*i/22))*.5),sign,.81 if z==top else 1)
                   for i in range(23)]
            if last:
                s.bridge(last,row,"Ivory" if z>top-.16 else SKIN,sign>0)
            if sign==1 and last and z<=divide:
                s.face([row[-1],skin_point(z,end,-1),skin_point(before,end,-1),last[-1]],
                       "Tub")
            last,before = row,z
        if sign<0:
            cap = last
        else:
            s.face(cap+last[::-1],"Ivory")
        # Fixed continuation above the rudder, with a horizontal seal.
        rows = []
        for z in (divide,divide+.006,3.60,3.755,top-.17,top-.16,top-.01,top-.003,top):
            te = edges(z)[1]
            rows.append([skin_point(z,mix(hinge-.037,te,i/9),sign,.81 if z==top else 1)
                         for i in range(10)])
        s.strips(rows,[SKIN]*5+["Ivory"]*3,sign>0)
        if sign<0:
            other = rows
        else:
            s.face(other[0]+rows[0][::-1],"Seal",True)
            s.face(other[-1]+rows[-1][::-1],"Ivory")
            s.bridge([r[-1] for r in rows],[r[-1] for r in other],"Ivory")
    # Rolled rudder nose with a cylindrical hinge line and tapered trailing edge.
    rudder = Surface(m,"Rudder")
    rows = []
    for z,k in [(2.143,.76),(2.147,.96),(2.16,1),(2.32,1),(2.65,1),(3.1,1),(3.35,1),
                (divide-.018,1),(divide-.008,.97),(divide-gap,.79)]:
        te = edges(z)[1]
        r = .032*mix(1,.72,(z-2.14)/1.35)*k
        outline = []
        for i in range(17):
            a = pi*i/16
            outline.append((-r*cos(a),hinge-r*sin(a)))
        for sign,seq in [(1,range(1,15)),(-1,range(14,0,-1))]:
            for i in seq:
                u = i/14
                outline.append((sign*(r*(1-u**1.38)+.002*u),mix(hinge,te,u)))
        rows.append([rudder.pt(x,d,z-.039*ease(hinge,13.94,d)*(1-ease(2.16,2.32,z)),fin_uv(d,z))
                     for x,d in outline])
    rudder.strips(rows,SKIN,True,True,"Frame")
    obj = rudder.emit(m.frame.point(0,hinge,2.143))
    motion(obj,"ext_rudder","Yaw",[0,1,0],[-30,30])
    for z in (2.18,2.72,3.398):
        turn(m.bearings,m.frame.point(0,hinge,z),(0,0,1),
             [(-.04,.034),(-.035,.041),(.033,.041),(.037,.034)],20,"Steel","Steel")
    turn(m.trim,m.frame.point(0,13.94,1.988),(0,-1,0),
         [(-.5,.043),(-.14,.097),(-.02,.103),(.017,.102),(.027,.097),(.033,.1),(.183,.093),
          (.271,.079),(.34,.047),(.37,.024),(.38,0)],32,
         ["Frame","Frame","Steel","Seal","Steel","Frame","Frame","Frame","Steel","Steel"])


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
                     ("PULL",4.50 if side<0 else 5.066,1.558,.114,.118),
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
    m.hull.face(ends[0]+ends[1][::-1],"Titanium",True)
    if liner:
        bay(m)
    fittings(m,nozzle_blanks)
    vertical(m)
    tailplanes(m)
    hull = m.hull.emit()
    fin = m.fin.emit()
    m.panes.emit()
    m.trim.emit()
    m.bearings.emit()
    markings(m,hull,fin)
    bpy.context.view_layer.update()
    return m.root

