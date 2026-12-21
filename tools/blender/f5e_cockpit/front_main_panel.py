"""Reusable E-3 front panel. All artwork is generated from strokes and surfaces.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Call build_front_main_panel() in the front design-eye frame. The assembly has
no scene-reset, camera, export or reference-pack dependency. Drawing coordinates
are (right, up, toward pilot) in mm relative to the main panel plane.
"""

from __future__ import annotations

from math import cos, radians, sin, sqrt, tan, tau
from pathlib import Path
from tempfile import TemporaryDirectory

import bmesh
import bpy
import numpy as np
from mathutils import Vector, geometry

from f5e_cockpit import (
    DESIGN_EYE_FRONT_M, MAIN_PANEL_Y_M, GLARESHIELD_LIP_Z_M, MAIN_PANEL_BOTTOM_Z_M,
    GEAR_SUBPANEL_ORIGIN_M, GEAR_SUBPANEL_CUTOUT_HALF_XZ_M,
    FLAP_WINDOW_ORIGIN_M, FLAP_WINDOW_CUTOUT_HALF_XZ_M,
)
from .tub_canopy_pedals import panel_arch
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
X_CENTER = 0.
LIP = 1000 * (GLARESHIELD_LIP_Z_M - DESIGN_EYE_FRONT_M[2])
BOTTOM = 1000 * (MAIN_PANEL_BOTTOM_Z_M - DESIGN_EYE_FRONT_M[2])
PRIMARY = ATI['three_inch_primary_3ati']['bezel_outer_width_mm']
SECONDARY = ATI['two_inch_secondary_2ati']['bezel_outer_width_mm']
OUTER, INNER = -228., -141.
HOOK_LEFT = BAYS[0][2] + 3.
# Fig 1-14. The aft gear unit, journals and flap column all move inboard.
F2_GEAR_INSET = 41.
F2_FLAP_CENTER = (-244., -284.)
F2_HOOK_X = -278.
F2_SCOPE_X = 16.
UPPER_ROW, MAIN_ROW, LOW_ROW = -197., -285., BOTTOM + 35.
SCOPE_HALF_WIDTH = 76.
GLASS_FOOT = LIP + 54.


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
        # Offset the compass card down into a square well. Keep both drums
        # clear of its perimeter, even at the upper diagonal graduations.
        t.rgb[:] = (16, 20, 33)
        for sign, digits, word in ((-1, '042', 'MILES'), (1, '036', 'COURSE')):
            u = sign*33
            t.box(u, 41, 26, 10, (55, 56, 59))
            for i, digit in enumerate(digits):
                pos = u+(i-1)*8
                t.box(pos, 41, 7.4, 8.8, (6, 9, 13))
                t.text(digit, pos, 41, 6)
            t.text(word, u, 32.5, 3.9)
        t.ink()
        windows = t
        t = Tile(100, 100, windows.pp, (16, 20, 33))
        t.scale(['N', '3', '6', 'E', '12', '15', 'S', '21', '24', 'W', '30', '33', ''],
                -18, 342, 6, 5.0, 30, 39)
        t.line((0, -14), (0, 14), 1.9)
        for z, w in ((3, 12), (-10, 5)):
            t.line((-w, z), (w, z), 2)
        for x in (-22, -16, 16, 22):
            t.line((x, -3), (x, -2), 1.5)
        t.ink()
        t.box(-21, 12, 8, 4, ORANGE)
        t.arc(38, 57, 72, 4)
        t.ink(ORANGE)
        for layer in ('rgb', 'engrave'):
            card = np.roll(getattr(t, layer), round(6*t.pp), axis=0)
            window = (abs(windows.x) > 19) & (windows.z > 29)
            card[window] = getattr(windows, layer)[window]
            setattr(t, layer, card)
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
        t.text('8 DAYS', 0, -12, 3.9)
        t.arc(22, 119, 241, .65)
    elif kind == 'Trim':
        t.scale([10, 5, 0, 5, 10], -168, -12, 5, 5.7)
        t.text('UP', 11, 30, 6.2)
        t.text('DN', 11, -30, 6.2)
        t.text('PITCH', 19, 6, 5.4)
        t.text('TRIM', 19, -6, 5.4)
    elif kind in ('FuelFlow', 'Oil', 'Cabin'):
        upper, lower, scale = {
            'FuelFlow': ('FUEL FLOW', 'PPH X 1000', [0, 3, 6, 9, 12, 15]),
            'Oil': ('OIL', 'PRESS', [0, 20, 40, 60, 80, 100]),
            'Cabin': ('CABIN PRESS', 'ALT X 1000', [0, 10, 20, 30, 40, 50])
        }[kind]
        t.scale(scale, -153, 153, 5, 6.1, 34)
        t.text(upper, 0, 14, 4.2)
        t.text(lower, 0, -14, 4.)
        if kind == 'Oil':
            t.ink()
            t.arc(47, -98, 122, 2.6)
            t.ink(GREEN)
    else:
        labels, start, end, top, low = {
            'RPM': (list(range(0, 101, 10)), -38, 271, 'PERCENT', 'RPM'),
            'EGT': (list(range(2, 13)), 118, 420, 'TEMP', 'C X100'),
            'Nozzle': ([0, 20, 40, 60, 80, 100], 25, 335, 'NOZZLE', 'PCT OPEN'),
            'FuelQty': ([0, 5, 10, 15, 20, 25], -103, 134, 'FUEL QTY', 'LB X100'),
            'Hydraulic': ([0, 1, 2, 3, 4], -126, 126, 'HYD', 'X1000'),
            'Accel': ([-4, -2, 0, 2, 4, 6, 8, 10], -143, 143, 'ACCEL', 'G'),
        }[kind]
        t.scale(labels, start, end, 5, 5.6, 32)
        t.text(top, 0, 13, 4.5)
        t.text(low, 0, -13, 4.4)
        if kind in ('EGT', 'RPM', 'Hydraulic'):
            t.ink()
            a, b = {'EGT': (154, 263), 'RPM': (171, 257), 'Hydraulic': (28, 87)}[kind]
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


def chart_layout(tiles, pad, size=SIZE):
    """Pack whole charts and gutters. Allow short rows alongside tall sleeves."""
    # Free rectangles may overlap each other but never occupied charts. Starting
    # with the long edges avoids letting tall narrow drums consume entire shelves.
    gaps = [(0,0,size,size)]
    for tile in sorted(tiles, key=lambda t: (-max(t.w,t.h), -t.w*t.h)):
        w,h = tile.w+2*pad,tile.h+2*pad
        places = [(min(b-y-h,r-x-w),max(b-y-h,r-x-w),y,x)
                  for x,y,r,b in gaps if x+w<=r and y+h<=b]
        if not places:
            raise ValueError(f'Instrument chart {tile.w} x {tile.h} exceeds atlas')
        _,_,top,left = min(places)
        right,bottom = left+w,top+h
        tile.left,tile.top = left+pad,top+pad
        splits = set()
        for x,y,r,b in gaps:
            if left>=r or top>=b or right<=x or bottom<=y:
                splits.add((x,y,r,b))
                continue
            if left>x:
                splits.add((x,y,left,b))
            if top>y:
                splits.add((x,y,r,top))
            if right<r:
                splits.add((right,y,r,b))
            if bottom<b:
                splits.add((x,bottom,r,b))
        gaps = [(x,y,r,b) for x,y,r,b in splits
                if not any(u<=x and v<=y and s>=r and q>=b and (u,v,s,q)!=(x,y,r,b)
                           for u,v,s,q in splits)]


def atlas(tiles, mat):
    """Shelf-pack once at build time. Pad the borders for mip filtering."""
    verify_normal_concavity()
    color = np.full((SIZE, SIZE, 3), BLACK, 'B')
    normal = np.full_like(color, (128, 128, 255))
    orm = np.full_like(color, (255, 150, 0))
    left = top = height = 0
    pad = 5
    tandem = 'pitch globe' in tiles
    if tandem:
        chart_layout(tiles.values(), pad)
    for t in sorted(tiles.values(), key=lambda v: -v.h):
        if tandem:
            left,top = t.left-pad,t.top-pad
        else:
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
        self.extras = {}
        self.verts, self.faces, self.mats, self.smooth, self.maps = [], [], [], [], {}
        self.corner_normals = {}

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

    def block(self, x, z, w, h, back, front, mat, corner=1.6, bevel=.65, angle=0, *,
              mounted=False, aperture=None):
        c = min(w*.4, h*.4, corner)
        b = min(c*.7, bevel, (front-back)*.45)

        def ring(delta, depth):
            pts = rounded(w-2*delta, h-2*delta, c-delta*.6)
            return self.points((x+u, z+v, depth) for u, v in (rotate(*p, angle) for p in pts))
        base = ring(0, back)
        sides = ring(0, front-b)
        top = ring(b, front)
        if not mounted:
            self.face(base[::-1], mat)
        self.bridge(base, sides, mat)
        self.bridge(sides, top, mat)
        if aperture is None:
            self.face(top, mat)
        else:
            # Recess for a gyro cap. The chart's annulus seats over the
            # same shoulder and the panel closes the instrument well.
            assert mounted and not angle and w==h
            r,count = aperture
            assert count==32
            inner = list(range(len(self.verts),len(self.verts)+count))
            self.wheel(x,z,[(r,front),(r,back)],mat,count,False)
            corners = (21,27,29,35,37,43,45,51,53)
            for i,(a,b) in enumerate(zip(corners,corners[1:])):
                self.face([top[i],top[(i+1)%8]]+[inner[j%count] for j in range(b,a-1,-1)],mat)

    def wheel(self, x, z, profile, mat, count=32, caps=True, flutes=0):
        """Turned section in (radius, depth), traversed outside then inward."""
        angles = [(cos(tau*i/count), sin(tau*i/count)) for i in range(count)]
        prev = None
        for r, depth in profile:
            ring = self.points((x+u*(r-flutes*(i%2)), z+v*(r-flutes*(i%2)), depth)
                               for i, (u, v) in enumerate(angles))
            if prev is None:
                if caps is True:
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
        group = self.extras.get('ocs_light_group')
        if group and 'print' in self.mats:
            name = 'art_'+group
            if name not in materials:
                ink = materials[name] = materials['print'].copy()
                ink.name = 'F-2 '+group+' backlit artwork'
                ink['ocs_light_group'] = group
            self.mats = [name if mat=='print' else mat for mat in self.mats]
        if self.maps and len(self.maps) < len(self.faces):
            display = 'hud' in self.mats
            main = Part(self.name, self.pivot)
            main.extras.update(self.extras)
            child = Part(self.name.replace('Needle_', 'Pointer_') + '_Insert')
            remap = {main: {}, child: {}}
            for i, (f, mat, smooth) in enumerate(zip(self.faces, self.mats, self.smooth)):
                dst = main if (i in self.maps) == display else child
                table = remap[dst]
                for j in f:
                    if j not in table:
                        table[j] = len(dst.verts)
                        dst.verts.append(self.verts[j])
                if i in self.corner_normals:
                    dst.corner_normals[len(dst.faces)] = self.corner_normals[i]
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
        if self.corner_normals:
            # Explicit normals on the rolled lips, ferrules and caps. Keep Blender's
            # automatic loop normals on all other surfaces of the same part.
            assert not self.maps and not hasattr(self,'turned_normals')
            normals = [(0.,0.,0.)]*len(mesh.loops)
            for f, field in self.corner_normals.items():
                indices = mesh.polygons[f].loop_indices
                assert len(indices)==len(field)
                for j,direction in zip(indices,field):
                    normals[j] = direction
            mesh.normals_split_custom_set(normals)
        elif hasattr(self,'turned_normals'):
            assert len(mesh.loops)==len(self.turned_normals),(
                self.name,len(mesh.loops),len(self.turned_normals),len(self.faces))
            mesh.normals_split_custom_set(self.turned_normals)
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent = root
        obj.location = xyz(*self.pivot)
        for key, value in self.extras.items():
            obj[key] = value
        return obj


def standalone_outline():
    """Retain the two rectangular keep-outs reserved by the standalone P-08 assembly."""
    # Open-bottom gear bay. The two short returns above it form the chute
    # recess. Only the flap window needs an interior edge loop.
    gl, gb, gr, gt = BAYS[0]
    fl, fb, fr, ft = BAYS[1]
    outer = [(gl-4, gb), (gl-1, gb), (gl-1, gt+1), (gr+1, gt+1),
             (gr+1, BOTTOM+6), (gr+7, BOTTOM+1), (-89, BOTTOM+1),
             (-62, BOTTOM), (65, BOTTOM), (94, BOTTOM+1), (352, BOTTOM+1),
             (361, BOTTOM+6), (365, BOTTOM+17), (365, -310), (361, -285),
             (349, -244), (335, -215), (315, -182), (297, -157),
             (277, -138), (260, -128), (235, -120), (205, -115),
             (167, -109), (118, LIP), (-116, LIP), (-164, LIP-3),
             (-218, -115), (-262, -122), (-305, -127), (fl-4, ft+4),
             (fl-8, ft-2), (fl-8, fb-1), (fl-4, fb-6), (-310, -186),
             (-298, -190), (-290, -197), (-290, -203), (-301, -208),
             (-346, -208), (-360, -213), (-374, -222), (-390, -241),
             (gl-4, gt+2)]
    loops = [outer, [(fl-1, fb-1), (fl-1, ft+1), (fr+1, ft+1), (fr+1, fb-1)]]
    return loops


def backplate(root, materials, rear=False, installed=True):
    """Cast both stations on the same sill lands. Leave the flap flange supported."""
    # The cast return runs just under the shared lip. Ease out the 3 mm
    # allowance as it seats against the sidewall at X 425.
    shoulder = [(0,-100)] if rear else [(0,-99),(46,-95),(96,-92.5)]
    shoulder.extend((x,z-min(3,(425-x)*.25)) for x,z in
                    panel_arch(tandem=installed,rear=rear))
    shoulder.extend([(425,-270),(435,-270),(435,BOTTOM)])
    outer = (shoulder[:0:-1]+[(-x,z) for x,z in shoulder])
    fx = FLAP_WINDOW_ORIGIN_M[0]*1000+11
    fz = FLAP_WINDOW_ORIGIN_M[2]*1000-9
    if rear:
        fx,fz = F2_FLAP_CENTER
    bore = [(fx+12.5*cos(i*tau/32),fz-12.5*sin(i*tau/32)) for i in range(32)]
    # Just the hinge journal reaches into the casting. A blind mortise
    # replaces the full-depth 92 x 142 mm equipment bay.
    gx,gz = GEAR_SUBPANEL_ORIGIN_M[0]*1000,GEAR_SUBPANEL_ORIGIN_M[2]*1000-4
    if rear:
        gx += F2_GEAR_INSET
    slot = [(gx+x,gz+z) for x,z in rounded(12,19,2)[::-1]]
    # The side lands are square, including the shoulder at the trim step.
    # Ease the front bevel out on the two chords above each land.
    # The sidewall continues past the equipment. Form a narrow return
    # after the last dial and turn back toward the sill. Both bends are
    # solid edges of the casting, sharing vertices with the front face.
    # The pilot and instructor have different outer instrument columns.
    folds = []
    if installed:
        first = 369 if rear else 395
        inner,land = [x for x,_ in shoulder if x>=first][:2]
        for x in (-land,-inner,inner,land):
            folds.append((next(i for i,v in enumerate(outer) if abs(v[0]-x)<.001),len(outer)))
            outer.append((x,BOTTOM))
        assert all(a[0]<b[0] for a,b in zip(outer[-4:],outer[-3:]))
    def relief(x):
        span = abs(x)
        if not installed or span<=inner+.001:
            return 0.
        if span<=land:
            return -4.8*(span-inner)/(land-inner)
        return -4.8+11.6*(span-land)/(435-land)
    rim = [(x,-237+(z+237)*(.994+.006*max(0,(abs(x)-410)/15)))
           if abs(x)<425 and z!=BOTTOM else (x,z) for x,z in outer]
    loops = [rim,slot,bore] if installed else standalone_outline()
    verts, edges = [], []
    for outline in loops:
        n = len(verts)
        verts.extend(map(Vector, outline))
        edges.extend((n+i-1 if i else n+len(outline)-1, n+i) for i in range(len(outline)))
    v, _, faces, orig, _, _ = geometry.delaunay_2d_cdt(verts, edges+folds, [], 1, 1e-5)
    p = Part(('Rear_' if rear else '')+'E3_MainPanelCasting')
    n_outer = len(outer)
    for depth in (-16, 0):
        def depth_at(i,x):
            if not depth:
                return relief(x)
            return -7 if installed and n_outer<=i<n_outer+len(slot) else depth
        p.points((x,z,depth_at(i,x)) for i,(x,z) in enumerate(verts))
    n = len(verts)
    for f in faces:
        cx, cz = sum((v[i] for i in f), Vector((0., 0.))) / len(f)
        if not installed:
            if any(l-1 < cx < r+1 and b-1 < cz < t+1 for l, b, r, t in BAYS):
                continue
        elif all(orig[i][0]>=n-len(bore) for i in f):
            continue
        idx = [orig[i][0] for i in f]
        journal = installed and all(n_outer<=i<n_outer+len(slot) for i in idx)
        if not installed:
            p.face(idx[::-1], 'case')
        if not journal:
            p.face([n+i for i in idx], 'case')
    if installed:
        # Roll only the exposed perimeter. The instrument seats stay flat,
        # with cylindrical walls from the surface to the back of the bore.
        edge = p.points((x,z,relief(x)-1.1) for x,z in outer)
        p.bridge(list(range(n_outer)),edge,'case',True)
        p.bridge(edge,list(range(n,n+n_outer)),'case',True)
        # A single cap on the shallow rear arch tessellates into long,
        # nearly collinear slivers. Close the flat back from an interior
        # point below both sill steps. Keep the projected area of every
        # facet positive through the folds and the two shoulder returns.
        pole, = p.points([(0,-322,-16)])
        for i,(x,z) in enumerate(outer):
            sx,sz = outer[i-1]
            assert sx*(z+322)-x*(sz+322)>0
            p.face([pole,i,(i-1)%n_outer],'case')
        p.face(list(reversed(range(n_outer,n_outer+len(slot)))),'shadow')
    for i,j in edges:
        if not installed or i>=n_outer:
            p.face([i,j,n+j,n+i], 'shadow' if installed and i<n_outer+len(slot) else 'case')
    if installed:
        return p.emit(root,materials)
    obj = p.emit(root, materials)
    bevel = obj.modifiers.new('Cast edge break', 'BEVEL')
    bevel.width, bevel.segments, bevel.limit_method = .0011, 1, 'ANGLE'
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
    def __init__(self, root, materials, *, installed=False):
        self.installed = installed
        self.root, self.m = root, materials
        self.parts, self.tiles = [], {'stud': screw_tile()}
        self.hardware = self.part('E3_Fasteners')
        self.fixed = self.part('E3_AncillaryHardware')
        self.bindings = {}
        self.emitters = {}

    def part(self, name, pivot=(0, 0, 0)):
        p = Part(name, pivot)
        self.parts.append(p)
        return p

    def control(self, cid, pivot, kind, sound, *, axis='y', span=0., stops='0.0,1.0',
                name=None, travel=None, lens=None):
        """Positive travel follows the Blender authoring axis, in millimetres."""
        p = self.part(name or cid, pivot)
        self.bindings[p] = (dict(control_id=cid, control_kind=kind, sound_profile=sound,
                                 axis=axis, range_deg=span, detents=stops), travel, lens)
        return p

    def button(self, cid, pivot, travel, name=None):
        return self.control(cid, pivot, 'momentary', 'pushbutton_momentary',
                            name=name, travel=travel)

    def lamp(self, cid, pivot, color, name):
        # Preserve the unlit finish, with a unique material for each emitting lens.
        mat = self.m[cid] = self.m[color].copy()
        mat.name = name + '_Lens_' + color
        return self.control(cid, pivot, 'indicator_lamp', 'silent_lamp', name=name, lens=mat.name)

    def screw(self, x, z, d, radius=2.65):
        p = self.hardware
        if self.installed:
            # Countersunk head: the perimeter lands on the instrument
            # housing. Share all vertices across the convex drive patch.
            # The physical head, drive rotation and painted relief are
            # independent. Keep the original orientation of each cross.
            n=8 if radius<=2.8 else 10
            rim=[(cos(i*tau/n),sin(i*tau/n)) for i in range(n)]
            steps=n+2
            angle=round(x*7+z*11) % (steps//2) * (360/steps)
            base=p.points((x+a,z+b,d-.06) for a,b in
                    (rotate(u*radius,v*radius,angle) for u,v in rim))
            peak,=p.points([(x,z,d+1.05)])
            coord=[(.5+.5*a,.5+.5*b) for a,b in rim]
            for j in range(n):
                p.face([base[j-1],base[j],peak],'print',True,
                       (self.tiles['stud'],[coord[j-1],coord[j],(.5,.5)]))
            return
        n = 8 if self.installed and radius<=2.8 else 10
        p.wheel(x, z, [(radius, d-.06), (radius*.84, d+1.05)],
                'oxide', n, False)
        p.graphic(self.tiles['stud'], x, z, 1.68*radius, 1.68*radius, d+1.05, n,
                  angle=round(x*7+z*11) % (n//2) * (360/n))

    def label_tile(self, text, w, h, cap, bg=(38, 40, 43), fg=INK):
        key = (text, w, h, cap, bg, fg)
        if key not in self.tiles:
            tile = Tile(w, h, min(6, 510/w), bg)
            lines = text.split('|')
            for i, line in enumerate(lines):
                tile.text(line, 0, (len(lines)/2-i-.5)*cap*1.45, cap, .98)
            tile.ink(fg, .15)
            self.tiles[key] = tile
        return self.tiles[key]

    def label(self, p, text, x, z, w, h, d, cap, bg=(38, 40, 43), fg=INK, angle=0):
        p.graphic(self.label_tile(text, w, h, cap, bg, fg), x, z, w, h, d, angle=angle)

    def knob(self, cid, x, z, d, radius=6, length=10, mat='knob', mark=False,
             *, name=None, span=270., stops=None,sleeve=False):
        if cid == 'panel_bit_test_sw':
            throw = SPECS['switches_mil_s_3950']['ms24523_bat_toggle']['throw_half_angle_deg']
            p = self.control(cid, (x, z, d+2), 'toggle_3pos', 'bat_toggle_snap',
                             axis='x', span=2*throw, stops='0.0,0.5,1.0')
        else:
            p = self.control(cid, (x, z, d), 'rotary', 'rotary_detent' if stops else 'rotary_smooth',
                             name=name, span=span, stops=stops or '0.0,1.0')
        if self.installed and cid in ('sight_mode_selector','sight_reticle_int_knob',
                                       'sight_reticle_depr_knob'):
            from .rotary_hardware import optical
            return optical(p,cid,x,z,d,radius,length)
        if self.installed and cid!='panel_bit_test_sw':
            from .rotary_hardware import adjuster
            return adjuster(p,cid,x,z,d,radius,length,mat,mark,sleeve)
        if self.installed:
            # The knurl flares out from the spindle, including the underside
            # visible on an extended cage knob. Keep the ratchet seat smooth.
            count = 32 if radius<7 else 40
            # The shoulder radius at the face is 0.77 of the handwheel OD
            # ratio. Retain an extra 0.30 mm of spindle through the panel.
            lower = p.wheel(x,z,[(radius*.734,d-.3)],'oxide',count//2,False)
            j = len(p.verts)
            p.wheel(x,z,[(radius,d+2),(radius,d+length-1),(radius*.88,d+length)],
                    mat,count,caps='front',flutes=radius*.065)
            for i,k in enumerate(lower):
                valley = j+(2*i-1)%count
                p.face([lower[i-1],k,valley],'oxide')
                p.face([k,j+2*i,valley],'oxide')
                p.face([lower[i-1],valley,j+(2*i-2)%count],'oxide')
        else:
            p.wheel(x,z,[(radius*.77,d-.3),(radius*.77,d+2.01)],'oxide',16,False)
            p.wheel(x, z, [(radius, d+2), (radius, d+length-1), (radius*.88, d+length)],
                    mat, 40, caps='front', flutes=radius*.065)
        if mark:
            p.block(x, z+radius*.38, 1.8, radius*.88, d+length-.2, d+length+.24, 'white', .24)
        return p

    def pointer(self, name, x, z, d, angle, length, color='white', width=1.):
        p = self.part('Needle_' + name, (x, z, d))
        shape = [(-.6, -.24), (.6, -.24), (.6, .46), (1.48, .46), (1.0, .84),
                 (0, 1), (-1.0, .84), (-1.48, .46), (-.6, .46)]
        points = [rotate(a*width, b*length, angle) for a, b in shape]
        p.solid([(x+u, z+v) for u, v in points], d, d+.45, color)

    def gauge(self, kind, x, z, *angles, side='', primary=False, size=1., od=None):
        if self.installed and kind == 'RWR':
            from .annunciators import rwr
            return rwr(self,x,z)
        if self.installed:
            from .instruments import install
            return install(self, kind, x, z, side, primary, size, od)
        spec = ATI['three_inch_primary_3ati' if primary else 'two_inch_secondary_2ati']
        w = size*spec['bezel_outer_width_mm']
        radius = size*spec['panel_cutout_diameter_mm']/2
        lip = size*spec['bezel_protrusion_mm']
        face = lip+.06
        top = face + spec['glass_recess_depth_mm']*size
        n = 32 if primary else 24
        suffix = kind + side
        p = self.part('Gauge_' + suffix, (x, z, 0))
        if od is None:
            # The casting supplies the back plane for fixed instrument flanges.
            p.block(x, z, w, w, 0, lip, 'grip', w*.055, 1.15, mounted=True)
            inset = spec['mounting_bolt_circle_diameter_mm'] * size / sqrt(8)
            for a in (-inset, inset):
                for b in (-inset, inset):
                    if kind == 'HSI':
                        self.screw(x+a*1.18, z+b*1.18, lip, 2.3)
                    else:
                        self.screw(x+a, z+b, lip, min(2.7, w*.045))
        else:
            radius = od/2 - .65
            p.wheel(x,z,[(od/2,0),(od/2,lip)],'flat',n,caps='front')
        if kind == 'HSI':
            p.block(x, z, 75, 74, lip, top-2, 'rim', 7)
            self.tiles.setdefault(kind, face_art(kind, primary))
            p.graphic(self.tiles[kind], x, z, 71, 70, top-1.9)
            for sign, word in ((-1, 'HDG'), (1, 'CRS')):
                knob = self.knob('hsi_'+word.lower()+'_knob', x+sign*30, z-30, top-2, 6.7, 12)
                self.label(knob, word, x+sign*30, z-30, 10, 5, top+10.1, 2.8)
            return p
        if kind == 'RWR':
            radius = 35.8
            self.label(p, 'IP-1310/ALR', x, z+38.2, 37, 5.2, lip+.08, 3.25)
        # Raised barrel and rolled lip surrounding the inset face.
        # One turned section carries the barrel and the rolled rim. The
        # crystal meets the inner lip, leaving no buried duplicate cylinder.
        p.wheel(x,z,[(radius,lip-.15),(radius,top-.85),(radius-.9,top),
                     (radius-2.35,top),(radius-3.4,lip+.05)],'knob',n,False)
        if kind not in self.tiles:
            self.tiles[kind] = face_art(kind, primary)
        diameter = 2*(radius-3.4)
        p.graphic(self.tiles[kind], x, z, diameter, diameter, lip+.06, n)
        # A shallow convex crystal keeps the scale visible under a grazing sun.
        r = radius-2.71
        crown = p.wheel(x, z, [(r, top-.98), (r*.65, top-.14)],
                        'crystal', n, False)
        p.face(crown, 'crystal', True)
        for i, angle in enumerate(angles):
            self.pointer(suffix + '_' + str(i), x, z, lip+.36+i*.61, angle,
                         diameter*(.44 if i == 0 else .32),
                         'white' if not i else ('ivory' if kind == 'Clock' else 'amber'),
                         min(1.35, diameter*.018))
        if angles:
            cap = diameter*.068
            pin = p.wheel(x,z,[(cap,lip+.11),(cap,lip+1.82),(cap*.74,lip+2.12)],
                          'rim',12 if self.installed else 16,False)
            p.face(pin,'knob')
        if kind in ('Attitude', 'Standby'):
            s = diameter/70
            for sign in (-1, 1):
                p.block(x+sign*16*s, z, 18*s, 1.9*s, lip+.2, top-.5, 'ivory', .28)
                p.block(x+sign*7*s, z-1.9*s, 2*s, 5.5*s, lip+.4, top-.45, 'ivory', .28)
            p.disc(x, z, 2.5*s, lip+.6, top-.4, 'ivory', 12)
            cid = 'adi_pitch_trim_knob' if kind == 'Attitude' else 'stby_adi_cage_knob'
            self.knob(cid, x+w*.37, z-w*.37, lip+1, 5, 10, 'oxide', True)
        adjusters = {
            'Altimeter': [(-1, 'altimeter_baro_knob')],
            'Clock': [(-1, 'clock_set_knob'), (1, 'clock_aux_knob')],
            'Airspeed': [(1, 'airspeed_index_knob')],
            'RWR': [(-1, 'rwr_int_knob')],
        }
        for sign, cid in adjusters.get(kind, ()):
            self.knob(cid, x+sign*w*.377, z+w*(.37 if kind == 'RWR' else -.376),
                      lip+1, 5.7, 12, 'knob', True,
                      stops='0.0,0.25,0.5,0.75,1.0' if kind == 'Clock' else None)
        return p

    def instruments(self):
        # Full MS33638 flanges. The F-2 lower cases sit close together
        # under the primary pair, with the hook button over their left edge.
        # Figs 1-13 and 1-14 place the scope right of the sight axis.
        # Preserve the 3-ATI cases and 87 mm station pitch. The camera
        # overhang needs the port trim instrument slightly outboard.
        delta = 11. if self.installed else 0.
        outer,inner = OUTER+delta,INNER+delta
        self.gauge('Airspeed', outer, UPPER_ROW, 9, primary=True)
        self.gauge('Attitude', inner, UPPER_ROW, primary=True)
        self.gauge('Altimeter', outer, MAIN_ROW, 83, primary=True)
        self.gauge('HSI', inner, MAIN_ROW, primary=True)
        first = HOOK_LEFT + SECONDARY/2 + delta
        last = inner + (PRIMARY-SECONDARY)/2
        if self.installed:
            # 2.17 mm daylight between successive 60.33 mm flanges.
            # Keep the right edge just inboard of the HSI flange.
            first,last = -245.,-120.
        self.gauge('AOA', first, LOW_ROW, 127)
        self.gauge('Standby', (first+last)/2, LOW_ROW)
        self.gauge('VSI', last, LOW_ROW, -87)
        if self.installed:
            from . import f2_gauges
            kind,_,x,z,_,od = f2_gauges.cases(0)[0]
            self.gauge(kind, x, z, od=od)
        else:
            self.gauge('Trim', INNER, -131, -79, od=37.5)
        self.gauge('Clock', 150 if self.installed else 136, -147 if self.installed else -144, 54, -61)
        self.gauge('RWR', 159 if self.installed else 141, MAIN_ROW, primary=True)
        self.gauge('Accel', 147 if self.installed else 131, LOW_ROW, -46, -101)

        if self.installed:
            f2_gauges.install(self, 0)
        else:
            self.standalone_engines()
        self.intake_doors()

    def standalone_engines(self):
        """P-08 retains the original 2¼-inch inventory."""
        for i, side in enumerate(('_L', '_R')):
            x = 237 + 60*i
            self.gauge('Hydraulic', x, -142.5, 116+i*4, side=side, od=37.5)
            self.gauge('RPM', x, -192, 3+i*2, side=side, od=57)
            self.gauge('EGT', x, -250, 89-i*3, side=side, od=57)
            self.gauge('Nozzle', x, -308, 10+i*4, side=side, od=57)
        self.gauge('FuelFlow', 237, -366, 33, 60, od=57)
        self.gauge('FuelQty', 297, -366, 72, 58, od=57)
        self.gauge('Oil', 357, -308, 169, 191, od=57)
        self.gauge('Cabin', 357, -366, -60, od=57)
        # Put the screw centres on the diagonals, between the round bezels.
        for z,xs in ((-169,(207,267,327)),(-221,(207,267,327)),
                     (-279,(207,267,327,387)),(-337,(207,267,327,387)),
                     (-392,(207,267,327,387))):
            for x in xs:
                self.screw(x,z,0,3.1)

        p = self.fixed
        p.block(267,-143,19,41,0,4.6,'flat',3)
        p.block(267,-123,30,7,0,4.5,'flat',2)
        for x,word in ((262.5,'UTILITY'),(271.5,'FLTCONT')):
            self.label(p,'|'.join(word),x,-143,7,38,4.7,3.6)
        self.screw(267,-122,4.6,2.1)

    def intake_doors(self):
        p = self.part('AuxIntakeDoors')
        x = 356
        p.block(x,-235,38,80,0,5.5,'flat',6,1)
        self.label(p,'AUX|INTAKE|DOORS',x,-222,29,24,5.6,4.1)
        p.disc(x,-248,10,5.4,6.9,'oxide')
        if self.installed:
            from .annunciators import aux
            aux(self,x,-248)
        else:
            drum = Tile(15, 15, 9)
            drum.rgb[(drum.x-drum.z) % 4 < 1.9] = INK
            self.tiles['drum'] = drum
            p.graphic(drum,x,-248,16,16,6.95,24)
        for dx,z in ((-11,-202),(11,-268)):
            self.screw(x+dx,z,5.5,2.2)

    def left_hardware(self, rear=False):
        p = self.fixed
        cx,cz = (37,-133) if rear else ((-217,-140) if self.installed else (OUTER,-138))
        p.block(cx,cz,51,23,0,.8,'flat',3)
        self.label(p,'RADIO CALL',cx,cz+4,39,7,.86,3.4)
        self.label(p,'00306',cx,cz-5,34,8,.86,4.1)
        for x in (cx-22,cx+22):
            self.screw(x,cz,.8,2)
        if rear:
            return self.chute_and_hook(rear=True)
        x = -78.8 if self.installed else -85.
        p.block(x, -195, 16, 40, 0, 4, 'flat', 2)
        if self.installed:
            p.wheel(x,-184,[(6.1,4),(6.1,6.6),(5.8,6.94),(5.19,6.94),(5.19,4)],
                    'oxide',16,False)
        else:
            p.disc(x, -184, 6.1, 4, 6, 'oxide')
        erect = self.button('adi_fast_erect_btn', (x,-184,6), 2.2)
        erect.disc(x, -184, 4.8, 6.56 if self.installed else 6, 11, 'knob')
        for offset, word in ((-3, 'FAST'), (3, 'ERECT')):
            self.label(p, '|'.join(word), x+offset, -202, 5, 21, 4.1, 2.9)

        self.chute_and_hook()

    def chute_and_hook(self,rear=False):
        if self.installed:
            from .f2_emergency import chute, arresting
            chute(self,rear)
            arresting(self,rear)
            return
        p = self.fixed
        x, z, angle = -302, -213, -27
        p.wheel(x, z, [(16, 0), (16, 3), (14, 9), (11, 12)], 'grip')
        p.disc(x, z, 9, 12, 15, 'oxide')
        handle = self.control('drag_chute_handle', (x, z, 15), 'momentary', 'canopy_latch_heavy',
                              name='DragChute_T_Handle', travel=-12.)
        # At the 12 mm out-stop 2.5 mm of shaft remains in the collet.
        handle.disc(x, z, 5, .5 if self.installed else 8, 40, 'steel')
        handle.wheel(x, z, [(7, 31), (9, 37), (12, 42)], 'ivory', 20)
        handle.block(x, z, 91, 18, 39, 52, 'white', 7, 2, angle)
        for sign, word in ((-1, 'DRAG'), (1, 'CHUTE')):
            u, v = rotate(26*sign, 0, angle)
            self.label(handle, word, x+u, z+v, 27, 10, 52.09, 5.1, INK, BLACK, angle)
        handle.wheel(x, z, [(10, 51), (9, 54), (6, 57), (3, 58)], 'ivory', 24)

        x, z = (F2_FLAP_CENTER[0],-356) if rear else (HOOK_LEFT+11,MAIN_ROW)
        p = self.part('HookGuard')
        p.block(x, z-4, 22, 69, 0, 5, 'flat', 2)
        for dz in (-34, 25):
            self.screw(x, z+dz, 5, 2.4)
        for sign in (-1, 1):
            p.block(x, z+sign*11, 21, 4, 5, 19, 'rim', 1.3)
            p.block(x, z+sign*11, 18, 1.1, 18.95, 19.35, 'steel', .25)
        if self.installed:
            p.wheel(x,z,[(9,5),(9,10),(8.77,10.29),(7.95,10.29),(7.95,5)],'oxide',24,False)
        else:
            p.disc(x, z, 9, 5, 10, 'oxide')
        btn = self.button('arresting_hook_btn', (x, z, 9), 4., 'ArrestingHook_Plunger')
        btn.wheel(x, z, [(7.5, 9.27 if self.installed else -1), (7.5, 14),
                         (6.3, 15.5), (4.5, 16)], 'red', 24)
        if self.installed:
            from .annunciators import lens
            mat = self.m['arresting_hook_btn'] = self.m['amber'].copy()
            mat.name = 'Hook warning pushlight'
            btn.wheel(x,z,[(4.4,15.96),(4.36,16.27),(3.55,16.7)],
                      'arresting_hook_btn',16,'front')
            lens(self,btn,'yellow',printed=False)
        if self.installed:
            self.label(p, 'HOOK|PUSH', x, z-26.64, 18.4, 10, 5.08, 3.42)
        else:
            self.label(p, 'HOOK|PUSH', x, z-23, 19, 15, 5.08, 4.1)

    def annunciators(self):
        if self.installed:
            from .annunciators import fire,frame,master,lens
            for x in (F2_SCOPE_X-90,F2_SCOPE_X+87):
                fire(self,x,-280,False)
            master(self,194,LOW_ROW,False)
        for sign, side in (() if self.installed else ((-1, 'L'), (1, 'R'))):
            x = X_CENTER + sign*(SCOPE_HALF_WIDTH+11)
            cid = 'fire_warning_' + side.lower() + '_lamp'
            p = self.lamp(cid, (x, -280, 0), 'red', 'FireBar_' + side)
            p.block(x, -280, 15, 65, 0, 7, 'knob', 1.5)
            p.block(x, -280, 12, 61, 7, 9, cid, 1.2)
            self.label(p, 'F|I|R|E', x, -280, 11, 59, 9.1, 6, (88, 26, 21), (206, 144, 120))

        if not self.installed:
            p = self.button('master_caution_btn', (176, LOW_ROW, 0), 2.2, 'MasterCaution')
            p.block(176, LOW_ROW, 16, 60, 0, 6, 'grip')
            self.label(p, 'C|A|U|T|I|O|N', 176, LOW_ROW, 12, 55, 6.1, 4.6, BLACK, GOLD)
        p = self.part('E3_Annunciators')
        rise = 5 if self.installed else 0
        bias = 9 if self.installed else 0
        plate = build_mil_dtl_7788_lightplate(
            'E3_LampCarrier', 124, 49, location_m=xyz(132+bias, -211+rise, 1.6),
            rot_deg=(90, 0, 0), parent=self.root)
        plate.data.transform(plate.rotation_euler.to_matrix().to_4x4())
        plate.rotation_euler = (0, 0, 0)
        depth = max(v.co.y * -1000 for v in plate.data.vertices) + 1.6
        # Keep the approved legends. The fourth lower cap is printed ACT/PWR.
        rows = [(('MODE', 'mode'), ('SEARCH', 'search'), ('HANDOFF', 'handoff'),
                 ('LAUNCH', 'launch'), ('ALTITUDE', 'low_alt')),
                (('T', 't'), ('SYS TEST', 'sys_test'), ('UNK', 'unknown'),
                 ('ACT/PWR', 'sep'), ('POWER', 'pwr'))]
        for row, words in enumerate(rows):
            z = -200.5-row*21+rise
            for col, (word, key) in enumerate(words):
                x = 86+bias+col*18.2
                if self.installed:
                    frame(p,x,z,18,18.72,depth,3.15,.36,.94,'oxide')
                else:
                    p.block(x, z, 17.9, 18.4, depth-.1, depth+3, 'oxide', .9)
                cap = self.button('rwr_'+key+'_btn', (x, z, depth+3), .8)
                cap.block(x, z, 16.8, 17, depth+3, depth+4, 'knob', .8)
                if self.installed and key=='unknown':
                    from .annunciators import ship
                    ship(self,cap,x,z,depth+4.1)
                else:
                    self.label(cap, word, x, z, 16, 13, depth+4.1, min(2.65, 16/len(word)), BLACK, INK)
                if self.installed:
                    lens(self,cap,'red' if key=='launch' else 'white')
            word = ('AUDIO', 'DIM')[row]
            self.knob('rwr_'+word.lower()+'_knob', 178+bias, z-2, depth, 6.2, 12, 'knob', True)
            self.label(p, word, 178+bias, z+7, 14, 4.4, depth+.1, 2.5)
        for x in (74+bias, 190+bias):
            for z in (-194, -228):
                self.screw(x, z+rise, depth, 2.1)

    def scope(self, x=X_CENTER, z=BOTTOM+78, *, face=39):
        if self.installed:
            from .annunciators import radar
            return radar(self,x,z,face,rear=face<39)
        p = self.part('RadarScope_APQ159', (x, z, 0))
        p.block(x, z, 146, 145, 0, face-11, 'flat', 10, 2)
        p.block(x, z, 2*SCOPE_HALF_WIDTH, 150, face-11, face-4, 'rim', 8, 1.6)
        p.block(x, z, 149, 148, face-4, face, 'grip', 12, 1.3)
        t = self.tiles.setdefault('Scope', face_art('Scope', True))
        p.graphic(t, x, z, 118, 118, face+.2, 64)
        p.wheel(x, z, [(62, face), (62, face+4), (61, face+5), (58, face+5), (57.9, face+.1)],
                'oxide', 56, False)
        # Cross-section returns down the inside of the hood. A sloping lip
        # adds shade at the crown without covering the bottom bezel legends.
        rings = []
        for r, depth, slope in [(61, 2, 0), (62, 6, 0), (60, 17, 4),
                                (61, 34, 13), (63, 39, 14), (62, 43, 14),
                                (58, 43, 14), (57, 39, 14), (56, 14, 3), (58, 3, 0)]:
            rings.append([xyz(x+r*cos(a), z+r*sin(a), face+depth+slope*sin(a))
                          for a in (tau*i/28 for i in range(28))])
        loft_station_profiles('E3_RubberHood', rings, cap_ends=False, subd_levels=0,
                              parent=self.root, material=self.m['rubber'])
        self.label(p, 'RADAR', x, z+67, 27, 7, face+.12, 3.7)
        for dx, dz, word, tx, tz in [(-66, 42, 'PITCH', -56, 53), (-43, 65, 'SCALE', -26, 67),
                                     (-66, -43, 'CURSOR', -56, -53), (66, -43, 'BRIGHT', 56, -53),
                                     (-43, -65, 'VIDEO', -25, -67), (43, -65, 'PER', 25, -67)]:
            key = 'pers' if word == 'PER' else word.lower()
            self.knob('radar_'+key+'_knob', x+dx, z+dz, face, 7.25, 16, 'ivory')
            self.label(p, word, x+tx, z+tz, 19, 5, face+.12, 2.85)
        for dx, dz in ((-59, 59), (59, 59), (-68, 20), (68, 20), (-68, -20), (68, -20)):
            self.screw(x+dx, z+dz, face, 3.1)

    def upper_housing(self):
        cx = X_CENTER
        p = self.part('E3_UpperHousing', (cx, -149.5, 0))
        if self.installed:
            p.extras['ocs_light_group'] = 'sight'
        p.block(cx, -149.5, 134, 89, 0, 57, 'flat', 6, 2)
        p.block(cx, -149.5, 136, 89, 56, 69, 'grip', 4, 1.5)
        for dx in (-60, 60):
            for z in (-114, -185):
                self.screw(cx+dx, z, 69, 3.4)
        # ASG-31. The operating index is on the round skirt (owner_09).
        x, z = cx-37, -157
        selector = self.knob('sight_mode_selector', x, z, 69, KNOB['pointer_bar_2p_skirt_diameter_mm']/2,
                             KNOB['knob_height_mm'], name='SightMode_Dial', span=120.,
                             stops='0.0,0.25,0.5,0.75,1.0')
        if self.installed:
            # Clockwise 120 degree selector. The pointer is modelled at OFF.
            selector.extras.update(ocs_rest=0.,ocs_pointer_deg=-60.,
                                   ocs_stops_deg='-60,-30,0,30,60',
                                   ocs_legend='OFF,MSL,A/A1,A/A2,MAN')
            for i,word in enumerate(('OFF','MSL','A/A1','A/A2','MAN')):
                a = -60+30*i
                u,v = radial(a,23.6)
                self.label(p,word,x+u,z+v,len(word)*2.86,5.5,69.12,2.94)
                u,v = radial(a,17.6)
                p.block(x+u,z+v,.94,2.53,69,69.13,'ivory',.28,.04,a,mounted=True)
        else:
            selector.block(x-2, z, 24, 7, 84, 88, 'rim', 2, 1)
            selector.block(x-10, z, 7, 1.6, 88, 88.3, 'ivory', .4)
            for a, word in [(-90, 'OFF'), (-55, 'MSL'), (-13, 'A/A1'), (34, 'A/A2'), (77, 'MAN')]:
                u, v = radial(a, 23)
                self.label(p, word, x+u, z+v, 14, 6, 69.12, 3.35)
        self.label(p, 'MODE', x, -182 if self.installed else -177, 23, 7, 69.12, 4.1)
        self.knob('sight_reticle_int_knob', cx, -158, 69, 8.7, 14, 'knob', True, name='E3_RetIntKnob')
        self.label(p, 'RET INT', cx, -182 if self.installed else -177, 32, 8, 69.12, 3.9)
        p.block(cx, -119, 46, 18, 69, 72, 'rim', 2)
        p.block(cx, -119, 36, 10, 72, 73, 'shadow', 3)
        p.block(cx, -119, 33, 7.5, 73, 74, 'ivory', 3)
        for dx in (-4, 4):
            p.block(cx+dx, -119, .9, 7.5, 74, 74.2, 'oxide', .2,
                    mounted=self.installed)
        p.disc(cx, -119, 2.6, 74, 74.6, 'rim', 16)
        depress = self.knob('sight_reticle_depr_knob', cx+42, -141, 69, 8.5, 14, 'knob',
                            not self.installed,stops='0.0,0.25,0.5,0.75,1.0')
        self.label(p, 'RET|DEPR', cx+42, -168 if self.installed else -161, 22, 14, 69.12, 4.1)
        p.block(cx+42, -118, 26, 13, 69, 71, 'rim', 1)
        if self.installed:
            from .instruments import counter,signal
            depress.extras.update(ocs_input='reticle_mils',ocs_input_values='0,25,50,75,100',
                                  ocs_rest=0.,ocs_shape_rest=0.)
            counter(self,'Reticle',signal('reticle_mils',0,999,0),cx+42,-118,71.12,
                    6.85,9.5,[100,10,1],group='sight')
        else:
            for dx in (-7, 0, 7):
                self.label(p, '0', cx+42+dx, -118, 6.6, 9.5, 71.12, 5.3)

        strip = self.part('E3_LowerStrip', (cx, -216.25, 0))
        if self.installed:
            strip.extras['ocs_light_group'] = 'sight'
        strip.block(cx, -216.25, 136, 43.5, 0, 62, 'knob', 3)
        strip.block(cx, -204, 134, 18, 62, 67, 'rim', 2)
        for dx, word, cid in ((-45, 'PNL LT', 'panel_light_knob'), (45, '1-BIT-2', 'panel_bit_test_sw')):
            if self.installed and cid=='panel_bit_test_sw':
                # BIT is a spring-centred bat. PNL LT is a push-on, push-off.
                x,z = cx+dx,-225
                sw = SPECS['switches_mil_s_3950']['ms24523_bat_toggle']
                r = sw['hex_nut_across_flats_mm']/sqrt(3)
                strip.wheel(x,z,[(r,62),(r,63.56),(r-.56,64)],'oxide',6,'front')
                strip.wheel(x,z,[(5.95,64),(5.95,64.88),(5.62,65.03),(5.95,65.19),
                                  (5.95,65.89),(5.56,66.2),(3.1,66.2),(3.1,64.2)],
                            'steel',16,False)
                bat = self.control(cid,(x,z,66.2),'toggle_3pos','bat_toggle_snap',
                                   axis='x',span=2*sw['throw_half_angle_deg'],stops='0.0,0.5,1.0')
                bat.wheel(x,z,[(1.8,65.4),(2.78,80.5),(3.05,82.2),(1.89,83.46)],'steel',10)
                bat.extras.update(ocs_spring_rest=.5,ocs_legend='1,BIT,2')
            elif self.installed:
                x,z = cx+dx,-225
                strip.wheel(x,z,[(7.35,62),(7.35,64.5),(6.71,65.2),(5.41,65.2),
                                 (5.41,62.2)],'oxide',16,False)
                cap = self.button('sight_panel_light_btn',(x,z,64.1),1.65)
                cap.wheel(x,z,[(5.07,64.1),(5.07,69.6),(4.47,70.1)],'knob',16)
                cap.extras.update(ocs_legend='PUSH ON / OFF')
            else:
                self.knob(cid, cx+dx, -225, 62, 7.6, 15)
            self.label(strip, word, cx+dx, -205, 30, 9, 67.12, 3.6, (73, 68, 56))
        for dx in (-23, 0, 23):
            self.screw(cx+dx, -225, 62, 2.5)
        self.camera_bridge(cx)

    def camera_bridge(self, cx):
        # Horizontal rounded profiles, wound clockwise viewed in X/depth.
        # Turn the cast lip down into an actual recessed cassette pocket.
        p = self.part('E3_CameraBridge', (cx, LIP+26, 0))

        def profile(w, depth, r, d, height):
            return p.points((cx+sx*(w/2-r)+r*cos(a), LIP+height, d+sd*(depth/2-r)+r*sin(a))
                            for i, (sx, sd) in enumerate(((1, -1), (-1, -1), (-1, 1), (1, 1)))
                            for a in (-radians(i*90+j*22.5) for j in range(5)))

        if self.installed:
            from .f2_camera import housing
            return housing(self,cx,p,profile)
        ring = profile(228, 80, 9, 39, 0)
        p.face(ring[::-1], 'grip')
        for w, depth, r, d, height, mat in (
                (234, 86, 12, 39, 3, 'rim'), (234, 86, 12, 39, 48, 'grip'),
                (232, 84, 11, 39, 51, 'rim'), (228, 80, 9, 39, 52, 'rim'),
                (112, 23, 10, 57, 52, 'grip'), (109, 20, 9, 57, 50, 'rim'),
                (109, 20, 9, 57, 42, 'shadow')):
            nxt = profile(w, depth, r, d, height)
            p.bridge(ring, nxt, mat)
            ring = nxt
        p.face(ring, 'shadow')
        # A rolled slot returns into the dark bed below the slotted cam.
        rim = None
        for w,h,d in ((42,17,81.95),(41,16,83.5),(38,13,83.5),(37,12,82.2)):
            edge = p.points((cx+x,-79+z,d) for x,z in rounded(w,h,h*.46))
            if rim is not None:
                p.bridge(rim,edge,'oxide')
            rim = edge
        p.face(rim,'shadow')
        p.solid([(cx+u,-79+v) for u,v in ((52,-7),(96,-7),(96,7),(52,7))],
                81.95,82.45,'oxide')
        self.label(p, 'NO FILM', cx+74, -79, 40, 11, 82.51, 4.2, BLACK, ORANGE)
        self.label(p, 'LOAD|LOCK', cx-38, -79, 24, 16, 82.12, 3.8)
        for dx in (-101, 101):
            self.screw(cx+dx, -79, 82, 3.3)

        c = self.part('SightCamera_Casing', (cx, -79, 0))
        # Forward is +Y (decreasing drawing depth). Only the machined cap
        # and a slotted fastener are visible on the pilot side.
        c.wheel(cx, -79, [(11, -62), (14, -59), (14, -48), (16, -44), (16, -4)], 'flat', 28)
        c.disc(cx, -79, 8, -62.4, -62, 'lens')
        c.wheel(cx, -79, [(5.85,82.15),(5.85,84.4),(5.25,85.1)], 'steel',24,caps='front')
        c.block(cx,-79,1.4,8.2,85,85.18,'shadow',.28,.07,18,mounted=True)

    def glass(self):
        x, z, d = X_CENTER, GLASS_FOOT, 19
        half, height, slope = 73, 110, tan(radians(40))
        base = self.part('CollimatorBase')
        base.block(x, z-1, 169, 2, 1, 56.9 if self.installed else 39,
                   'oxide', .9,.38 if self.installed else .65)
        # The display UVs use projected height. The laminated edge and both
        # shoes follow the same inclined plane, including the rounded crown.
        p = self.part('OpticalSight_CombinerGlass', (x, z, d))
        contour = [(-half, 0), (half, 0)] + [
            (half*i/20, height-24*(i/20)**2) for i in range(20, -21, -1)]
        a, b = [p.points((x+u, z+v, d+slope*v+dd) for u, v in contour) for dd in (-2, 2)]
        p.face(b, 'hud', uv=(None, [(.5+u/(2*half), v/height) for u, v in contour]))
        if self.installed:
            # Seat the open heel on the continuous metal bed. The two
            # edges share the footprint without coating the bed twice.
            for i in range(len(a)):
                if i != 1:
                    p.face([a[i-1], a[i], b[i], b[i-1]], 'edge')
            from .f2_combiner import supports
            return supports(self,base,x,z,d,slope)
        p.bridge(a, b, 'edge')
        for sign, side in ((-1, 'L'), (1, 'R')):
            sx = x+sign*(half+5)
            bracket = self.part('CombinerClip_' + side, (sx, z, d))
            bracket.block(sx, z+23, 8.8, 46, d-7, d+7, 'knob', 2)
            bracket.block(sx, z+19, 7, 35, d+7, d+9, 'rim', 1)
            bracket.verts = [(u, y-slope*v, v) for u, y, v in bracket.verts]
            for h in (7, 31):
                self.screw(sx, z+h, d+slope*h+9, 2.2)

        ix, iz = x-98, z+35
        base.block(ix, z, 18, 4, 8, 34, 'rim', 1)
        self.indexer(ix, iz)

    def indexer(self, ix, iz):
        if self.installed:
            from .annunciators import indexer
            return indexer(self,ix,iz)
        p = self.part('AOA_Indexer', (ix, iz, 0))
        n = 24
        p.block(ix, iz, 21, 66, 8, 38, 'grip', 4)
        for offset, state, color in ((18, 'slow', 'green'), (0, 'onspeed', 'amber'), (-18, 'fast', 'red')):
            h = iz+offset
            # A rolled black bezel returns into a recessed, stepped reflector.
            p.wheel(ix,h,[(8.5,37.9),(8.5,41.1),(7.9,41.7),(7.15,41.7),
                           (7,40.7),(7,40.25)],'knob',n,False)
            p.wheel(ix,h,[(7,40.25),(6.5,40.2),(5.95,39.15)],'oxide',n,False)
            mask = p.wheel(ix,h,[(5.95,39.15),(5.95,39.22)],'shadow',n,False)
            p.face(mask,'shadow')
            cid = 'aoa_'+state+'_lamp'
            lamp = self.lamp(cid, (ix,h,39.28), color, 'AOA_'+state.title())
            shader = self.m[cid].node_tree.nodes['Principled BSDF'].inputs
            shader['Emission Color'].default_value = shader['Base Color'].default_value
            shader['Emission Strength'].default_value = .22
            if offset:
                s = 1 if offset>0 else -1
                lamp.face(lamp.points((ix+x,h+s*z,39.29) for x,z in
                    [(-4.9,2.95),(-2.7,2.95),(0,-.85),(2.7,2.95),(4.9,2.95),
                     (0,-4.35)][::-s]),cid)
            else:
                lamp.wheel(ix,h,[(4.7,39.29),(2.75,39.29)],cid,24,False)
            tint = 'Filter_'+color
            self.m.setdefault(tint,enamel('AOA dome '+color,
                {'green':(.025,.34,.10),'amber':(.65,.28,.008),'red':(.57,.015,.008)}[color],.115,.06,.27))
            apex = p.wheel(ix,h,[(7,40.45),(6.65,41.7),(4.3,42.42)],tint,n,False)
            p.face(apex,tint,True)
        for h in (iz-28, iz+28):
            self.screw(ix, h, 38, 1.6)


def batch_static(root):
    """Join only fixed parts, keeping printed inserts in a separate UV batch."""
    keep = {'E3_MainPanelCasting', 'E3_RubberHood', 'E3_LampCarrier', 'AOA_Indexer',
            'OpticalSight_CombinerGlass', 'RadarScope_APQ159'}
    fixed = [obj for obj in root.children if obj.type == 'MESH' and obj.name not in keep
             and not obj.name.startswith('Needle_') and 'ocs_control_id' not in obj]
    inserts = [child for obj in fixed for child in obj.children]
    assert all(obj.name.endswith('_Insert') and 'ocs_control_id' not in obj for obj in inserts)
    bpy.context.view_layer.update()
    # Join inserts before removing their individual parents. The fastener
    # mesh and its print are already in the assembly's coordinate frame.
    anchor, = (obj for obj in fixed if obj.name == 'E3_Fasteners')
    artwork, = anchor.children
    artwork.parent = root
    for active, group, name in ((artwork, inserts, 'E3_StaticArtwork'),
                                (anchor, fixed, 'E3_StaticHardware')):
        with bpy.context.temp_override(active_object=active, selected_editable_objects=group):
            if bpy.ops.object.join() != {'FINISHED'}:
                raise RuntimeError(f'Could not batch {name}')
        active.name = name


def build_front_main_panel(parent=None, *, batch=True, repeater=None):
    """Return an assembly root in the design-eye frame for standalone or P-11 builds."""
    root = bpy.data.objects.new('F5E_FrontMainPanel', None)
    bpy.context.collection.objects.link(root)
    root.parent = parent
    root.location = (DESIGN_EYE_FRONT_M[0], MAIN_PANEL_Y_M, DESIGN_EYE_FRONT_M[2])
    materials = finishes()
    if repeater:
        from .hardware_finish import get
        materials['machined']=get()
    backplate(root, materials, installed=bool(repeater))
    panel = Panel(root, materials, installed=bool(repeater))
    panel.instruments()
    panel.left_hardware()
    panel.annunciators()
    panel.scope(F2_SCOPE_X if repeater else X_CENTER)
    panel.upper_housing()
    panel.glass()
    # The standby compass belongs to the separate windscreen bow.
    if repeater:
        repeater(panel)
    atlas(panel.tiles, materials['print'])
    if repeater:
        # Screws, camera scales and similar inscriptions are paint over
        # metal. They share atlas space with edge-lit charts but no lamps.
        glaze=materials['passive']=materials['print'].copy()
        glaze.name='F-2 mechanical inscriptions'
        glaze['ocs_passive']=1
        panel.repeater.m['passive']=glaze
        # The two end windows are the only parts of the camera reflecting
        # an entrance pupil. Keep the etched index and the bore separate.
        cell=materials['camera_cell']=glaze.copy()
        cell.name='KB-26A optical cell'
        cell['ocs_aperture_id']='sight_camera_f_stop'
        tips=materials['miniature']=materials['ivory'].copy()
        tips.name='F-2 flight miniature'
        tips['ocs_light_group']='flight'
        panel.repeater.m['miniature']=tips
        passive={panel.tiles['stud'],panel.tiles['indexer slot']}
        for desk in (panel,panel.repeater):
            for piece in desk.parts:
                for face,(tile,_) in piece.maps.items():
                    if tile in passive:
                        assert piece.mats[face]=='print'
                        piece.mats[face]='passive'
        from .annunciators import finish_lenses
        finish_lenses(panel)
        finish_lenses(panel.repeater)
        repeater(panel, emit=True)
        materials.update((key,mat) for key,mat in panel.repeater.m.items()
                         if key.startswith('art_'))
    for part in panel.parts:
        obj = part.emit(root, materials)
        if part in panel.bindings:
            binding, travel, lens = panel.bindings[part]
            stamp_ocs_control_extras(obj, seat_id=0, **binding)
            if panel.installed and binding['control_id']=='stby_adi_cage_knob':
                from .instrument_mounts import cage
                cage(obj)
            if travel is not None:
                obj['ocs_travel_mm'] = travel
            if panel.installed and binding['control_id']=='sight_panel_light_btn':
                from .avionics import shaft_compatibility
                shaft_compatibility(obj,'panel_light_knob','rotary','y',270,'rotary_smooth',
                                    'Sight panel push-on/off command')
            if lens:
                obj['ocs_lens_material'] = lens
    if repeater:
        from .f2_emergency import rig_chute
        rig_chute(root)
        rig_chute(panel.repeater.root)
    if batch:
        batch_static(root)
    return root
