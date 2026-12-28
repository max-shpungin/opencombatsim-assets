# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Build the isolated grip. All inputs except station metadata are authored here."""
from collections import Counter
from pathlib import Path
from math import cos, sin, tau, radians
import hashlib
import json
import struct
import sys

import bpy
import numpy as np
from mathutils import Vector as V

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / 'tools/blender'))
from ocs_mil_std import load_mil_std_specs
from ocs_mil_std.pbr_bake import write_rgb8_png, heightfield_to_opengl_normal_rgb8

SPEC = load_mil_std_specs()['lamps_knobs_grips']['ms25451_b8_stick_grip_envelope']
COPY = ('Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors '
        '(https://github.com/max-shpungin/opencombatsim-assets). Licensed under Creative Commons '
        'Attribution-ShareAlike 4.0 International (CC BY-SA 4.0, '
        'https://creativecommons.org/licenses/by-sa/4.0/, provided AS-IS without warranties per Section 5).')
X, Y, Z = (V(v) for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
O = V()
MAT = {
    # sRGB, linear roughness, metalness
    'shell': ((27, 28, 31), .39, .015),
    'rubber': ((17, 18, 20), .57, 0),
    'button': ((212, 24, 22), .31, 0),
    'blade': ((187, 23, 20), .42, 0),
    'socket': ((20, 20, 22), .31, .32),
    'ring': ((107, 104, 99), .37, .72),
    'edge': ((150, 144, 133), .33, .81),
    'hole': ((6, 7, 9), .84, 0),
    'hat': ((24, 24, 26), .46, .04),
    'pin': ((55, 56, 59), .45, .54),
    'land': ((32, 33, 36), .34, .14),
}
W, H = 512, 1024
TILES = {k: (360, 20+i*88, 490, 84+i*88) for i,k in enumerate(MAT)}
TILES['check'] = (16, 24, 336, 984)


def maps():
    """Tileable finishes and a bordered insert. All fit inside the vacant grip atlas region."""
    color = np.full((H, W, 3), MAT['shell'][0], dtype=float)
    orm = np.full_like(color, (255, 100, 4))
    norm = np.full_like(color, (128, 128, 255))
    for key, (base, rough, metal) in MAT.items():
        a, b, c, d = TILES[key]
        area = np.s_[b-10:d+10, a-10:c+10]
        color[area] = base
        orm[area] = (255, round(255*rough), round(255*metal))
        if key in ('shell', 'land'):
            y, x = np.indices(orm[area].shape[:2])
            # Broad handling polish with a much finer, lower contrast mould grain.
            orm[area][...,1] += np.rint(3*np.sin(.16*x+.11*y) + 1.3*np.cos(.56*x-.23*y))
    a, b, c, d = TILES['check']
    y, x = np.indices((d-b, c-a))
    margin = np.minimum(np.minimum(x, c-a-1-x), np.minimum(y, d-b-1-y))
    # Opposed diagonal cuts leave truncated diamond points at a 1.7 mm pitch.
    ridge = np.maximum(abs(((x+y)/20+.5) % 1-.5), abs(((x-y)/20+.5) % 1-.5))
    point = np.clip((.49-ridge)*2.45, 0, 1)
    rim = np.clip((margin-4)/5, 0, 1)
    relief = -.33*rim + .14*point*np.clip((margin-11)/3, 0, 1)
    relief -= .092*np.exp(-((margin-8)/2)**2)
    area = np.s_[b:d, a:c]
    norm[area] = heightfield_to_opengl_normal_rgb8(relief, 11.6)
    ao = np.where(margin<11, 1-.62*rim, .60+.4*point)
    color[area] = np.where((margin<11)[...,None], [27,28,31], [35,36,39]) * ao[...,None]
    orm[area][...,0] = 255*ao
    orm[area][...,1] = np.where(margin<11, 100, 142-30*point)
    temp = HERE / '_renders'
    temp.mkdir(exist_ok=True)
    return [write_rgb8_png(temp/f'{k}.png', data).read_bytes()
            for k,data in zip(('albedo','orm','normal'), (color,orm,norm))]


def unit(v):
    return V(v).normalized()


def uv(tile, u, v):
    a, b, c, d = TILES[tile]
    return ((a+.5+(c-a-1)*u)/W, (d-.5-(d-b-1)*v)/H)


def y_up(v):
    return (v.x, v.z, -v.y)


class Part:
    """One local origin and indexed primitive per moving part, with UV and shading splits."""
    def __init__(self, name, pivot=O):
        self.name, self.pivot = name, V(pivot)
        self.verts, self.faces = {}, []
        parts[name] = self

    def tri(self, corners):
        ids = []
        for p,n,t in corners:
            key = (*y_up((p-self.pivot)*.001), *y_up(n), *t)
            ids.append(self.verts.setdefault(key, len(self.verts)))
        self.faces.append(ids)

    def loft(self, rings, tile='shell', *, caps=(True,True), breaks=(), colors=None,
             mapping=None, tag=None, omit=None, sharp=()):
        """Positive winding seen down the last station. Average face directions,
        keeping explicit shoulders sharp even along very short bevels."""
        rings = [[V(v) for v in r] for r in rings]
        n, m = len(rings[0]), len(rings)-1
        assert all(len(r)==n for r in rings)
        start = len(self.faces)
        fn = {}
        for j in range(m):
            for i in range(n):
                k = (i+1)%n
                a,b,c,d = rings[j][i],rings[j][k],rings[j+1][k],rings[j+1][i]
                fn[j,i] = unit((c-a).cross(d-b))
        for j in range(m):
            for i in range(n):
                if omit and omit(j, i):
                    continue
                q = []
                for h,l in ((j,i),(j,i+1),(j+1,i+1),(j+1,i)):
                    rows = [j] if h in breaks else [t for t in (h-1,h) if 0<=t<m]
                    normal = unit(sum((fn[t,r%n] for t in rows for r in ([i] if l%n in sharp else (l-1,l))), V()))
                    tc = (mapping(j,i,h,l) if mapping else
                          uv((colors or {}).get(j,tile), l/n, h/m))
                    q.append((rings[h][l%n],normal,tc))
                self.tri([q[0],q[1],q[2]])
                self.tri([q[0],q[2],q[3]])
        for end, cap in enumerate(caps):
            if not cap:
                continue
            r = rings[-1] if end else rings[0][::-1]
            center = sum(r,V())/n
            normal = unit(sum(((r[i-1]-center).cross(p-center) for i,p in enumerate(r)),V()))
            paint = cap if isinstance(cap,str) else tile
            def vertex(i):
                a = tau*i/n
                return (r[i%n],normal,uv(paint,.5+.48*cos(a),.5+.48*sin(a)))
            if tile=='hat' and n>24:
                # Ear clipping keeps the serrated pad ends inside their concave contour.
                from mathutils.geometry import tessellate_polygon
                for tri in tessellate_polygon([r]):
                    self.tri([vertex(i) for i in tri])
            else:
                for i in range(n):
                    self.tri([(center,normal,uv(paint,.5,.5)),vertex(i),vertex(i+1)])
        costs[tag or self.name] += len(self.faces)-start

    def blend(self, seam):
        # Join normals across the texture boundaries of adjoining sections.
        normals = {y_up(p*.001): [] for p in seam}
        for v in self.verts:
            if v[:3] in normals:
                normals[v[:3]].append(V(v[3:6]))
        mean = {p:tuple(unit(sum(group,V()))) for p,group in normals.items() if group}
        replacement = {}
        ids = {}
        for v,idx in self.verts.items():
            key = (*v[:3], *mean.get(v[:3],v[3:6]), *v[6:])
            ids[idx] = replacement.setdefault(key,len(replacement))
        self.faces = [[ids[i] for i in f] for f in self.faces]
        self.verts = replacement

    def lathe(self, center, axis, profile, tile, count=16, **kw):
        z = unit(axis)
        x = unit((Y if abs(z.x)>.9 else X).cross(z))
        y = z.cross(x)
        dirs = [x*cos(tau*i/count)+y*sin(tau*i/count) for i in range(count)]
        self.loft([[center+z*h+rad*d for d in dirs] for h,rad in profile], tile, **kw)


def sp(x, power):
    return abs(x)**power * (1 if x>=0 else -1)


def shell():
    # Height, aft tangent, forward tangent, half beam, Lamé exponent. The three
    # finger saddles are cut into the forward arc only. Retain a single flowing back.
    sections = [
        (0,-21,21,21,1), (.85,-22.8,22.5,22.8,1), (3.1,-23.9,23.2,23.9,1),
        (11,-24.2,24.2,24.2,1), (20,-24.3,24.2,24.3,1),
        (23,-24.5,24,24,.94), (27,-24.8,23.5,22.1,.88),
        (33,-25.1,23.8,20.9,.84), (39,-25.2,22.6,20.3,.82),
        (44,-25,22,19.9,.81), (49,-24.5,23.1,19.5,.8),
        (52,-24.1,25.2,19.3,.8), (54,-23.7,25.6,19.1,.8),
        (58,-23,24.2,18.9,.8), (63,-21.9,24.1,18.7,.8),
        (68,-20.6,25.7,18.5,.8), (72,-19.4,28.9,18.35,.8),
        (74,-18.8,29.6,18.25,.8), (78,-17.5,28.3,18.1,.8),
        (84,-15.2,29.3,18,.8), (90,-12.7,32.2,17.85,.79),
        (94,-11,36.1,17.8,.79), (97,-9.8,37.6,17.8,.79),
        (103,-7.4,37.7,17.9,.8), (110,-4.8,40,18.1,.8),
        (117,-2.8,45.4,18.5,.82), (121,-2,49,18.8,.84),
        (124,-1.6,55.5,20.2,.86), (127,-1.5,59.4,22.6,.88),
        (131,-2.3,61.4,23.5,.91), (137,-2.9,59.8,23.5,.94),
        (144,-1.5,55,21.9,.98), (150,4,48.8,19.5,1),
        (155,9,41,15.3,1), (158,19,33.8,9.8,1), (159.2,23,30,5,1)]
    rings = []
    for z,a,f,w,e in sections:
        r = []
        for i in range(28):
            t = tau*i/28
            u, v = sp(sin(t),e), -sp(cos(t),e)
            front = max(v,0)
            # Ease the scallops out before reaching the insert land.
            neutral = float(np.interp(z, [27,44,66,86,104,117], [23,23,26,31,38,45]))
            delta = (f-neutral) if 33<=z<=103 else 0
            y = a+(v+1)*.5*(f-delta-a) + delta*front**4
            x = w*u
            if z==90 and 12<=i<=16:
                y = 30.51
            if z==131 and 12<=i<=16:
                y = 61.92-.06*abs(i-14)
                x = (14-i)*4.8
            if z==127 and i in (12,16):
                x = (14-i)*4.8
                y = 61.36
            if z==124 and i in (12,16):
                y = 56.3
            x += max(u,0)**3 * float(np.interp(z,[117,121,124,127,131,137],[0,-.35,1,2.1,1.2,0]))
            # The raised flange behind the trigger sweeps upwards on the palm side.
            h = z+max(0,u)**2*max(0,1-abs(z-125)/12)*2.8
            if 33<=z<=121:
                weight = max(0,1-abs(z-117)/22)
                if z==121:
                    weight = .38
                h += weight*(.65-4.8*v)*(1-abs(v)**6)
            if 25<=i<=27:
                # Bias the rear boundary around the neck, below the inclined socket.
                ease = min(1,max(0,(z-121)/16),max(0,(159-z)/7))
                x *= 1-.51*ease
                y -= ease*(28-i)*1.07
            if 18<=i<=25 and z in (150,155):
                blend = max(0,1-abs(z-155)/7)*min(1,(i-18)/2,(26-i)/3)
                x += 4.9*blend
                y += 2.7*blend
            r.append(V((x,y,h)))
        rings.append(r)
    def panel(j,i,h,l):
        z = sections[h][0]
        for edge in (4,18):
            if edge<=i<edge+6 and 39<=sections[j][0]<117:
                return uv('check', (l-edge)/6, (z-39)/78)
        return uv('shell',l/28,z/160)
    def opening(j,i):
        return ((2<=j<4 and (i+2)%14<4) or (20<=j<29 and 12<=i<16)
                or (27<=j<29 and i in (9,10,17,18)) or (26<=j<33 and 19<=i<25))
    bridge,boundary = release_bridge(rings,opening)
    body.loft(rings, mapping=panel, tag='shell', omit=opening)
    body.blend(rings[-1])
    body.loft(bridge,tag='release deck',caps=(False,True))
    body.blend(boundary)
    # The pilot-view study affects the skin, release deck and outer pin rim.
    # Select by position so the UV and hard-normal splits share one boundary.
    body.shoulder = {v[:3] for v in body.verts}
    for side,i in [(1,10),(-1,18)]:
        # The aperture follows the canopy of the mould. A dark pin sits inside it.
        border = [rings[j][k] for j,k in [(27,i-1),(27,i),(27,i+1),(28,i+1),
                                          (29,i+1),(29,i),(29,i-1),(28,i-1)]]
        center = rings[28][i].copy()
        center.z = 127.9+max(side,0)*1.1
        a = unit(border[3]-border[7])
        b = a.cross(unit(border[5]-border[1])).cross(a).normalized()
        rays = [a*cos(tau*(t-3)/8)+b*sin(tau*(t-3)/8) for t in range(8)]
        def bore(rad,depth):
            return [center+d*rad-side*depth*X for d in rays]
        rim = bore(2.42,.05)
        if side==1:
            body.shoulder.update(y_up(p*.001) for p in rim)
        body.loft([border,rim,bore(1.95,.4),bore(1.72,1.5),bore(1.2,1.5)],
                  'shell',colors={1:'pin',2:'hole',3:'pin'},breaks=(2,3),caps=(False,'hole'),tag='bore')
        body.blend(border)
    # Recess behind the blade, including room for the return at the second stop.
    path = ([(20,i) for i in range(12,17)]+[(j,16) for j in range(21,29)] +
            [(29,i) for i in range(16,11,-1)]+[(j,12) for j in reversed(range(21,29))])
    edge = [rings[j][i] for j,i in path]
    rear = [V(((14-i)*4.57,28.5,sections[j][0])) for j,i in path]
    body.loft([edge,rear],'hole',caps=(False,True),tag='well')
    # Actual counterbores in the collar, centered on the fore/aft cross bolt.
    for side,k in [(-1,0),(1,14)]:
        outline = [rings[j][(k+i)%28] for j,i in
                   [(2,-2),(2,-1),(2,0),(2,1),(2,2),(3,2),(4,2),(4,1),(4,0),(4,-1),(4,-2),(3,-2)]]
        circle = [V((-side*cos(tau*(i-5)/12),0,sin(tau*(i-5)/12))) for i in range(12)]
        def ring(r,y):
            return [V((d.x*r,y*side,d.z*r+11.1)) for d in circle]
        body.loft([outline,ring(5.1,23.8),ring(4.4,23.7),ring(4.15,22.9),ring(4.15,17),
                   ring(2.55,17),ring(2.45,17.8)],'shell',breaks=(2,4,5),
                  colors={2:'socket',3:'hole',4:'hole',5:'pin'},caps=(False,'pin'),tag='counterbore')
        body.blend(outline)
    # Rounded right-hand heel. Width dies away at the outboard corner.
    rings = []
    for x,cy,w,z,thick in [(4,0,24,23,4.6),(14,0,25,23,4),(23,-1,24,23,3.15),
                           (34,-1,21,23.3,2.8),(41,0,17.6,24.1,2.7),
                           (45,1,13,24.9,2.5),(47,1,8,25.2,2.15),(47.7,1,4.5,25.3,1.55)]:
        r=[]
        for i in range(16):
            a = tau*i/16
            v = sp(cos(a),.55)
            r.append((x, cy+w*v, z+thick*sp(sin(a),.6)+v*v*1.5))
        rings.append(r)
    body.loft(rings, caps=(False,True), tag='shelf')


def release_bridge(rings,opening):
    # Replace the port cheek patch with continuous radial sections to the release land.
    path = ([(26,i) for i in range(19,26)]+[(j,25) for j in range(27,34)]+
            [(33,i) for i in reversed(range(19,25))]+[(j,19) for j in reversed(range(27,33))])
    boundary = [rings[j][i] for j,i in path]
    # x and tangent offsets in the tilted release plane, then fillet guide points.
    lip = [(-32,6.8),(-34,4.1),(-35,0),(-34,-4.3),(-32,-7.3),(-28.5,-9.5),(-24,-10),
           (-21,-10),(-18,-10.3),(-15,-10.6),(-12,-11),(-10,-10.8),(-8,-9),(-6,-5),
           (-6,0),(-7,4),(-9,7),(-12,9),(-15,10),(-18,10.2),
           (-20,10.2),(-22,10.2),(-24,10.2),(-26,10.1),(-28,9.5),(-30,8.5)]
    guide = [(-26,4,-34),(-30,2,-33),(-31,-1,-32),(-31,-5,-30),(-29,-8,-28),
             (-26,-11,-26),(-23,-13,-24),
             (-21,-14,-21),(-19,-15,-18),(-17,-15,-15),(-15,-15,-11),
             (-12,-14,-7),(-10,-11,-3),(-9,-5,1),
             (-9,1,2),(-10,5,1),(-12,8,-1),(-14,11,-3),(-17,12,-5),(-20,13,-8),
             (-22,13,-11),(-24,13,-15),(-25,13,-20),(-26,12,-25),(-26,10,-29),(-26,7,-32)]
    rows = [boundary,[boss+X*(x+25)+fore*v+up*h for x,v,h in guide]]
    for h,s in [(-4,1),(-1.25,.985),(0,.91)]:
        rows.append([boss+X*((x+25)*s)+fore*(v*s)+up*(h+max(0,x+13)*.48) for x,v in lip])
    for i,p in enumerate(rows[1]):
        if 7<=i<=22:
            rows[1][i] = p.lerp(boundary[i].lerp(rows[2][i],.53),
                                max(0,min(1,(i-7)/4,(22-i)/3)))
    for _ in range(4):
        row = rows[1]
        rows[1] = [p.lerp((row[i-1]+row[(i+1)%len(row)])/2,.4) for i,p in enumerate(row)]
    # Relax the shared crown patch while holding the land, trigger port,
    # neck and apex fixed. Work on the same point objects on both sides.
    near = {}
    def connect(grid,skip):
        for j in range(len(grid)-1):
            for i in range(len(grid[0])):
                if skip(j,i):
                    continue
                k = (i+1)%len(grid[0])
                loop = [grid[j][i],grid[j][k],grid[j+1][k],grid[j+1][i]]
                for t,p in enumerate(loop):
                    near.setdefault(id(p),[]).extend([loop[t-1],loop[(t+1)%4]])
    connect(rings,opening)
    connect(rows,lambda j,i: False)
    active = [p for row in rows[1:3] for p in row[6:23]]
    active.extend(boundary[7:23])
    active.extend(rings[j][i] for j in (31,32,33,34) for i in (17,18,26,27))
    active.extend(rings[34][19:26])
    active.extend(rings[j][i] for j in (27,28,29,30) for i in (26,27))
    for _ in range(18):
        targets = [sum(near[id(p)],V())/len(near[id(p)]) for p in active]
        for p,t in zip(active,targets):
            p[:] = p.lerp(t,.41)
    return rows,boundary


angle = radians(33)
up = V((0,-sin(angle),cos(angle)))
fore = V((0,cos(angle),sin(angle)))
boss = V((-25,13.5,153.9))


def trim_and_release():
    # Aft-canted trim race, nested cap and concentric ridges.
    n = V((0,-.60,.80)).normalized()
    hub = V((5, 9.4, 158.02))
    body.lathe(hub,n,[(-22,13),(-2,16.2),(0,15.5),(.7,14.8),
                       (2.3,14.8),(2.85,14.2),(2.85,11.7),(.0,10.6)],
               'socket',24,breaks=(3,5,6),colors={1:'land',2:'pin',6:'hole'},
               caps=(False,'hole'),tag='race')
    knob = Part('trim_roll',hub)
    profile = [(-1.45,5.4),(4.65,8.7),(5.8,13),(6.8,13.4)]
    for r in (12.6,11,9.4,7.8,6.2,4.6,3.0):
        h = 7.2+.34*(12.6-r)+.022*(12.6-r)**2
        profile.extend([(h,r),(h+.15,r-.68)])
    profile.extend([(14,2.1),(14.5,1.25)])
    knob.lathe(hub,n,profile,'hat',20,breaks=tuple(range(2,len(profile))),
               colors={0:'hole',1:'socket'},caps=(False,True))
    button('weapon_release',boss,up,4.85,6.8)


def button(name, p, n, r, length):
    body.lathe(p,n,[(-1.25,r+2.7),(.55,r+2.7),(1.2,r+2.2),(1.35,r+.9),(.4,r+.8)],
               'socket',16,colors={1:'ring',2:'pin',3:'hole'}, breaks=(2,3),
               caps=(False,'hole'),tag=name+' bezel')
    release = name=='weapon_release'
    part = Part(name,p+n*3.55 if release else p)
    # Slim plunger guided under the cap. Offset for the oblique press vector.
    lift = 3.75 if release else 2.55
    axis = p+unit(n.cross(X))*.67 if release else p
    stem = 3.77 if release else 3.31
    part.lathe(axis,n,[(-1.1,stem),(lift-.42,stem),(lift,r),(length+.65,r),(length+1.2,r-.38),
                    (length+1.36,r-1)],'button',16,caps=(False,True))


def steering():
    # The lower housing sweeps around the port heel before meeting the plunger face.
    p = V((-24.5,18.8,28.7))
    n = unit((-.18,.982,-.05))
    rows = []
    for x,y,z,r,tilt in [(-9,-18.8,27.6,3,0),(-15,-18,27.6,7.6,0),
                         (-18,-14,27.5,9.4,-.12),(-20,-7,28,10.2,-.16),
                         (-23,10,28.5,10.6,-.18),(-24.35,17.8,28.6,10.5,-.18),
                         (-24.5,18.8,28.7,9.6,-.18)]:
        rows.append([V((x,y,z))+V((-cos(tilt),sin(tilt),0))*r*cos(tau*i/16)
                     +Z*r*sin(tau*i/16) for i in range(16)])
    body.loft(rows,tag='NWS fairing',caps=(False,True))
    button('nosewheel_steering', p, n, 4.55, 6.1)


def search():
    # Swept D-section thumb tower. The black F-2 rocker turns about X.
    face = V((-34, 11.5, 84))
    n = unit((-.34, .44,.83))
    across = unit(n.cross(Y))
    fore = n.cross(across)
    rows = []
    for dz,s,dx in [(-41,.62,4.5),(-28,.76,1),(-10,.93,0),(-1.4,1,0),(0,.95,0)]:
        row = []
        for i in range(16):
            a = tau*i/16
            u = sp(cos(a),.86)
            v = sp(sin(a),.88)
            row.append(face + n*dz + X*dx + across*s*(u*(10.8 if u>0 else 23))
                       +fore*s*v*11.6)
        rows.append(row)
    body.loft(rows,tag='tower')
    # Small retaining screw sits within the flat above the search switch.
    screw = face-across*13.8
    body.lathe(screw,n,[(-.25,1.95),(.7,1.85),(.95,1.45)],'ring',10,
               caps=(False,'edge'),tag='retainer')
    body.lathe(face,n,[(-1,10.2),(.5,10.25),(1.35,9.35),(1.5,8.15),(1.8,7.3)],
               'socket',16,breaks=(2,3),colors={1:'pin',2:'ring',3:'rubber'},
               caps=(False,'hole'),tag='rocker seal')
    # The flat thrust pad is horizontal within the canted gasket.
    pivot = face+n*2.85
    body.lathe(pivot,Z,[(-2,1.65),(.5,1.65)],'hole',8,
               caps=(False,True),tag='rocker seal')
    # Raised flexible gasket enclosing the short switch stem.
    body.lathe(face,n,[(1.6,7.2),(2.7,6.65),(2.9,4.8),(2.65,2.45),(1.6,2.25)],
               'rubber',12,caps=(False,False),tag='boot')
    key = Part('radar_search',pivot)
    # Keep the grooves on the crown alone. Use an extruded rib profile to avoid hidden cuts.
    arc = [(-8,-1.1),(-5,-2.7),(5,-2.7),(8,-1.1),(8.4,1.2)]
    for t in reversed(range(-7,8,2)):
        arc.extend([(t+.65,3.2),(t-.65,3.2),(t-1,2.52)])
    arc.append((-8.4,1.2))
    rows=[]
    for x,h,s in [(-6,-.87,.72),(-5,.45,.94),(-2,1.45,1),(2,1.45,1),(5,.45,.94),(6,-.87,.72)]:
        rows.append([pivot+across*x+fore*(y*s)+n*(z+h if z>0 else z+.67-abs(x)*.074) for y,z in arc])
    key.loft([[p+n*3.94 for p in r] for r in rows],'hat')
    key.lathe(pivot,n,[(1.64,4.6),(2.22,5.35),(4.65,4.9)],'rubber',12,caps=(True,False))
    key.lathe(pivot,Z,[(.16,1.1),(4.9,1.24)],'rubber',8,caps=(False,False))


def trigger():
    # Stop the finger face at the lip of the throat. The top cheek hides the pin bore.
    p = V((0,47.8,127.5))
    trigger = Part('stick_trigger',p)
    def paddle(profile):
        rings = []
        for z,a,b,w in profile:
            cham = min(1.15,(b-a)*.32)
            rings.append([(x,y,z) for x,y in [(-w+cham,a),(w-cham,a),(w,a+cham),
                          (w,b-cham),(w-cham,b),(-w+cham,b),(-w,b-cham),(-w,a+cham)]])
        return rings
    # Bearing shoulders stay within the narrow tongue. Cheek pins terminate
    # in the cheeks, outside this gap.
    body.lathe(p,X,[(-13,2.05),(-1,2.05),(-.8,1.32),(13,1.32)],
               'pin',8,caps=(False,False),tag='axle')
    trigger.loft(paddle([(123,43.7,56,4.8),(129.6,43.7,56,4.8)]),'blade',
                 caps=(False,True))
    blade=[(94,48,55.4,7.3),(94.8,42,56.8,8.1),(96,39.6,56.8,8.25),
           (99,38,55.2,8.25),(104,38,53.7,8.1),(110,39,53.3,7.8),
           (116,40,54.6,7.7),(121,43,57,7.75),(125,51.3,61.1,8.1),
           (127.5,51.5,61.5,8.15),(130.15,51.6,61.15,7.7)]
    lip = []
    for z,a,b,w in blade:
        bevel = min(.68,(b-a)*.2)
        step = min(2.55,(b-a)*.48)
        lip.append([(x,y,z) for x,y in [(-w+1.45,a),(w-1.45,a),(w-.85,a+bevel),
                    (w-.75,b-step),(w,b-step+.48),(w,b-bevel),(w-bevel,b),
                    (-w+bevel,b),(-w,b-bevel),(-w,b-step+.48),(-w+.75,b-step),(-w+.85,a+bevel)]])
    trigger.loft(lip,'blade',sharp=(3,4,9,10))



def finish_shoulder(vertices, selection):
    """Apply Max's combined pilot-view study in right, forward, up millimetres."""
    def smooth(t):
        s = t.clip(0,1)
        return s*s*(3-2*s)

    def shape(p):
        x,y,z = p.T
        right = (smooth((x-14)/8)*smooth((z-121.5)/8)*smooth((149-z)/13)
                 *smooth((y-9)/17)*smooth((46-y)/15))
        left = smooth((-x-27.5)/5.25)*smooth((z-115)/18)
        crown = (smooth((x-5)/9)*smooth((y-28)/15)*smooth((z-130)/7)
                 *smooth((160-z)/5)*smooth((24.7-x)/5))
        q = p.copy()
        q[:,0] += 3.5*right - 1.5*left + 2.15*crown
        return q

    ids = np.flatnonzero(selection)
    p = vertices[ids][:,[0,2,1]] * [1000.,-1000.,1000.]
    q = shape(p)
    # Transport the split normals with the same local deformation as the study.
    # Switch seats, controls, insert edges and all lower geometry stay fixed.
    jac = np.stack([(shape(p+e)-shape(p-e))/.002 for e in np.eye(3)*.001],axis=-1)
    assert np.all(np.linalg.det(jac)>0)
    n = vertices[ids][:,[3,5,4]] * [1.,-1.,1.]
    n = (np.linalg.inv(jac).transpose(0,2,1) @ n[:,:,None]).squeeze(-1)
    n /= np.linalg.norm(n,axis=1)[:,None]
    changed = q[:,0] != p[:,0]
    vertices[ids[changed],0] = q[changed,0]/1000
    vertices[ids[changed],3:6] = n[changed][:,[0,2,1]] * [1.,1.,-1.]
    assert np.allclose([q[:,0].min(),q[:,0].max()],[-36.5,28.2],atol=1e-4)


def export(path):
    # Read only the JSON chunk, explicitly excluding meshes, accessors and binary data.
    source = HERE.parent / 'f5f_cockpit_polish/f5f_2seat.glb'
    with source.open('rb') as f:
        f.seek(12)
        size, kind = struct.unpack('<I4s', f.read(8))
        assert kind == b'JSON'
        station = {a['name']:a.get('extras') for a in json.loads(f.read(size))['nodes']}
    data = bytearray()
    doc = dict(asset=dict(version='2.0', generator='OpenCombatSim | F-2 B-8', copyright=COPY),
               scene=0, scenes=[dict(nodes=[0])], nodes=[], meshes=[], accessors=[],
               bufferViews=[], images=[], textures=[], materials=[dict(
                   name='B8_Albedo_PBR',doubleSided=False,
                   pbrMetallicRoughness=dict(baseColorTexture=dict(index=0),
                                             metallicRoughnessTexture=dict(index=1)),
                   occlusionTexture=dict(index=1),normalTexture=dict(index=2))])

    def view(payload):
        data.extend(bytes(-len(data)%4))
        doc['bufferViews'].append(dict(buffer=0,byteOffset=len(data),byteLength=len(payload)))
        data.extend(payload)
        return len(doc['bufferViews'])-1

    def accessor(arr,fmt):
        a = dict(bufferView=view(arr.tobytes()),count=len(arr),type=fmt,
                 componentType=5123 if fmt=='SCALAR' else 5126)
        if fmt=='VEC3':
            a.update(min=arr.min(0).tolist(), max=arr.max(0).tolist())
        doc['accessors'].append(a)
        return len(doc['accessors'])-1

    for i, (key,part) in enumerate(parts.items()):
        node = dict(name='B8_'+key)
        if key=='mould':
            node['children'] = [j for j,k in enumerate(parts) if k not in ('mould','trim_roll')]
        else:
            node['extras'] = station[key+'_Front']
            if key=='trim_pitch':
                node['children'] = [list(parts).index('trim_roll')]
            if key!='trim_roll':
                node['translation'] = y_up(part.pivot*.001)
        doc['nodes'].append(node)
        if not part.faces:
            continue
        v = np.asarray(list(part.verts),dtype='<f4')
        if key=='mould':
            finish_shoulder(v, [row[:3] in part.shoulder for row in part.verts])
        attrs = dict(POSITION=accessor(v[:,:3],'VEC3'),NORMAL=accessor(v[:,3:6],'VEC3'),
                     TEXCOORD_0=accessor(v[:,6:],'VEC2'))
        idx = accessor(np.asarray(part.faces,dtype='<u2').reshape(-1),'SCALAR')
        node['mesh'] = len(doc['meshes'])
        doc['meshes'].append(dict(name='B8_'+key,primitives=[dict(attributes=attrs,indices=idx,material=0)]))
    for i,(name,blob) in enumerate(zip(('albedo','orm','normal'),maps())):
        doc['images'].append(dict(name='Grip_'+name,bufferView=view(blob),mimeType='image/png'))
        doc['textures'].append(dict(source=i))
    data.extend(bytes(-len(data)%4))
    doc['buffers'] = [dict(byteLength=len(data))]
    head = json.dumps(doc,separators=(',',':'),allow_nan=False).encode()
    head += b' '*(-len(head)%4)
    raw = (struct.pack('<4sIII4s',b'glTF',2,len(head)+len(data)+28,len(head),b'JSON')+head+
           struct.pack('<I4s',len(data),b'BIN\0')+data)
    path.write_bytes(raw)
    print(sum(costs.values()),costs,len(raw),hashlib.sha256(raw).hexdigest(),flush=True)


if __name__=='__main__':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    parts, costs = {}, Counter()
    body = Part('mould')
    shell()
    trim_and_release()
    Part('trim_pitch',parts['trim_roll'].pivot)
    steering()
    search()
    trigger()
    output = HERE / ('_renders' if '--draft' in sys.argv else '.')
    output.mkdir(exist_ok=True)
    export(output/'b8_grip.glb')
