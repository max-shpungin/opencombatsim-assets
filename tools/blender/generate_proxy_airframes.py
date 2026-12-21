"""Headless Blender generator for lean clean-room OpenCombatSim proxy silhouettes (.glb).

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Usage:
    blender -b --factory-startup --python-exit-code 1 -P tools/blender/generate_proxy_airframes.py -- --out-dir assets/proxies
"""

import argparse
import math
import os
import sys
import bpy
import bmesh
from mathutils import Matrix, Vector

ASSET_COPYRIGHT = (
    "Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). "
    "Licensed under Creative Commons Attribution-NonCommercial 4.0 International "
    "(CC BY-NC 4.0, https://creativecommons.org/licenses/by-nc/4.0/, provided AS-IS "
    "without warranties per Section 5); commercial use requires a separate written "
    "commercial license from Max Shpungin."
)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", required=True, help="Output directory for proxy .glb files")
    return parser.parse_args(argv)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_material(name, base_color, roughness=0.55, metallic=0.25, emission=None, alpha=1.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
    if emission is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 2.4
    return mat


def _finish_mesh(name, bm, mat):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


def add_lofted_fuselage(name, stations, mat, segments=10):
    """Creates a closed lofted tube along Blender +Y axis.

    stations: list of (y, rx, rz, z_center) from tail (negative y) to nose (positive y).
    """
    bm = bmesh.new()
    rings = []
    for y, rx, rz, zc in stations:
        ring = []
        for i in range(segments):
            ang = 2.0 * math.pi * i / segments
            x = rx * math.cos(ang)
            z = zc + rz * math.sin(ang)
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)

    for r0, r1 in zip(rings[:-1], rings[1:]):
        for i in range(segments):
            j = (i + 1) % segments
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))

    # Cap tail and nose
    tail_c = bm.verts.new((0.0, stations[0][0], stations[0][3]))
    nose_c = bm.verts.new((0.0, stations[-1][0], stations[-1][3]))
    for i in range(segments):
        j = (i + 1) % segments
        bm.faces.new((rings[0][j], rings[0][i], tail_c))
        bm.faces.new((rings[-1][i], rings[-1][j], nose_c))

    return _finish_mesh(name, bm, mat)


def add_airfoil_slab(name, pts_xy, z_bot, z_top, mat, tilt_x=0.0):
    """Extrudes a 2D polygon in (x, y) into a crisp tapered airfoil/panel slab."""
    bm = bmesh.new()
    bot = [bm.verts.new((x, y, z_bot + tilt_x * x)) for x, y in pts_xy]
    top = [bm.verts.new((x, y, z_top + tilt_x * x)) for x, y in pts_xy]
    n = len(pts_xy)
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot[i], bot[j], top[j], top[i]))
    return _finish_mesh(name, bm, mat)


def add_fin_yz(name, pts_yz, x_center, thickness, cant_rad, mat):
    """Creates a vertical/canted stabilizer fin from a 2D (y, z) outline."""
    bm = bmesh.new()
    half = thickness * 0.5
    sin_c = math.sin(cant_rad)
    cos_c = math.cos(cant_rad)
    z0 = pts_yz[0][1]
    left = []
    right = []
    for y, z in pts_yz:
        dz = z - z0
        cx = x_center + dz * sin_c
        cz = z0 + dz * cos_c
        left.append(bm.verts.new((cx - half * cos_c, y, cz + half * sin_c)))
        right.append(bm.verts.new((cx + half * cos_c, y, cz - half * sin_c)))
    n = len(pts_yz)
    bm.faces.new(list(reversed(left)))
    bm.faces.new(right)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((left[i], left[j], right[j], right[i]))
    return _finish_mesh(name, bm, mat)


def add_symmetric_wings(prefix, half_pts_xy, z_mid, thickness, mat, dihedral=0.0):
    objs = []
    z_bot = z_mid - thickness * 0.5
    z_top = z_mid + thickness * 0.5
    objs.append(add_airfoil_slab(f"{prefix}_R", half_pts_xy, z_bot, z_top, mat, tilt_x=dihedral))
    left_pts = [(-x, y) for x, y in reversed(half_pts_xy)]
    objs.append(add_airfoil_slab(f"{prefix}_L", left_pts, z_bot, z_top, mat, tilt_x=-dihedral))
    return objs


def add_box(name, center, size, mat, rot_euler=(0.0, 0.0, 0.0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    scale_m = Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    rot_m = Matrix.Identity(4)
    if rot_euler != (0.0, 0.0, 0.0):
        from mathutils import Euler
        rot_m = Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    trans_m = Matrix.Translation(Vector(center))
    bmesh.ops.transform(bm, matrix=trans_m @ rot_m @ scale_m, verts=bm.verts)
    return _finish_mesh(name, bm, mat)


def add_cylinder_y(name, center, radius_back, radius_front, length, mat, segments=10):
    bm = bmesh.new()
    half = length * 0.5
    cx, cy, cz = center
    r_back = []
    r_front = []
    for i in range(segments):
        ang = 2.0 * math.pi * i / segments
        ca, sa = math.cos(ang), math.sin(ang)
        r_back.append(bm.verts.new((cx + radius_back * ca, cy - half, cz + radius_back * sa)))
        r_front.append(bm.verts.new((cx + radius_front * ca, cy + half, cz + radius_front * sa)))
    for i in range(segments):
        j = (i + 1) % segments
        bm.faces.new((r_back[i], r_back[j], r_front[j], r_front[i]))
    c_back = bm.verts.new((cx, cy - half, cz))
    c_front = bm.verts.new((cx, cy + half, cz))
    for i in range(segments):
        j = (i + 1) % segments
        bm.faces.new((r_back[j], r_back[i], c_back))
        bm.faces.new((r_front[i], r_front[j], c_front))
    return _finish_mesh(name, bm, mat)


def export_glb(out_path):
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        export_yup=True,
        export_extras=True,
        export_apply=True,
        export_copyright=ASSET_COPYRIGHT,
        use_selection=False,
    )
    print(f"exported {out_path} ({os.path.getsize(out_path)} bytes)")


def build_proxy_f16(out_path):
    clear_scene()
    m_top = make_material("NATO_GhostGrey", (0.44, 0.48, 0.53), roughness=0.52, metallic=0.22)
    m_dark = make_material("NATO_Radome", (0.20, 0.22, 0.25), roughness=0.58, metallic=0.18)
    m_glass = make_material("CanopyTint", (0.14, 0.22, 0.30), roughness=0.12, metallic=0.65)
    m_nozzle = make_material("ExhaustNozzle", (0.16, 0.17, 0.19), roughness=0.45, metallic=0.75)

    # Length ~15.0 m, cropped-delta span 9.5 m, +Y forward
    add_lofted_fuselage(
        "Fuselage",
        [
            (-7.3, 0.52, 0.52, 0.0),
            (-5.8, 0.72, 0.65, 0.0),
            (-2.0, 0.90, 0.76, 0.02),
            (1.8, 0.82, 0.72, 0.04),
            (4.8, 0.56, 0.46, 0.02),
            (7.5, 0.06, 0.06, -0.05),
        ],
        m_top,
        segments=12,
    )
    # Nose radome cap
    add_lofted_fuselage(
        "Radome",
        [(4.9, 0.57, 0.47, 0.02), (7.6, 0.04, 0.04, -0.06)],
        m_dark,
        segments=10,
    )
    # Ventral chin intake
    add_box("VentralIntake", (0.0, 1.3, -0.62), (0.95, 3.6, 0.58), m_dark)
    # Bubble canopy
    add_lofted_fuselage(
        "BubbleCanopy",
        [(0.3, 0.44, 0.38, 0.55), (2.2, 0.50, 0.56, 0.62), (4.1, 0.32, 0.26, 0.42)],
        m_glass,
        segments=10,
    )
    # Cropped-delta wings with LERX
    add_symmetric_wings(
        "MainWing",
        [(0.7, 3.0), (0.7, -3.3), (4.75, -3.1), (4.75, -1.6), (1.3, 1.8)],
        0.02,
        0.18,
        m_top,
    )
    # Horizontal stabilators
    add_symmetric_wings(
        "Stab",
        [(0.55, -4.4), (0.55, -6.7), (2.8, -6.9), (2.8, -5.8)],
        -0.06,
        0.12,
        m_top,
    )
    # Single swept vertical fin
    add_fin_yz("VerticalFin", [(-3.4, 0.55), (-6.8, 0.55), (-6.95, 3.45), (-5.5, 3.45)], 0.0, 0.14, 0.0, m_top)
    # Nozzle cone
    add_cylinder_y("Nozzle", (0.0, -7.45, 0.0), 0.44, 0.54, 0.65, m_nozzle, segments=12)
    export_glb(out_path)


def build_proxy_heavy_fighter(out_path):
    clear_scene()
    m_air = make_material("NATO_CompassGrey", (0.48, 0.51, 0.55), roughness=0.52, metallic=0.22)
    m_dark = make_material("NATO_DarkGrey", (0.22, 0.24, 0.27), roughness=0.58, metallic=0.18)
    m_glass = make_material("CanopyGlass", (0.14, 0.24, 0.34), roughness=0.12, metallic=0.68)
    m_noz = make_material("TwinNozzle", (0.16, 0.17, 0.20), roughness=0.45, metallic=0.78)

    # Length ~19.4 m, span 13.0 m (F-15 / F-4 class)
    add_lofted_fuselage(
        "Fuselage",
        [
            (-9.4, 1.05, 0.68, 0.0),
            (-5.0, 1.25, 0.80, 0.05),
            (1.5, 1.35, 0.85, 0.08),
            (5.5, 0.82, 0.72, 0.04),
            (9.7, 0.08, 0.08, -0.08),
        ],
        m_air,
        segments=12,
    )
    add_lofted_fuselage("Radome", [(6.2, 0.76, 0.66, 0.03), (9.8, 0.06, 0.06, -0.09)], m_dark, segments=10)
    add_box("Intake_L", (-1.18, 1.5, 0.0), (0.85, 4.6, 0.96), m_dark)
    add_box("Intake_R", (1.18, 1.5, 0.0), (0.85, 4.6, 0.96), m_dark)
    add_lofted_fuselage(
        "Canopy",
        [(0.8, 0.56, 0.42, 0.66), (3.4, 0.58, 0.58, 0.76), (5.8, 0.38, 0.28, 0.48)],
        m_glass,
        segments=10,
    )
    add_symmetric_wings(
        "MainWing",
        [(1.1, 2.2), (1.1, -4.6), (6.5, -4.5), (6.5, -3.1)],
        0.10,
        0.22,
        m_air,
    )
    add_symmetric_wings(
        "Stab",
        [(0.95, -5.6), (0.95, -8.8), (4.2, -9.2), (4.2, -7.8)],
        0.02,
        0.15,
        m_air,
    )
    add_fin_yz("Fin_L", [(-4.8, 0.62), (-8.6, 0.62), (-9.0, 3.8), (-7.2, 3.8)], -1.12, 0.16, 0.0, m_air)
    add_fin_yz("Fin_R", [(-4.8, 0.62), (-8.6, 0.62), (-9.0, 3.8), (-7.2, 3.8)], 1.12, 0.16, 0.0, m_air)
    add_cylinder_y("Nozzle_L", (-0.56, -9.6, 0.0), 0.45, 0.54, 0.8, m_noz, segments=10)
    add_cylinder_y("Nozzle_R", (0.56, -9.6, 0.0), 0.45, 0.54, 0.8, m_noz, segments=10)
    export_glb(out_path)


def build_proxy_attacker(out_path):
    clear_scene()
    m_camo = make_material("NATO_LizardGreen", (0.28, 0.34, 0.25), roughness=0.68, metallic=0.14)
    m_dark = make_material("NATO_Charcoal", (0.17, 0.19, 0.18), roughness=0.62, metallic=0.22)
    m_glass = make_material("CanopyGlass", (0.14, 0.22, 0.28), roughness=0.14, metallic=0.60)

    # Length ~16.3 m, straight wing span 17.5 m (A-10 / Tornado class)
    add_lofted_fuselage(
        "Fuselage",
        [
            (-8.0, 0.56, 0.56, 0.05),
            (-3.2, 0.85, 0.78, 0.02),
            (2.8, 0.88, 0.82, 0.0),
            (6.2, 0.62, 0.55, -0.05),
            (8.2, 0.14, 0.14, -0.15),
        ],
        m_camo,
        segments=10,
    )
    add_lofted_fuselage(
        "Canopy",
        [(1.2, 0.50, 0.42, 0.62), (3.5, 0.52, 0.54, 0.68), (5.5, 0.34, 0.24, 0.42)],
        m_glass,
        segments=10,
    )
    add_symmetric_wings(
        "StraightWing",
        [(0.7, 1.4), (0.7, -1.7), (8.75, -1.45), (8.75, 0.5)],
        -0.12,
        0.24,
        m_camo,
        dihedral=0.04,
    )
    # High twin turbofan nacelles
    add_cylinder_y("EnginePod_L", (-1.35, -3.5, 0.82), 0.58, 0.64, 3.8, m_dark, segments=10)
    add_cylinder_y("EnginePod_R", (1.35, -3.5, 0.82), 0.58, 0.64, 3.8, m_dark, segments=10)
    # Wide H-tail
    add_symmetric_wings(
        "Tailplane",
        [(0.45, -5.8), (0.45, -7.8), (3.1, -7.6), (3.1, -6.2)],
        0.15,
        0.15,
        m_camo,
    )
    add_fin_yz("Fin_L", [(-6.0, -0.2), (-7.9, -0.2), (-8.1, 2.7), (-6.8, 2.7)], -3.05, 0.16, 0.0, m_camo)
    add_fin_yz("Fin_R", [(-6.0, -0.2), (-7.9, -0.2), (-8.1, 2.7), (-6.8, 2.7)], 3.05, 0.16, 0.0, m_camo)
    export_glb(out_path)


def build_proxy_tanker_awacs(out_path):
    clear_scene()
    m_body = make_material("Heavy_AirframeGrey", (0.60, 0.63, 0.67), roughness=0.48, metallic=0.18)
    m_dark = make_material("Heavy_EngineNacelle", (0.28, 0.30, 0.33), roughness=0.45, metallic=0.45)
    m_radome = make_material("Heavy_Radome", (0.19, 0.21, 0.24), roughness=0.52, metallic=0.25)

    # Length ~42 m, swept span 40 m (KC-135 / E-3 / KC-10 / C-160 / Il-78 class)
    add_lofted_fuselage(
        "Fuselage",
        [
            (-20.5, 0.55, 0.65, 0.8),
            (-12.0, 1.85, 1.95, 0.2),
            (10.0, 1.95, 2.05, 0.0),
            (17.5, 1.65, 1.70, -0.1),
            (21.2, 0.25, 0.25, -0.5),
        ],
        m_body,
        segments=14,
    )
    add_symmetric_wings(
        "SweptWing",
        [(1.5, 4.5), (1.5, -4.0), (20.0, -10.5), (20.0, -8.2)],
        -0.4,
        0.55,
        m_body,
        dihedral=0.05,
    )
    add_symmetric_wings(
        "Tailplane",
        [(0.9, -15.5), (0.9, -19.5), (7.5, -21.0), (7.5, -19.2)],
        0.8,
        0.35,
        m_body,
    )
    add_fin_yz("VerticalFin", [(-13.5, 1.4), (-19.8, 1.4), (-22.0, 9.2), (-18.5, 9.2)], 0.0, 0.42, 0.0, m_body)
    for x, y in [(-6.8, -0.2), (-12.5, -3.5), (6.8, -0.2), (12.5, -3.5)]:
        add_cylinder_y(f"Pod_{x:.1f}", (x, y, -1.65), 0.72, 0.78, 4.8, m_dark, segments=10)
    # Subtle AWACS dorsal rotodome silhouette on support struts
    add_box("NoseCap", (0.0, 21.0, -0.45), (0.9, 1.2, 0.9), m_radome)
    export_glb(out_path)


def build_proxy_pact_fighter(out_path):
    clear_scene()
    m_air = make_material("Pact_BlueGrey", (0.37, 0.43, 0.42), roughness=0.56, metallic=0.22)
    m_dark = make_material("Pact_Radome", (0.20, 0.25, 0.22), roughness=0.60, metallic=0.16)
    m_glass = make_material("Pact_Canopy", (0.12, 0.20, 0.25), roughness=0.12, metallic=0.66)
    m_noz = make_material("Pact_Nozzle", (0.15, 0.16, 0.18), roughness=0.42, metallic=0.80)

    # Length ~17.3 m, span 11.4 m (MiG-29 / Su-27 / MiG-21 class)
    add_lofted_fuselage(
        "Fuselage",
        [
            (-8.5, 1.02, 0.56, 0.0),
            (-4.2, 1.35, 0.72, 0.05),
            (1.2, 1.25, 0.68, 0.04),
            (5.2, 0.72, 0.62, -0.05),
            (8.7, 0.06, 0.06, -0.22),
        ],
        m_air,
        segments=12,
    )
    add_lofted_fuselage("Radome", [(5.6, 0.68, 0.58, -0.06), (8.8, 0.05, 0.05, -0.23)], m_dark, segments=10)
    add_lofted_fuselage(
        "Canopy",
        [(0.6, 0.48, 0.42, 0.58), (3.1, 0.50, 0.55, 0.65), (5.2, 0.32, 0.25, 0.36)],
        m_glass,
        segments=10,
    )
    add_symmetric_wings(
        "LerxWing",
        [(1.0, 4.2), (1.0, -4.0), (5.7, -4.3), (5.7, -2.8), (1.5, 1.6)],
        0.04,
        0.18,
        m_air,
    )
    add_symmetric_wings(
        "Stab",
        [(0.95, -5.0), (0.95, -7.8), (3.7, -8.3), (3.7, -6.9)],
        0.0,
        0.13,
        m_air,
    )
    add_fin_yz("CantedFin_L", [(-3.8, 0.45), (-7.8, 0.45), (-8.4, 3.2), (-6.8, 3.2)], -1.15, 0.14, -0.14, m_air)
    add_fin_yz("CantedFin_R", [(-3.8, 0.45), (-7.8, 0.45), (-8.4, 3.2), (-6.8, 3.2)], 1.15, 0.14, 0.14, m_air)
    add_cylinder_y("Nozzle_L", (-0.60, -8.6, -0.05), 0.44, 0.50, 0.85, m_noz, segments=10)
    add_cylinder_y("Nozzle_R", (0.60, -8.6, -0.05), 0.44, 0.50, 0.85, m_noz, segments=10)
    export_glb(out_path)


def build_proxy_pact_swingwing(out_path):
    clear_scene()
    m_air = make_material("Pact_OliveGrey", (0.36, 0.37, 0.30), roughness=0.62, metallic=0.18)
    m_dark = make_material("Pact_Cone", (0.20, 0.22, 0.18), roughness=0.58, metallic=0.20)
    m_glass = make_material("Pact_Canopy", (0.14, 0.20, 0.22), roughness=0.14, metallic=0.62)

    # Length ~16.7 m, swept swing-wing span 10.5 m (MiG-23/27 / Su-17/24 class)
    add_lofted_fuselage(
        "Fuselage",
        [
            (-8.3, 0.65, 0.65, 0.0),
            (-4.0, 0.90, 0.88, 0.04),
            (2.2, 0.94, 0.88, 0.04),
            (5.8, 0.62, 0.56, 0.0),
            (8.4, 0.08, 0.08, -0.08),
        ],
        m_air,
        segments=10,
    )
    add_lofted_fuselage("Radome", [(6.0, 0.58, 0.52, -0.01), (8.5, 0.06, 0.06, -0.09)], m_dark, segments=10)
    add_box("Intake_L", (-0.95, 2.2, 0.08), (0.55, 3.6, 0.82), m_dark)
    add_box("Intake_R", (0.95, 2.2, 0.08), (0.55, 3.6, 0.82), m_dark)
    add_lofted_fuselage(
        "Canopy",
        [(1.5, 0.42, 0.36, 0.72), (3.8, 0.44, 0.46, 0.74), (5.5, 0.28, 0.20, 0.48)],
        m_glass,
        segments=10,
    )
    add_symmetric_wings(
        "SwingWing",
        [(0.9, 1.8), (0.9, -2.5), (5.3, -5.2), (5.3, -3.6)],
        0.35,
        0.18,
        m_air,
    )
    add_symmetric_wings(
        "Stab",
        [(0.65, -5.4), (0.65, -7.8), (2.9, -8.3), (2.9, -7.0)],
        -0.08,
        0.13,
        m_air,
    )
    add_fin_yz("VerticalFin", [(-3.6, 0.6), (-8.0, 0.6), (-8.5, 3.55), (-6.6, 3.55)], 0.0, 0.16, 0.0, m_air)
    export_glb(out_path)


def build_proxy_pact_attacker(out_path):
    clear_scene()
    m_camo = make_material("Pact_OliveBrown", (0.34, 0.32, 0.23), roughness=0.68, metallic=0.14)
    m_dark = make_material("Pact_DarkMetal", (0.18, 0.18, 0.17), roughness=0.56, metallic=0.30)
    m_glass = make_material("Pact_Canopy", (0.12, 0.18, 0.22), roughness=0.14, metallic=0.60)

    # Length ~15.5 m, span 14.4 m (Su-25 class)
    add_lofted_fuselage(
        "Fuselage",
        [
            (-7.7, 0.48, 0.56, 0.05),
            (-2.6, 0.88, 0.80, 0.02),
            (2.8, 0.84, 0.78, 0.02),
            (5.8, 0.54, 0.48, -0.05),
            (7.8, 0.12, 0.12, -0.18),
        ],
        m_camo,
        segments=10,
    )
    add_lofted_fuselage(
        "Canopy",
        [(1.2, 0.44, 0.36, 0.64), (3.4, 0.46, 0.46, 0.66), (5.2, 0.28, 0.22, 0.38)],
        m_glass,
        segments=10,
    )
    add_symmetric_wings(
        "HighStraightWing",
        [(0.75, 1.5), (0.75, -1.6), (7.2, -2.1), (7.2, -0.2)],
        0.48,
        0.22,
        m_camo,
        dihedral=-0.03,
    )
    add_cylinder_y("Nacelle_L", (-1.05, -1.6, -0.18), 0.46, 0.50, 4.6, m_dark, segments=10)
    add_cylinder_y("Nacelle_R", (1.05, -1.6, -0.18), 0.46, 0.50, 4.6, m_dark, segments=10)
    add_symmetric_wings(
        "Stab",
        [(0.45, -5.6), (0.45, -7.4), (3.0, -7.9), (3.0, -6.7)],
        0.12,
        0.13,
        m_camo,
    )
    add_fin_yz("VerticalFin", [(-4.8, 0.52), (-7.7, 0.52), (-8.1, 3.3), (-6.6, 3.3)], 0.0, 0.15, 0.0, m_camo)
    export_glb(out_path)


def build_proxy_missile_aa(out_path):
    clear_scene()
    m_body = make_material("MissileWhite", (0.86, 0.87, 0.89), roughness=0.35, metallic=0.25)
    m_fin = make_material("MissileFin", (0.28, 0.30, 0.33), roughness=0.42, metallic=0.55)
    m_glow = make_material("MotorPlume", (1.0, 0.72, 0.25), roughness=0.2, metallic=0.0, emission=(1.0, 0.62, 0.18))

    # Length ~3.7 m, diameter ~0.22 m (oversized slightly for crisp mid-range readability)
    add_lofted_fuselage(
        "Body",
        [(-1.85, 0.11, 0.11, 0.0), (1.15, 0.11, 0.11, 0.0), (1.85, 0.015, 0.015, 0.0)],
        m_body,
        segments=10,
    )
    # 4 mid-body + 4 tail cruciform fins
    add_box("MidFin_H", (0.0, 0.25, 0.0), (0.95, 0.58, 0.03), m_fin)
    add_box("MidFin_V", (0.0, 0.25, 0.0), (0.03, 0.58, 0.95), m_fin)
    add_box("TailFin_H", (0.0, -1.55, 0.0), (1.05, 0.50, 0.03), m_fin)
    add_box("TailFin_V", (0.0, -1.55, 0.0), (0.03, 0.50, 1.05), m_fin)
    # Glowing nozzle tip
    add_cylinder_y("NozzleGlow", (0.0, -2.02, 0.0), 0.05, 0.10, 0.36, m_glow, segments=8)
    export_glb(out_path)


def build_proxy_ground_armor(out_path):
    clear_scene()
    m_hull = make_material("ArmorOlive", (0.29, 0.33, 0.22), roughness=0.72, metallic=0.24)
    m_track = make_material("ArmorTrack", (0.14, 0.14, 0.13), roughness=0.85, metallic=0.35)
    m_gun = make_material("ArmorGun", (0.20, 0.22, 0.18), roughness=0.55, metallic=0.55)

    # Bottom at Z=0.0 so glTF Y=0 rests cleanly on terrain
    add_box("Track_L", (-1.45, 0.0, 0.42), (0.62, 6.9, 0.84), m_track)
    add_box("Track_R", (1.45, 0.0, 0.42), (0.62, 6.9, 0.84), m_track)
    add_box("Hull", (0.0, -0.1, 0.92), (3.1, 7.2, 0.92), m_hull)
    add_box("Glacis", (0.0, 3.3, 0.84), (3.0, 1.1, 0.65), m_hull, rot_euler=(-0.38, 0.0, 0.0))
    add_box("Turret", (0.0, -0.25, 1.72), (2.45, 3.2, 0.78), m_hull)
    add_cylinder_y("MainGun", (0.0, 3.45, 1.76), 0.11, 0.08, 4.9, m_gun, segments=8)
    export_glb(out_path)


def build_proxy_sam_tel(out_path):
    clear_scene()
    m_chassis = make_material("SamChassis", (0.28, 0.31, 0.24), roughness=0.74, metallic=0.22)
    m_dark = make_material("SamWheel", (0.13, 0.14, 0.14), roughness=0.86, metallic=0.32)
    m_can = make_material("SamCanister", (0.44, 0.46, 0.36), roughness=0.58, metallic=0.30)
    m_radar = make_material("SamRadar", (0.58, 0.60, 0.56), roughness=0.42, metallic=0.48)

    # Bottom at Z=0.0, ~9.5 m length, elevated canisters + radar mast
    add_box("Track_L", (-1.32, 0.0, 0.44), (0.55, 8.8, 0.88), m_dark)
    add_box("Track_R", (1.32, 0.0, 0.44), (0.55, 8.8, 0.88), m_dark)
    add_box("Chassis", (0.0, 0.0, 1.08), (2.95, 9.2, 1.02), m_chassis)
    add_box("Cab", (0.0, 3.25, 1.85), (2.6, 2.2, 0.85), m_chassis)
    # Angled quad launcher canisters
    for cx in (-0.85, -0.28, 0.28, 0.85):
        add_box(f"Canister_{cx:.2f}", (cx, -0.8, 2.65), (0.46, 4.8, 0.46), m_can, rot_euler=(0.48, 0.0, 0.0))
    # Radar mast & dish
    add_box("RadarMast", (0.0, -3.5, 2.85), (0.35, 0.35, 2.8), m_dark)
    add_box("RadarDish", (0.0, -3.4, 4.35), (2.1, 0.22, 0.95), m_radar, rot_euler=(-0.15, 0.0, 0.0))
    export_glb(out_path)


def main():
    args = parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    builders = [
        ("proxy_f16.glb", build_proxy_f16),
        ("proxy_heavy_fighter.glb", build_proxy_heavy_fighter),
        ("proxy_attacker.glb", build_proxy_attacker),
        ("proxy_tanker_awacs.glb", build_proxy_tanker_awacs),
        ("proxy_pact_fighter.glb", build_proxy_pact_fighter),
        ("proxy_pact_swingwing.glb", build_proxy_pact_swingwing),
        ("proxy_pact_attacker.glb", build_proxy_pact_attacker),
        ("proxy_missile_aa.glb", build_proxy_missile_aa),
        ("proxy_ground_armor.glb", build_proxy_ground_armor),
        ("proxy_sam_tel.glb", build_proxy_sam_tel),
    ]
    for filename, fn in builders:
        fn(os.path.join(args.out_dir, filename))


if __name__ == "__main__":
    main()
