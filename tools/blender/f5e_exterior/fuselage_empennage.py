"""F-5E hull, transparencies, inlet ducts, and tail group. All dimensions in metres.

SPDX-License-Identifier: LGPL-3.0-only — Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors (https://github.com/max-shpungin/opencombatsim-assets).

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
    """Signed polynomial radii. Rounded station measurements at 1.00 and
    1.40 are inconsistent with concavity, so constrain both end stations
    and the rear derivative instead of interpolating rounding noise.
    """
    a,b = HULL[1],HULL[4]
    length = b[0]-a[0]
    sec = (b[column]-a[column])/length
    t = d-a[0]
    if column==3:
        # Begin easing the chin before the colour break. Positive second
        # derivative in world Z means negative curvature of the lower radius.
        u = t/length
        return a[column]+t*(sec+.004*(u-1)+.009*(u**7-1))
    end_slope = {2:.207, 4:.2}[column]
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
    if d<2.60:
        rake = (HULL[1][3]-HULL[4][3])/1.21-.004-7*.009
        b = 1+.01*(1-(d-1.8)/.8)**(80*rake)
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
    make("Optical",(.035,.105,.140),.055,.18,.42)
    make("Frame",(.46,.51,.55),.34,.52)
    make("Steel",(.28,.315,.34),.28,.84)
    make("Seal",(.021,.028,.032),.65,.03)
    make("Depth",(.003,.005,.007),.9,.01)
    make("Titanium",(.12,.114,.104),.38,.72)
    make("Graphite",(.032,.04,.048),.56,.68)
    make("Gunmetal",(.108,.127,.148),.31,.81)
    make("Reflector",(.79,.83,.88),.16,.95)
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
    return ((18+560*(d-(7.2 if aft else .55)))/4096,
            1-((2652 if aft else 1302)-1280*q)/4096)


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
        if self.name=="Airframe" or self.name.startswith("Duct_"):
            splice_normals(mesh,self.model.frame)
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


def forward(d,j,camber=0.):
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
    # Add camber in front of the ellipse. Both the added drop and its
    # derivative vanish at each point of the inclined P-10a trim curve.
    depth = nose(BOW_D)-nose(foot)
    def drop(u):
        edge = BOW_D-(BOW_D-foot)*u
        # Roll the upper shoulder into the existing windscreen footprint.
        # sin²(2 theta) preserves both end tangents and the centre profile.
        roll = camber*ease(3.1,3.94,d)*ease(0,.275,edge-d)
        return (1-u)*(depth+.134*ease(0,1.16,edge-d)) + roll*4*u*u*(1-u*u)
    shoulder = h-drop(0)
    if j<=LOW:
        u = j/LOW
        xx = w*sin(min(1.,u/.69)*pi/2)+(rail-w)*ease(.69,1.,u)
        zz = b+(shoulder-b)*(1-cos(u*pi/2))
    else:
        theta = pi/2*(j-LOW)/HIGH
        xx = rail*cos(theta)
        zz = h-drop(sin(theta))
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
    camber = getattr(getattr(m,"assembly",None),"shoulder_camber",0.)
    gun = not m.frame.tandem or side<0
    deck = getattr(getattr(m,"assembly",None),"gun_deck",None) if gun else None
    last = None
    ds = [r[0] for r in HULL[1:9]]+[1.85,1.86,1.885,2.31,2.38,2.43,2.48,2.50,2.515,2.535,2.555,2.57,2.62]
    if deck:
        # Preserve the old kits and their closed, stamped troughs on replay.
        gun = False
        ds = [d for d in ds if not deck.start <= d <= deck.end] + deck.stations
        panel = []
    for d in sweep(sorted(ds),.145):
        row = []
        fine = gun and 1.8<=d<=2.62
        js = list(range(LOW+HIGH+1))
        if fine:
            js[24:33] = [24+i/2 for i in range(17)]
        for j in js:
            at,k,e = trough(d,j) if gun else (d,j,0.)
            x,z = forward(at,k,camber)
            row.append(s.pt(side*(x-.031*e),at,z-.054*e,fore_uv(at,k)))
        if fine and 1.85<=d<=2.57:
            liner = [(row[24+i][0],((3904-128*cos(pi*i/16))/4096,1-(160+1070*(d-1.85)/.72)/4096))
                     for i in range(17)]
        if deck and deck.start <= d <= deck.end:
            panel.append(row[deck.lo:deck.hi+1])
        if not last:
            # Return the elliptical apex under the round probe ferrule.
            socket = [s.pt(side*.017*sin(pi*j/(LOW+HIGH)),.59,
                           1.2-.017*cos(pi*j/(LOW+HIGH))) for j in js]
            s.bridge(socket,row,"Boot",side<0)
        else:
            def alloy(i):
                if d<=1.8:
                    return "Boot"
                return SKIN
            if deck and deck.start < d <= deck.end:
                s.bridge(last[:deck.lo+1],row[:deck.lo+1],SKIN,side<0)
                s.bridge(last[deck.hi:],row[deck.hi:],SKIN,side<0)
            elif fine and 1.85<d<=2.57:
                s.bridge(last[:25],row[:25],SKIN,side<0)
                s.bridge(previous_liner,liner,SKIN,side<0)
                s.bridge(last[40:],row[40:],SKIN,side<0)
            elif len(last)==len(row):
                s.bridge(last,row,alloy,side<0)
            else:
                # Transition the M39 sampling locally without a T-junction.
                a,b = (last,row) if fine else (row,last)
                rev = (side<0)==fine
                mat = "Boot" if d<=1.8 else SKIN
                s.bridge(a[:25],b[:25],mat,rev)
                for j in range(8):
                    k = 24+2*j
                    s.face(a[24+j:26+j]+b[k:k+3][::-1],mat,rev)
                s.bridge(a[32:],b[40:],mat,rev)
        if fine and 1.85<=d<=2.57:
            previous_liner = liner
        last = row
    if deck:
        deck.install(m, side, panel)
    if gun:
        x,z = forward(2.43,28)
        dx,dz = getattr(getattr(m,"assembly",None),"muzzle_inset",(.020,.034))
        centre = m.frame.point(side*(x-dx),2.43,z-dz)
        turn(m.trim,centre,(0,1,0),[(-.112,.024),(-.06,.031),(-.038,.030),(-.035,.027),
             (-.034,.022),(.018,.021),(.021,.022),(.025,.021),(.026,.018),(.026,.012),
             (.024,.010),(-.046,.010),(-.047,0)],24,
             ["Graphite","Steel","Titanium","Seal","Gunmetal","Titanium","Gunmetal",
              "Steel","Titanium","Steel","Boot","Depth"])
    return last


def windscreen(m,side,last):
    """Intersect the same curved station field with the P-10a sill ellipse."""
    s,g = m.hull,m.panes
    camber = getattr(getattr(m,"assembly",None),"shoulder_camber",0.)
    flip = side<0
    prev = last
    for i in range(1,15):
        row = []
        for j in range(LOW+HIGH+1):
            a = pi/2*max(0,j-LOW)/HIGH
            _,y = tub.footprint(sin(a),18)
            end = BOW_D-(y-tub.BOW)*.001
            d = mix(FORE_END,end,i/14)
            x,z = forward(d,j,camber)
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
    for off,dz in [(17,3),(12,5),(5,4.5),(2.5,1.7),(0,0)]:
        ring = []
        for j in range(HIGH+1):
            u = sin(pi/2*j/HIGH)
            x,y = tub.footprint(u,off)
            d = BOW_D-(y-tub.BOW)*.001
            z = min(SILL+.001*dz,nose(d)) if d<=4.30 else SILL+.001*dz
            ring.append(s.pt(side*x*.001,d,z))
        rail.append(ring)
    s.strips(rail,["Frame","Frame","Frame","Steel","Seal"],flip)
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
    # Terminate the arch below the continuous longeron rather than at
    # its tangent. The heel follows each offset of the rolled channel.
    for profile in channel:
        p = bow.verts[profile[0][0]]
        profile.insert(0,bow.vertex(p-Vector((0,0,.018))))
    bow.strips(channel,["Steel","Frame","Gunmetal","Tub","Gunmetal","Steel"],not flip)
    return lower, [ring[0] for ring in rail]


def arch_dims(d):
    # One station field carries the aft glass, retaining bands and spine.
    w = sample([(BOW_D,FOOT),(5.74,.445),(6.4,.434),(7.2,.358),(8.2,.297),
                (10.2,.196),(11.2,.16),(13,.125),(14.3,.095)],d)
    base = sample([(BOW_D,SILL),(6.4,2.035),(7.2,2.015),(9.4,1.995),
                   (11.2,1.976),(13,1.944),(14.3,1.914)],d)
    crown = sample([(BOW_D,SILL+.397)]+[(r[0],r[4]) for r in HULL if r[0]>=5.16],d)
    return w,base,crown


def arch(m,side,d,glass,aft,lift=0,rail_v=None):
    s = getattr(m, "lid", m.panes) if glass else m.hull
    w,z,h = arch_dims(d)
    row = []
    for j in range(HIGH+1):
        a = j*pi/(2*HIGH)
        # Inclined rear bow, easing out the sweep over the next frames.
        station = d-.255*cos(a)**2*ease(5.41,6.32,d)*(1-ease(6.4,7.2,d))
        # Flatten the tangent where the narrow aft spine meets the twin
        # cases so each ray from the exhaust axis meets the rim only once.
        top = z+(h-z)*mix(sin(a),sin(a)**2,ease(13.48,14.30,d))
        uv = skin(d,.77+.23*j/HIGH,aft) if rail_v is None else rail_uv(j/HIGH*(.47 if d<6 else .26),rail_v)
        row.append(s.pt(side*(w+lift)*cos(a),station,top+lift*sin(a),uv))
    return row


def rail_uv(length,width):
    return ((171+2184*length)/4096,1-(2692+80*width)/4096)


def pressure_band(m,side,start,end):
    # The outer skin rises 4.8 mm, leaving the silicone in the bottom
    # of a 2.5 mm rebate on either side. The same inclined section drives
    # the glass and the band, including the return into the sill.
    sections = [(start,0,0),(start+.0025,.0011,0),(start+.0031,.0033,0),
                (start+.005,.0048,0),(end-.005,.0048,1),(end-.0031,.0033,1),
                (end-.0025,.0011,1),(end,0,1)]
    rows = [arch(m,side,d,False,False,h,v) for d,h,v in sections]
    m.hull.strips(rows,["Seal","Steel","Frame",SKIN,"Frame","Steel","Seal"],side<0)


def aft_side(d,t):
    """Round both bilges into the mounting band and then the J85 cases."""
    w = sample(HULL[1:],d,2)
    rail,base,_ = arch_dims(d)
    # A continuous shallow keel through the aft equipment bay provides
    # room for a true 140 mm turn below the lowest swept root corner.
    z0 = sample([(7.2,1.02),(8.2,1.03),(9.4,1.053),(11.2,1.070),
                 (12.26,1.084),(13,1.184),(13.8,1.33),(14.3,1.39)],d)
    x,z = barrel_section(w,z0,rail,base,t)
    k = ease(8.56,12.18,d)
    if k:
        xx,zz = mount_cheek(d,t,w,z0,rail,base)
        x,z = mix(x,xx,k),mix(z,zz,k)
    if d>12.58:
        # Raise the centre seam between the cans and carry each bilge
        # around its own centre. The last two points meet the spine fairing.
        j = LOW*t
        if j<=4:
            xx = NOZZLE_X*j/4
            zz = 1.39+.071*(1-ease(0,4,j))
        elif j<=20:
            a = pi*(j-4)/16
            xx,zz = NOZZLE_X+.278*sin(a),NOZZLE_Z-.27*cos(a)
        else:
            xx,zz = mix(NOZZLE_X,.095,(j-20)/2),1.93-.016*ease(20,22,j)
        f = ease(12.58+ease(3,8,j),14.3,d)
        zz += (z0-1.39)*(1-ease(6,13,j))
        x,z = mix(x,xx,f),mix(z,zz,f)
    return x,z


def splice_normals(mesh,frame):
    """Share normals across the two UV islands and the separate cowls.
    Each intermediate cowl vertex lies on the edge of two hull stations.
    Interpolate the same endpoint normals the renderer uses on that edge.
    """
    normals = {}
    for side in (-1,1):
        def position(d,j):
            x,z = aft_side(d,j/LOW)
            return Vector(frame.point(side*x,d,z))
        for j in range(5,19):
            p = position(7.2,j)
            up = position(7.2,j+.25)-position(7.2,j-.25)
            aft = position(7.25,j)-p
            n = side*up.cross(aft).normalized()
            normals[tuple(round(a,5) for a in p)] = n
            if j>5:
                normals[tuple(round(a,5) for a in p.lerp(last,.5))] = n.lerp(prev,.5).normalized()
            last,prev = p,n
    station = frame.y(7.2)
    matches = {v.index:normals[k] for v in mesh.vertices if abs(v.co.y-station)<1e-5
               for k in [tuple(round(a,5) for a in v.co)] if k in normals}
    assert len(matches)>=26,(mesh.name,len(matches))
    mesh.normals_split_custom_set([matches.get(loop.vertex_index,(0,0,0)) for loop in mesh.loops])


def mount_cheek(d,t,w,z0,rail,base):
    j = LOW*t
    radius = .140
    if j<=3:
        return (w-radius)*j/3,z0+.006*(j/3)**2
    if j<=9:
        a = pi*(j-3)/12
        return w-radius*(1-sin(a)),z0+.006+radius*(1-cos(a))
    if j<=14:
        u = (j-9)/5
        return w-.001*(2*u-1)**2,mix(z0+.006+radius,1.714,u)
    a = pi*(j-14)/16
    return rail+(w-.001-rail)*cos(a),1.714+(base-1.714)*sin(a)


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
    # The inner longeron tapers into the forward gasket. Keep its outer
    # shoulder buried in the metal flange as the windshield turns in.
    def stringer(width,station,z,f=1):
        return [m.trim.pt(side*(width+dx*f),station,z+dz) for dx,dz in
                ((.006,-.038),(.006,-.001),(-.005,.002),(-.037,.002),
                 (-.042,-.003),(-.042,-.031),(-.037,-.038))]
    sill,heel = [],[]
    for advance,scale in ((.22,.15),(.165,.34),(.083,.77),(.035,.96)):
        x,_ = tub.footprint(advance*1000/tub.RUN)
        sill.append(stringer(.001*x,BOW_D-advance,SILL,scale))
    tube = []
    pressure_band(m,side,BOW_D,5.12)
    pressure_band(m,side,6.295,6.40)
    for i,d in enumerate(sweep(ds,.099)):
        w,base,_ = arch_dims(d)
        at = d-.255*ease(5.41,6.32,d)*(1-ease(6.4,7.2,d))
        outer = w+.018
        if d<=6.40:
            sill.append(stringer(w,at,base))
            tube.append([m.trim.pt(side*(w-.031+.013*cos(j*tau/10)),at,base+.011+.013*sin(j*tau/10))
                         for j in range(10)])
            if d>=6.295:
                heel.append([m.trim.pt(side*(w+dx),at,base+dz) for dx,dz in
                             ((.001,-.018),(.001,.014),(-.003,.023),(-.023,.019),
                              (-.032,.006),(-.032,-.018))])
        ring = [s.pt(side*(w+dx*.001),at,base+dz*.001,skin(d,.77-.008*dx/18)) for dx,dz in
                [(18,-1.4154),(17,3),(12,5),(5,4.5),(2.5,1.7),(0,0)]]
        if i:
            window = prev>=5.12 and d<=6.295
            surf = getattr(m, "lid", m.panes) if window else s
            if window or d>6.4:
                surf.bridge(arch(m,side,prev,window,False),arch(m,side,d,window,False),
                            "Optical" if window else SKIN,flip)
            # Taper the external flange down to the common spine edge.
            if d>6.4:
                k = ease(6.4,7.2,d)
                ring = [s.pt(side*(w+dx*.001*(1-k)),at,base+dz*.001*(1-k),
                             skin(d,.77-.008*dx/18)) for dx,dz in
                        [(18,-6),(17,3),(12,5),(5,4.5),(2.5,1.7),(0,0)]]
            s.bridge(foot,ring,(lambda j:"Frame" if j<3 else "Steel" if j==3 else "Seal") if d<=6.4 else SKIN,flip)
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
                # Return the inner waist behind the splitter rather than
                # running a solid body panel through the induction path.
                if 5<j<18:
                    xx = min(.449,xx)
                    # Lift the hidden return clear of the ramp's underside.
                    zz += .091*(1-ease(6,10,j))
                # Roll the keel up into the buried edge of the diverter.
                # Avoid a second exposed chine below the cowl junction.
                lift = .042*ease(6.20,6.80,d)*(1-ease(6.98,7.20,d))*ease(2,5,j)*(1-ease(5,11,j))
                row.append(s.pt(side*mix(x,xx,k),mix(d,at,u**3),mix(z,zz,k)+lift,
                                skin(mix(d,at,u**3),mix(.70*(.45*u+.55*(1-cos(u*pi/2))),.77*u,k))))
            row[-1] = ring[0][0],skin(at,mix(.70,.77,k))
            s.bridge(lower,row,SKIN,flip)
            lower = row
        prev = d
    m.trim.strips(tube,"Gunmetal",side<0,True,"Steel")
    m.trim.strips(sill,lambda i: ["Frame","Frame","Seal","Boot","Boot","Seal","Seal"][i],flip,True,"Seal")
    m.trim.strips(heel,lambda i: "Frame" if i<3 else "Seal",flip,True,"Seal")
    # The fairing and crown share the same edge and hence vertex normals.
    stations = [r[0] for r in HULL if 7.2<=r[0]<=NOZZLE_D]+[12.16,12.28,13.60]
    for d in sweep(sorted(stations+[10.69,10.714,11.076,11.10]),.218):
        row = [s.pt(side*x,d,z,skin(d,.77*j/LOW,True))
               for j in range(LOW) for x,z in [aft_side(d,j/LOW)]]
        if 10.714<=d<=11.076:
            for j in range(9,17):
                x,z = aft_side(d,j/LOW)
                row[j] = s.pt(side*(x-.073),d,z,skin(d,.77*j/LOW,True))
        row += arch(m,side,d,False,True)
        # Run the barrel skin to the new narrow lips. The subdivided
        # strips collapse back to the original facets beyond the jambs.
        strip = row.copy()
        for j,sign in ((16,1),(9,-1)):
            edge = row[j]
            if 10.69<=d<=11.10:
                a,b = [aft_side(d,k/LOW) for k in (j,j+sign)]
                edge = s.pt(side*mix(a[0],b[0],.09),d,mix(a[1],b[1],.09),
                            skin(d,.77*(j+sign*.09)/LOW,True))
            strip.insert(max(j,j+sign),edge)
        if d>7.2:
            # The rim belongs to the skin itself. Fold the inner wall
            # down into the plenum without laying trim over the paint.
            if 10.714<=d<=11.10:
                jamb = d==10.714 or d==11.10
                def finish(j):
                    if j in (9,17):
                        return "Graphite"
                    if 10<=j<=16:
                        return "Gunmetal" if jamb else "Depth"
                    return SKIN
                s.bridge(last,strip,finish,flip)
            else:
                s.bridge(last,strip,SKIN,flip)
        last = strip
    return row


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
    for i in range(1,5):
        a = pi*i/8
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
    """The external D lip ends on the barrel ring. The return skin stays
    outside the throat all the way back to the circular compressor case.
    """
    s = Surface(m,"Duct_"+("L" if side<0 else "R"))
    flip = side<0
    count = 26

    def section(fwd,scale,wall,shade=None,run=0):
        row = []
        for j in range(count+1):
            u = j/count
            a = u*pi
            sn = max(0.,sin(a))**.68
            cs = cos(a)
            # Adjust the leading turn independently of the shoulder and throat.
            power = getattr(getattr(m, "assembly", None), "lip_power", 2.55)
            station = 6.043+.049*cs+.32*sn**power+fwd
            x = wall+(.88-wall)*scale*sn
            z = 1.495-.386*scale*mix(cs,1.5*cs-.5*cs**3,.37)
            # Match the exact facets of the receiving body at the splice.
            q = 5+j/2
            lo = int(q)
            p,r = [aft_side(7.2,k/LOW) for k in (lo,lo+1)]
            d = mix(station,7.2,run)
            k = ease(.065,.995,run)
            x = mix(x,mix(p[0],r[0],q-lo),k)
            z = mix(z,mix(p[1],r[1],q-lo),k)
            uv = skin(d,.77*q/LOW) if shade is None else duct_uv(shade,u)
            row.append(s.pt(side*x,d,z,uv))
        return row

    def throat(d,cx,w,h,angle,shade):
        # Expand the inboard return as the waist clears the cockpit.
        row = []
        for j in range(count+1):
            u = j/count
            a = (2*u-1)*pi*angle
            row.append(s.pt(side*(cx+w*cos(a)),d,1.495+h*sin(a),duct_uv(shade,u)))
        return row

    inner = [throat(8.02,.567,.192,.192,.969,.988),
             throat(7.71,.578,.194,.199,.946,.92),
             throat(7.57,.586,.197,.207,.886,.878),
             throat(7.44,.582,.205,.216,.79,.83),
             throat(7.335,.565,.230,.244,.627,.78),
             throat(7.26,.553,.239,.264,.532,.73),
             throat(7.16,.539,.259,.290,.50,.65),
             throat(6.94,.531,.281,.304,.50,.54)]
    wall_end = len(inner)
    inner += [section(f,k,w,v) for f,k,w,v in
              [(.383,.835,.529,.43),(.034,.94,.523,.09),(.012,.975,.522,.038),
               (0,.984,.516,0),(.001,.993,.512,0),(.006,.998,.508,0)]]
    outer = [section(.015,1,.506,run=i/7) for i in range(8)]
    outer += [throat(7.31,.368,.441,.372,.50,1),
              throat(8.055,.567,.215,.215,.97,1)]
    # Ease the flat splitter into both returns. A tangent quadratic at
    # each corner shrinks to zero on the round compressor and rolled lip.
    rows = []
    radii = [0,.005,.014,.036,.064,.078,.078,.067,.041,.022,.010]
    for i,row in enumerate(inner+outer):
        radius = radii[i] if i<len(radii) else 0
        def fillet(k,neighbour,opposite):
            idx,tex = row[k]
            p = s.verts[idx]
            v = s.verts[row[neighbour][0]]-p
            w = s.verts[row[opposite][0]]-p
            a = v.normalized()*min(.94*v.length,radius)
            b = w.normalized()*min(.45*w.length,radius)
            return [s.vertex(p+a*t*t+b*(1-t)**2,(tex[0],tex[1]+(.008 if k else -.008)*t))
                    for t in (0,.25,.5,.75,1)]
        rows.append(fillet(0,1,-1)+row[1:-1]+fillet(-1,-2,0)[::-1])
    for i,(a,b) in enumerate(zip(rows,rows[1:])):
        material = SKIN if i<wall_end+3 or len(inner)<=i<len(inner)+7 else (
            "Frame" if i<len(inner) else "Depth")
        s.bridge(a,b,material,flip)
        if i==wall_end:
            if hasattr(m, "assembly"):
                m.assembly.bleed(s,side,a,b)
            else:
                bleed_panel(s,side,a,b)
        elif i<wall_end+3:
            # Keep the long closing quad off the return's panel lines.
            # The unbroken gutter carries the same axial falloff.
            def wall(row,j):
                idx,tex = row[j]
                return idx,(tex[0],1-(3468 if j else 3480)/4096)
            s.face([wall(a,-1),wall(a,0),wall(b,0),wall(b,-1)],SKIN,flip)
        else:
            s.face([a[-1],a[0],b[0],b[-1]],"Frame",flip)
    s.face(rows[0],"Depth",not flip)
    s.face(rows[-1],"Depth",flip)
    sealed(s)
    compressor(m,side)
    diverter(m,side)
    navigation(m,side)


def compressor(m,side):
    """Separate stationary guides and a twisted first rotor in the bellmouth."""
    s = m.trim
    c = Vector(m.frame.point(side*.567,8.01,1.495))
    axis = (0,1,0)
    def polar(a,r,q):
        return c+Vector((r*cos(a),q,r*sin(a)))

    # Stepped annulus with a recessed black core behind the rotor.
    turn(s,c,axis,[(-.008,.192),(.078,.192),(.09,.19),(.091,.175),(.085,.171),
         (.063,.171),(.058,.178),(.001,.178),(-.004,.173),(-.004,0)],32,
         ["Graphite","Steel","Gunmetal","Steel","Gunmetal","Titanium","Graphite","Seal","Depth"])
    for j in range(16):
        turn(s,polar(tau*j/16,.182,.091),axis,[(0,.0038),(.002,.0032),(.002,0)],8,"Steel")
    for j in range(28):
        a = tau*j/28
        rows = []
        for r,sweep_angle,pitch in ((.045,0,.23),(.105,.055,.16),(.18,.199,.105)):
            rows.append([s.vertex(polar(a+sweep_angle+k*pitch,r,d)) for k,d in
                         ((-.47,.008),(.04,.037),(.47,.042),(.45,.036),(-.47,.008))])
        s.strips(rows,lambda i:("Gunmetal","Steel","Titanium","Graphite")[i])
    for j in range(13):
        a = tau*j/13
        rows = [[s.vertex(polar(a+angle+offset,r,q)) for angle,q in
                 ((-.034,.052),(-.008,.084),(.016,.087),(.039,.054))]
                for r,offset in ((.048,0),(.173,-.043))]
        s.strips(rows,lambda i:("Gunmetal","Steel","Titanium","Graphite")[i],loop=True)
    turn(s,c,axis,[(-.002,.053),(.047,.053),(.051,.055),(.089,.055),(.097,.052),
         (.134,.046),(.162,.033),(.164,.031),(.166,.032),(.181,.020),(.19,.008),(.191,0)],24,
         ["Graphite","Steel","Gunmetal","Steel","Titanium","Steel","Seal","Gunmetal","Steel","Titanium","Steel"])
    for j in range(8):
        turn(s,polar(tau*j/8,.025,.176),axis,[(0,.0024),(.003,.0021),(.003,0)],8,"Gunmetal")


def duct_uv(shade,u):
    return ((3596+420*shade)/4096,1-(3490+510*u)/4096)


def bleed_panel(s,side,a,b):
    """Swept splitter face with rolled edges and an atlas of punched holes."""
    # The narrow bevels at the front are shared with the lip rings.
    quad = [a[-1],a[0],b[0],b[-1]]
    def map_vertex(i):
        p = s.verts[i]
        # Account for both rake and taper. A constant spacing in the
        # metal is preserved over both triangles of the panel.
        y = 3115-(p.z-1.495)*785
        return i,((4030 if i in (a[-1][0],a[0][0]) else 3780)/4096,1-y/4096)
    s.face([map_vertex(i) for i,_ in quad],SKIN,side<0)


def diverter(m,side):
    s = Surface(m,"Diverter_"+("L" if side<0 else "R"))
    rows = []
    for i in range(9):
        u = i/8
        # Hold the ramp within the lip envelope, curling both edges into
        # the splitter. The return disappears into the curved lower waist.
        lower = 1.117-.042*ease(0,1,u)
        upper = 1.849+.023*ease(0,1,u)
        outline = [(.158,lower+.020),(.313,lower-.006),(.395,lower-.005),
                   (.470,lower-.002),(.515,lower),(.515,upper),
                   (.496,upper-.007),(.47,upper-.01),(.498-.135*ease(.11,.66,u),upper-.01),
                   (.495-.12*ease(.11,.66,u),1.35)]
        if hasattr(m, "assembly"):
            # Continue the lower return into the cheek under the stand-off
            # slot. Preserve the leading edge and the two captive spacers.
            outline[-1] = (outline[-1][0],1.39)
            outline.append((.369-.047*ease(.11,.66,u),1.397))
        row = []
        for x,z in outline:
            backset = .026+.016*ease(.42,.51,x)
            d = mix(6.0675-.049*(z-1.495)/.386+backset,7.198,u)
            x += .008*ease(6.52,7.2,d)*ease(.47,.515,x)
            row.append(s.pt(side*x,d,z,skin(d,.18+.42*(z-1.1)/.8)))
        rows.append(row)
    s.strips(rows,SKIN,side<0,True,SKIN)
    sealed(s)
    # Bridge the boundary-layer gap. The swept wedge tapers to the
    # splitter underside, with two captive spacers on the leading edge.
    for z in (1.348,1.636):
        d = 6.17-.049*(z-1.495)/.386
        turn(m.trim,m.frame.point(side*.431,d,z),(side,0,0),
             [(0,.017),(.042,.016),(.049,.009),(.058,.009),(.062,.015),(.079,.015)],12,
             ["Gunmetal","Steel","Titanium","Steel","Gunmetal"])
    wedge = [[m.trim.pt(side*x,d,z) for x,z in
              [(.422,1.485-h),(.502,1.485-h),(.502,1.485+h),(.422,1.485+h)]]
             for d,h in ((6.166,.002),(6.235,.019),(6.377,.048))]
    m.trim.strips(wedge,"Gunmetal",side<0,True,"Steel")


def navigation(m,side):
    """Half-recessed fairing with a bright cup and smooth unlit cover."""
    s = m.trim
    c = Vector(m.frame.point(side*.873,6.58,1.495))
    axis = Vector((-side*.042,-1,0)).normalized()
    # Roll the cap into the gasket, then taper the tail to the cowl.
    nose = [(-.061-.029*cos(pi*i/14),.024*sin(pi*i/14)) for i in range(8)]
    tail = [(.030,.025),(.060,.024),(.088,.0215),(.140,.014),(.215,.003),(.235,0)]
    taper = [(q,sample(tail,q)) for q in sweep([p[0] for p in tail],.022)]
    cup = [(-.058,.025),(-.055,.025),(-.053,.020),(-.05,.018),
           (-.027,.015),(.012,.018),(.019,.020),(.020,.025),(.024,.025)]
    turn(s,c,axis,nose+cup+taper,24,["Steel"]*8+["Seal","Seal"]+["Reflector"]*4+
         ["Seal","Seal"]+["Steel"]*len(taper))
    cover = [(-.055,.021),(-.052,.025),(-.044,.027),(-.025,.029),(-.009,.029),
             (.007,.0275),(.016,.025),(.02,.021)]
    lens = [(q,sample(cover,q)) for q in sweep([p[0] for p in cover],.008)]
    turn(s,c,axis,lens,24,"Ruby" if side<0 else "Emerald")
    # Compressed teardrop gasket at the contact line.
    rows = []
    for l,r in [(-.085,.008),(-.080,.018),(-.065,.025),(-.042,.029),(-.01,.030),
                (.025,.027),(.060,.026),(.12,.019),(.175,.009),(.195,.004)]:
        rows.append([s.vertex(c+axis*l+Vector((side*(.003*cos(tau*j/10)-.004),0,r*sin(tau*j/10))))
                     for j in range(10)])
    s.strips(rows,"Seal",side<0,True,"Seal")


def auxiliary(m,side):
    """Rolled flush jambs around a sunken spring vane cassette."""
    s = m.trim
    def vertex(d,j,offset,uv=(0,0)):
        # Match the real barrel facets on the lands, not an analytic
        # radius that can stand proud of the chords between stations.
        i = int(j)
        a,b = [aft_side(d,k/LOW) for k in (i,i+1)]
        return s.pt(side*(mix(a[0],b[0],j-i)+offset),d,mix(a[1],b[1],j-i),uv)

    # The hull already closes the pocket at 73 mm. Split each vane on
    # the central pivot and turn the nose back under its sloping face.
    for i in range(8):
        profile = [(-.053,.18),(-.017,.036),(-.010,.058),(-.008,.10),
                   (-.010,.14),(-.044,.78),(-.060,.98),(-.063,.91)]
        for left,right in ((10.712,10.892),(10.898,11.078)):
            rows = [[vertex(d,9+(i+h)*7/8,v) for v,h in profile] for d in (left,right)]
            s.strips(rows,lambda j:("Depth","Graphite","Gunmetal","Gunmetal",
                     "Graphite","Well","Depth","Depth")[j],side<0,True,"Graphite")
        pin = s.verts[vertex(10.885,9+(i+.17)*7/8,-.015)[0]]
        turn(s,pin,(0,-1,0),[(0,.004),(.020,.004)],8,"Gunmetal","Graphite")
    s.strips([[vertex(10.895+delta,j,off) for delta,off in
               [(-.005,-.070),(-.005,-.017),(0,-.012),(.005,-.017),(.005,-.070)]]
              for j in range(9,17)],lambda j:"Gunmetal" if j in (1,2) else "Graphite",side<0)


def antenna(m,d,up,l,w,h,centre=0.):
    """Seat blade and ferrule against the triangulated skin, including rake."""
    def base(x,at):
        p = m.frame.point(x+centre,at,3 if up>0 else 0)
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
            row.append(m.frame.point(x+centre,q,base(x,q)+up*t*h))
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
        for j in range(20):
            a = tau*j/20
            x = w*2.34*scale*sin(a)
            q = d-.67*l*scale*cos(a)
            row.append(m.trim.pt(x+centre,q,base(x,q)+up*offset))
        rows.append(row)
    # Annular flange with a contoured socket. Its return is buried inside
    # the swept blade. Avoid a planar cap spanning the curved dorsal crown.
    for offset in (.0033,-.004):
        rows.append([m.trim.pt(x+centre,q,base(x,q)+up*offset) for i in range(20)
                     for x,q in [(.42*w*sin(tau*i/20),d-.34*l*cos(tau*i/20))]])
    m.trim.strips(rows,["Seal","Steel","Frame","Frame","Steel","Seal"],up>0,True)


def shroud(m,ends,blanks):
    """Roll each outer half of the afterbody into its own annular socket.
    The two halves share a central web and the actual last fuselage ring.
    """
    s = m.hull
    for side,half in zip((-1,1),ends):
        keel = s.verts[half[0][0]].z
        crown = s.verts[half[-1][0]].z
        rim = half+[s.pt(0,NOZZLE_D,mix(crown,keel,i/14)) for i in range(1,14)]
        rays = [Vector((abs(s.verts[i].x)-NOZZLE_X,s.verts[i].z-NOZZLE_Z)) for i,_ in rim]
        # Following the actual radial angle keeps the collar from folding
        # over the irregular crown or the central web.
        folds = [i for i,p in enumerate(rays) if p.cross(rays[(i+1)%len(rays)])<=0]
        assert not folds,folds
        def fairing(row,t):
            # Open a UV seam at the keel, retaining shared geometry.
            return [(idx,((2450+1600*i/len(rim))/4096,1-(2690+84*t)/4096))
                    for i,(idx,_) in enumerate(row+[row[0]])]
        rows = [fairing(rim,0)]
        for t,depth in [(.095,.009),(.52,.026),(.80,.043),(.94,.046),(1,.041),(1,-.018)]:
            row = []
            for v in rays:
                xx,zz = v.lerp(v.normalized()*.2215,t)
                reveal = ease(.222,.274,v.length)
                d = NOZZLE_D+depth*(.39+.61*reveal)
                row.append(s.pt(side*(NOZZLE_X+xx),d,NOZZLE_Z+zz))
            rows.append(fairing(row,t))
        s.strips(rows,[SKIN,SKIN,SKIN,"Steel","Gunmetal","Seal"],side<0)
        if blanks:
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

    def base(d,z,w,h,power,nseg=20):
        rows = []
        for k,lift in [(1,-.002),(1,.0007),(.98,.0012),(.75,.0016),(.38,.0018),(.0,.0018)]:
            loop = []
            for i in range(nseg):
                t = tau*i/nseg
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
    if side<0:
        base(3.975,1.536,.045,.045,1.,32)
        for i in range(4):
            a = tau*(i+.5)/4
            p,n = hit(3.975+.035*cos(a),1.536+.035*sin(a))
            turn(s,p,n,[(.001,.004),(.0024,.004),(.0028,.0032),(.0028,0)],
                 12,["Seal","Steel","Gunmetal"])
        p,n = hit(3.975,1.536)
        turn(s,p,n,[(.001,.027),(.006,.026),(.01,.017),(.014,.017),(.016,.009),
             (.049,.006),(.051,.004),(.051,0)],32,
             ["Steel","Steel","Seal","Steel","Titanium","Steel","Graphite"])
        paddle = Surface(m,"AoA_Port")
        outline = ((.015,0),(.013,.003),(.005,.005),(-.009,.006),(-.092,.011),
                   (-.096,.010),(-.096,-.005),(-.092,-.006),(-.009,-.006),
                   (.005,-.005),(.013,-.003))
        rows = [[paddle.vertex(p+n*t+Vector((0,dy*k,dz*k))) for dy,dz in outline]
                for t,k in ((.029,.98),(.030,1),(.046,1),(.047,.98))]
        paddle.strips(rows,"Titanium",True,True,"Gunmetal")
        sealed(paddle)
    for d in (3.82,4.08,4.287,5.73):
        z = 1.692 if d<4 else 1.756
        base(d,z,.012,.044,.45)
        p,n = hit(d,z)
        turn(s,p,n,[(0,.006),(.0025,.005),(.003,0)],12,["Seal","Steel"])
        for delta in (-.033,.033):
            p,n = hit(d,z+delta)
            turn(s,p,n,[(.001,.003),(.0022,.0028),(.0023,0)],10,"Titanium")


def fittings(m,blanks,ventral_offset):
    s = m.trim
    # Probe and dielectric nose cap with separate ferrule and recessed bore.
    turn(s,m.frame.point(0,0,1.2),(0,1,0),[(-.615,.018),(-.59,.021),(-.557,.018),(-.548,.014),
         (-.47,.014),(-.465,.012),(-.104,.009),(-.098,.008),(0,.007),(0,.003),(-.014,.003),(-.014,0)],
         24,["Boot","Boot","Steel","Titanium","Steel","Steel","Steel","Steel","Steel","Depth","Depth"])
    antenna(m,2.91,-1,.158,.014,.167,ventral_offset)
    antenna(m,3.46,-1,.123,.012,.121,ventral_offset)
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
                 [(0,.218),(.092,.219),(.103,.215),(.11,.220),(.381,NOZZLE_EXIT_RADIUS),
                  (.381,.205),(.08,.186),(.06,0)],32,
                 ["Titanium","Seal","Steel","Titanium","Steel","Tub","Depth"])
        end.emit()


def foil(u):
    # Symmetric section with finite trailing edge and rounded leading edge.
    return 10*(.2969*sqrt(u)-.126*u-.3516*u*u+.2843*u**3-.1015*u**4)


def motion(obj,cid,group,axis,travel):
    stamp_ocs_control_extras(obj,cid,"axis_lever",axis="x" if group=="Pitch" else "y",
                             range_deg=abs(travel[1]-travel[0]),sound_profile="axis_mechanical")
    obj["ocs_motion"] = json.dumps(dict(group=group,axis=axis,travel=travel))


def tailplanes(m):
    formed = getattr(getattr(m,"assembly",None),"formed_edges",False)
    def thickness(u,ratio,chord,k):
        h = foil(u)*ratio*chord*.5
        if formed and u>.88:
            h += (.0013-foil(1)*ratio*chord*.5)*ease(.88,1,u)
        return h*k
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
                x = sample(HULL[1:],d,2)+.004+.005*ease(12.27,12.75,d)+inset
                h = (1 if i<=24 else -1)*thickness(u,STAB[0][4],STAB[0][2]-STAB[0][1],k)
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
                height = (1 if i<=24 else -1)*thickness(u,th,te-le,k)
                loop.append(s.pt(side*x,d,z+height,((2160+900*(d-12))/4096,1-(3990-1040*v)/4096)))
            rows.append(loop)
        mat = (lambda j: "Frame" if j==48 else SKIN) if formed else SKIN
        s.strips(rows,mat,side>0,True,"Frame")
        # Geometry is local to the common trunnion, not to a second pivot.
        obj = s.emit(pivot,group)
        obj.location = (0,0,0)
        root = sample(HULL[1:],STAB_AXIS_D,2)
        turn(m.bearings,pivot,(side,0,0),[(root+dx,r) for dx,r in
             [(-.018,.039),(-.009,.029),(-.006,.022),(-.002,.017),(.001,.014),
              (.005,.012),(.014,.012)]],24,["Frame","Frame","Steel","Steel","Titanium","Steel"],"Steel")


def fin_uv(d,z):
    return ((42+605*(d-10.8))/4096,1-(4055-570*(z-2))/4096)


def vertical(m):
    s = m.fin
    hinge = RUDDER_AXIS_D
    gap = .003
    top = FIN[3][4]-(.044 if m.frame.tandem else 0)
    divide = getattr(getattr(m,"assembly",None),"rudder_top",3.49)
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
        stations = [3.1,3.32,3.45]
        cap_z = [divide,divide+.006]+[z for z in stations if z>divide]+[3.60,3.755,top-.17,top-.16,
                 top-.042,top-.024,top-.012,top-.005,top-.001,top]
        for z in [2.04,2.15,2.182,2.201,2.212,2.222,2.232,2.25,2.27,2.305,2.34,2.38,
                  2.48,2.63,2.87]+[z for z in stations if z<divide]+cap_z:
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
        s.strips(rows,["Ivory" if z>top-.16 else SKIN for z in cap_z[1:]],sign>0)
        if sign<0:
            other = rows
        else:
            s.face(other[0]+rows[0][::-1],"Seal",True)
            s.face(other[-1]+rows[-1][::-1],"Ivory")
            s.bridge([r[-1] for r in rows],[r[-1] for r in other],"Ivory")
    # Rolled rudder nose with a cylindrical hinge line and tapered trailing edge.
    rudder = Surface(m,"Rudder")
    rows = []
    body = [(2.099,.94),(2.104,.99),(2.16,1),(2.32,1),(2.65,1)]
    body.extend((z,1) for z in (3.1,3.35) if z<divide-.018)
    for z,k in body+[(divide-.018,1),(divide-.008,.99),(divide-gap,.94)]:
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
    for z in (2.18,2.72,divide-.092):
        turn(m.bearings,m.frame.point(0,hinge,z),(0,0,1),
             [(-.04,.011),(.04,.011)],12,"Titanium","Titanium")
    for sign in (-1,1):
        m.bearings.strips([[m.bearings.pt(sign*x,d,z) for x,d in
                          [(0,edge_d(z)-.004),(.009,hinge-radius(z)+.004)]]
                          for z in (2.103,2.2,divide-.013)],"Seal",sign>0)
    # A fixed, narrow rubbing strip over the chute closes the heel seam
    # under the centred rudder without entering the yaw envelope.
    m.trim.strips([[m.trim.pt(x,d,z+lift) for x,lift in
                    [(-.018,-.072),(-.011,-.003),(-.007,0),(.007,0),(.011,-.003),(.018,-.072)]]
                   for d,z in [(hinge-.028,2.098),(hinge+.035,2.098),(13.32,2.094),
                               (13.45,2.090),(13.68,2.090),(13.92,2.090)]],"Seal",True,False,"Seal")
    # Separate rolled door seam, latch escutcheons and aft pressure cap.
    if hasattr(getattr(m,"assembly",None),"chute"):
        return m.assembly.chute(m)
    rows = []
    for q,r in [(-.84,.051),(-.72,.085),(-.53,.093),(-.28,.097),(-.02,.098),
                (.017,.098),(.022,.093),(.030,.093),(.033,.098),(.183,.093),(.271,.079),
                (.34,.047),(.37,.024),(.38,0)]:
        rows.append([m.trim.pt(r*cos(j*tau/32),13.94+q,1.986+r*sin(j*tau/32),
                     ((2942+(q+.84)*718)/4096,1-(1654+j*18)/4096)) for j in range(33)])
    m.trim.strips(rows,[SKIN]*5+["Frame","Seal","Frame"]+[SKIN]*5)
    for side in (-1,1):
        for x,l,w,mat in [(.097,.032,.013,"Gunmetal"),(.099,.024,.009,"Steel")]:
            m.trim.face([m.trim.pt(side*x,13.964+a,1.987+b) for a,b in
                         [(-l,-w),(-l,w),(l,w),(l,-w)]],mat,side<0)
        for d in (13.948,13.980):
            turn(m.trim,m.frame.point(side*.099,d,1.987),(side,0,0),[(0,.003),(.001,.003),(.001,0)],8,"Titanium")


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
                     ("service",8.49,1.535,1.442,.187),("star",9.91,1.578,.765,.362),
                     ("intake",7.048,1.405,.285,.048)]:
            decal(m,hull,*item,side)
        for item in [("USAF",12.48,2.95,.60,.162),("01549",12.48,2.694,.671,.16)]:
            decal(m,fin,*item,side)
    m.cards.emit()


def build_fuselage_empennage(map_dir, airframe=F5E, *, parent=None, liner=True,
                             nozzle_blanks=True, rebake=True, ventral_offset=0., assembly=None):
    m = Model(airframe,materials(map_dir,rebake),parent)
    if assembly:
        assert not liner and not nozzle_blanks
        m.lid = Surface(m,"Canopy")
        m.assembly = assembly
    ends = []
    for side in (-1,1):
        nose_row = forebody(m,side)
        lower,lip = windscreen(m,side,nose_row)
        ends.append(barrel(m,side,lower,lip))
        inlet(m,side)
        if assembly:
            assembly.auxiliary(m, side)
        else:
            auxiliary(m,side)
    shroud(m,ends,nozzle_blanks)
    if liner:
        bay(m)
    elif assembly:
        assembly.bay(m)
    vertical(m)
    tailplanes(m)
    hull = m.hull.emit()
    m.skin_tree = BVHTree.FromPolygons([v.co for v in hull.data.vertices],
                                       [tri.vertices[:] for tri in hull.data.loop_triangles],all_triangles=True)
    fittings(m,nozzle_blanks,ventral_offset)
    fin = m.fin.emit()
    m.panes.emit()
    m.trim.emit()
    m.bearings.emit()
    markings(m,hull,fin)
    bpy.context.view_layer.update()
    return m.root

