"""Headless Blender builders for MIL-DTL-3950 toggles, MS25224 guards, MS25041 lamps, MS25165 gear wheels & MS33638 bezels.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""

from __future__ import annotations

import math

from . import load_mil_std_specs
from .panels import make_ams_std_595_material

VALID_OCS_CONTROL_KINDS = {
    "momentary",
    "toggle_2pos",
    "toggle_3pos",
    "rotary",
    "axis_lever",
    "guard",
    "indicator_lamp",
}

VALID_OCS_SOUND_PROFILES = {
    "bat_toggle_snap",
    "locking_toggle_pull",
    "guard_cover_flip",
    "pushbutton_momentary",
    "rotary_detent",
    "rotary_smooth",
    "gear_handle_clunk",
    "flap_lever_detent",
    "throttle_detent",
    "canopy_latch_heavy",
    "axis_mechanical",
    "silent_lamp",
}


def stamp_ocs_control_extras(
    obj,
    control_id: str,
    control_kind: str,
    seat_id: int = 0,
    axis: str | None = None,
    range_deg: float | None = None,
    detents: str | None = None,
    sound_profile: str | None = None,
):
    """Attach convention-validated OpenCombatSim glTF custom properties (`ARCHITECTURE.md` Section 3.3)."""
    if control_kind not in VALID_OCS_CONTROL_KINDS:
        raise ValueError(f"Invalid ocs_control_kind `{control_kind}` (expected {sorted(VALID_OCS_CONTROL_KINDS)})")
    if sound_profile is not None and sound_profile not in VALID_OCS_SOUND_PROFILES:
        raise ValueError(f"Invalid ocs_sound_profile `{sound_profile}` (expected {sorted(VALID_OCS_SOUND_PROFILES)})")
    obj["ocs_control_id"] = str(control_id)
    obj["ocs_control_kind"] = str(control_kind)
    obj["ocs_seat_id"] = int(seat_id)
    if axis is not None:
        obj["ocs_axis"] = str(axis)
    if range_deg is not None:
        obj["ocs_range_deg"] = float(range_deg)
    if detents is not None:
        obj["ocs_detents"] = str(detents)
    if sound_profile is not None:
        obj["ocs_sound_profile"] = str(sound_profile)
    return obj


def _lathe_profile_bmesh(profile_rz_mm: list[tuple[float, float]], segs: int = 24, cap_top: bool = True, cap_bot: bool = False):
    import bmesh
    import bpy

    bm = bmesh.new()
    mm = 0.001
    rings = []
    for r_mm, z_mm in profile_rz_mm:
        r = max(0.00005, float(r_mm) * mm)
        z = float(z_mm) * mm
        rings.append(
            [
                bm.verts.new((r * math.cos(2.0 * math.pi * i / segs), r * math.sin(2.0 * math.pi * i / segs), z))
                for i in range(segs)
            ]
        )
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new([r0[i], r0[j], r1[j], r1[i]]).smooth = True
    if cap_bot and rings:
        bm.faces.new(list(reversed(rings[0])))
    if cap_top and rings:
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def build_ms24523_toggle(
    name: str,
    control_id: str,
    control_kind: str = "toggle_2pos",
    seat_id: int = 0,
    location_m: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    axis: str = "x",
    parent=None,
    sound_profile: str | None = "bat_toggle_snap",
    exposed_bushing_mm: float = 4.2,
):
    """Build an exact-dimension MS24523 / MS27407 flat hex nut + smooth round collar + hinge-pivoted bat actuator."""
    import bpy

    sw = load_mil_std_specs()["switches_mil_s_3950"]["ms24523_bat_toggle"]
    steel_mat = make_ams_std_595_material("CADMIUM_CHROMATE_STEEL")

    # Static 9/16 in flat hex mounting nut (segs=6) + separate smooth round threaded collar (segs=12)
    r_bush = float(sw["bushing_outer_diameter_mm"]) * 0.5
    h_bush = max(3.2, float(exposed_bushing_mm))
    h_nut = min(2.0, h_bush * 0.5)
    r_nut = float(sw["hex_nut_across_flats_mm"]) * 0.55
    bm_base = _lathe_profile_bmesh([(r_nut, 0.0), (r_nut, h_nut - 0.25), (r_nut * 0.94, h_nut), (r_bush * 0.95, h_nut)], segs=6, cap_top=False)
    for f in bm_base.faces:
        f.smooth = False
    bm_collar = _lathe_profile_bmesh([(r_bush, h_nut - 0.1), (r_bush, h_bush - 0.2), (r_bush * 0.92, h_bush), (r_bush * 0.55, h_bush)], segs=12, cap_top=True)
    base_mesh = bpy.data.meshes.new(f"{name}_BushingMesh")
    collar_mesh = bpy.data.meshes.new(f"{name}_CollarTmp")
    bm_collar.to_mesh(collar_mesh)
    bm_collar.free()
    bm_base.from_mesh(collar_mesh)
    bpy.data.meshes.remove(collar_mesh)
    bm_base.to_mesh(base_mesh)
    bm_base.free()
    base_obj = bpy.data.objects.new(f"{name}_Bushing", base_mesh)
    bpy.context.collection.objects.link(base_obj)
    base_obj.data.materials.append(steel_mat)
    base_obj.location = location_m
    base_obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    if parent is not None:
        base_obj.parent = parent

    # Articulated bat handle pivoted at top of bushing
    r_root = float(sw["bat_root_diameter_mm"]) * 0.5
    r_tip = float(sw["bat_tip_diameter_mm"]) * 0.5
    h_bat = float(sw["bat_length_from_bushing_mm"])
    bm_bat = _lathe_profile_bmesh(
        [
            (r_root, 0.0),
            (r_root * 1.15, h_bat * 0.35),
            (r_tip * 0.92, h_bat - r_tip),
            (r_tip, h_bat - r_tip * 0.45),
            (r_tip * 0.62, h_bat - r_tip * 0.08),
        ],
        segs=12,
        cap_top=True,
        cap_bot=True,
    )
    bat_mesh = bpy.data.meshes.new(f"{name}_BatMesh")
    bm_bat.to_mesh(bat_mesh)
    bm_bat.free()
    bat_obj = bpy.data.objects.new(name, bat_mesh)
    bpy.context.collection.objects.link(bat_obj)
    bat_obj.data.materials.append(steel_mat)
    bat_obj.parent = base_obj
    bat_obj.location = (0.0, 0.0, h_bush * 0.001)

    total_throw = float(sw["throw_half_angle_deg"]) * 2.0
    detents = "0.0,0.5,1.0" if control_kind == "toggle_3pos" else "0.0,1.0"
    stamp_ocs_control_extras(
        bat_obj,
        control_id,
        control_kind,
        seat_id=seat_id,
        axis=axis,
        range_deg=total_throw,
        detents=detents,
        sound_profile=sound_profile,
    )
    return base_obj, bat_obj


def build_ms25041_ptt_lamp(
    name: str,
    control_id: str,
    lens_color_srgb: tuple[float, float, float] = (0.06, 0.68, 0.24),
    seat_id: int = 0,
    location_m: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    parent=None,
    sound_profile: str | None = "silent_lamp",
):
    """Build an MS25041 knurled press-to-test indicator lamp assembly."""
    import bpy

    spec = load_mil_std_specs()["lamps_knobs_grips"]["ms25041_press_to_test_lamp"]
    collar_mat = make_ams_std_595_material("FS_37038_INSIGNIA_FLAT_BLACK")

    lens_mat = bpy.data.materials.new(name=f"{name}_LensMat")
    lens_mat.use_nodes = True
    bsdf = lens_mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*lens_color_srgb, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.16
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*lens_color_srgb, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 0.45

    r_col = float(spec["knurled_collar_outer_diameter_mm"]) * 0.5
    h_col = float(spec["collar_height_mm"])
    r_lens = float(spec["lens_dome_diameter_mm"]) * 0.5
    h_lens = float(spec["lens_protrusion_from_collar_mm"])

    bm = _lathe_profile_bmesh(
        [
            (r_col, 0.0),
            (r_col, h_col * 0.85),
            (r_lens * 1.04, h_col),
            (r_lens, h_col + h_lens * 0.55),
            (r_lens * 0.65, h_col + h_lens * 0.90),
            (r_lens * 0.20, h_col + h_lens),
        ],
        segs=28,
        cap_top=True,
    )
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(collar_mat)
    obj.data.materials.append(lens_mat)
    for poly in obj.data.polygons:
        if poly.center.z > (h_col * 0.95) * 0.001:
            poly.material_index = 1
    obj.location = location_m
    obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    if parent is not None:
        obj.parent = parent
    stamp_ocs_control_extras(obj, control_id, "indicator_lamp", seat_id=seat_id, sound_profile=sound_profile)
    return obj


def build_ms25165_gear_wheel_knob(name: str = "GearHandleWheel", parent=None):
    """Build a ribbed translucent MS25165 landing-gear tire/wheel knob."""
    import bmesh
    import bpy

    spec = load_mil_std_specs()["lamps_knobs_grips"]["ms25165_landing_gear_wheel_knob"]
    r_out = float(spec["wheel_outer_diameter_mm"]) * 0.5 * 0.001
    half_t = float(spec["wheel_thickness_mm"]) * 0.5 * 0.001
    ribs = int(spec["tread_rib_count"])
    segs = ribs * 2

    ruby_mat = bpy.data.materials.new(name=f"{name}_RubyTranslucent")
    ruby_mat.use_nodes = True
    bsdf = ruby_mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.52, 0.02, 0.015, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.22

    bm = bmesh.new()
    rings = []
    for x_off, rad_scale in ((-half_t, 0.72), (-half_t * 0.78, 0.96), (0.0, 1.0), (half_t * 0.78, 0.96), (half_t, 0.72)):
        ring = []
        for i in range(segs):
            ang = 2.0 * math.pi * i / segs
            rib_bump = 1.0 + (0.035 if (i % 2 == 0 and abs(x_off) < half_t * 0.85) else 0.0)
            r = r_out * rad_scale * rib_bump
            ring.append(bm.verts.new((x_off, r * math.cos(ang), r * math.sin(ang))))
        rings.append(ring)

    for r0, r1 in zip(rings, rings[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new([r0[i], r0[j], r1[j], r1[i]]).smooth = True
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(ruby_mat)
    if parent is not None:
        obj.parent = parent
    return obj
