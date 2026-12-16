"""Reusable E-3 front panel. All artwork is generated from strokes and surfaces.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Call build_front_main_panel() in the front design-eye frame. The assembly has
no scene-reset, camera, export or reference-pack dependency. Drawing coordinates
are (right, up, toward pilot) in mm relative to the main panel plane.
"""

from __future__ import annotations

from math import cos, radians, sin, sqrt, tau
from pathlib import Path
from tempfile import TemporaryDirectory

import bmesh
import bpy
import numpy as np
from mathutils import Vector, geometry

from f5e_cockpit import (
    DESIGN_EYE_FRONT_M, FRONT_STICK_PIVOT_M, MAIN_PANEL_Y_M,
    GEAR_SUBPANEL_ORIGIN_M, GEAR_SUBPANEL_CUTOUT_HALF_XZ_M,
    FLAP_WINDOW_ORIGIN_M, FLAP_WINDOW_CUTOUT_HALF_XZ_M,
)
from ocs_loft.subd_cage import loft_station_profiles
from ocs_mil_std import load_mil_std_specs
from ocs_mil_std.controls import stamp_ocs_control_extras
from ocs_mil_std.panels import build_mil_dtl_7788_lightplate, make_ams_std_595_material
from ocs_mil_std.pbr_bake import (
    heightfield_to_opengl_normal_rgb8, pack_orm_rgb8, verify_normal_concavity, write_rgb8_png,
)
from ocs_mil_std.typography import draw_ms33558_text, draw_rounded_segment_mm

SPECS = load_mil_std_specs()
ATI = SPECS["instruments_ms33638"]
KNOB = SPECS["lamps_knobs_grips"]["ms91528_rotary_knobs"]
INK = (236, 235, 228)
BLACK = (19, 21, 24)
GREEN = (78, 203, 145)
GOLD = (247, 181, 58)
ORANGE = (244, 88, 45)
PALE = (159, 177, 183)
SIZE = 2048


def xyz(x, z, d):
    return x * .001, -d * .001, z * .001


def radial(angle, radius):
    a = radians(angle)
    return sin(a) * radius, cos(a) * radius


def cutout(origin, half):
    cx, cz = (origin[i] - DESIGN_EYE_FRONT_M[i] for i in (0, 2))
    return tuple(v * 1000 for v in (cx - half[0], cz - half[1], cx + half[0], cz + half[1]))


BAYS = (cutout(GEAR_SUBPANEL_ORIGIN_M, GEAR_SUBPANEL_CUTOUT_HALF_XZ_M),
        cutout(FLAP_WINDOW_ORIGIN_M, FLAP_WINDOW_CUTOUT_HALF_XZ_M))

# Local X is relative to the front eye. Never derive this datum from the casting.
X_CENTER = 1000 * (FRONT_STICK_PIVOT_M[0] - DESIGN_EYE_FRONT_M[0])
CONTROL_HALF_WIDTH = 55.
FIRE_HALF_WIDTH = 4.7
SCOPE_HALF_WIDTH = 48.


class Tile:
    """Local stroke drawing with its own scale. Dial artwork spans 100 units."""

    def __init__(self, width, height, density, color=BLACK):
        self.pp = density
        self.w, self.h = round(width * density), round(height * density)
        self.width, self.height = self.w / density, self.h / density
        self.x, self.z = np.meshgrid(
            (np.arange(self.w, dtype='f') + .5 - self.w / 2) / density,
            (self.h / 2 - np.arange(self.h, dtype='f') - .5) / density)
        self.rgb = np.full((self.h, self.w, 3), color, dtype='B')
        self.mask = np.zeros_like(self.x)
        self.engrave = np.zeros_like(self.x)
        self.ao = np.ones_like(self.x)
        self.rough = .58
        self.metal = .015

    def ink(self, color=INK, depth=.065):
        where = self.mask > 0
        alpha = self.mask[where, None]
        self.rgb[where] = self.rgb[where] * (1 - alpha) + color * alpha
        self.engrave[where] = -depth * self.mask[where]
        self.mask.fill(0)

    def line(self, a, b, stroke=.65):
        draw_rounded_segment_mm(self.mask, self.x, self.z, a, b, stroke, self.pp,
                                self.width, self.height)

    def text(self, string, x, z, cap, tracking=1.03):
        draw_ms33558_text(self.mask, self.x, self.z, string, x, z, cap, self.pp,
                          self.width, self.height, tracking)

    def box(self, x, z, w, h, color):
        self.rgb[(abs(self.x - x) <= w / 2) & (abs(self.z - z) <= h / 2)] = color

    def arc(self, r, start=0, end=360, stroke=.8):
        radius = np.hypot(self.x, self.z)
        ring = np.clip(.5 + (stroke / 2 - abs(radius - r)) * self.pp, 0, 1)
        if end - start < 360:
            ring[(np.degrees(np.arctan2(self.x, self.z)) - start) % 360 > end - start] = 0
        np.maximum(self.mask, ring, out=self.mask)

    def scale(self, labels, start=-148, end=148, steps=5, cap=5.5, radius=34, outer=46):
        n = (len(labels) - 1) * steps
        for i in range(n + 1):
            a = start + (end - start) * i / n
            major = i % steps == 0
            self.line(radial(a, outer - (6 if major else 3)), radial(a, outer),
                      1.15 if major else .62)
            if major:
                self.text(str(labels[i // steps]), *radial(a, radius), cap, .95)

    def uv(self, u, v):
        return (self.left + u * self.w) / SIZE, 1 - (self.top + (1 - v) * self.h) / SIZE


def face_art(kind, primary=False):
    t = Tile(100, 100, 3.9 if primary else 2.75)
    r = np.hypot(t.x, t.z)
    # Soft rim shadow under the bezel lip.
    t.ao = np.clip((51 - r) / 10, .32, 1)
    t.rgb += np.clip((46 - r) / 7, 0, 4).astype('B')[:, :, None]
    if kind in ('Attitude', 'Standby'):
        sky = (158, 182, 192) if primary else (205, 201, 181)
        t.rgb[(r < 38) & (t.z >= 0)] = sky
        t.rgb[(r < 38) & (t.z < 0)] = (43, 42, 42)
        for z in (-18, -9, 9, 18):
            t.line((-9, z), (9, z), 1)
            t.text(str(abs(z) // 9 * 10), 15, z, 3.6)
            t.ink(BLACK if z > 0 else INK)
        for i in (-60, -45, -30, -20, -10, 0, 10, 20, 30, 45, 60):
            t.line(radial(i, 39), radial(i, 45 if i % 30 == 0 else 42), 1.3)
        t.line((-38, 0), (38, 0), 1.6)
        t.arc(5, 0, 360, 1.4)
        t.ink()
        t.line((-17, -30), (-7, -30), 1.8)
        t.line((-7, -30), (-14, -35), 1.8)
        t.ink(ORANGE)
    elif kind == 'Airspeed':
        t.scale(['1', '1.5', '2', '3', '4', '5', '6', '7', '8'], 30, 338, 8, 6.3)
        t.arc(26, 250, 432, .9)
        for a in range(-105, 75, 5):
            t.line(radial(a, 23 if a % 15 == 0 else 24.5), radial(a, 26), .6)
        t.text('MACH', 0, 15, 3.6)
        t.text('KNOTS', 0, -14, 4.0)
        t.text('X 100', 0, -20, 3.3)
        t.ink()
        t.arc(46, 317, 334, 2.8)
        t.ink(ORANGE)
    elif kind == 'Altimeter':
        t.scale(list(range(10)) + [''], 0, 360, 5, 7.3, 35)
        t.ink()
        t.box(-5, 3, 41, 13, (7, 9, 11))
        t.box(-15, 3, 18, 11, INK)
        t.text('05', -15, 3, 7.2)
        t.ink(BLACK)
        t.text('140', 5, 3, 6)
        t.text('ALT', 0, 23, 5.1)
        t.box(9, -12, 23, 7, (56, 58, 58))
        t.text('29.92', 9, -12, 3.7)
        t.text('FT', -16, -12, 3.4)
    elif kind == 'HSI':
        t.scale(['N', '3', '6', 'E', '12', '15', 'S', '21', '24', 'W', '30', '33', ''],
                -18, 342, 6, 5.2)
        t.line((0, -14), (0, 14), 1.9)
        for z, w in ((3, 12), (-10, 5)):
            t.line((-w, z), (w, z), 2)
        for x in (-22, -16, 16, 22):
            t.line((x, -3), (x, -2), 1.5)
        t.ink()
        t.box(-21, 12, 8, 4, ORANGE)
        t.arc(45, 57, 72, 4)
        t.ink(ORANGE)
    elif kind in ('Scope', 'RWR'):
        t.rough = .29
        t.rgb[:] = (10, 29, 26) if kind == 'Scope' else (14, 50, 29)
        if kind == 'Scope':
            for p in range(-36, 37, 12):
                a = sqrt(44**2 - p**2)
                t.line((p, -a), (p, a), .33)
                t.line((-a, p), (a, p), .33)
            t.arc(44, 90, 270, .45)
            t.ink((56, 87, 73))
        else:
            for rad in (8, 25, 46):
                t.arc(rad, stroke=.53)
            for a in range(0, 360, 15):
                t.line(radial(a, 8 if a % 90 == 0 else 41), radial(a, 46), .67)
            t.ink((161, 193, 153))
    elif kind == 'AOA':
        t.scale([0, '', 10, '', 20, '', 30], 215, -58, 5, 7.2, 31)
        t.text('AOA', 0, 22, 6)
        t.ink()
        t.arc(43, 61, 84, 4)
        t.ink(INK)
    elif kind == 'VSI':
        t.scale(['0', '1', '2', '4', '6', '10', ''], -90, 90, 4)
        t.scale(['', '1', '2', '4', '6', '10', ''], 270, 90, 4)
        for s, z in [('CLIMB', 14), ('DOWN', -11), ('1000 FT/MIN', -19)]:
            t.text(s, 0, z, 4 if z != -19 else 3.1)
    elif kind == 'Clock':
        t.scale([12] + list(range(1, 12)) + [''], 0, 360, 5, 6, 33)
        t.text('8 DAYS', 0, -18, 3.9)
        t.arc(19, 108, 252, .55)
    elif kind in ('FuelFlow', 'Oil', 'Cabin'):
        upper, lower, scale = {
            'FuelFlow': ('FUEL FLOW', 'PPH X 1000', [0, 2, 4, 6, 8, 10]),
            'Oil': ('OIL', 'PRESS', [0, 20, 40, 60, 80, 100]),
            'Cabin': ('CABIN PRESS', 'ALT X 1000', [0, 10, 20, 30, 40, 50])
        }[kind]
        t.scale(scale, -76, 76, 5, 5.1)
        t.scale(scale, 256, 104, 4, 5)
        t.text(upper, 0, 14, 3.85)
        t.text(lower, 0, -12, 3.6)
        if kind == 'Oil':
            t.ink()
            t.arc(47, -80, 24, 2.6)
            t.ink(GREEN)
    else:
        labels, start, end, top, low = {
            'RPM': (list(range(0, 101, 10)), -38, 271, 'PERCENT', 'RPM'),
            'EGT': (list(range(13)), 66, 401, 'TEMP', 'C X100'),
            'Nozzle': ([0, 20, 40, 60, 80, 100], 25, 335, 'NOZZLE', 'PCT OPEN'),
            'FuelQty': ([0, 5, 10, 15, 20, 25], -103, 134, 'FUEL QTY', 'LB X100'),
            'Hydraulic': ([0, 1, 2, 3, 4], -126, 126, 'HYD', 'X1000'),
            'Trim': ([0, 5, 10, 15, 20], -115, 115, 'PITCH', 'TRIM'),
            'Accel': ([-4, -2, 0, 2, 4, 6, 8, 10], -143, 143, 'ACCEL', 'G'),
        }[kind]
        t.scale(labels, start, end, 5, 5.6, 32)
        t.text(top, 0, 13, 4.5)
        t.text(low, 0, -13, 4.4)
        if kind in ('EGT', 'RPM', 'Hydraulic'):
            t.ink()
            a, b = {'EGT': (138, 250), 'RPM': (171, 257), 'Hydraulic': (28, 87)}[kind]
            t.arc(47, a, b, 2.5)
            t.ink(GREEN)
            for angle in (a - 2, b + 2):
                t.line(radial(angle, 39), radial(angle, 48), 3.2)
            t.ink(ORANGE)
    t.ink()
    return t


def enamel(name, rgb, rough, metal=0., alpha=1.):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes['Principled BSDF']
    shader.inputs['Base Color'].default_value = (*rgb, 1.)
    shader.inputs['Roughness'].default_value = rough
    shader.inputs['Metallic'].default_value = metal
    if alpha < 1:
        mat.surface_render_method = 'BLENDED'
        shader.inputs['Alpha'].default_value = alpha
    return mat


def finishes():
    m = {k: make_ams_std_595_material(key) for k, key in {
        'case': 'FS_36231_DARK_GULL_GRAY', 'flat': 'FS_37038_INSIGNIA_FLAT_BLACK',
        'white': 'FS_37875_INSIGNIA_WHITE', 'red': 'FS_31136_INSIGNIA_RED',
        'knob': 'SATIN_BLACK_PHENOLIC', 'steel': 'CADMIUM_CHROMATE_STEEL',
        'grip': 'CAST_GRIP_WRINKLE_BLACK', 'ivory': 'MOLDED_PHENOLIC_IVORY',
        'amber': 'FS_13538_ORANGE_YELLOW',
    }.items()}
    m.update({
        'rim': enamel('Blue black anodized edges', (.048, .052, .059), .4, .52),
        'oxide': enamel('Parkerized steel', (.073, .078, .084), .42, .75),
        'rubber': enamel('Folded rubber', (.009, .011, .012), .81),
        'shadow': enamel('Instrument well', (.003, .004, .005), .87),
        'lens': enamel('Smoked sapphire', (.009, .044, .048), .18, .3),
        'crystal': enamel('Domed instrument crystal', (.024, .048, .065), .16, .12, .10),
        'green': enamel('Jade lens', (.06, .51, .23), .29),
        'edge': enamel('Laminated glass edge', (.143, .32, .29), .2, .22, .64),
        'hud': enamel('OCS_HUD', (.26, .54, .48), .13, .02, .22),
        'print': enamel('F5E engraved instrument artwork', (1., 1., 1.), 1., 1.),
    })
    return m


def atlas(tiles, mat):
    """Shelf-pack once at build time. Pad the borders for mip filtering."""
    verify_normal_concavity()
    color = np.full((SIZE, SIZE, 3), BLACK, 'B')
    normal = np.full_like(color, (128, 128, 255))
    orm = np.full_like(color, (255, 150, 0))
    left = top = height = 0
    pad = 5
    for t in sorted(tiles.values(), key=lambda v: -v.h):
        if left + t.w + pad * 2 > SIZE:
            left, top, height = 0, top + height, 0
        height = max(height, t.h + pad * 2)
        if top + height > SIZE:
            raise ValueError('P-08 legend sheet overflow')
        t.left, t.top = left + pad, top + pad
        relief = heightfield_to_opengl_normal_rgb8(t.engrave, t.pp)
        packed = pack_orm_rgb8(t.ao, t.rough + .14 * t.engrave, np.full_like(t.ao, t.metal))
        for page, src in ((color, t.rgb), (normal, relief), (orm, packed)):
            page[top:top+t.h+2*pad, left:left+t.w+2*pad] = np.pad(
                src, ((pad, pad), (pad, pad), (0, 0)), mode='edge')
        left += t.w + pad * 2
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    bsdf = nodes['Principled BSDF']

    def sample(name, pixels, space):
        path = write_rgb8_png(Path(tmp) / ('E3_' + name + '.png'), pixels)
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.load(str(path))
        tex.image.colorspace_settings.name = space
        tex.image.pack()
        return tex.outputs['Color']

    with TemporaryDirectory() as tmp:
        link(sample('Legends', color, 'sRGB'), bsdf.inputs['Base Color'])
        nm = nodes.new('ShaderNodeNormalMap')
        link(sample('Recesses', normal, 'Non-Color'), nm.inputs['Color'])
        link(nm.outputs['Normal'], bsdf.inputs['Normal'])
        split = nodes.new('ShaderNodeSeparateColor')
        link(sample('ORM', orm, 'Non-Color'), split.inputs[0])
        link(split.outputs['Green'], bsdf.inputs['Roughness'])
        link(split.outputs['Blue'], bsdf.inputs['Metallic'])
        output = nodes.new('ShaderNodeGroup')
        group = bpy.data.node_groups.get('glTF Material Output')
        if not group:
            group = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
            group.interface.new_socket(name='Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
        output.node_tree = group
        link(split.outputs['Red'], output.inputs['Occlusion'])


def rounded(w, h, c):
    return [(-w/2+c, -h/2), (w/2-c, -h/2), (w/2, -h/2+c), (w/2, h/2-c),
            (w/2-c, h/2), (-w/2+c, h/2), (-w/2, h/2-c), (-w/2, -h/2+c)]


def rotate(x, z, angle):
    a = radians(angle)
    return x*cos(a) + z*sin(a), z*cos(a) - x*sin(a)


class Part:
    """Batch disconnected solids into a mesh per instrument or moving part."""

    def __init__(self, name, pivot=(0, 0, 0)):
        self.name, self.pivot = name, pivot
        self.verts, self.faces, self.mats, self.smooth, self.maps = [], [], [], [], {}

    def points(self, positions):
        start = len(self.verts)
        x0, z0, d0 = self.pivot
        self.verts.extend(xyz(x-x0, z-z0, d-d0) for x, z, d in positions)
        return list(range(start, len(self.verts)))

    def face(self, indices, mat, smooth=False, uv=None):
        if uv:
            self.maps[len(self.faces)] = uv
        self.faces.append(indices)
        self.mats.append(mat)
        self.smooth.append(smooth)

    def bridge(self, back, front, mat, smooth=False):
        for i in range(len(back)):
            self.face([back[i-1], back[i], front[i], front[i-1]], mat, smooth)

    def solid(self, profile, back, front, mat):
        a, b = [self.points((x, z, d) for x, z in profile) for d in (back, front)]
        self.face(a[::-1], mat)
        self.bridge(a, b, mat)
        self.face(b, mat)

    def block(self, x, z, w, h, back, front, mat, corner=1.6, bevel=.65, angle=0):
        c = min(w*.4, h*.4, corner)
        b = min(c*.7, bevel, (front-back)*.45)

        def ring(delta, depth):
            pts = rounded(w-2*delta, h-2*delta, c-delta*.6)
            return self.points((x+u, z+v, depth) for u, v in (rotate(*p, angle) for p in pts))
        base = ring(0, back)
        sides = ring(0, front-b)
        top = ring(b, front)
        self.face(base[::-1], mat)
        self.bridge(base, sides, mat)
        self.bridge(sides, top, mat)
        self.face(top, mat)

    def wheel(self, x, z, profile, mat, count=32, caps=True, flutes=0):
        """Turned section in (radius, depth), traversed outside then inward."""
        angles = [(cos(tau*i/count), sin(tau*i/count)) for i in range(count)]
        prev = None
        for r, depth in profile:
            ring = self.points((x+u*(r-flutes*(i%2)), z+v*(r-flutes*(i%2)), depth)
                               for i, (u, v) in enumerate(angles))
            if prev is None:
                if caps:
                    self.face(ring[::-1], mat)
            else:
                self.bridge(prev, ring, mat, not flutes and count >= 16)
            prev = ring
        if caps:
            self.face(ring, mat)
        return ring

    def disc(self, x, z, r, back, front, mat, n=20):
        self.wheel(x, z, [(r, back), (r, front)], mat, n)

    def graphic(self, tile, x, z, w, h, d, count=0, angle=0):
        pts = ([(cos(i*tau/count)*.5, sin(i*tau/count)*.5) for i in range(count)]
               if count else [(-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)])
        pos = [rotate(u*w, v*h, angle) for u, v in pts]
        self.face(self.points((x+u, z+v, d) for u, v in pos), 'print',
                  uv=(tile, [(u+.5, v+.5) for u, v in pts]))

    def emit(self, root, materials):
        # Keep the UVs and tangent stream off plain hardware. Parent printed
        # inserts to the moving mesh so all pickable parts retain their pivots.
        if self.maps and len(self.maps) < len(self.faces):
            display = 'hud' in self.mats
            main = Part(self.name, self.pivot)
            child = Part(self.name + '_Insert')
            remap = {main: {}, child: {}}
            for i, (f, mat, smooth) in enumerate(zip(self.faces, self.mats, self.smooth)):
                dst = main if (i in self.maps) == display else child
                table = remap[dst]
                for j in f:
                    if j not in table:
                        table[j] = len(dst.verts)
                        dst.verts.append(self.verts[j])
                dst.face([table[j] for j in f], mat, smooth, self.maps.get(i))
            obj = main.emit(root, materials)
            child.emit(obj, materials)
            return obj
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.verts, [], self.faces)
        slots = list(dict.fromkeys(self.mats))
        for key in slots:
            mesh.materials.append(materials[key])
        for f, mat, smooth in zip(mesh.polygons, self.mats, self.smooth):
            f.material_index, f.use_smooth = slots.index(mat), smooth
        if self.maps:
            uv = mesh.uv_layers.new()
            for i, (tile, coords) in self.maps.items():
                for idx, (u, v) in zip(mesh.polygons[i].loop_indices, coords):
                    uv.data[idx].uv = tile.uv(u, v) if tile else (u, v)
            # MikkTSpace requires triangles or quads.
            bm = bmesh.new()
            bm.from_mesh(mesh)
            bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
            bm.to_mesh(mesh)
            bm.free()
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent = root
        obj.location = xyz(*self.pivot)
        return obj


def backplate(root, materials):
    # CCW outline around the casting, followed by the two clockwise apertures.
    outer = [(-303, -297), (-295, -305), (-200, -305), (-191, -300),
             (-62, -300), (-45, -305), (45, -305), (62, -300),
             (297, -300), (306, -291), (306, -201), (300, -163),
             (284, -127), (256, -88), (224, -56), (187, -30),
             (158, -20), (85, -20), (60, -31), (-60, -31),
             (-85, -20), (-159, -20), (-210, -28), (-245, -52),
             (-272, -84), (-295, -128), (-303, -151)]
    loops = [outer] + [[(l-1, b-1), (l-1, t+1), (r+1, t+1), (r+1, b-1)]
                       for l, b, r, t in BAYS]
    verts, edges = [], []
    for outline in loops:
        n = len(verts)
        verts.extend(map(Vector, outline))
        edges.extend((n+i-1 if i else n+len(outline)-1, n+i) for i in range(len(outline)))
    v, _, faces, orig, _, _ = geometry.delaunay_2d_cdt(verts, edges, [], 1, 1e-5)
    p = Part('E3_MainPanelCasting')
    for depth in (-16, 0):
        p.points((x, z, depth) for x, z in verts)
    n = len(verts)
    for f in faces:
        cx, cz = sum((v[i] for i in f), Vector((0., 0.))) / len(f)
        if any(l-1 < cx < r+1 and b-1 < cz < t+1 for l, b, r, t in BAYS):
            continue
        idx = [orig[i][0] for i in f]
        p.face(idx[::-1], 'case')
        p.face([n+i for i in idx], 'case')
    for i, j in edges:
        p.face([i, j, n+j, n+i], 'case')
    obj = p.emit(root, materials)
    bevel = obj.modifiers.new('Cast edge break', 'BEVEL')
    bevel.width, bevel.segments, bevel.limit_method = .0011, 2, 'ANGLE'
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=bevel.name)


def screw_tile():
    t = Tile(8, 8, 12, (75, 77, 81))
    t.metal, t.rough = .65, .4
    t.arc(3.5, stroke=.25)
    t.ink((122, 123, 123))
    t.line((-2.45, 0), (2.45, 0), 1.15)
    t.line((0, -1.65), (0, 1.65), .78)
    t.ink((18, 20, 22), .34)
    return t


class Panel:
    def __init__(self, root, materials):
        self.root, self.m = root, materials
        self.parts, self.tiles = [], {'stud': screw_tile()}
        self.hardware = self.part('E3_Fasteners')
        self.fixed = self.part('E3_AncillaryHardware')
        self.bindings = {}

    def part(self, name, pivot=(0, 0, 0)):
        p = Part(name, pivot)
        self.parts.append(p)
        return p

    def screw(self, x, z, d, radius=2.65):
        p = self.hardware
        p.wheel(x, z, [(radius, d-.12), (radius, d+.45), (radius*.84, d+1.05)],
                'oxide', 10, False)
        p.graphic(self.tiles['stud'], x, z, 1.68*radius, 1.68*radius, d+1.05, 10,
                  angle=round(x*7+z*11) % 5 * 36)

    def label(self, p, text, x, z, w, h, d, cap, bg=BLACK, fg=INK, angle=0):
        key = (text, w, h, cap, bg, fg)
        if key not in self.tiles:
            tile = Tile(w, h, min(8, 510/w), bg)
            lines = text.split('|')
            for i, line in enumerate(lines):
                tile.text(line, 0, (len(lines)/2-i-.5)*cap*1.45, cap, .98)
            tile.ink(fg, .15)
            self.tiles[key] = tile
        p.graphic(self.tiles[key], x, z, w, h, d, angle=angle)

    def knob(self, p, x, z, d, radius=6, length=10, mat='knob', mark=False):
        p.disc(x, z, radius*.77, d-.3, d+2.5, 'oxide', 16)
        p.wheel(x, z, [(radius, d+2), (radius, d+length-1), (radius*.88, d+length)],
                mat, 32, flutes=radius*.085)
        if mark:
            p.block(x, z+radius*.38, 1.8, radius*.88, d+length-.2, d+length+.24, 'white', .24)

    def pointer(self, name, x, z, d, angle, length, color='white', width=1.):
        p = self.part('Needle_' + name, (x, z, d))
        shape = [(-.6, -.24), (.6, -.24), (.6, .46), (1.48, .46), (1.0, .84),
                 (0, 1), (-1.0, .84), (-1.48, .46), (-.6, .46)]
        points = [rotate(a*width, b*length, angle) for a, b in shape]
        p.solid([(x+u, z+v) for u, v in points], d, d+.45, color)

    def gauge(self, kind, x, z, *angles, side='', primary=False, size=1., flange=True):
        spec = ATI['three_inch_primary_3ati' if primary else 'two_inch_secondary_2ati']
        w = size*spec['bezel_outer_width_mm']
        radius = size*spec['panel_cutout_diameter_mm']/2
        lip = size*spec['bezel_protrusion_mm']
        face = lip+.06
        top = face + spec['glass_recess_depth_mm']*size
        n = 48 if primary else 36
        suffix = kind + side
        p = self.part('Gauge_' + suffix, (x, z, 0))
        if flange:
            p.block(x, z, w, w, 0, lip, 'grip', w*.055, 1.15)
            inset = spec['mounting_bolt_circle_diameter_mm'] * size / sqrt(8)
            for a in (-inset, inset):
                for b in (-inset, inset):
                    self.screw(x+a, z+b, lip, min(2.7, w*.045))
        else:
            p.disc(x, z, radius*1.025, -.1, lip, 'flat', n)
        # Raised barrel and rolled lip surrounding the inset face.
        p.wheel(x, z, [(radius, lip-.3), (radius, top-1.2), (radius-.85, top),
                        (radius-1.8, top), (radius-2.6, top-.75),
                        (radius-3.25, lip+.32)], 'knob', n, False)
        p.wheel(x, z, [(radius-3.24, lip+.36), (radius-3.45, lip+.03)],
                'oxide', n, False)
        if kind not in self.tiles:
            self.tiles[kind] = face_art(kind, primary)
        diameter = 2*(radius-3.4)
        p.graphic(self.tiles[kind], x, z, diameter, diameter, lip+.06, n)
        # A shallow convex crystal keeps the scale visible under a grazing sun.
        r = radius-2.71
        crown = p.wheel(x, z, [(r, top-.98), (r*.78, top-.32), (r*.38, top)],
                        'crystal', n, False)
        p.face(crown, 'crystal', True)
        for i, angle in enumerate(angles):
            self.pointer(suffix + '_' + str(i), x, z, lip+.36+i*.61, angle,
                         diameter*(.44 if i == 0 else .32),
                         'white' if not i else ('ivory' if kind == 'Clock' else 'amber'),
                         min(1.35, diameter*.018))
        if angles:
            cap = diameter*.068
            p.disc(x, z, cap, lip+.11, lip+1.82, 'rim', 16)
            p.disc(x, z, cap*.74, lip+1.8, lip+2.12, 'knob', 16)
        if kind in ('Attitude', 'Standby'):
            s = diameter/70
            for sign in (-1, 1):
                p.block(x+sign*16*s, z, 18*s, 1.9*s, lip+.2, top-.5, 'ivory', .28)
                p.block(x+sign*7*s, z-1.9*s, 2*s, 5.5*s, lip+.4, top-.45, 'ivory', .28)
            p.disc(x, z, 2.5*s, lip+.6, top-.4, 'ivory', 12)
            self.knob(p, x+w*.37, z-w*.37, lip+1, 5, 10, 'oxide', True)
        if kind in ('Altimeter', 'HSI', 'Clock', 'Airspeed', 'RWR'):
            signs = (-1, 1) if kind in ('HSI', 'Clock') else (-1,) if kind != 'Airspeed' else (1,)
            for side_sign in signs:
                self.knob(p, x+side_sign*w*.377, z+w*(.37 if kind == 'RWR' else -.376),
                          lip+1, 5.7, 12, 'knob', True)
        return p

    def instruments(self):
        # Fit two equal square flanges between the fixed gear bay and the fire
        # bar, keeping the MS33638 proportions and a gap on each side.
        left = BAYS[0][2] + 3.0
        right = X_CENTER - CONTROL_HALF_WIDTH - FIRE_HALF_WIDTH - 3.3
        width = (right - left - 3) / 2
        primary = width / ATI['three_inch_primary_3ati']['bezel_outer_width_mm']
        outer, inner = left + width/2, right - width/2
        self.gauge('Airspeed', outer, -135, 111, primary=True, size=primary)
        self.gauge('Attitude', inner, -135, primary=True, size=primary)
        self.gauge('Altimeter', outer, -205, 52, primary=True, size=primary)
        self.gauge('HSI', inner, -205, 18, primary=True, size=primary)
        self.gauge('AOA', -173, -268, 127, size=.75)
        self.gauge('Standby', -125, -268, size=.75)
        self.gauge('VSI', -77, -268, -82, size=.75)
        self.gauge('Trim', -80, -69, -18, size=.52, flange=False)
        self.gauge('Clock', 99, -73, 174, -53, size=.81)
        self.gauge('RWR', 100, -205, primary=True, size=primary)
        self.gauge('Accel', 87, -268, -46, -101, size=.81)

        # Paired engine rows share their columns with the two lower fuel dials.
        for i, side in enumerate(('_L', '_R')):
            x = 167 + 53*i
            self.gauge('Hydraulic', 153+31*i, -60, 53+i*3, side=side, size=.46, flange=False)
            self.gauge('RPM', x, -109, 231+i*2, side=side, size=.82, flange=False)
            self.gauge('EGT', x, -162, 204-i*3, side=side, size=.82, flange=False)
            self.gauge('Nozzle', x, -215, 27+i*4, side=side, size=.82, flange=False)
        self.gauge('FuelFlow', 167, -268, 18, 177, flange=False, size=.82)
        self.gauge('FuelQty', 220, -268, 66, 61, flange=False, size=.82)
        self.gauge('Oil', 273, -215, 3, 181, flange=False, size=.82)
        self.gauge('Cabin', 273, -268, -61, 235, flange=False, size=.82)
        for x in (140, 193, 247, 299):
            for z in (-135, -188, -241, -292):
                if (x == 247 and z == -135) or (x == 299 and z != -241):
                    continue
                self.screw(x, z, 0, 2.25)
        p = self.fixed
        p.block(270, -162, 37, 48, -.25, 4.7, 'flat', 7)
        self.label(p, 'AUX|INTAKE|DOORS', 270, -156, 32, 20, 4.8, 3.6)
        p.disc(270, -175, 8.5, 4.6, 6.4, 'oxide')
        drum = Tile(15, 15, 9)
        drum.rgb[(drum.x-drum.z) % 4 < 1.9] = INK
        self.tiles['drum'] = drum
        p.graphic(drum, 270, -175, 15, 15, 6.45, 24)
        self.screw(270, -142, 4.7, 2.2)
        self.label(p, 'FLT', 153, -40, 18, 7, .09, 3.6)
        self.label(p, 'UTIL', 184, -40, 20, 7, .09, 3.6)

    def left_hardware(self):
        p = self.fixed
        p.block(-124, -54, 51, 24, 0, 4, 'flat', 4)
        self.label(p, 'RADIO CALL', -124, -49, 39, 7, 4.12, 3.4)
        self.label(p, '0 1 7 4', -124, -59, 37, 9, 4.12, 4.7, PALE, BLACK)
        for x in (-146, -102):
            self.screw(x, -54, 4, 2)
        p.block(-122, -85, 46, 21, 0, 3.6, 'flat', 2)
        p.disc(-108, -85, 7.6, 3, 6, 'oxide')
        p.disc(-108, -85, 5.8, 6, 11, 'knob')
        self.label(p, 'FAST|ERECT', -130, -85, 22, 13, 3.69, 3.2)
        x, z = -240, -106
        p.wheel(x, z, [(18, 0), (18, 3), (14, 9), (11, 12)], 'grip')
        p.disc(x, z, 9, 12, 15, 'oxide')
        handle = self.part('DragChute_T_Handle', (x, z, 15))
        self.bindings[handle] = ('drag_chute_handle', 'momentary', 'canopy_latch_heavy', {})
        handle.disc(x, z, 5, 8, 40, 'steel')
        handle.wheel(x, z, [(7, 31), (9, 37), (12, 42)], 'ivory', 20)
        handle.block(x, z, 83, 18, 39, 52, 'white', 6.5, 2, -19)
        for sign, word in ((-1, 'DRAG'), (1, 'CHUTE')):
            u, v = rotate(24*sign, 0, -19)
            self.label(handle, word, x+u, z+v, 25, 10, 52.09, 4.8, INK, BLACK, -19)
        handle.wheel(x, z, [(10, 51), (9, 54), (6, 57), (3, 58)], 'ivory', 24)
        # The gear aperture owns the full height below this short return.
        x, z = -214, -137
        p.block(x-11, z, 46, 27, 0, 5, 'flat', 2)
        for dz in (-9, 9):
            self.screw(x-29, z+dz, 5, 1.8)
        for sign in (-1, 1):
            p.block(x, z+sign*10.8, 18, 4, 5, 19, 'rim', 1.3)
            p.block(x, z+sign*10.8, 15, 1.1, 18.95, 19.35, 'steel', .25)
        p.disc(x, z, 9, 5, 10, 'oxide')
        btn = self.part('ArrestingHook_Plunger', (x, z, 9))
        self.bindings[btn] = ('arresting_hook_btn', 'momentary', 'pushbutton_momentary', {})
        btn.wheel(x, z, [(7.5, -1), (7.5, 14), (6.3, 15.5), (4.5, 16)], 'red', 24)
        self.label(p, 'HOOK|PUSH', x-22, z, 18, 14, 5.08, 3.9)
        for x, z in ((-285, -144), (-255, -78), (-221, -53), (-158, -28),
                     (-188, -92), (-113, -30), (110, -32), (135, -39), (209, -62)):
            self.screw(x, z, 0, 3.5)

    def annunciators(self):
        for sign, side in ((-1, 'L'), (1, 'R')):
            x = X_CENTER + sign*CONTROL_HALF_WIDTH
            p = self.part('FireBar_' + side, (x, -197, 0))
            p.block(x, -197, FIRE_HALF_WIDTH*2, 45, 0, 7, 'knob', 1)
            p.block(x, -197, 7.6, 41, 7, 9, 'red', 1)
            self.label(p, 'F|I|R|E', x, -197, 6.8, 36, 9.1, 4.5, (124, 31, 22), INK)

        p = self.part('E3_Annunciators')
        p.block(126, -268, 14, 49, 0, 6, 'grip')
        self.label(p, 'C|A|U|T|I|O|N', 126, -268, 11, 44, 6.1, 3.85, BLACK, GOLD)
        plate = build_mil_dtl_7788_lightplate(
            'E3_LampCarrier', 78, 48, location_m=xyz(98, -130, 1.6),
            rot_deg=(90, 0, 0), parent=self.root)
        plate.data.transform(plate.rotation_euler.to_matrix().to_4x4())
        plate.rotation_euler = (0, 0, 0)
        for row, words in enumerate([('MODE', 'SEARCH', 'HANDOFF', 'LAUNCH', 'LOW'),
                                     ('TEST', 'ALTITUDE', 'AUDIO', 'ACT/PWR', 'POWER')]):
            z = -121-row*18
            for col, word in enumerate(words):
                x = 68+col*12.4
                p.block(x, z, 12, 17.3, 7, 10, 'oxide', .9)
                p.block(x, z, 11.3, 15.6, 10, 11, 'knob', .7)
                self.label(p, word, x, z, 10.7, 9, 11.1, min(2.4, 10/len(word)), BLACK, PALE)
            self.knob(p, 130, z, 7.2, 5.0, 11, 'knob', True)
        self.label(p, 'IP-1310/ALR', 100, -163, 47, 7, .1, 3.3)
        for x in (63, 133):
            for z in (-109.7, -150.3):
                self.screw(x, z, 7.1, 1.8)

    def scope(self):
        x, z = X_CENTER, -233
        p = self.part('RadarScope_APQ159', (x, z, 0))
        w = SCOPE_HALF_WIDTH*2
        p.block(x, z, w, 124, -.3, 12, 'rim', 8, 2.6)
        p.block(x, z, w-4, 120, 11, 16, 'grip', 10, 1.5)
        t = self.tiles['Scope'] = face_art('Scope', True)
        scale = w/136
        p.graphic(t, x, z, 109*scale, 109*scale, 16.2, 64)
        p.wheel(x, z, [(r*scale, d) for r, d in ((59, 16), (59, 20), (56, 22),
                                                  (54, 22), (53, 16.1))], 'oxide', 56, False)
        # Hollow rolled rubber shroud, with a deeper upper overhang.
        rings = []
        for radius, depth, slope in [(58, 17, 0), (59, 23, 0), (56, 32, 3),
                                     (58, 50, 14), (61, 54, 14), (60, 59, 14),
                                     (55, 59, 14), (54, 55, 14), (52, 30, 2),
                                     (53, 19, 0)]:
            r = radius*scale
            rings.append([xyz(x+r*cos(a), z+r*sin(a), 16+scale*(depth-16+slope*sin(a)))
                          for a in (tau*i/28 for i in range(28))])
        loft_station_profiles('E3_RubberHood', rings, cap_ends=False, subd_levels=1,
                              parent=self.root, material=self.m['rubber'])
        for dx, dz, word in [(-35, 43, 'PITCH'), (-35, -40, 'CURSOR'), (35, -40, 'BRIGHT'),
                             (-17, -48, 'VIEW'), (17, -48, 'GAIN')]:
            self.knob(p, x+dx, z+dz, 16, 5.45, 13, 'ivory')
            self.label(p, word, x+dx, z+dz+(9 if dz > 0 else -8), 15, 4.5, 16.15, 2.3)
        for dx, dz in ((-18, 50), (36, 46), (-42, 25), (42, 25), (-42, -24), (42, -24)):
            self.screw(x+dx, z+dz, 16, 2.35)
        self.label(p, 'RANGE', x, z+50, 25, 8, 16.14, 3.2)

    def upper_housing(self):
        cx = X_CENTER
        p = self.part('E3_UpperHousing', (cx, -87, 0))
        p.block(cx, -96, 102, 134, -1, 53, 'flat', 7, 2)
        p.block(cx, -87, 2*CONTROL_HALF_WIDTH, 88, 52, 68, 'grip', 4, 1.8)
        strip = self.part('E3_LowerStrip', (cx, -146, 0))
        strip.block(cx, -146, 104, 29, 53, 64, 'knob', 3)
        strip.block(cx, -146, 96, 19, 64, 65, 'rim')
        for dx, word in ((-32, 'PNL LT'), (32, '1-BIT-2')):
            self.knob(strip, cx+dx, -152, 65, 5.9, 12)
            self.label(strip, word, cx+dx, -141, 26, 7, 65.1, 2.9, (68, 64, 56))
        for dx in (-48, 48):
            for z in (-52, -123):
                self.screw(cx+dx, z, 68, 3)
        for dx, text in ((-33, 'MODE'), (0, 'RET INT'), (33, 'DEPR')):
            x = cx+dx
            self.label(p, text, x, -111, 31, 9, 68.12, 3.5)
            for a in (-60, -30, 0, 30, 60):
                u, v = radial(a, 15)
                p.block(x+u, -89+v, 1.1, 3.5, 68, 68.25, 'white', .3, .08, a)
            if dx < 0:
                selector = self.part('SightMode_Dial', (x, -89, 68))
                self.bindings[selector] = ('sight_mode_selector', 'rotary', 'rotary_detent',
                                           dict(axis='y', range_deg=120., detents='0.0,0.25,0.5,0.75,1.0'))
                self.knob(selector, x, -89, 68, KNOB['pointer_bar_2p_skirt_diameter_mm']/2,
                          KNOB['knob_height_mm'], 'knob', True)
            else:
                dial = self.part('E3_RetIntKnob', (cx, -89, 68)) if dx == 0 else p
                self.knob(dial, x, -89, 68, 8.7, 14, 'knob', True)
        p.block(cx, -56, 38, 20, 68, 73, 'rim')
        p.disc(cx, -56, 8, 73, 77, 'lens')
        self.label(p, '0 0 0', cx+33, -57, 18, 8, 68.1, 3.1)

        bridge = self.part('E3_CameraBridge', (cx, -24, 0))
        bridge.block(cx, -24, 180, 39, 2, 76, 'grip', 6, 2.1)
        bridge.block(cx, -24, 174, 31, 75, 78, 'rim', 3, 1.1)
        bridge.block(cx, -24, 40, 17, 78, 81, 'steel')
        for dz in (-4, 0, 4):
            bridge.block(cx, -24+dz, 34, 1.2, 81, 81.4, 'oxide', .4)
        for dx in (-82, 82):
            self.screw(cx+dx, -24, 78, 3.1)
        self.label(bridge, 'NO FILM', cx+53, -24, 34, 9, 78.16, 3.7, BLACK, ORANGE)
        self.label(bridge, 'LOAD|LOCK', cx-37, -24, 24, 15, 78.1, 3.45)
        c = self.part('SightCamera_Casing', (cx, 4, 0))
        c.wheel(cx, 4, [(13, 36), (13, 67), (12, 72), (10, 74)], 'flat', 28)
        c.disc(cx, 4, 8, 74, 76, 'oxide')
        c.disc(cx, 4, 6, 76, 76.5, 'lens')
        for a in range(-80, 81, 20):
            dx, dz = radial(a, 10.5)
            c.block(cx+dx, 4+dz, .8, 2.4, 74, 74.4, 'ivory', .2, .1, a)

    def glass(self):
        # Plane has a curved crown and a dedicated full-range display UV set.
        x, z, half = X_CENTER, -6, 64
        p = self.part('OpticalSight_CombinerGlass', (x, z+46, 27))
        contour = [(-half, 0), (half, 0)] + [(u, 94-21*(u/half)**2) for u in range(half, -half-1, -4)]
        a, b = [p.points((x+u, z+v, 34-.14*v+dd) for u, v in contour) for dd in (-2, 2)]
        p.face(b, 'hud', uv=(None, [(.5+u/(2*half), v/94) for u, v in contour]))
        p.bridge(a, b, 'edge')
        for sign in (-1, 1):
            sx = x+sign*(half+1)
            bracket = self.part('CombinerClip_' + ('L' if sign < 0 else 'R'))
            for height, w, d in ((14, 11, 15), (40, 7, 11), (56, 5, 9)):
                bracket.block(sx, z+height, w, 30 if height != 56 else 8, 21, 34+d, 'knob', 1)
            for h in (10, 42):
                self.screw(sx, z+h, 45 if h == 42 else 49, 2.2)
        ix = x-half-19
        p = self.part('AOA_Indexer', (ix, 25, 0))
        p.block(ix, 25, 20, 64, 24, 42, 'grip', 4)
        for z, color in ((43, 'amber'), (25, 'green'), (7, 'red')):
            p.disc(ix, z, 8, 42, 44, 'oxide')
            p.disc(ix, z, 7, 44, 45, 'shadow')
            if z == 25:
                p.wheel(ix, z, [(5, 45), (5, 45.6), (3, 45.6), (3, 45)], color, 20, False)
            else:
                for i in (-1, 1):
                    p.block(ix+2.25*i, z, 1.9, 7.7, 45, 45.5, color, .4,
                            angle=i*(37 if z > 25 else -37))
        for h in (-3, 53):
            self.screw(ix, h, 42, 1.6)


def build_front_main_panel(parent=None):
    """Return an assembly root in the design-eye frame for standalone or P-11 builds."""
    root = bpy.data.objects.new('F5E_FrontMainPanel', None)
    bpy.context.collection.objects.link(root)
    root.parent = parent
    root.location = (DESIGN_EYE_FRONT_M[0], MAIN_PANEL_Y_M, DESIGN_EYE_FRONT_M[2])
    materials = finishes()
    backplate(root, materials)
    panel = Panel(root, materials)
    panel.instruments()
    panel.left_hardware()
    panel.annunciators()
    panel.scope()
    panel.upper_housing()
    panel.glass()
    # The standby compass belongs to the separate windscreen bow.
    atlas(panel.tiles, materials['print'])
    for part in panel.parts:
        obj = part.emit(root, materials)
        if part in panel.bindings:
            cid, kind, sound, kwargs = panel.bindings[part]
            stamp_ocs_control_extras(obj, cid, kind, seat_id=0, sound_profile=sound, **kwargs)
    return root
