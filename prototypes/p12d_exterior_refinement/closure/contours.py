# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Follow the aft skin in three dimensions. Preserve the approved nozzle socket."""
import bpy
from math import cos,sin,pi,exp,tau,sqrt
from types import SimpleNamespace
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from f5e_exterior import F5E
from f5e_exterior.fuselage_empennage import arch_dims,ease,mix,turn,SKIN,HIGH,LOW
from f5e_exterior.wings_gear_stores import Part
from finish import join,X,Y,Z


def develop(obj):
    # The old ordinate advanced by station index, even where one segment
    # is four times as long as its neighbour. Develop the metal by girth.
    mesh = obj.data
    uv = mesh.uv_layers.active.data
    strips = {}
    for face in mesh.polygons:
        if face.material_index!=mesh.materials.find(SKIN):
            continue
        for i in face.loop_indices:
            u,v = uv[i].uv
            p = mesh.vertices[mesh.loops[i].vertex_index].co
            d = F5E.y(0)-p.y
            j = (2652-4096*(1-v))*LOW/(1280*.77)
            if (13.19<d<14.302 and abs(u*4096-18-560*(d-7.2))<.1
                    and -.001<j<LOW+.001 and abs(j-round(j))<.001):
                strips.setdefault(round(d,4),{}).setdefault(round(j),[]).append(
                    (i,Vector((abs(p.x),p.z))))
    assert len(strips)>=5
    for d,row in strips.items():
        assert len(row)==LOW+1,(d,len(row))
        arc = [0.]
        for j in range(1,LOW+1):
            arc.append(arc[-1]+(row[j][0][1]-row[j-1][0][1]).length)
        for j,pts in row.items():
            f = mix(j/LOW,arc[j]/arc[-1],ease(13.20,13.54,d))
            for i,p in pts:
                uv[i].uv.y = 1-(2652-1280*.77*f)/4096


def plain_uv(s,start=0):
    """Give plain finishes a tangent frame without touching paint islands."""
    i = sum(len(f) for f in s.faces[:start])
    origin = s.verts[s.faces[start][0]]
    for face,mat in zip(s.faces[start:],s.shaders[start:]):
        if mat!=SKIN:
            pts = [s.verts[k]-origin for k in face]
            n = (pts[1]-pts[0]).cross(pts[2]-pts[0])
            j = max(range(3),key=lambda k:abs(n[k]))
            s.uv[i:i+len(pts)] = [(p[(j+1)%3],p[(j+2)%3]) for p in pts]
        i += len(face)
    assert i==len(s.uv)


def seal(objects):
    # A fixed rubber backing under the moving bead. Sweep this with the
    # pressure band in the closed position only. Leave the operating gap.
    model = SimpleNamespace(root=objects["TigerII"],mats=bpy.data.materials,frame=F5E)
    kit = Part(model,"CompressionLip")
    d = 6.295
    w,z,top = arch_dims(d)
    for side in (-1,1):
        rows = []
        for j in range(HIGH+1):
            a = pi*j/(2*HIGH)
            h = z+(top-z)*sin(a)
            t = max(0.,h-2.073)
            s = d-.255*cos(a)**2*ease(5.41,6.32,d)
            s += .756*(t-.032*(1-exp(-t/.032))) - .255*(t/.45)**2
            # Recess the upper lip locally beneath the deeper crown return.
            recess = .006*ease(1.08,1.38,a)
            rows.append([kit.pt(side*(w-r-recess)*cos(a),s+off,h-(r+recess)*sin(a))
                         for off,r in ((-.011,.012),(-.011,.009),(-.008,.0075),
                                       (.002,.0075),(.007,.003),(.011,.004),(.008,.013))])
        kit.strips(rows,"Seal",side>0,True)
        kit.face(rows[0],"Seal",side<0)
    plain_uv(kit)
    join(objects["Fittings"],kit)


def well_return(s,rows,flip):
    s.model.mats[SKIN] = bpy.data.materials[SKIN]
    for row in rows:
        arc = 0.
        for k,(idx,_) in enumerate(row):
            p = s.verts[idx]
            if k:
                arc += (p-s.verts[row[k-1][0]]).length
            row[k] = (idx,((1816+500*(abs(p.x)-.274))/4096,1-(686+500*arc)/4096))
        assert arc<.30,arc
    s.strips(rows,SKIN,flip)


def chute(m):
    # Keep an annular seam around the lid and flatten its lower bedding
    # into the spine. The upper profile clears the yawing rudder.
    s = m.trim
    start = len(s.faces)
    def uv(d,v):
        return ((2060+(d-13.10)*400)/4096,1-(880+274*v)/4096)
    def radius(d):
        if d<=13.957:
            return .098-.047*(1-ease(13.10,13.49,d))**2
        f = (d-13.957)/.363
        return .098*sqrt(max(0,1-f**2.55))
    rings = [(d,radius(d)) for d in (13.10,13.15,13.21,13.28,13.35,13.42,
             13.49,13.60,13.72,13.84,13.93,13.956)]
    rings += [(13.958,.0975),(13.960,.0955),(13.962,.0945),
              (13.967,.0945),(13.970,.0975)]
    rings += [(d,radius(d)) for d in (13.972,14.01,14.05,14.09,14.13,14.17,14.20,
              14.23,14.25,14.27,14.285,14.297,14.306,14.313,14.317,14.319,14.32)]
    rows = [[s.pt(r*cos(tau*j/48),d,1.986+r*sin(tau*j/48),uv(d,j/48))
             for j in range(49)] for d,r in rings]
    s.strips(rows,[SKIN]*11+["Frame","Steel","Seal","Seal","Steel","Frame"]+[SKIN]*(len(rows)-18))
    # Resolve the foot of the fillet on the actual triangulated crown.
    tree = BVHTree.FromPolygons(m.hull.verts,m.hull.faces)
    for side in (-1,1):
        bed = []
        for d,r in rings:
            if d>14.297:
                break
            # Meet the painted spine just inboard of the hot casing.
            width = max(arch_dims(d)[0]-.005-.037*ease(14.095,14.30,d),r+.003)
            root = 1.986-.13*r
            fade = ease(13.16,13.49,d)*(1-ease(14.24,14.297,d))
            def pt(i,x,t):
                surface = tree.ray_cast(m.frame.point(side*x,d,2.35),-Z)[0].z
                z = mix(root,surface,t)
                h = mix(min(z,surface-.006),z,fade)
                return s.pt(side*x,d,h,uv(d,.54+i*.028))
            bed.append([pt(0,.96*r,-.08),pt(1,.994*r,0),
                        pt(2,r+.0005,.28),pt(3,mix(r,width,.28),.64),
                        pt(4,mix(r,width,.58),.88),pt(5,mix(r,width,.85),.97),
                        pt(6,width,1.012),pt(7,width+.001,1.14)])
        s.strips(bed,lambda i: SKIN if i<6 else "Steel",side>0)
        # A curved flush latch follows the cap, with captive screw heads.
        for off,dx,h,mat in ((.001,.030,.012,"Gunmetal"),(.002,.026,.009,"Steel")):
            rows = []
            for dd in (-dx,-dx+.003,dx-.003,dx):
                high = h-.003 if abs(dd)==dx else h
                rows.append([s.pt(side*(sqrt(.098**2-b*b)+off),13.964+dd,1.987+b)
                             for b in (-high,0,high)])
            s.strips(rows,mat,side<0)
        for d in (13.948,13.980):
            turn(s,m.frame.point(side*.098,d,1.987),side*X,
                 [(0,.003),(.0025,.003),(.003,.002)],10,"Titanium","Gunmetal")
    plain_uv(s,start)
