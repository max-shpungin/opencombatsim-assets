"""Build the P-02 cockpit study with Blender in factory-startup background mode.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Run from the project root with one thread for reproducible tangent rounding:
blender -b --factory-startup --python-exit-code 1 -t 1 -P prototypes/p02_f5e_gear_flap_panel/generate_f5e_gear_flap_panel.py
The design eye is the origin. Dimensions below are millimetres unless marked.
"""
from math import atan2, cos, hypot, pi, radians, sin, sqrt, tau
from pathlib import Path
import json
import struct
import sys
import tomllib

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1] / "tools"
sys.dont_write_bytecode = True
sys.path.insert(0, str(TOOLS / "blender"))
from ocs_loft.subd_cage import loft_station_profiles
from ocs_mil_std import ASSET_COPYRIGHT, load_mil_std_specs
from ocs_mil_std.controls import (
    build_ms25041_ptt_lamp, build_ms25165_gear_wheel_knob, stamp_ocs_control_extras,
)
from ocs_mil_std.panels import (
    build_mil_dtl_7788_lightplate, make_ams_std_595_material, ms25212_panel_dimensions_mm,
)
from ocs_mil_std.pbr_bake import (
    heightfield_to_opengl_normal_rgb8, pack_orm_rgb8, verify_normal_concavity, write_rgb8_png,
)
from ocs_mil_std.typography import draw_diagonal_hazard_field, draw_ms33558_text

CARD = TOOLS / "proto/ref_specs/f5e_e3_gear_flap_quadrant/SPEC_SHEET.toml"
SPEC = tomllib.loads(CARD.read_text(encoding="utf-8"))
CONTROLS = {c["id"]: c for c in SPEC["controls"]}
STD = load_mil_std_specs()
PLATE = STD["panels_dzus_ms25212"]["mil_dtl_7788_type_iii_lightplate"]
DIMS = STD["typography_ms33558"]["standard_sizes_mm"]
SURFACES = STD["finishes_ams_std_595"]["finishes"]
SCRATCH = HERE / "_renders" / "p02_bake"
MM = 0.001
TOP = Matrix.Identity(3)
FRONT = Matrix.Rotation(pi / 2, 3, "X")  # local u,v,n -> right, up, aft
SIDE = Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0)))  # forward, up, right
ZERO = (0, 0, 0)


def finish(key):
    return np.array(list(bytes.fromhex(SURFACES[key]["srgb_hex"][1:])), dtype=np.float32)


WHITE = finish("FS_37875_INSIGNIA_WHITE")
BLACK = finish("FS_37038_INSIGNIA_FLAT_BLACK")
LIGHT = finish("FS_36440_LIGHT_AIRCRAFT_GRAY_CAST_ALUMINUM")
YELLOW = finish("FS_13538_ORANGE_YELLOW")
RNG = np.random.default_rng(528)
SIZE = 2048
ATLAS = np.empty((3, SIZE, SIZE, 3), dtype=np.uint8)
ATLAS[0] = BLACK
ATLAS[1] = (255, 120, 5)
ATLAS[2] = (128, 128, 255)


class Tile:
    """Independent physical texel density and local origin for each atlas island."""

    def __init__(self, left, top, width, height, density, color=BLACK, rough=.48, metal=.02):
        self.cx, self.cy = left + width / 2, top + height / 2
        self.density = density
        self.width, self.height = width / density, height / density
        self.dest = ATLAS[:, top:top + height, left:left + width]
        x = (np.arange(width, dtype=np.float32) + .5 - width / 2) / density
        z = (height / 2 - np.arange(height, dtype=np.float32) - .5) / density
        self.x, self.z = np.meshgrid(x, z)
        self.mask = np.zeros_like(self.x)
        self.color = np.full((*self.x.shape, 3), color, dtype=np.float32)
        self.ao = np.ones_like(self.x)
        self.relief = np.zeros_like(self.x)
        self.roughness, self.metal = rough, metal

    def uv(self, u, v):
        return ((self.cx + self.density * u) / SIZE, 1 - (self.cy - self.density * v) / SIZE)

    def legend(self, text, x, z, h=DIMS["switch_position_cap_mm"], pitch=.96):
        draw_ms33558_text(self.mask, self.x, self.z, text, x, z, h,
                          self.density, self.width, self.height, pitch)

    def stripe(self, x, z, w, h, period, color):
        field = np.zeros_like(self.x)
        draw_diagonal_hazard_field(field, self.x, self.z, x, z, w/2, h/2, period, self.density)
        self.color += (color - self.color) * field[..., None]

    def relief_cut(self, distance, depth=.27, bevel=.45):
        f = np.clip(.5 - distance / bevel, 0, 1)
        self.relief -= depth * f
        self.ao *= 1 - .48 * f

    def seat(self, u, v, r):
        d = np.hypot(self.x - u, self.z - v) - r
        self.ao *= 1 - .65 * np.exp(-np.maximum(d, 0) / 1.4)
        self.relief_cut(abs(d - .5) - .29, .21, .38)

    def bake(self, ink=WHITE, grain=1):
        self.color += (ink - self.color) * self.mask[..., None]
        # The white core remains visible at the floor of each milled legend.
        self.relief -= .15 * self.mask
        self.ao *= 1 - .08 * self.mask
        noise = RNG.standard_normal(self.x.shape, dtype=np.float32) * grain
        # Sparse fine-scale variation keeps flat areas compressible at 2k.
        dust = np.where(abs(noise) > 1.35, np.sign(noise), 0).astype(np.float32)
        self.dest[0] = np.clip(np.rint(self.color + 3 * dust[..., None]), 0, 255)
        self.dest[1] = pack_orm_rgb8(self.ao, self.roughness + dust * .032,
                                     self.metal * (1 - self.mask))
        self.dest[2] = heightfield_to_opengl_normal_rgb8(self.relief + dust * .003, self.density)
        del self.x, self.z, self.relief, self.color, self.mask, self.ao


def bake_plates():
    verify_normal_concavity()
    gear = Tile(0, 0, 960, 1440, 10)
    gear.legend("LG UP", 0, 34, 3.97)
    gear.legend("DOWN", -20, -10, 3.18)
    gear.legend("WARNING", -27, -19)
    gear.legend("SILENCE", -27, -47)
    gear.legend("DOWNLOCK", 26, -10)
    gear.legend("OVERRIDE", 26, -15)
    gear.stripe(26, -33, 29, 30, 11.7, YELLOW)
    for u, v, radius in SEATS:
        gear.seat(u, v, radius)
    for u, v in STUDS:
        gear.seat(u, v, 4)
    # Round-ended slot border. Test the actual horizontal cut before export.
    dist = np.hypot(gear.x, np.maximum(abs(gear.z - 3) - 15, 0))
    gear.relief_cut(abs(dist - 9.1) - .54, .34, .54)
    gear.ao *= 1 - .65 * np.clip((9 - dist) / 2, 0, 1)
    gear.bake()
    line = gear.dest[2, :, int(gear.cx), 1]
    middle = round(gear.cy - (3 + 15 + 9.1) * gear.density)
    assert line[middle-8:middle].min() < 100 and line[middle:middle+8].max() > 155

    flap = Tile(0, 1440, 704, 608, 12.8)
    flap.legend("FLAPS", 10, 7.8, 3.97)
    for x, z in FLAP_BOLTS:
        flap.seat(x, z, 3.75)
    flap.bake()

    faces = Tile(704, 1440, 256, 608, 10)
    for j, text in enumerate(("UP", "FXD", "AUTO", "FULL", "")):
        if text:
            faces.legend(text, 0, (2-j)*12, (5.8, 4.6, 3.85, 3.85)[j])
        else:
            faces.stripe(0, -24, 21, 11.5, 5.2, WHITE)
    faces.bake(grain=.5)

    control = Tile(960, 0, 1024, 1152, 16, LIGHT, .46, .12)
    control.legend("SPEED", -4, 30.2, 2.38)
    control.legend("BRAKE", -4, 26.8, 2.38)
    control.legend("MIC", -5, 7.6, 2.38)
    control.legend("SIGHT", 19, -4.6, 2.05)
    control.legend("CAGE", 19, -7.5, 2.05)
    control.legend("AUTO", -15, -13.8, 2.38)
    control.legend("FXD", -5, -15.8, 2.38)
    control.legend("UP", 5, -14.2, 2.38)
    for j, ch in enumerate("FLAPS"):
        control.legend(ch, -5 + (j - 2) * 3.55, -22.9 + .47 * (j-2)**2, 2.38)
    for x, direction in ((-15, -1), (5, 1)):
        dz = (control.z + 17.4) * direction
        control.mask[(abs(dz) < 1.55) & (abs(control.x - x) < (1.55-dz)*.55)] = 1
    control.mask[np.hypot(control.x + 5, control.z + 19.1) < 1.15] = 1
    control.seat(12.5, 4, 5.6)
    # Local lacquer wear on the rim of the thumb track.
    d = np.hypot(np.maximum(abs(control.x + 5) - 9, 0), control.z + 3 + .29*(control.x+5))
    control.ao *= 1 - .27 * np.exp(-np.maximum(d - 4, 0) / 1.5)
    control.color[(abs(d-4.3) < .32) & (RNG.random(d.shape) < .7)] = (199, 198, 190)
    control.bake(ink=(28, 31, 34))

    gate = Tile(960, 1152, 640, 896, 8.5)
    gate.legend("FLAPS", -20, 32, 3.97)
    for x, z, word in ((6, 34, "EMER UP"), (-25, 17, "THUMB"), (-25, 12, "SW"),
                       (-26, -23, "FULL")):
        gate.legend(word, x, z, 2.94)
    for x, z in ((0, 26), (-25, 6), (-26, -29)):
        gate.mask[np.hypot(gate.x-x, gate.z-z) <= 1.75] = 1
    for u, v in GATE_SCREWS:
        gate.seat(u, v, 3.55)
    gate.bake()

    scale = Tile(1664, 1152, 256, 896, 6.4)
    for v, legend in ((-54, "OFF"), (-38, "IDLE"), (35, "MIL"), (53, "MAX")):
        scale.legend(legend, 1.5, v, 3.97)
        scale.mask[(abs(scale.z-v) < .54) & (abs(scale.x+9.1) < 1.65)] = 1
    scale.relief_cut(abs(scale.x+11.1)-.36)
    scale.bake()

    head = Tile(1920, 1152, 128, 128, 14, (112, 115, 115), .31, .72)
    head.relief_cut(np.minimum(np.maximum(abs(head.x)-.45, abs(head.z)-2.12),
                               np.maximum(abs(head.x)-2.12, abs(head.z)-.45)), .66, .48)
    head.ao *= np.clip(1 + head.relief, .25, 1)
    head.bake()
    bezel = Tile(1920, 1280, 128, 768, 24, (180, 174, 158), .33, .78)
    draw_ms33558_text(bezel.mask[::-1].T, bezel.z[::-1].T, -bezel.x[::-1].T,
                      "PRESS TO TEST", 0, 0, 1.36, 24, bezel.height, bezel.width, 1.02)
    bezel.bake(ink=(63, 63, 61))
    return gear, flap, faces, control, gate, scale, head, bezel


def shader(mat):
    return mat.node_tree.nodes.get("Principled BSDF")


def plain(name, rgb, rough, metal=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bs = shader(mat)
    bs.inputs["Base Color"].default_value = (*rgb, 1)
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metal
    return mat


def map_materials(materials, prefix, color, orm, normal):
    """One packed ORM resource for both glTF texture references."""
    group = bpy.data.node_groups.get("glTF Material Output")
    if group is None:
        group = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        group.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
        group.nodes.new("NodeGroupInput")
    for label, pixels in (("Color", color), ("ORM", orm), ("Normal", normal)):
        if pixels is None:
            continue
        path = write_rgb8_png(SCRATCH / f"{prefix}_{label}.png", pixels)
        image = bpy.data.images.load(str(path))
        image.colorspace_settings.name = "sRGB" if label == "Color" else "Non-Color"
        for mat in materials:
            tree = mat.node_tree
            bs = shader(mat)
            link, new = tree.links.new, tree.nodes.new
            tex = new("ShaderNodeTexImage")
            tex.image = image
            if label == "Color":
                link(tex.outputs[0], bs.inputs["Base Color"])
            elif label == "Normal":
                node = new("ShaderNodeNormalMap")
                link(tex.outputs[0], node.inputs["Color"])
                link(node.outputs[0], bs.inputs["Normal"])
            else:
                split = new("ShaderNodeSeparateColor")
                occlusion = new("ShaderNodeGroup")
                occlusion.node_tree = group
                link(tex.outputs[0], split.inputs[0])
                link(split.outputs[0], occlusion.inputs["Occlusion"])
                link(split.outputs[1], bs.inputs["Roughness"])
                link(split.outputs[2], bs.inputs["Metallic"])


def enamel(mat, prefix, roughness, metal):
    noise = RNG.standard_normal((256, 256), dtype=np.float32)
    orm = pack_orm_rgb8(np.ones_like(noise), roughness + noise * .035, metal + noise * .012)
    normal = heightfield_to_opengl_normal_rgb8(noise * .0055, 8)
    map_materials([mat], prefix, None, orm, normal)


def at(obj, parent, center):
    obj.parent = parent
    obj.location = Vector(center) * MM
    return obj


def pivot(name, parent, center):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    return at(obj, parent, center)


def control(key, parent, center, *, axis=None, throw=None):
    data = CONTROLS[key]
    obj = pivot(data.get("required_node_name", key), parent, center)
    if data["interactivity_tier"] == "interactive_bound":
        stamp_ocs_control_extras(obj, key, data["ocs_control_kind"], data["ocs_seat_id"],
                                 data.get("ocs_axis", axis), data.get("ocs_range_deg", throw),
                                 data.get("ocs_detents"))
    return obj


def project(obj, uv=None):
    """Planar metric UVs on stock surfaces. Custom projections use local mm."""
    mesh = obj.data
    layer = mesh.uv_layers.new(name="UVMap")
    for face in mesh.polygons:
        axis = max(range(3), key=lambda a: abs(face.normal[a]))
        for loop in face.loop_indices:
            point = mesh.vertices[mesh.loops[loop].vertex_index].co / MM
            coords = uv(face, point) if uv else None
            if coords is None:
                coords = (point[(axis+1)%3] / 32, point[(axis+2)%3] / 32)
            layer.data[loop].uv = coords
    return obj


def mesh_part(parent, name, center, verts, faces, mat, bevel=0, smooth=False, uv=None):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    points = [bm.verts.new(p) for p in verts]
    for indices in faces:
        face = bm.faces.new([points[i] for i in indices])
        face.smooth = smooth and len(indices) == 4
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    if bevel:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2,
                        affect="EDGES", clamp_overlap=True)
    bmesh.ops.scale(bm, vec=(MM, MM, MM), verts=list(bm.verts))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    at(obj, parent, center)
    return project(obj, uv)


def strip_faces(n, count, wrap=False):
    faces = []
    for k in range(count if wrap else count-1):
        a, b = k*n, ((k+1)%count)*n
        for i in range(n):
            j = (i+1)%n
            faces.append((a+i, a+j, b+j, b+i))
    if not wrap:
        faces += [list(reversed(range(n))), list(range((count-1)*n, count*n))]
    return faces


def plate(parent, name, center, outline, depth, mat, bevel=0, basis=TOP, tile=None, offset=(0, 0)):
    vertices = [basis @ Vector((u, v, z)) for z in (-depth/2, depth/2) for u, v in outline]
    def uv(face, p):
        if face.normal.dot(basis.col[2]) > .999:
            u, v, _ = basis.transposed() @ p
            return tile.uv(u + offset[0], v + offset[1])
        return None

    obj = mesh_part(parent, name, center, vertices, strip_faces(len(outline), 2),
                    mat, bevel, uv=uv if tile else None)
    if tile:
        obj.data.materials.append(INK)
        for face in obj.data.polygons:
            if face.normal.dot(basis.col[2]) > .999:
                face.material_index = 1
    return obj


def rect(w, h):
    return [(-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2)]


def block(parent, name, center, size, mat, bevel=0, basis=TOP):
    return plate(parent, name, center, rect(*size[:2]), size[2], mat, bevel, basis)


def turn(parent, name, center, profile, mat, basis=TOP, n=40, bore=False, tooth=0, tile=None):
    vertices = []
    for r, depth in profile:
        for i in range(n):
            radius = r - (i % 2) * tooth
            angle = tau * i / n
            vertices.append(basis @ Vector((radius*cos(angle), radius*sin(angle), depth)))
    def uv(face, p):
        u, v, _ = basis.transposed() @ p
        return tile.uv(u, v)
    obj = mesh_part(parent, name, center, vertices, strip_faces(n, len(profile), bore),
                    mat, smooth=not tooth, uv=uv if tile else None)
    return obj


def collar(parent, center, r, inner, h, mat, basis=TOP, n=32):
    b = min((r-inner)*.32, h*.3, .55)
    return turn(parent, "Turned lip", center, [(r-b, 0), (r, b), (r, h-b), (r-b, h),
                (inner+b, h), (inner, h-b), (inner, 0)], mat, basis, n, True)


def screw(parent, center, basis=TOP, angle=0, r=3.6):
    collar(parent, center, r+.58, r-.2, .5, DARK, basis)
    turn(parent, "Cross recess", center, [(r, .1), (r, .65), (r*.88, 1.15), (r*.68, 1.3)],
         INK, basis @ Matrix.Rotation(radians(angle), 3, "Z"), 24, tile=HEAD)


def loft(parent, name, rings, mat, levels=2):
    obj = loft_station_profiles(name, [[Vector(p)*MM for p in ring] for ring in rings],
                                material=mat, parent=parent, subd_levels=levels)
    return project(obj)

# Centres on the gear lightplate, viewed from the pilot's side.
SEATS = [(0, 53, 11.1), (-28, 37, 11.1), (28, 37, 11.1), (-27, -33, 9.7), (26, -33, 9.7)]
STUDS = [(-18, 61), (18, 61), (-18, -61), (18, -61)]
FLAP_BOLTS = [(-17, -4), (13, 16)]
GATE_SCREWS = [(-12, 6), (-18.5, -29)]


def lamp_bezel(parent, x, z):
    # Cylindrical unwrap with the seam at six o'clock. Use the long side
    # of the little atlas strip for the circumference of the labelled arc.
    vertices, faces = [], []
    for i in range(65):
        a = tau*(i/64-.5)
        for radius in (8.55,10.55):
            vertices.append((radius*sin(a), -8.04, radius*cos(a)))
        if i:
            k = 2*i
            faces.append((k-2,k,k+1,k-1))

    def uv(face, p):
        angle = atan2(p.x,p.z)
        return BEZEL.uv(9.55-hypot(p.x,p.z), np.clip(angle*9.55, -14, 14))

    obj = mesh_part(parent, "Press ring", (x,0,z), vertices, faces, INK, uv=uv)
    if obj.data.polygons[0].normal.y > 0:
        obj.data.flip_normals()


def gear_assembly(root):
    face = pivot("Gear lightplate", root, (0, 27.5, 0))
    block(face, "Gull gray carrier", (0, 6.3, 0), (88, 1.6, 138), TUB, .7)
    for x in (-34, 34):
        for z in (-60, 60):
            screw(face, (x, 5.5, z), FRONT, x + z)
    outline = [(-25,-68), (25,-68), (25,-56), (29,-52), (43,-52), (43,50),
               (29,50), (25,54), (25,68), (-25,68), (-25,54), (-29,50),
               (-43,50), (-43,-52), (-29,-52), (-25,-56)]
    t = PLATE["acrylic_faceplate_thickness_mm"]
    plate(face, "Notched acrylic", (0, t/2, 0), outline, t, SATIN,
          PLATE["outer_chamfer_mm"], FRONT, GEAR)
    for x, z in STUDS:
        screw(face, (x, 0, z), FRONT, x-z)
    for key, (x, z, radius) in zip("nlr", SEATS):
        lamp = build_ms25041_ptt_lamp("Gear lens " + key, "gear_down_lamp_" + key,
                                      (.006, .115, .052), parent=face)
        lamp.location = (x*MM, 0, z*MM)
        for vert in lamp.data.vertices:
            if vert.co.z <= .0067:
                vert.co.x *= .95
                vert.co.y *= .95
        lamp.data.transform(FRONT.to_4x4())
        lamp.data.materials[0] = DARK
        shader(lamp.data.materials[1]).inputs["Emission Strength"].default_value = .09
        project(lamp)
        # The retaining rings stay with the plate when the lens is highlighted.
        turn(face, "Diamond ferrule", (x, 0, z), [(radius,.8), (radius,6.35), (10.45,6.75)],
             STEEL, FRONT, 112, tooth=.32)
        collar(face, (x, -6.35, z), 10.85, 8.15, 1.65, NICKEL, FRONT, 48)
        lamp_bezel(face, x, z)
        collar(face, (x, -7.5, z), 8.41, 7.95, .68, DARK, FRONT)

    for x, z, r in SEATS[3:]:
        collar(face, (x, 0, z), r, 6.4, 4.8, DARK, FRONT)
        collar(face, (x, -4.45, z), 8.95, 8.3, .43, STEEL, FRONT)
        key = "gear_downlock_override" if x > 0 else "gear_flap_warning_silence"
        node = control(key, face, (x, 0, z))
        turn(node, "Recessed button", ZERO, [(6,0), (6,3.9), (5.4,4.3), (4.85,4.48)],
             RED if x > 0 else CAP, FRONT)

    slot = [(8*cos(a), z+8*sin(a)) for z, start in ((15, 0), (-15, pi))
            for a in np.linspace(start, start+pi, 17)]
    plate(face, "Recess liner", (0,-.19,3), slot, .46, RUBBER, .18, FRONT)
    block(face, "Lever gate", (0,-.58,3), (9.6, .42, 38), VOID, .18)
    for x in (-5.4, 5.4):
        block(face, "Guide rail", (x,-.98,3), (1.05, 1.5, 34), DARK, .45)
    lever = control("gear_handle", face, (0, 2, -4))
    # Neutral hinge frame. The visible arm is already at the lower stop in the GLB.
    arm = pivot("Gear yoke", lever, ZERO)
    arm.rotation_euler.x = radians(21)
    block(arm, "Forged lever", (0,-25,0), (7,54,9.5), CAP, 1.4)
    turn(arm, "Lever root", ZERO, [(7,-4.5), (7,4.5)], DARK, SIDE)
    center = (0,-49,0)
    wheel = build_ms25165_gear_wheel_knob(parent=arm)
    wheel.location = Vector(center)*MM
    wheel.data.materials[0] = AMBER
    project(wheel)
    for x in (-4.45,-1.55,1.55,4.45):
        radius = 18.6 - .16*abs(x)
        turn(arm, "Moulded tread", center,
             [(radius-.7,x-.56),(radius+.2,x-.42),(radius+.2,x+.42),(radius-.7,x+.56)],
             HONEY, SIDE, 48, True)
    bulb = control("gear_warning_lamp", arm, center)
    turn(bulb, "Ruby diffuser", ZERO, [(10,-4.2), (15,-3), (15,3), (10,4.2)],
         RUBY, SIDE)
    for s in (-1, 1):
        basis = SIDE @ Matrix.Rotation(pi if s < 0 else 0, 3, "Y")
        collar(arm, center, 10.2, 8.7, 7.4, AMBER, basis)
        turn(arm, "Hub insert", center, [(7.8,6.9), (7.8,7.12), (6.9,7.5)], NICKEL, basis)
        screw(arm, (s*7.5,-49,0), basis, 28)


def flap_window(root):
    # The clipped title plate and round window are separate fittings.
    mount = [(-26,-21), (25,-21), (25,21), (1,21), (-26, -3)]
    carrier = plate(root, "Flap_indicator casting", (0,4,0), mount, 21, TUB, 1.1, FRONT)
    shape = [(-24,-9), (-3,-9), (-2,-4), (1,.5), (5,3), (10,3.6),
             (24,3.6), (24,21), (2,21), (-24,-2)]
    plate(root, "Clipped legend", (0,-9.25,0), shape, 5.5, SATIN, 1, FRONT, FLAP)
    for x, z in FLAP_BOLTS:
        screw(root, (x,-12,z), FRONT, x+z)
    # Bore the carrier so the entire pentagonal drum can turn behind the aperture.
    center = (11,-6.5,-9)
    cutter = turn(root, "Bore tool", center, [(11.5,-12), (11.5,3)], DARK, FRONT, 56)
    mod = carrier.modifiers.new("Drum bore", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.object = cutter
    bpy.context.view_layer.objects.active = carrier
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)
    collar(root, center, 12, 9.85, 10.3, DARK, FRONT)
    collar(root, (11,-16,-9), 11.5, 10.25, 1.18, SATIN, FRONT)
    # Clip the upper and lower chords of a circular aperture, leaving a slit.
    for s in (-1, 1):
        chord = [(u, s*sqrt(10.1**2-u*u)) for u in np.linspace(-8.6,8.6,29)]
        plate(root, "Eyebrow", (11,-16,-9), chord, 1.2, CAP, .14, FRONT)
    rotor = control("flap_position_indicator", root, center, axis="x", throw=288)
    for j, word in enumerate(("UP", "FXD", "AUTO", "FULL", "Barber pole")):
        basis = Matrix.Rotation(radians(72*(2-j)), 3, "X") @ FRONT
        plate(rotor, "Flap_drum " + word, basis.col[2]*7.33, rect(18.7,11.3),
              .94, RUBBER, .14, basis, FACES, (0, (2-j)*12))
    turn(rotor, "Spindle", ZERO, [(7.1,-10), (7.1,10)], RUBBER, SIDE)

def arch(root, name, x0, x1, r, depth, mat, angle=55, scale=False):
    """Circular sheet with a constant arc-length UV for the power graduations."""
    span = radians(angle)
    points = []
    for a in np.linspace(-span, span, 57):
        for x, radius in ((x0,r-depth), (x1,r-depth), (x1,r), (x0,r)):
            points.append((x, radius*sin(a), radius*cos(a)))

    def uv(face, p):
        if abs(face.normal.x) < .01:
            return SCALE.uv(p.x - (x0+x1)/2, r*atan2(p.y,p.z))
        return None

    obj = mesh_part(root, name, (0,0,-124), points, strip_faces(4,57), mat,
                    smooth=False, uv=uv if scale else None)
    if scale:
        obj.data.materials.append(INK)
    for poly in obj.data.polygons:
        if poly.index < 224 and poly.index%4 in (0,2):
            poly.use_smooth = True
            if scale and poly.index%4 == 2:
                poly.material_index = 1


def quadrant(root):
    w, length, studs = ms25212_panel_dimensions_mm(23)
    # Offset the tray half a Dzus pitch to support the extended flap gate
    # within the console envelope. Keep the power drum and grip pivots fixed.
    tray_y = studs[0][1] - length/2
    tray = build_mil_dtl_7788_lightplate("Quadrant mounting tray", w, length,
                                         (0,tray_y*MM,-.0809), face_material=SATIN,
                                         backplate_material=TUB, parent=root)
    project(tray)
    for x, y in studs[:4]:
        screw(root, (x,y+tray_y,-75.4), TOP, x+y, 3.35)
    # Curved cheeks, two visible full-depth tracks and a separate scale band.
    edge = [(117*sin(a), -124+117*cos(a)) for a in np.linspace(-.955,.955,41)]
    section = [(-96,-75.4), *edge, (96,-75.4)]
    for x in (-33, 69.1):
        plate(root, "Quadrant cheek", (x,0,0), section, 5.6, TUB, .85, SIDE)
    for angle in (-46,-25,0,25,46):
        a = radians(angle)
        screw(root, (71.9,105*sin(a),-124+105*cos(a)), SIDE, angle+14, 2.9)
    for start, end in [(-35,-17), (-3,24), (38,73)]:
        arch(root, "Power drum", start,end,118,3, SATIN)
    for x in (-17,-3,24,38):
        arch(root, "Rolled track edge", x-.6,x+.6,118.45,6, DARK)
    for x in (-10,31):
        arch(root, "Slot shadow", x-8,x+8,107,1.8,RUBBER)
        for edge_x in (x-7, x+6):
            arch(root, "Return flange", edge_x,edge_x+1,117,12,DARK)
    arch(root, "Throttle stops", 45,71,118.6,1.1,SATIN,30,True)
    for angle in (-38,38):
        a = radians(angle)
        screw(root, (57,118*sin(a),-124+118*cos(a)),
              Matrix.Rotation(-a,3,"X"), angle)
    # Tuck the forward closure under the arch to clear the forward stud row.
    rear_y, wall = -99, 4
    for end_y, fastener_y, radius in ((rear_y+wall/2,-103,3.6), (94,100,3)):
        block(root, "End closure", (17.5,end_y,-66.1), (110,wall,19), DARK, 1.2)
        for x in (-27, 9, 51):
            screw(root, (x,fastener_y,-75.4), TOP, 22*x, radius)

    flap_gate(root, rear_y)


def flap_gate(root, rear_y):
    # Aft overhang leaves the legend and its two fastening points exposed.
    panel = [(-35,-37), (-30,-42), (27,-42), (33,15), (22,39),
             (-30,40), (-35,35)]
    plate(root, "Outboard flap legend", (-71.15,-90,-31), panel, 3, SATIN, .85, SIDE, GATE)
    for u, v in GATE_SCREWS:
        screw(root, (-69.65,-90+u,-31+v), SIDE, v-31, 2.95)

    # Align both the foot and the toe of the incline with the rear wall.
    # The independent placard and the paddle project past this plane.
    foot_end = -68
    block(root, "Gate foot", (-53.5,(rear_y+foot_end)/2,-73.8),
          (31.5,foot_end-rear_y,3.2), SATIN, .45)
    x, y, z = -49.5, -68, -34
    profile = [(rear_y,-72.2), (-66,-19), (33,-21), (64,-36),
               (75,-75.4), (foot_end,-75.4), (foot_end,-72.2)]
    casing = plate(root, "Flap housing", (-52.7,0,0), profile, 34, SATIN, basis=SIDE)
    # The face leans towards the paddle at the lower stop. Allow extra
    # travel below the pivot while leaving a solid lip beneath the top fold.
    slot = block(root, "Lever clearance", (x,y-9,-42.5), (7.8,66,41), VOID)
    cut = casing.modifiers.new("Vertical flap slot", "BOOLEAN")
    cut.operation = "DIFFERENCE"
    cut.material_mode = "TRANSFER"
    cut.object = slot
    bpy.context.view_layer.objects.active = casing
    bpy.ops.object.modifier_apply(modifier=cut.name)
    bpy.data.objects.remove(slot, do_unlink=True)
    rim = casing.modifiers.new("Sheet edge breaks", "BEVEL")
    rim.width = .38*MM
    rim.segments = 3
    rim.limit_method = "ANGLE"
    rim.angle_limit = radians(20)
    bpy.ops.object.modifier_apply(modifier=rim.name)
    # Project the final edges directly. Interpolating the cutter UVs through
    # the bevel can round differently between otherwise identical exports.
    casing.data.uv_layers.remove(casing.data.uv_layers.active)
    project(casing)

    paddle = control("flap_lever", root, (x,y,z))
    turn(paddle, "Gate shutter", ZERO, [(5.5,-3.3),(5.5,3.3)], VOID, SIDE, 48)
    # Short cast shank with a broad shoulder under the paddle.
    reach, rise = 34.5, 3
    section = [(-3,-3.8), (10-reach,-4.8), (2-reach,-1.7), (2-reach,3.2),
               (9-reach,4.8), (-3,3.8)]
    blade = [(u, v-u*rise/reach) for u,v in section]
    plate(paddle, "Exposed flap arm", ZERO, blade, 5.2, GRAPHITE, .7, SIDE)
    # A deep root tapers to a blunt trailing edge. The inclined thumb face
    # stays broad across the middle of the casting and rolls off at the ends.
    foil = [(-6.4,-7.3), (-6.4,-3.8), (-6.1,-2.7), (2.6,7.6), (4.6,7.9),
            (6.1,6.95), (6.15,-1.8), (5.6,-2.7), (-4.9,-7.65), (-6.15,-7.8)]
    loft(paddle, "Tapered flap paddle",
         [[(w, -reach + u*f, rise + v*f) for u,v in foil]
          for w,f in [(-8.5,.8),(-8.2,.96),(-7,1),(7,1),(8.2,.96),(8.5,.8)]], CAST)


def lever(root, side, x):
    node = control("throttle_lever_" + side, root, (x,0,-22))
    arm = [(-9,-7), (9,-7), (9,19), (12,31), (10,49), (6,63), (-10,63),
           (-14,45), (-12,27), (-9,20)]
    plate(node, "Slotted arm", ZERO, arm, 9, CAST, 1.25, SIDE)
    block(node, "Shank insert", (4.45,0,18), (1,10,34), DARK,.4)
    for y,z in ((-5,39),(4,48)):
        screw(node, (4.5,y,z), SIDE, z, 2.55)
    # Exposed clevis, hinge pin and separately parented forward lift.
    for s in (-1,1):
        plate(node, "Clevis ear", (5*s,0,0), [(3,33),(19,34),(22,40),(18,45),(6,48)],
              2.4, CAST, .88, SIDE)
    turn(node, "Pin", (0,16,39), [(4.1,-7.5),(4.1,7.5)], STEEL, SIDE)
    screw(node,(7.5,16,39),SIDE,36,2.6)
    lift = control("finger_lift_" + side, node, (0,16,39))
    blade = [(-4,-2.5),(3,-4),(26,-2.5),(28,-1),(27,1),(18,3),(-3,3)]
    plate(lift, "Lift arm", ZERO, blade, 7, NICKEL, .71, SIDE)
    cross = [(15,-2),(17,2.8),(25,4),(31,1),(32,-1),(31,-2.8),(21,-3)]
    half_width = 15 if side == "l" else 12
    loft(lift, "Finger lift casting",
         [[(width*half_width, y, z) for y,z in cross] for width in (-1,-.93,.93,1)], CAST, 1)
    return node

def left_palm(node):
    # Horizontal stations through a D-shaped barrel. The lower corners broaden
    # into the webs on either side of the arm before tapering at the end caps.
    contour = [(-19,-21),(-21,-17),(-21,.4),(-19,9),(-13,16),(-6,19.6),
               (2,20.1),(10,18.3),(17,13),(21,5),(21,-16),(20,-21),
               (17,-23),(-16,-23)]
    stations = [(-19,.92),(-18.6,.98),(-17,1),(-11,1.012),(9,1.01),
                (17,1),(18.8,.98),(19,.94)]
    rings = [[(x-4, y*scale, 83+z*scale - (3 if z < -10 else 0)) for y,z in contour]
             for x, scale in stations]
    loft(node, "Palm casting", rings, CAST)


def right_casting(node):
    """Loft the palm and cheek together, then close the rim with the labelled face."""
    # Stations in mm along the barrel. The heel deepens towards the switch
    # face. The two raised edges of the forward channel share the same skin.
    # X, crown centre Y, heel depth below Z68, forward edge Y, rim scale
    stations = [
        (-20.0, -5.3,  8, 16.0, .940), (-19.9, -5.3,  8, 16.0, .980),
        (-19.0, -5.3,  8, 16.0, 1.00), (-17.0, -5.2, 10, 17.0, 1.00),
        (-15.0, -5.0, 22, 18.0, 1.00), (-10.0, -4.7, 24, 20.0, 1.00),
        (  7.0, -4.0, 26, 22.0, 1.00), (  9.0, -4.0, 26, 23.0, 1.00),
        (  9.4, -4.0, 26, 28.5, 1.00), ( 11.6, -4.0, 26, 28.5, 1.00),
        ( 12.0, -4.0, 26, 22.5, 1.00), ( 18.6, -4.0, 27, 22.5, 1.00),
        ( 19.0, -4.0, 27, 28.5, 1.00), ( 21.0, -4.0, 27, 28.5, 1.00),
        ( 21.7, -4.0, 27, 28.5, .993), ( 22.0, -4.0, 27, 28.5, .978),
        ( 22.0, -4.0, 27, 28.5, .966),
    ]
    rings = []
    for x, centre, depth, edge, scale in stations:
        crown = [(centre-19.15*cos(a),16+19.15*sin(a)) for a in np.linspace(0,pi,17)]
        shoulder = min(edge-1, 22)
        # Blend the short D-shaped inner end into the full-depth cheek.
        t = (depth-8)/19
        profile = [
            (-20-5*t,-depth+3), (-24,5), *crown,
            (centre+19.3,13.6), (centre+20,12.8), (shoulder,12.3),
            (edge-1,10), (edge,9), (edge,-2-4*t), (edge-.5,-3-4.5*t),
            (15+10*t,-depth*.7), (14+7*t,-depth+1+2*t), (3,-depth), (-15-4*t,-depth),
        ]
        rings.append([Vector((x, y*scale, 68+z*scale))*MM for y,z in profile])

    # Subdivide the sides first. Filling their actual boundary loops keeps
    # the face dead flat and shares every rim vertex, including the shoulder.
    shell = loft_station_profiles("Right grip casting", rings, cap_ends=False,
                                  subd_levels=2, material=CAST, parent=node)
    shell.data.materials.append(INK)
    bm = bmesh.new()
    bm.from_mesh(shell.data)
    rim = [e for e in bm.edges if e.is_boundary]
    caps = bmesh.ops.holes_fill(bm, edges=rim, sides=0)["faces"]
    assert len(caps) == 2
    for cap in caps:
        cap.smooth = False
        cap.material_index = int(cap.calc_center_median().x > 0)
        plane = (22 if cap.material_index else -20) * MM
        for v in cap.verts:
            assert abs(v.co.x - plane) < 1e-7
            v.co.x = plane
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    assert all(e.is_contiguous for e in bm.edges), "Open or reversed edge on right casting"
    bm.to_mesh(shell.data)
    bm.free()
    shell.data.update()
    project(shell, lambda face, p: GRIP.uv(p.y, p.z-68) if face.material_index else None)


def grips(root):
    left = lever(root, "l", -10)
    left_palm(left)
    outward = SIDE @ Matrix.Rotation(pi,3,"Y")
    collar(left, (-22,0,82), 9.5, 6.85, 2.4, NICKEL, outward)
    end = control("missile_uncage_switch", left, (-23,0,82))
    turn(end, "End cap", ZERO, [(6.7,0),(6.7,2.7),(5.8,4.1),(4.6,4.8)], CAP, outward)

    right = lever(root, "r", 31)
    right_casting(right)
    # Short aft boss with an oblique, fluted plunger face.
    boss_dir = Matrix.Rotation(radians(-32), 3, "Z") @ SIDE
    origin = Vector((-7,-23,68))
    turn(right, "Cast rear boss", origin, [(9,-8),(10,-5),(10,12),(9.5,16),(8.8,17)],
         CAST, boss_dir)
    collar(right, origin+boss_dir.col[2]*16, 9, 6.55, 2.6, DARK, boss_dir)
    rear = control("chaff_flare_release_button", right, origin+boss_dir.col[2]*16)
    turn(rear, "Knurled plunger", ZERO, [(6.5,0),(6.5,4),(6.1,4.5)], NICKEL, boss_dir, 56, tooth=.18)
    for i in range(-4,5):
        h = sqrt(6**2-(i*1.23)**2)
        block(rear, "Knurl", boss_dir @ Vector((i*1.23,0,4.52)), (.56,h*2,.48),
              CAST, .2, boss_dir)

    # Recess and arched ribbed rocker. Pivot lies behind the visible arc.
    block(right, "Brake escutcheon", (22,-4,85.3), (1.45,27,11.85), DARK, .7)
    rocker = control("speed_brake_switch", right, (4,-4,85.3), axis="y", throw=12)
    arc = [(23.1*cos(a),23.1*sin(a)) for a in np.linspace(-.51,.51,19)]
    plate(rocker, "Rocker arc", ZERO, [(17,-11.3),*arc,(17,11.3)], 9.35,CAP,.36)
    for a in np.linspace(-.47,.47,9):
        block(rocker, "Rocker flute", (23.25*cos(a),23.25*sin(a),0),
              (1.4,1.56,9.25), CAP,.55,Matrix.Rotation(a,3,"Z"))

    # Recess, two lips and the sliding ribbed thumb piece. Its travel is in
    # the local YZ plane. There is no rotation around the plate normal.
    track = Matrix.Rotation(radians(-16),3,"X")
    base = Vector((22,-5,65))
    block(right, "Slider track", base, (1.2,26,8), DARK,.55,track)
    for s in (-1,1):
        block(right, "Polished rail", base+track @ Vector((.85,0,3.7*s)),
              (1.22,25.4,1), STEEL,.43,track)
    thumb = control("flap_thumb_switch", right, base, axis="x", throw=0)
    block(thumb, "Slider shoe", (2.52,0,0), (4.95,16.8,6.5), DARK,.86,track)
    for i in range(-5,6):
        block(thumb, "Slider rib", track @ Vector((5,i*1.43,0)), (1.35,1,6.6),
              GRAPHITE,.48,track)
    mic = control("microphone_button", right, (22,12.5,72))
    collar(right, (22,12.5,72),5.7,4.25,2.5,DARK,SIDE)
    turn(mic,"Mic cap",ZERO,[(4,0),(4,4.85),(3.8,5.46),(3.2,5.92),(1.8,6.3)],CAP,SIDE)
    front = control("sight_cage_button", right, (15.3,24.5,69))
    block(front, "Vertical rocker", (0,1.5,0), (6.3,5.1,14),CAP,1.3)


def consolidate():
    """Batch rigid pieces at their own pivot, retaining all movable children."""
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    structural = {c["required_node_name"] for c in CONTROLS.values() if "required_node_name" in c}
    for root in reversed(list(bpy.context.scene.objects)):
        if root.type != "EMPTY":
            continue
        parts = [o for o in root.children if o.type == "MESH" and
                 "ocs_control_id" not in o and o.name not in structural]
        if not parts:
            continue
        # Blender joins into the active object's coordinate frame.
        combined = bpy.data.objects.new("Rigid batch", bpy.data.meshes.new("Parts"))
        bpy.context.collection.objects.link(combined)
        combined.parent = root
        bpy.context.view_layer.update()
        bpy.context.view_layer.objects.active = combined
        # Join deletes each source object. Reattach nested moving parts first,
        # including the lamp inside the wheel and the lens nodes on the plate.
        for part in parts:
            for child in list(part.children):
                local = part.matrix_basis @ child.matrix_basis
                child.parent = root
                child.matrix_basis = local
        for o in [combined,*parts]:
            o.select_set(True)
        bpy.ops.object.join()
        combined.select_set(False)
        # A pivot carrying geometry should survive importers which discard empties.
        combined.parent = root.parent
        combined.matrix_basis = root.matrix_basis.copy()
        for child in list(root.children):
            child.parent = combined
        for k,v in root.items():
            combined[k] = v
        name = root.name
        bpy.data.objects.remove(root, do_unlink=True)
        combined.name = combined.data.name = name
    for obj in bpy.context.scene.objects:
        if obj.type == "MESH":
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            bmesh.ops.triangulate(bm, faces=list(bm.faces))
            assert all(f.calc_area() > 5e-14 for f in bm.faces), f"Degenerate face on {obj.name}"
            bm.to_mesh(obj.data)
            bm.free()
    bpy.context.view_layer.update()


def check_flap_travel():
    """Check the triangulated lever against the fixed quadrant in its local frame."""
    lever = bpy.data.objects["flap_lever"]
    quadrant_mesh = lever.parent.data
    fixed = BVHTree.FromPolygons([v.co for v in quadrant_mesh.vertices],
                                 [p.vertices[:] for p in quadrant_mesh.polygons],
                                 all_triangles=True)
    faces = [p.vertices[:] for p in lever.data.polygons]
    limit = lever["ocs_range_deg"] / 2
    angles = np.linspace(-limit, limit, round(2*limit/.5)+1)
    for angle in angles:
        pose = lever.matrix_basis @ Matrix.Rotation(radians(angle), 4, "X")
        moving = BVHTree.FromPolygons([pose @ v.co for v in lever.data.vertices], faces,
                                      all_triangles=True)
        assert not fixed.overlap(moving), f"Flap lever intersects quadrant at {angle} degrees"
    print(f"Flap lever cleared the quadrant in {len(angles)} poses from {-limit} to {limit} deg.")


def export():
    target = HERE / "f5e_gear_flap_panel.glb"
    bpy.ops.export_scene.gltf(filepath=str(target), export_format="GLB", export_yup=True,
                              export_extras=True, export_copyright=ASSET_COPYRIGHT,
                              export_texcoords=True, export_normals=True, export_tangents=True,
                              export_animations=False, export_image_format="AUTO")
    data = target.read_bytes()
    doc = json.loads(data[20:20 + struct.unpack_from("<I", data, 12)[0]])
    assert doc["asset"]["copyright"] == ASSET_COPYRIGHT
    nodes = {n["name"]:n for n in doc["nodes"]}
    roots = {doc["nodes"][i]["name"] for i in doc["scenes"][doc["scene"]]["nodes"]}
    assert roots == {a["assembly_id"] for a in SPEC["assemblies"]}, roots
    assert nodes["gear_handle"]["children"] == [doc["nodes"].index(nodes["gear_warning_lamp"])]
    for assembly in SPEC["assemblies"]:
        x, y, z = assembly["cockpit_offset_from_design_eye_m"]
        assert np.allclose(nodes[assembly["assembly_id"]]["translation"], (x,z,-y))
        obj = bpy.data.objects[assembly["assembly_id"]]
        points = np.array([o.matrix_world @ v.co for o in [obj,*obj.children_recursive]
                           for v in o.data.vertices])
        extent = np.ptp(points, axis=0) / MM
        dims = assembly["envelope_mm"]
        assert all(abs(actual-dims[axis]) <= dims["tol_mm"]
                   for actual,axis in zip(extent, ("width_x","depth_y","height_z"))), extent
        print(obj.name, "XYZ mm", extent.round(2))
    keys = {n.get("extras",{}).get("ocs_control_id"):n for n in doc["nodes"]}
    for key, sub in CONTROLS.items():
        node = nodes[sub["required_node_name"]] if "required_node_name" in sub else keys[key]
        assert "mesh" in node, key
    mapped = [m for m in doc["materials"] if "normalTexture" in m]
    assert len(mapped) == 3
    for mat in mapped:
        pbr = mat["pbrMetallicRoughness"]
        assert mat["occlusionTexture"]["index"] == pbr["metallicRoughnessTexture"]["index"]
    for mesh in doc["meshes"]:
        for pr in mesh["primitives"]:
            if doc["materials"][pr["material"]] in mapped:
                assert {"TANGENT", "TEXCOORD_0"} <= pr["attributes"].keys()
    print("Verified 19 mesh-backed nodes, packed ORM, tangents and Gate 1D.")


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    GEAR, FLAP, FACES, GRIP, GATE, SCALE, HEAD, BEZEL = bake_plates()
    INK = plain("MS33558 engraved enamel", (1,1,1), 1, 1)
    map_materials([INK], "P02", *ATLAS)
    TUB = make_ams_std_595_material("FS_36231_DARK_GULL_GRAY")
    SATIN = make_ams_std_595_material("FS_37038_INSIGNIA_FLAT_BLACK")
    CAST = make_ams_std_595_material("FS_36440_LIGHT_AIRCRAFT_GRAY_CAST_ALUMINUM")
    enamel(CAST, "Cast", .46, .12)
    enamel(SATIN, "Satin", .49, .02)
    CAP = make_ams_std_595_material("SATIN_BLACK_PHENOLIC")
    STEEL = make_ams_std_595_material("CADMIUM_CHROMATE_STEEL")
    RED = make_ams_std_595_material("FS_31136_INSIGNIA_RED")
    VOID = plain("Slot", (.001,.001,.002),.92)
    RUBBER = plain("Recess", (.004,.005,.007), .83)
    DARK = plain("Black oxide", (.033,.036,.041),.38,.61)
    GRAPHITE = plain("Graphite", (.12,.105,.095),.31,.78)
    NICKEL = plain("Worn nickel", (.46,.43,.37),.34,.81)
    AMBER = plain("Amber acrylic", (.73,.42,.12),.17)
    shader(AMBER).inputs["Alpha"].default_value = .42
    AMBER.surface_render_method = "BLENDED"
    HONEY = plain("Amber ribs", (.56,.32,.073), .21)
    shader(HONEY).inputs["Alpha"].default_value = .29
    HONEY.surface_render_method = "BLENDED"
    RUBY = plain("Ruby lamp", (.19,.003,.002), .24)
    shader(RUBY).inputs["Emission Color"].default_value = (.65,.003,.002,1)
    shader(RUBY).inputs["Emission Strength"].default_value = .06

    gear, indicator, base = [pivot(a["assembly_id"], None, Vector(a["cockpit_offset_from_design_eye_m"])/MM)
                             for a in SPEC["assemblies"]]
    gear_assembly(gear)
    flap_window(indicator)
    quadrant(base)
    grips(base)
    consolidate()
    check_flap_travel()
    export()
