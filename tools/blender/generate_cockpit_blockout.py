"""Headless Blender generator for OpenCombatSim's convention-based 2-seat cockpit blockout (.glb).

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

Usage:
    blender -b --factory-startup --python-exit-code 1 -P tools/blender/generate_cockpit_blockout.py -- --out assets/cockpits/generic_2seat_blockout.glb
"""

import argparse
import math
import os
import sys
import bpy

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
    parser.add_argument("--out", required=True, help="Output .glb path")
    return parser.parse_args(argv)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_material(name, base_color, roughness=0.5, metallic=0.1, emission=None, alpha=1.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        mat.blend_method = "BLEND"
    if emission is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 1.6
    return mat


def add_box(name, loc, scale, mat, rot_deg=(0.0, 0.0, 0.0), extras=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    obj.data.materials.append(mat)
    if extras:
        for k, v in extras.items():
            obj[k] = v
    return obj


def main():
    args = parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    clear_scene()

    # Convention materials (bound automatically by WebGPU Console & UE5)
    mat_hud = make_material("OCS_HUD", (0.12, 0.85, 0.35), roughness=0.05, emission=(0.1, 0.9, 0.35), alpha=0.35)
    mat_mfd_left = make_material("OCS_MFD_LEFT", (0.04, 0.16, 0.08), roughness=0.15, emission=(0.08, 0.55, 0.22))
    mat_mfd_right = make_material("OCS_MFD_RIGHT", (0.04, 0.14, 0.18), roughness=0.15, emission=(0.08, 0.45, 0.72))
    mat_rwr = make_material("OCS_RWR", (0.04, 0.14, 0.06), roughness=0.15, emission=(0.15, 0.78, 0.25))
    mat_tub = make_material("OCS_COCKPIT_DARK", (0.08, 0.09, 0.11), roughness=0.72, metallic=0.35)
    mat_metal = make_material("OCS_ACCENT_METAL", (0.28, 0.31, 0.36), roughness=0.45, metallic=0.75)
    mat_switch = make_material("OCS_SWITCH_CAP", (0.72, 0.56, 0.14), roughness=0.4, metallic=0.3)
    mat_amber = make_material("OCS_SWITCH_WARN", (0.85, 0.22, 0.18), roughness=0.35, metallic=0.2)

    # Cockpit structural tub & canopy frame (Blender Z-up, +Y forward)
    add_box("CockpitTubFloor", (0.0, 0.0, 0.0), (0.96, 3.30, 0.08), mat_tub)
    add_box("SideWallLeft", (-0.48, 0.0, 0.32), (0.06, 3.25, 0.62), mat_tub)
    add_box("SideWallRight", (0.48, 0.0, 0.32), (0.06, 3.25, 0.62), mat_tub)
    add_box("FrontConsoleHood", (0.0, 1.25, 0.56), (0.88, 0.48, 0.42), mat_tub)
    add_box("RearConsoleHood", (0.0, -0.35, 0.64), (0.88, 0.44, 0.42), mat_tub)

    # Ejection seats: Seat 0 (Pilot forward), Seat 1 (WSO/RIO aft)
    add_box("PilotEjectionSeat", (0.0, 0.42, 0.44), (0.48, 0.46, 0.84), mat_metal)
    add_box("WsoEjectionSeat", (0.0, -1.10, 0.54), (0.48, 0.46, 0.88), mat_metal)

    # Dynamic display surfaces bound by material name
    add_box("HudCombinerGlass", (0.0, 1.18, 0.90), (0.26, 0.02, 0.22), mat_hud, rot_deg=(-38.0, 0.0, 0.0))
    add_box("PilotMfdLeft", (-0.22, 1.04, 0.55), (0.17, 0.02, 0.17), mat_mfd_left, rot_deg=(-14.0, 0.0, 0.0))
    add_box("PilotMfdRight", (0.22, 1.04, 0.55), (0.17, 0.02, 0.17), mat_mfd_right, rot_deg=(-14.0, 0.0, 0.0))
    add_box("PilotRwrScope", (-0.34, 1.04, 0.72), (0.10, 0.02, 0.10), mat_rwr, rot_deg=(-14.0, 0.0, 0.0))

    # WSO aft displays
    add_box("WsoMfdLeft", (-0.20, -0.52, 0.64), (0.19, 0.02, 0.19), mat_mfd_left, rot_deg=(-14.0, 0.0, 0.0))
    add_box("WsoMfdRight", (0.20, -0.52, 0.64), (0.19, 0.02, 0.19), mat_mfd_right, rot_deg=(-14.0, 0.0, 0.0))

    # Pilot (Seat 0) interactive controls bound by glTF custom properties
    add_box(
        "MasterArmSwitch",
        (-0.34, 0.98, 0.60),
        (0.03, 0.05, 0.05),
        mat_amber,
        extras={
            "ocs_control_id": "master_arm_sw",
            "ocs_control_kind": "toggle_2pos",
            "ocs_seat_id": 0,
            "ocs_axis": "x",
            "ocs_range_deg": 35.0,
        },
    )
    add_box(
        "LandingGearHandle",
        (-0.37, 0.90, 0.44),
        (0.04, 0.08, 0.04),
        mat_switch,
        extras={
            "ocs_control_id": "gear_handle",
            "ocs_control_kind": "toggle_2pos",
            "ocs_seat_id": 0,
            "ocs_axis": "x",
            "ocs_range_deg": 40.0,
        },
    )
    add_box(
        "CanopyLatchLever",
        (-0.42, 0.55, 0.54),
        (0.04, 0.11, 0.04),
        mat_switch,
        extras={
            "ocs_control_id": "canopy_lever",
            "ocs_control_kind": "toggle_2pos",
            "ocs_seat_id": 0,
            "ocs_axis": "y",
            "ocs_range_deg": 45.0,
        },
    )
    add_box(
        "PilotThrottleLever",
        (-0.36, 0.64, 0.42),
        (0.07, 0.12, 0.09),
        mat_metal,
        extras={
            "ocs_control_id": "throttle_lever",
            "ocs_control_kind": "axis_lever",
            "ocs_seat_id": 0,
            "ocs_axis": "x",
            "ocs_range_deg": 55.0,
            "ocs_detents": "0.78",
        },
    )
    add_box(
        "PilotControlStick",
        (0.35, 0.64, 0.46),
        (0.05, 0.05, 0.22),
        mat_metal,
        extras={
            "ocs_control_id": "control_stick",
            "ocs_control_kind": "axis_lever",
            "ocs_seat_id": 0,
            "ocs_axis": "x",
            "ocs_range_deg": 24.0,
        },
    )
    add_box(
        "IcpButton1",
        (0.0, 1.03, 0.72),
        (0.05, 0.03, 0.04),
        mat_switch,
        extras={
            "ocs_control_id": "icp_1",
            "ocs_control_kind": "momentary",
            "ocs_seat_id": 0,
        },
    )
    add_box(
        "HotasTmsUp",
        (0.35, 0.66, 0.58),
        (0.025, 0.025, 0.025),
        mat_amber,
        extras={
            "ocs_control_id": "hotas_tms_up",
            "ocs_control_kind": "momentary",
            "ocs_seat_id": 0,
        },
    )

    # WSO/RIO (Seat 1) interactive controls
    add_box(
        "WsoSensorModeSwitch",
        (-0.35, -0.58, 0.56),
        (0.04, 0.05, 0.04),
        mat_switch,
        extras={
            "ocs_control_id": "wso_sensor_mode",
            "ocs_control_kind": "toggle_3pos",
            "ocs_seat_id": 1,
            "ocs_axis": "x",
            "ocs_range_deg": 30.0,
        },
    )
    add_box(
        "WsoLaserArmSwitch",
        (-0.35, -0.68, 0.56),
        (0.03, 0.05, 0.04),
        mat_amber,
        extras={
            "ocs_control_id": "wso_laser_arm",
            "ocs_control_kind": "toggle_2pos",
            "ocs_seat_id": 1,
        },
    )
    add_box(
        "WsoHandController",
        (0.35, -0.82, 0.52),
        (0.05, 0.05, 0.18),
        mat_metal,
        extras={
            "ocs_control_id": "wso_tdc_stick",
            "ocs_control_kind": "axis_lever",
            "ocs_seat_id": 1,
            "ocs_axis": "y",
            "ocs_range_deg": 20.0,
        },
    )

    bpy.ops.export_scene.gltf(
        filepath=args.out,
        export_format="GLB",
        export_extras=True,
        export_yup=True,
        export_copyright=ASSET_COPYRIGHT,
    )
    print(f"Exported convention-validated 2-seat cockpit blockout to {args.out}")


if __name__ == "__main__":
    main()
