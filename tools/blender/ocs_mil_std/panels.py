"""Headless Blender builders for MS25212 console faceplates, MIL-DTL-7788 lightplates, Dzus studs, and AMS-STD-595 finishes.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""

from __future__ import annotations

import math
from typing import Iterable

from . import load_mil_std_specs


def ms25212_panel_dimensions_mm(dzus_units: int) -> tuple[float, float, list[tuple[float, float]]]:
    """Return (plate_width_mm, plate_height_mm, dzus_stud_centers_mm) for an N-unit MS25212 Type I panel."""
    if dzus_units < 2:
        raise ValueError("MS25212 panel height must be at least 2 Dzus pitch units (2 * 0.375 in).")
    specs = load_mil_std_specs()["panels_dzus_ms25212"]["ms25212_type_i"]
    width_mm = float(specs["actual_plate_width_mm"])
    pitch_mm = float(specs["dzus_vertical_pitch_mm"])
    height_mm = dzus_units * pitch_mm
    half_rail_mm = float(specs["rail_center_to_center_mm"]) * 0.5
    top_z = height_mm * 0.5 - float(specs["first_notch_offset_mm"])
    bot_z = -top_z
    studs = [(-half_rail_mm, top_z), (half_rail_mm, top_z), (-half_rail_mm, bot_z), (half_rail_mm, bot_z)]
    if dzus_units >= 12:
        studs.extend([(-half_rail_mm, 0.0), (half_rail_mm, 0.0)])
    return width_mm, height_mm, studs


def make_ams_std_595_material(finish_key: str, material_name: str | None = None):
    """Create a Blender Principled BSDF material from finishes_ams_std_595.toml."""
    import bpy

    finishes = load_mil_std_specs()["finishes_ams_std_595"]["finishes"]
    if finish_key not in finishes:
        raise KeyError(f"Unknown AMS-STD-595 finish `{finish_key}` (available: {sorted(finishes)})")
    spec = finishes[finish_key]
    mname = material_name or finish_key
    existing = bpy.data.materials.get(mname)
    if existing is not None:
        return existing
    mat = bpy.data.materials.new(name=mname)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    r, g, b = spec["linear_rgb"]
    bsdf.inputs["Base Color"].default_value = (float(r), float(g), float(b), 1.0)
    bsdf.inputs["Roughness"].default_value = float(spec["roughness"])
    bsdf.inputs["Metallic"].default_value = float(spec["metallic"])
    return mat


def build_mil_dtl_7788_lightplate(
    name: str,
    width_mm: float,
    height_mm: float,
    location_m: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    dzus_centers_mm: Iterable[tuple[float, float]] = (),
    face_material=None,
    backplate_material=None,
    stud_material=None,
    parent=None,
):
    """Build a beveled MIL-DTL-7788 acrylic lightplate over an aluminum backplate with Dzus quarter-turn studs."""
    import bmesh
    import bpy

    specs = load_mil_std_specs()["panels_dzus_ms25212"]
    lp = specs["mil_dtl_7788_type_iii_lightplate"]
    dz = specs["dzus_stud_aj5"]

    face_mat = face_material or make_ams_std_595_material("FS_37038_INSIGNIA_FLAT_BLACK")
    back_mat = backplate_material or make_ams_std_595_material("FS_36231_DARK_GULL_GRAY")
    fastener_mat = stud_material or make_ams_std_595_material("CADMIUM_CHROMATE_STEEL")

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(face_mat)
    obj.data.materials.append(back_mat)
    obj.data.materials.append(fastener_mat)

    bm = bmesh.new()
    mm_to_m = 0.001

    # 1. Beveled acrylic lightplate (local +Z up, -Y facing pilot or +Z thickness depending on panel mount;
    # authored in panel-local XY plane with +Z outward normal, then placed via location_m / rot_deg).
    t_face = float(lp["acrylic_faceplate_thickness_mm"]) * mm_to_m
    chamfer = float(lp["outer_chamfer_mm"]) * mm_to_m
    hw = (width_mm * 0.5 - float(lp["backplate_edge_reveal_mm"])) * mm_to_m
    hh = (height_mm * 0.5 - float(lp["backplate_edge_reveal_mm"])) * mm_to_m

    b0 = [bm.verts.new((-hw, -hh, 0.0)), bm.verts.new((hw, -hh, 0.0)), bm.verts.new((hw, hh, 0.0)), bm.verts.new((-hw, hh, 0.0))]
    b1 = [bm.verts.new((-hw, -hh, t_face - chamfer)), bm.verts.new((hw, -hh, t_face - chamfer)), bm.verts.new((hw, hh, t_face - chamfer)), bm.verts.new((-hw, hh, t_face - chamfer))]
    b2 = [
        bm.verts.new((-hw + chamfer, -hh + chamfer, t_face)),
        bm.verts.new((hw - chamfer, -hh + chamfer, t_face)),
        bm.verts.new((hw - chamfer, hh - chamfer, t_face)),
        bm.verts.new((-hw + chamfer, hh - chamfer, t_face)),
    ]
    top_f = bm.faces.new(b2)
    top_f.material_index = 0
    bot_f = bm.faces.new(list(reversed(b0)))
    bot_f.material_index = 0
    for i in range(4):
        j = (i + 1) % 4
        f_side = bm.faces.new([b0[i], b0[j], b1[j], b1[i]])
        f_cham = bm.faces.new([b1[i], b1[j], b2[j], b2[i]])
        f_side.material_index = 0
        f_cham.material_index = 0

    # 2. Aluminum backing sub-plate
    t_back = float(lp["aluminum_backplate_thickness_mm"]) * mm_to_m
    bhw = width_mm * 0.5 * mm_to_m
    bhh = height_mm * 0.5 * mm_to_m
    k0 = [bm.verts.new((-bhw, -bhh, -t_back)), bm.verts.new((bhw, -bhh, -t_back)), bm.verts.new((bhw, bhh, -t_back)), bm.verts.new((-bhw, bhh, -t_back))]
    k1 = [bm.verts.new((-bhw, -bhh, 0.0)), bm.verts.new((bhw, -bhh, 0.0)), bm.verts.new((bhw, bhh, 0.0)), bm.verts.new((-bhw, bhh, 0.0))]
    for f in (bm.faces.new(k1), bm.faces.new(list(reversed(k0)))):
        f.material_index = 1
    for i in range(4):
        j = (i + 1) % 4
        fs = bm.faces.new([k0[i], k0[j], k1[j], k1[i]])
        fs.material_index = 1

    # 3. Turned Dzus quarter-turn domed slotted fastener heads
    r_stud = float(dz["head_diameter_mm"]) * 0.5 * mm_to_m
    h_crown = float(dz["head_crown_height_mm"]) * mm_to_m
    segs = 20
    for sx_mm, sz_mm in dzus_centers_mm:
        cx, cy = sx_mm * mm_to_m, sz_mm * mm_to_m
        ring_base = [
            bm.verts.new((cx + r_stud * math.cos(2.0 * math.pi * s / segs), cy + r_stud * math.sin(2.0 * math.pi * s / segs), 0.0))
            for s in range(segs)
        ]
        ring_mid = [
            bm.verts.new((cx + r_stud * 0.88 * math.cos(2.0 * math.pi * s / segs), cy + r_stud * 0.88 * math.sin(2.0 * math.pi * s / segs), t_face + h_crown * 0.55))
            for s in range(segs)
        ]
        apex = bm.verts.new((cx, cy, t_face + h_crown))
        for s in range(segs):
            sn = (s + 1) % segs
            f1 = bm.faces.new([ring_base[s], ring_base[sn], ring_mid[sn], ring_mid[s]])
            f2 = bm.faces.new([ring_mid[s], ring_mid[sn], apex])
            f1.material_index = 2
            f2.material_index = 2

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj.location = location_m
    obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    if parent is not None:
        obj.parent = parent
    return obj
