"""Northrop improved seat, Fig 1-70. Stations in eye-relative Blender millimetres.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from math import cos, sin, pi, tau, radians, sqrt, hypot
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from . import DESIGN_EYE_FRONT_M, DESIGN_EYE_REAR_M, SEAT_SRP_FRONT_M
from ocs_loft import loft_station_profiles
from ocs_mil_std import load_mil_std_specs
from ocs_mil_std.controls import stamp_ocs_control_extras
from ocs_mil_std.typography import draw_ms33558_text
from ocs_mil_std.pbr_bake import (heightfield_to_opengl_normal_rgb8, pack_orm_rgb8,
                                  verify_normal_concavity, write_rgb8_png)

X, Y, Z = (Vector(v) for v in ((1,0,0),(0,1,0),(0,0,1)))
SRP = Vector(SEAT_SRP_FRONT_M)*1000
BAT = load_mil_std_specs()['switches_mil_s_3950']['ms24523_bat_toggle']
# Tiles have replicated gutters, independent of physical edge wear.
PAD = 16
TILES = {
    'nomex': (0,0,1024,1024), 'black': (1024,0,512,1024), 'gull': (1536,0,512,1024),
    'hide': (0,1024,640,512), 'web': (640,1024,384,1024),
    'steel': (1024,1024,512,512), 'hose': (1536,1024,512,512),
    'stripe': (0,1536,640,192), 'danger': (0,1728,320,320), 'lock': (320,1728,320,320),
    'adjust': (1024,1536,384,512), 'plate': (1408,1536,640,272),
    'screw': (1408,1808,160,160), 'stud': (1568,1808,160,160),
    'bronze': (1728,1808,320,240), 'welt': (1408,1968,320,80),
}
# sRGB, roughness, metal fraction
COAT = {
    'nomex': ((111,109,76),.86,0), 'black': ((38,41,44),.62,.09),
    'gull': ((90,96,101),.62,.08), 'steel': ((168,173,176),.31,.84),
    'hide': ((31,33,38),.52,.015), 'web': ((110,121,103),.79,0),
    'hose': ((54,67,58),.56,0), 'bronze': ((158,130,78),.36,.77),
    'stripe': ((238,176,29),.47,.04), 'welt': ((51,51,45),.73,0),
}


def paint(key, w, h):
    """All artwork is analytic. Repeat a short thread draft and a longer
    mottled finish to keep the lossless maps inexpensive in both stations."""
    y,x = np.indices((h,w),dtype='f')
    u,v = (x+.5)/w, (y+.5)/h
    rgb,rough,metal = COAT.get(key,((27,30,33),.62,.04))
    field = np.zeros_like(x)
    ao = field+1
    relief = field.copy()
    color = field[:,:,None]+np.array(rgb,dtype='f')
    rng = np.random.default_rng(170)
    # Continuous, periodic 3-scale milling and enamel grain.
    def noise(n, scale):
        grid = rng.standard_normal((n,n)).astype('f')
        a,b = x/scale,y/scale
        i,j = a.astype(int),b.astype(int)
        def tap(d):
            return grid[(j+d)%n,i%n]*(1-(a-i))+grid[(j+d)%n,(i+1)%n]*(a-i)
        return tap(0)*(1-(b-j))+tap(1)*(b-j)

    if key in ('nomex','web','hide','welt'):
        if key=='nomex':
            # Alternating over/under warp and fill, broken by bias creases.
            warp,fill = np.cos(tau*x/4),np.cos(tau*y/4)
            twill = np.cos(tau*(x-y)/8)
            yarn = (warp+fill)*.46+.33*twill
            field = np.round(yarn*11+noise(4,12)*2)*1.
            relief = yarn*.12
            for ox,oy,dx,dy,length in [(43,230,1,.24,180),(975,295,-1,.45,171),
                    (8,758,1,-.31,140),(840,970,-.48,-1,155),(218,15,.25,1,145),
                    (659,905,.53,-1,100),(290,922,-.38,-1,142)]:
                s = (x-ox)*dx+(y-oy)*dy
                t = (x-ox)*dy-(y-oy)*dx+.0009*s*s
                groove = np.exp(-(s/length)**2)*(np.exp(-(t/9)**2)-.38*np.exp(-((t-14)/13)**2))
                field -= np.rint(groove*21)
                relief -= groove*1.65
            ao -= .17*np.exp(-((v-.075)/.135)**2)
        elif key=='web':
            braid = np.cos(tau*x/6)+.6*np.cos(tau*(x+y)/12)+.4*np.sin(tau*y/4)
            relief = braid*.08
            field = np.round(8*braid+3*np.cos(tau*x/30))
            edge = np.minimum(u,1-u)
            field -= 35*(edge<.052)
            seam = (np.abs(edge-.091)<.007)&(y%26<17)
            field += seam*55
            relief += .15*seam
        elif key=='hide':
            grain = np.round(noise(12,2)*1.6)
            field = grain+np.rint(1.5*noise(3,8))
            relief = grain*.016
        else:
            thread = (abs(v-.75)<.074)&(x%12<8)
            field += thread*84
            relief += .24*thread
    elif key in ('gull','black','steel','bronze'):
        satin = key in ('steel','bronze')
        grain = np.rint(noise(8,4)*1.5+1.75*noise(4,8))
        field = grain + (np.round(3*np.cos(y*2.4)) if satin else 0)
        # Sparse directional abrasions away from UV boundaries.
        for i in range(46):
            a,b = rng.uniform(.05,.95,2)
            length = rng.uniform(4,35)
            streak = np.maximum(0,1-abs(x-w*a)/length)*np.maximum(
                0,1-abs(y-h*b+(x-w*a)*rng.uniform(-.65,.65)))
            field += np.rint(streak*34)
            relief -= streak*.08
        rough = rough+np.rint(grain*.45)*.015
        relief += np.rint(noise(4,4)*1.15)*.012
    elif key=='stripe':
        # Four whole turns around the grip. Integrate the sloping paint
        # edge over a texel to suppress stairsteps at macro magnification.
        band = (x-y*384/(h-1))%96
        coverage = np.clip(.5+(13-np.abs(band-48))/2.7,0,1)
        color += coverage[:,:,None]*(np.array([26,25,23])-color)
        relief = .035*np.cos(tau*y/8)
        field = np.rint(noise(8,8)*3)
    elif key=='hose':
        ridge = np.cos(tau*y*16/h)
        field = 11*ridge+1.7*np.cos(tau*x/6)
        relief = 2.1*ridge
        ao = .83+.17*ridge
    elif key in ('stud','screw'):
        r = np.hypot(u-.5,v-.5)*2
        color[:] = (97,102,104) if key=='stud' else (158,163,170)
        lip = np.exp(-((r-.84)/.074)**2)
        field = 14*np.maximum(0,1-r*r)-64*lip
        relief = 5*np.maximum(0,1-(r/.83)**2)-lip*2
        if key=='screw':
            slot = (np.minimum(abs(u-.5),abs(v-.5))<.045)&(r<.55)
            field -= slot*108
            relief -= slot*3
        rough,metal = .39,.67
    else:
        mask = field.copy()
        def text(label, pos, size, tracking=1.02):
            draw_ms33558_text(mask,x-w/2,h/2-y,label,0,h*(.5-pos),size,1,w,h,tracking)
        edge = np.minimum(np.minimum(x,w-1-x),np.minimum(y,h-1-y))
        if key=='danger':
            color[:] = (170,27,24)
            mask[(edge>=7)&(edge<11)] = 1
            text('DANGER',.19,40)
            mask[(y>=87)&(y<=91)&(edge>8)] = 1
            text('WARNING',.425,30)
            text('DROGUE GUN',.615,23)
            text('KEEP CLEAR',.826,22)
        elif key=='plate':
            color[:] = (53,58,60)
            mask[(edge>=9)&(edge<13)] = 1
            text('NORTHROP',.255,46)
            text('IMPROVED SEAT',.53,33)
            mask[(abs(y-163)<2)&(edge>18)] = 1
            text('F-5  /  PILOT ESCAPE SYSTEM',.816,17)
        else:
            mask[(edge>5)&(edge<9)] = 1
            for label,pos,cap in ([('LOCK',.159,36),('SHOULDER',.408,30),
                                  ('HARNESS',.582,30),('AUTO',.846,36)] if key=='lock'
                                  else [('UP',.167,53),('SEAT',.5,53),('DOWN',.833,53)]):
                text(label,pos,cap)
            mask[(np.abs(y-h*.296)<1.6)&(edge>w*.12)] = 1
            mask[(np.abs(y-h*.704)<1.6)&(edge>w*.12)] = 1
        color += mask[:,:,None]*(np.array([239,236,220])-color)
        relief = -.06*mask if key in ('adjust','lock') else field
    color += field[:,:,None]
    normal = heightfield_to_opengl_normal_rgb8(relief,1.0)
    if key=='nomex':
        normal[:,:,:2] = (normal[:,:,:2].astype('i2')//3*3+1).astype('u1')
    return np.clip(color,0,255).astype('u1'),pack_orm_rgb8(ao,y*0+rough,y*0+metal),normal


def atlas():
    name = 'Northrop | Improved seat'
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    verify_normal_concavity()
    maps = [np.zeros((2048,2048,3),'u1') for _ in range(3)]
    for (key,(x,y,w,h)) in TILES.items():
        for dst,src in zip(maps,paint(key,w-2*PAD,h-2*PAD)):
            dst[y:y+h,x:x+w] = np.pad(src,((PAD,PAD),(PAD,PAD),(0,0)),mode='edge')
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    add,link = tree.nodes.new,tree.links.new
    shader = tree.nodes['Principled BSDF'].inputs
    channels = []
    with TemporaryDirectory() as scratch:
        for title,data in zip(('Albedo','ORM','Normal'),maps):
            tex = add('ShaderNodeTexImage')
            path = write_rgb8_png(Path(scratch)/('Northrop_'+title+'.png'),data)
            tex.image = bpy.data.images.load(str(path))
            tex.image.colorspace_settings.name = 'sRGB' if title=='Albedo' else 'Non-Color'
            tex.image.pack()
            channels.append(tex.outputs[0])
    link(channels[0],shader['Base Color'])
    split = add('ShaderNodeSeparateColor')
    link(channels[1],split.inputs[0])
    link(split.outputs[1],shader['Roughness'])
    link(split.outputs[2],shader['Metallic'])
    from io_scene_gltf2.blender.com.material_helpers import create_settings_group
    settings = add('ShaderNodeGroup')
    settings.node_tree = bpy.data.node_groups.get('glTF Material Output') or create_settings_group('glTF Material Output')
    link(split.outputs[0],settings.inputs['Occlusion'])
    bump = add('ShaderNodeNormalMap')
    link(channels[2],bump.inputs['Color'])
    link(bump.outputs[0],shader['Normal'])
    return mat

def uv(key,u,v):
    x,y,w,h = TILES[key]
    assert -.0001<=u<=1.0001 and -.0001<=v<=1.0001,(key,u,v)
    return ((x+PAD+.5+u*(w-2*PAD-1))/2048,1-(y+h-PAD-.5-v*(h-2*PAD-1))/2048)


def lengths(row):
    steps = [0.]
    for p,q in zip(row,row[1:]+row[:1]):
        steps.append(steps[-1]+(Vector(q)-Vector(p)).length)
    return steps


def inset(poly,d):
    """Parallel inward offset of a CCW section, including re-entrant corners."""
    p = list(map(Vector,poly))
    edges = [(b-a).normalized() for a,b in zip(p,p[1:]+p[:1])]
    for i,v in enumerate(p):
        a,b = edges[i-1],edges[i]
        t = (a+b)*(d/(1+a.dot(b)))
        yield (v.x-t.y,v.y+t.x)


def rounded(w,h,r,n=3):
    return [(a*(w/2-r)+r*cos(t),b*(h/2-r)+r*sin(t))
            for i,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
            for t in [(i+j/n)*pi/2 for j in range(n+1)]]


class Batch:
    """One draw per rigid transform. Face labels survive through BVH testing."""
    def __init__(self, rig, name, pivot=(0,0,0), parent=None, control=None):
        self.rig,self.name,self.parent,self.control = rig,name,parent,control
        self.pivot = Vector(pivot)
        self.points,self.faces,self.info = [],[],[]
        self.tag = name
        self.res = rig.res
        rig.bodies[name] = self

    def face(self,indices,key,coords,smooth=True):
        self.faces.append(tuple(indices))
        self.info.append((self.tag,smooth,[uv(key,*c) for c in coords]))

    def cap(self,row,key,smooth=False):
        pts = [self.points[i] for i in row]
        norm = (pts[1]-pts[0]).cross(pts[-1]-pts[0])
        axis = max(range(3),key=lambda a:abs(norm[a]))
        a,b = ((1,2),(0,2),(0,1))[axis]
        lo,bt = min(p[a] for p in pts),min(p[b] for p in pts)
        w,h = max(p[a] for p in pts)-lo,max(p[b] for p in pts)-bt
        # The port placard reads from forward to aft when viewed from -X.
        coords = [((p[a]-lo)/w,(p[b]-bt)/h) for p in pts]
        if key=='danger':
            coords = [(1-u,v) for u,v in coords]
        self.face(row,key,coords,smooth)

    def loft(self,rows,key,*,bottom=None,top=None,coords=None,sides=None,soft=False,loop=False):
        rings = []
        for row in rows:
            rings.append(list(range(len(self.points),len(self.points)+len(row))))
            self.points.extend(map(Vector,row))
        n = len(rows[0])
        arc = lengths(rows[len(rows)//2])
        for j,(a,b) in enumerate(zip(rings,rings[1:]+(rings[:1] if loop else []))):
            tile = sides[j] if sides else key
            for i in range(n):
                k = (i+1)%n
                if coords:
                    tex = coords(i,j)
                else:
                    u,v = arc[i]/arc[-1],arc[i+1]/arc[-1]
                    t = 1/(len(rows)-1+int(loop))
                    tex = [(u,j*t),(v,j*t),(v,(j+1)*t),(u,(j+1)*t)]
                self.face([a[i],a[k],b[k],b[i]],tile,tex)
        if not loop:
            self.cap(rings[0][::-1],bottom or key,soft)
            self.cap(rings[-1],top or key,soft)
        return rings

    def lathe(self,p,axis,rz,key='steel',n=None,top=None,sides=None):
        n = n or self.res(20,16)
        axis = axis.normalized()
        q = Z.rotation_difference(axis)
        rays = [q@Vector((cos(i*tau/n),sin(i*tau/n),0)) for i in range(n)]
        self.loft([[Vector(p)+axis*z+rad*r for rad in rays] for r,z in rz],key,
                  top=top,sides=sides)

    def peg(self,p,axis,r,d,key='steel',n=None):
        self.lathe(p,axis,[(r,0),(r,d)],key,n)

    def stud(self,p,axis,r=4,key='stud'):
        if key=='screw':
            self.lathe(p,axis,[(r,-.45),(r*.92,.72)],'black',16,top=key)
            return
        # A shallow convex lens, countersunk rim and normal-baked crown.
        n = self.res(14,12)
        q = Z.rotation_difference(axis)
        start = len(self.points)
        self.points.extend([Vector(p)+axis*.9,Vector(p)-axis*.83])
        for i in range(n):
            a = i*tau/n
            self.points.append(Vector(p)+q@Vector((r*cos(a),r*sin(a),-.09)))
        for i in range(n):
            a,d = i*tau/n,(i+1)*tau/n
            tex = [(.5,.5),(.5+.5*cos(a),.5+.5*sin(a)),(.5+.5*cos(d),.5+.5*sin(d))]
            j,k = start+2+i,start+2+(i+1)%n
            self.face([start,j,k],key,tex)
            self.face([start+1,k,j],key,tex[::-1])

    def panel(self,c,u,v,poly,depth,key='gull',bevel=0,*,top=None):
        """Place a panel from its outer face. u cross v points outwards."""
        c,n = Vector(c),u.cross(v)
        cuts = [(0,depth),(0,0)] if not bevel else [
            (bevel,depth),(0,depth-bevel),(0,bevel),(bevel,0)]
        self.loft([[c+x*u+y*v-z*n for x,y in inset(poly,d)] for d,z in cuts],
                  key,top=top)

    def pad(self,c,u,v,w,h,r,d,key='gull',bevel=0,top=None):
        self.panel(c,u,v,rounded(w,h,r,self.res(2,1)),d,key,bevel,top=top)

    def finish(self):
        root = self.parent is None
        name = self.name+'_'+self.rig.suffix
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([(p-self.pivot)*.001 for p in self.points],[],self.faces)
        mesh.materials.append(self.rig.material)
        layer = mesh.uv_layers.new(name='Northrop')
        labels = mesh.attributes.new('seat_part','INT','FACE')
        self.parts = list(dict.fromkeys(tag for tag,_,_ in self.info))
        for f,(tag,smooth,tex) in zip(mesh.polygons,self.info):
            f.use_smooth = smooth
            labels.data[f.index].value = self.parts.index(tag)
            for j,coord in zip(f.loop_indices,tex):
                layer.data[j].uv = coord
        bm = bmesh.new()
        bm.from_mesh(mesh)
        assert all(e.is_manifold for e in bm.edges),name
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.normal_update()
        for e in bm.edges:
            if e.calc_face_angle()>radians(57):
                e.smooth = False
        bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>4])
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        self.obj = obj = bpy.data.objects.new(name,mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent = self.rig.parent if root else self.parent.obj
        obj.location = self.rig.offset+self.pivot*.001 if root else (self.pivot-self.parent.pivot)*.001
        if self.control:
            kind,deg,profile,stops = self.control
            stamp_ocs_control_extras(obj,self.rig.suffix.lower()+'_'+self.name,
                                     kind,self.rig.seat,'x',deg,stops,profile)


class Seat:
    def __init__(self,parent,seat_id,detail):
        if seat_id not in (0,1) or detail not in ('hero','assembly'):
            raise ValueError('Expected seat 0 or 1, hero or assembly detail')
        self.parent,self.seat,self.hero = parent,seat_id,detail=='hero'
        self.suffix = ('Front','Rear')[seat_id]
        self.offset = Vector((DESIGN_EYE_FRONT_M,DESIGN_EYE_REAR_M)[seat_id])-Vector(DESIGN_EYE_FRONT_M)
        self.material = atlas()
        self.bodies = {}

    def res(self,hi,lo):
        return hi if self.hero else lo


def stitched(b,rows,key,*,welt=None,cloth=False):
    """Unroll each dress panel by meridian length and perimeter distance.
    Split the perimeter at seams to keep physical weave pitch on the crown."""
    mid = rows[len(rows)//2]
    around = lengths(mid)
    n = len(mid)
    along = [lengths(list(column))[:-1] for column in zip(*rows)]
    span = max(c[-1] for c in along)
    strips = []
    start = 0
    for i in range(n):
        if around[i+1]-around[start]>405:
            start = i
        strips.append(start)

    def coords(i,j):
        if j==welt:
            a = 0
            e = min(1,max(1,round((around[i+1]-around[i])/8))/24)
            return [(a,0),(e,0),(e,.5),(a,.5)]
        def st(k,m):
            s = around[k]-around[strips[i]]
            t = along[k%n][m]
            return s/410,t/(410 if cloth else span)
        return [st(i,j),st(i+1,j),st(i+1,j+1),st(i,j+1)]
    b.loft(rows,key,coords=coords,sides=['welt' if i==welt else key for i in range(len(rows)-1)],
           soft=True)


def pan_outline(n):
    # Counter-clockwise around the stick boot, including the concave U.
    corners = [(162,247,27,0),(111,250,24,90),(70,198,17,0),
               (-70,198,17,-90),(-111,250,24,0),(-162,247,27,90),
               (-156,-21,33,180),(156,-21,33,270)]
    points = []
    for i,(x,y,r,start) in enumerate(corners):
        for j in range(n+1):
            a = radians(start+(-1 if i in (2,3) else 1)*90*j/n)
            points.append((x+r*cos(a),y+r*sin(a)))
    return points


def upholstery(b):
    b.tag = 'survival pan'
    outline = pan_outline(b.res(5,4))
    def section(d,z):
        return [(x,y,SRP.z+z+.039*y) for x,y in inset(outline,d)]
    b.loft([section(d,z) for d,z in [(0,-62),(-3,-58),(-3,-45),(-1,-42)]],'gull')
    b.loft([section(d,z) for d,z in [(3,-42),(0,-38),(0,-30),(3,-27)]],'black')
    b.tag = 'Nomex cushion'
    courses = [(6,-28),(1,-23),(-.5,-14),(.6,-9),(-.55,-7),(-.55,-4),
               (.5,-2),(2,3),(6,7),(12,10),(18,11)]
    rows = []
    for d,z in courses:
        rows.append([(x,y,h+1.4*sin(.048*y+.025*x)*sin(.071*x)*min(1,(z+28)/25))
                     for x,y,h in section(d,z)])
    stitched(b,rows,'nomex',welt=4,cloth=True)
    b.tag = 'lumbar'
    # Transverse pillow with a shallow valley across the spine.
    rows = []
    for d in (26,18,10,4,0,3,10,19,29):
        j = len(rows)
        y = (-112,-105,-97,-85,-74,-59,-48,-40,-36)[j]
        rows.append([(x,y-.12*z+19*(x/180)**2,-687+z-16*(x/180)**2)
                     for x,z in rounded(374-2*d,161-2*d,43-d*.77,b.res(5,3))])
    stitched(b,rows,'hide',welt=4)


UP = (Z-.12*Y).normalized()
FWD = (Y+.12*Z).normalized()


def back(x,z):
    return Vector((x,-119-.12*(z-SRP.z),z))


def frame(b):
    b.tag = 'bucket'
    c = back(0,-481)
    b.pad(c,-X,UP,386,674,28,24,'black',4)
    # The forward flange rolls into the pan. A full-width structural
    # shoe and two channels close the underside behind the stick socket.
    b.panel((0,0,-808),X,Y,[(-194,-109),(-174,-132),(174,-132),(194,-109),
            (194,206),(165,242),(104,242),(96,174),(-96,174),(-104,242),
            (-165,242),(-194,206)],24,'black',4)
    b.pad((0,-59,-833),X,-Y,329,99,18,6,'gull',2)
    for s in (-1,1):
        b.pad((132*s,110,-835),X,-Y,26,197,10,7,'gull',2)
        for y in (30,183):
            b.stud((132*s,y,-835),-Z,4,'screw')
    b.tag = 'back ribs'
    for s in (-1,1):
        b.pad(c+X*(s*178)+FWD*5,-X,UP,24,636,9,8,'gull',2)
        b.pad(c+X*(s*148)+FWD*2,-X,UP,11,615,4,3,'black',1)
        # Domed rivets have a closed skirt seated below the paint.
        for j in range(13):
            if (s<0 and j in (1,2,3,4)) or (s>0 and j in (1,2)):
                continue
            b.stud(c+X*(s*178)+UP*(292-j*44)+FWD*5,FWD,3.55)
        for h in (-59,83,226):
            for a in (25,79,131):
                b.stud(c+X*(s*a)+UP*h,FWD,3.2)
        b.tag = 'catapult channels'
        base = back(s*137,-485)
        b.pad(base-FWD*51,X,UP,57,658,9,28,'gull',3)
        b.pad(base-FWD*54,X,UP,34,640,7,5,'black',1.5)
        b.lathe(base-FWD*54,UP,[(10,-312),(10,312)],'steel',b.res(16,12))
        for a in (-288,0,287):
            b.pad(base-FWD*69+UP*a,X,UP,46,34,7,18,'gull',2)
            b.stud(base-FWD*69+UP*a,-FWD,5,'screw')
        b.tag = 'back ribs'
    b.tag = 'catapult'
    # Rear actuator, gland, telescopic inner tube and crosshead.
    p = back(0,-771)-47*FWD
    b.lathe(p,UP,[(20,0),(24,4),(24,304),(26,305),(26,327),(22,330),(17,330),
                  (17,556),(20,557),(20,577)],'gull',b.res(24,16),
            sides=['steel','gull','black','black','steel','black','steel','black','gull'])
    for t in (28,273,574):
        b.pad(p+t*UP-27*FWD,X,UP,132,35,10,52,'black',4)
        for s in (-1,1):
            b.stud(p+t*UP-27*FWD+48*s*X,-FWD,5,'screw')
    for s in (-1,1):
        b.tag = 'elbow shield'
        # Closed bent-sheet profile also supports the two cheek controls.
        profile = [(-145,-778),(-131,-810),(-101,-819),(229,-819),
                   (263,-807),(288,-780),(298,-747),(298,-694),
                   (286,-676),(272,-671),(129,-671),(108,-659),
                   (87,-642),(52,-623),(-12,-582),(-89,-523),
                   (-118,-505),(-145,-511),(-167,-535)]
        b.panel((s*250,0,0),s*Y,Z,[(s*y,z) for y,z in profile[::s]],60,'gull',3)
        b.panel((s*252,0,0),s*Y,Z,[(s*y,z) for y,z in
                ([(-134,-760),(-110,-792),(190,-792),(223,-742),(90,-674),(-129,-550)]
                 [::s])],3,'black',1)
        for y,z in [(-107,-804),(-33,-804),(40,-804),(114,-804),(188,-804),
                    (249,-792),(270,-757),(-144,-552),(-47,-578),(11,-620),(67,-653)]:
            b.stud((s*250,y,z),s*X)
        for y,z in ((-103,-744),(-106,-612),(170,-752)):
            b.stud((s*252,y,z),s*X,6,'screw')
        b.tag = 'arm upholstery'
        # One continuous variable-section elbow roll, with no butt joint
        # at the transition from the angled tread to the rear guard.
        axis = (Y-.66*Z).normalized()
        up = X.cross(axis)
        rows = []
        for t,w,h in [(-155,32,13),(-151,54,24),(-143,63,30),(-124,65,32),
                      (-79,65,32),(-15,65,32),(38,64,33),(85,63,32),
                      (116,61,30),(129,57,26),(136,45,18),(139,26,11)]:
            at = Vector((222*s,-16,-585))+t*axis+up*(4-11*(t/155)**4)
            rows.append([at+X*x+up*z for x,z in rounded(w,h,h*.45,b.res(3,2))])
        stitched(b,rows,'hide')


def head(b):
    b.tag = 'canister'
    # Port cover is broad and flat on the lower flank. The shoulder
    # contracts through the crown much later than the opposite cheek.
    rows = []
    for z,l,r,y0,y1,rad in [(-164,-191,136,-252,-129,18),(-158,-200,145,-262,-120,17),
            (-144,-203,148,-266,-118,15),(-57,-203,148,-266,-120,15),
            (-44,-201,145,-266,-122,18),(-25,-190,133,-266,-125,20),
            (0,-165,113,-266,-127,23),(42,-127,96,-266,-133,23),
            (88,-101,83,-265,-142,19),(99,-94,78,-261,-147,16),
            (103,-88,73,-255,-151,15)]:
        rows.append([((l+r)/2+x,(y0+y1)/2+y,z)
                     for x,y in rounded(r-l,y1-y0,rad,b.res(3,2))])
    b.loft(rows,'gull')
    b.tag = 'warning'
    b.pad((-204,-199,-100),-Y,Z,82,72,3,1.8,'black',.65,'danger')
    for y in (-243,-140):
        for z in (-135,-67):
            b.stud((-203,y,z),-X,4,'screw')
    b.pad((0,-267,1),X,Z,142,54,5,3,'black',1,'plate')
    for s in (-1,1):
        for z in (-115,-38):
            b.stud((s*83,-266,z),-Y,4,'screw')
        # Twin wedge piercers bed into the crown along their full foot.
        poly = [(-233,100),(-153,100),(-159,110),(-205,138),(-214,139),(-222,132)]
        b.panel((s*64,0,0),s*Y,Z,[(s*y,z) for y,z in poly[::s]],7,'steel',1.4)
        b.pad((s*60,-194,105),X,Y,23,87,5,5,'black',1)
        for y in (-228,-160):
            b.stud((s*60,y,105),Z,3.4)
    b.tag = 'head pad'
    # A Catmull-Clark cage gives the pad its bell-shaped, cupped front.
    rows = []
    for z,w,y,depth,bow in [(-157,221,-113,30,8),(-153,247,-112,45,13),
            (-143,256,-116,54,16),(-101,241,-119,63,17),
            (-14,205,-127,76,18),(60,173,-140,79,12),
            (89,155,-150,67,7),(104,110,-162,46,4),(105,70,-166,29,3)]:
        row = []
        for x,a in rounded(w,depth,depth*.42,b.res(3,2)):
            row.append(Vector((x-4,y+a+bow*(2*x/w)**2,z-6*(2*x/w)**2))*.001)
        rows.append(row)
    form = loft_station_profiles('Improved headrest',rows,cap_ends=True,subd_levels=1)
    mesh = form.data
    first = len(b.points)
    b.points.extend(v.co*1000 for v in mesh.vertices)
    for f in mesh.polygons:
        pts = [b.points[first+i] for i in f.vertices]
        axis = max(range(3),key=lambda i:abs(f.normal[i]))
        a,d = ((1,2),(0,2),(0,1))[axis]
        b.face([first+i for i in f.vertices],'hide',[(.5+p[a]/330 if a==0 else .5+(p[a]+125)/330,
                .5+(p[d]+(125 if d==1 else 25))/330) for p in pts])
    # Lay the welt directly on the evaluated surface. Sampling from the
    # forward side preserves the soft crown and the wider lower corners.
    hull = BVHTree.FromPolygons([v.co*1000 for v in mesh.vertices],
                                [f.vertices[:] for f in mesh.polygons])
    side = [(0,95),(36,91),(56,85),(67,73),(77,37),(88,-11),
            (100,-65),(111,-117),(111,-135),(105,-143),(89,-146),(0,-146)]
    path = []
    for a,d in zip(side,side[1:]):
        steps = max(1,round(hypot(a[0]-d[0],a[1]-d[1])/b.res(11,16)))
        path.extend(Vector(a).lerp(Vector(d),i/steps) for i in range(steps))
    path.append(Vector(side[-1]))
    path += [Vector((-v.x,v.y)) for v in path[-2:0:-1]]
    points,normals = [],[]
    for x,z in path:
        p,normal,_,_ = hull.ray_cast(Vector((x-4,0,z)),-Y)
        assert p is not None,(x,z)
        points.append(p)
        normals.append(normal if normal.y>0 else -normal)
    n = b.res(8,6)
    seam = []
    for j,(p,normal) in enumerate(zip(points,normals)):
        tangent = (points[(j+1)%len(points)]-points[j-1]).normalized()
        cross = normal.cross(tangent).normalized()
        out = tangent.cross(cross)
        seam.append([p+1.8*(cross*cos(i*tau/n)+out*sin(i*tau/n)) for i in range(n)])
    def stitch(i,j):
        pitch = (points[j]-points[(j+1)%len(points)]).length
        u = max(1,round(pitch/5))/24
        return [(0,i/n),(0,(i+1)/n),(u,(i+1)/n),(u,i/n)]
    b.tag = 'headrest welt'
    b.loft(seam,'welt',coords=stitch,loop=True)
    bpy.data.objects.remove(form,do_unlink=True)
    bpy.data.meshes.remove(mesh)
    b.tag = 'drogue actuator'
    # Two trunnions carry the barrel above a pinned bellcrank.
    axis = (Y+.06*Z).normalized()
    p = Vector((177,-261,-98))
    for d in (21,102):
        b.pad(p+axis*d+15*X,Y,Z,24,57,8,48,'gull',3)
        b.stud(p+axis*d+15*X,X,5,'screw')
    b.lathe(p,axis,[(11,0),(16,3),(16,11),(14,14),(14,34),(17,37),(17,84),
                    (15,87),(14,90),(14,115),(12,121),(8,122),(8,138),(5,141)],
            'steel',b.res(22,16),sides=['steel','black','steel','steel','bronze','black',
                                        'bronze','steel','steel','gull','steel','black','steel'])
    b.peg((144,-164,-119),X,6,13)
    b.panel((161,0,0),Y,Z,[(-217,-134),(-170,-133),(-155,-126),(-155,-111),
            (-165,-108),(-181,-118),(-217,-121)],9,'steel',2)
    b.stud((161,-165,-119),X,5,'screw')
    b.peg((145,-211,-127),X,6,12,'bronze')
    b.stud((161,-210,-127),X,3.7,'screw')
    b.tag = 'harness guides'
    for s in (-1,1):
        b.pad((58*s,-132,-173),-X,Z,74,32,8,69,'black',3)
        b.pad((58*s,-131,-172),-X,Z,53,13,5,3,'gull',1)


def spline(knots,count):
    """Chord-sampled cubic Hermite route with tangent-constrained end sockets."""
    pts = list(map(Vector,knots))
    path = []
    for j,(p,q) in enumerate(zip(pts,pts[1:])):
        a = (q-pts[j-1])*.5 if j else q-p
        d = (pts[j+2]-p)*.5 if j+2<len(pts) else q-p
        for i in range(16):
            t = i/16
            path.append(p+(q-p)*t*t*(3-2*t)+t*(1-t)*((1-t)*a-t*d))
    path.append(pts[-1])
    span = lengths(path)[:-1]
    curve = []
    j = 1
    for i in range(count+1):
        u = span[-1]*i/count
        while j<len(path)-1 and span[j]<u:
            j += 1
        curve.append(path[j-1].lerp(path[j],(u-span[j-1])/(span[j]-span[j-1])))
    return curve


def tangents(curve):
    return [(curve[min(i+1,len(curve)-1)]-curve[max(0,i-1)]).normalized()
            for i in range(len(curve))]


def hose(b,knots,segments,clamp,r):
    count = segments*8
    curve = spline(knots,count)
    dirs = tangents(curve)
    axis = X
    rows = []
    dirs[0] = Y
    dirs[-1] = -Y if knots[-1][1]<0 else -Z
    n = b.res(18,14)
    for i,(p,t) in enumerate(zip(curve,dirs)):
        axis = (axis-t*t.dot(axis)).normalized()
        binormal = t.cross(axis)
        rows.append([p+r*(axis*cos(k*tau/n)+binormal*sin(k*tau/n)) for k in range(n)])
    def coords(i,j):
        a,c = i/n,(i+1)/n
        t = (j%8)/8
        return [(a,t),(c,t),(c,t+.125),(a,t+.125)]
    b.loft(rows,'hose',coords=coords)
    for i in clamp:
        t,p = dirs[i],curve[i]
        b.lathe(p,t,[(r-.5,-8),(r+2,-6.5),(r+2,6.5),(r-.5,8)],'steel',b.res(22,16))
        b.pad(p+17*X,Y,Z,13,11,3,6,'gull',1)
        b.stud(p+17*X,X,3.6,'screw')
        # A saddle extends only from the back half of each wrap to the rail.
        length = p.y-back(p.x,p.z).y
        b.pad(p-Y*(r-2),-X,Z,16,13,4,length-r+4,'black',2)
    for p,t in ((curve[0],dirs[0]),(curve[-1],-dirs[-1])):
        # Matching spigot, nut and ferrule all use the same centreline.
        b.lathe(p,t,[(r+4,-13),(r+6,-12),(r+6,-6),(r+4,-5),(r+3,2),(r+1,4)],
                'steel',b.res(24,16),sides=['black','steel','steel','bronze','black'])
        b.peg(p-20*t,t,r+5,8,'gull',8)


def services(b):
    b.tag = 'anti G'
    # Both port connectors emerge normal to their machined faces.
    b.pad((-167,-144,-301),-X,Z,63,163,14,39,'gull',4)
    for z in (-250,-351):
        b.lathe((-167,-146,z),Y,[(27,0),(27,8),(23,12),(23,39),(21,41)],
                'gull',b.res(24,16),sides=['gull','steel','black','gull'])
    for x in (-184,-150):
        b.stud((x,-144,-300),Y,4,'screw')
    hose(b,[(-167,-86,-250),(-167,-53,-250),(-167,-7,-278),(-167,-6,-325),
            (-167,-48,-351),(-167,-86,-351)],3,[],12)
    b.tag = 'oxygen'
    b.pad((168,-117,-252),-X,Z,56,55,9,77,'gull',4)
    # The oxygen lead terminates at a disconnect on the right cheek.
    b.pad((173,47,-656),X,Y,57,47,12,47,'gull',4)
    hose(b,[(168,-98,-252),(168,-66,-252),(168,-45,-279),(168,-52,-330),
            (168,-68,-413),(168,-63,-487),(166,-27,-553),(163,36,-589),
            (163,47,-610),(163,47,-637)],5,[14,22],13)


def tape(b,path,w,across,count):
    curve = spline(path,count)
    rows = []
    for p,t in zip(curve,tangents(curve)):
        normal = across.cross(t).normalized()
        u = t.cross(normal)
        rows.append([p+u*x+normal*z for x,z in
                     [(-w/2,-1.8),(w/2,-1.8),(w/2,1.8),(0,2.65),(-w/2,1.8)]])
    def coords(i,j):
        a,d = [(1,0),(0,.05),(0,.5),(.5,1),(.95,1)][i]
        v = (j%8)/8
        return [(a,v),(d,v),(d,v+.125),(a,v+.125)]
    b.loft(rows,'web',coords=coords)


def release(b,p,u,v):
    """Koch fitting. Rounded open frame, roller and narrow hinged release shoe."""
    up = u.cross(v)
    p = Vector(p)
    for s in (-1,1):
        b.pad(p+s*u*24+up*7,u,v,7,59,2.6,14,'steel',1.05)
    for y in (-22,22):
        b.peg(p+y*v-u*28,u,4,56,'bronze',b.res(12,8))
    b.pad(p+up*6,u,v,46,26,6,11,'steel',2)
    b.pad(p+up*7,u,v,33,18,4,3,'black')
    b.panel(p+up*10,u,v,[(-14,-5),(-10,-11),(10,-11),(14,-5),(14,5),
                          (11,9),(-11,9),(-14,5)],5,'steel',1.3)
    for s in (-1,1):
        b.stud(p+up*10+u*(s*9),up,2.4)


def restraints(b):
    for s in (-1,1):
        b.tag = 'shoulder webbing'
        tape(b,[(58*s,-135,-171),(58*s,-125,-177),(66*s,-143,-221),
                (80*s,-158,-290),(89*s,-153,-365),(94*s,-134,-453),
                (106*s,-113,-519),(108*s,-61,-577),(103*s,-16,-640),
                (95*s,-18,-696),(84*s,-1,-730),(68*s,21,-742),
                (52*s,48,-742),(43*s,72,-741)],40,X,b.res(36,30))
        b.tag = 'Koch releases'
        release(b,(94*s,-130,-452),X,(-Z+.24*Y).normalized())
        b.tag = 'lap webbing'
        tape(b,[(200*s,70,-729),(178*s,75,-733),(159*s,81,-738),
                (134*s,90,-740),(86*s,104,-740),(34*s,111,-739)],
             43,s*Y,b.res(13,9))
        # Keeper around the inboard end of the loose shoulder tail.
        b.pad((42*s,74,-735),X,Y,50,19,5,8,'steel',2)
        b.pad((42*s,74,-734),X,Y,37,9,3,2,'black')
    b.tag = 'lap catch'
    b.pad((0,110,-736),X,Y,79,36,7,9,'bronze',2)
    release(b,(0,110,-733),Y,-X)


def controls(b):
    for s,letter in ((-1,'l'),(1,'r')):
        x = 220*s
        pivot = Vector((x,127,-650))
        b.tag = 'grip cradle'
        b.pad((x,176,-669),X,Y,48,131,9,7,'black',2)
        for k in (-1,1):
            cheek = x+k*22
            b.panel((cheek+3,0,0),Y,Z,[(107,-675),(244,-675),(244,-653),
                    (232,-645),(148,-645),(135,-637),(118,-637),(107,-651)],6,'gull',1.7)
            b.stud((x+k*25,127,-650),k*X,8,'screw')
        b.tag = 'grip spindle '+letter
        b.peg(pivot-21*X,X,6.5,42,'steel')
        grip = Batch(b.rig,'ejection_handgrip_'+letter,pivot,b,
                     ('axis_lever',63,'canopy_latch_heavy','0.0,1.0'))
        # Radiused handle, continuous developed diagonal band across the top.
        section = rounded(31,16,6,b.res(4,3))
        rows = []
        for d,scale in [(-9,.65),(-6,.95),(-3,1),(14,1),(33,.97),(72,.97),
                        (94,1),(100,1),(104,.88),(106,.63)]:
            rows.append([pivot+Y*d+(X*u+Z*v)*scale for u,v in section])
        arc = lengths(section)
        def coords(i,j):
            def at(k,m):
                return ((rows[m][k%len(section)].y-118)/115,arc[k]/arc[-1])
            return [at(i,j),at(i+1,j),at(i+1,j+1),at(i,j+1)]
        grip.loft(rows,'stripe',bottom='black',top='black',coords=coords)
        pin = Vector((x,143,-662))
        grip.tag = 'trigger pin'
        grip.peg(pin-X*13,X,3.25,26,'steel',16)
        for k in (-1,1):
            grip.pad(pin+X*(10*k)+Z*5,X,Y,5,14,2,9,'black')
        trigger = Batch(b.rig,'firing_trigger_'+letter,pin,grip,
                        ('momentary',3.8,'pushbutton_momentary',None))
        trigger.panel(pin+6*X,Y,Z,[(-3,-3),(34,-5),(58,-5),(63,-3),(63,-1),
                      (56,0),(21,1),(3,3),(-3,3)],12,'bronze',1)
        b.tag = 'control housing'
        b.pad((x,267,-649),X,Y,59,57,9,27,'gull',3)
        a = x-s*10
        b.pad((a,267,-648),X,Y,34,42,3,2,'black',.6,'lock' if s<0 else 'adjust')
        q = Vector((x+s*19,267,-649))
        if s<0:
            b.tag = 'lever bearing'
            b.pad(q+Z,X,Y,13,39,6,3,'black')
            b.lathe(q,Z,[(6.3,.9),(6.3,2.5),(5.6,3.25)],'steel',20,top='black')
            ball = Batch(b.rig,'shoulder_harness_lock',q+Z*2,b,
                         ('toggle_2pos',48,'locking_toggle_pull','0.0,1.0'))
            ball.peg(q+1.6*Z,Z,2.2,31,'steel',14)
            ball.lathe(q+Z*35,Z,[(10.4*cos(t),10.4*sin(t)) for t in
                       [(-.45+.9*i/b.res(10,7))*pi for i in range(b.res(10,7)+1)]],
                       'hide',b.res(20,16))
        else:
            b.tag = 'toggle bearing'
            b.peg(q,Z,BAT['hex_nut_across_flats_mm']/sqrt(3),2,'steel',6)
            r = BAT['bushing_outer_diameter_mm']/2
            b.lathe(q,Z,[(r,2),(r,3.9),(r-.5,4.4)],'steel',20,top='black')
            arm = Batch(b.rig,'seat_adjust',q+Z*3,b,
                        ('toggle_3pos',2*BAT['throw_half_angle_deg'],'bat_toggle_snap','0.0,0.5,1.0'))
            arm.lathe(q,Z,[(1.8,2.2),(1.8,7),(3.05,18.8),(2.92,20),(2.3,21),(1,21.8)],
                      'steel',b.res(16,12))


def build_improved_ejection_seat(parent=None, *, seat_id=0, detail='hero'):
    """Create one station relative to parent, sharing the atlas between seats.
    Return a rig with .root, .material and the rigid .bodies for inspection."""
    rig = Seat(parent,seat_id,detail)
    body = Batch(rig,'EjectionSeat',SRP)
    frame(body)
    upholstery(body)
    head(body)
    services(body)
    restraints(body)
    controls(body)
    for part in rig.bodies.values():
        part.finish()
    rig.root = body.obj
    bpy.context.view_layer.update()
    return rig
