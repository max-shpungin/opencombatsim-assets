"""Run only in the Motion editor via run.py. All actors come from ImportScene.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
import math
from pathlib import Path
import struct
import sys
import uuid

import unreal as ue

TASK = Path(__file__).resolve().parent
OUT = TASK / "_renders"
GLB = TASK.parent / "p02_f5e_gear_flap_panel/f5e_gear_flap_panel.glb"
sys.dont_write_bytecode = True
sys.path.insert(0, str(TASK.parent / "ue5_harness"))
from source_contract import read_source, require
from capture import to_ue

GEAR, LEVER, THUMB, BRAKE = "gear_handle", "flap_lever", "flap_thumb_switch", "speed_brake_switch"
LAMPS = ["gear_down_lamp_" + key for key in "nlr"]
# Local points on the handle rim, paddle, ribbed slider and rocker, in imported cm.
AIM = {GEAR: (.60, 4.57, -1.76), LEVER: (0, 3.45, .30),
       THUMB: (.47, 0, 0), BRAKE: (2.33, 0, 0)}
# Focus in source meters, yaw and elevation in radians, distance in meters.
VIEWS = {
    GEAR: ((-.245, -.225, -.695), .47, .10, .204),
    LEVER: ((-.406, -.376, -.305), .75, .47, .135),
    THUMB: ((-.301, -.296, -.385), 1.26, .23, .077),
    BRAKE: ((-.300, -.287, -.386), 1.02, .32, .074),
}
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)
ASSETS = ue.get_editor_subsystem(ue.EditorAssetSubsystem)
WORLD = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()


def xyz(v):
    return [round(i, 6) for i in (v.x, v.y, v.z)]


def pose(c):
    r = c.relative_rotation
    return dict(local_cm=xyz(c.relative_location), world_cm=xyz(c.get_world_location()),
                rpy_deg=[round(i, 5) for i in (r.roll, r.pitch, r.yaw)])


def audit_materials(materials, images, bindings):
    textures, wires = {}, {}
    for name, expected in bindings.items():
        params = materials[name].get_editor_property("texture_parameter_values")
        actual = {str(p.parameter_info.name): p.parameter_value.get_name() for p in params}
        require(actual == expected, f"{name}: incorrect map wiring {actual}")
        wires[name] = actual
        for p in params:
            tex = p.parameter_value
            key = tex.get_name()
            srgb = tex.get_editor_property("srgb")
            flip = tex.get_editor_property("flip_green_channel")
            normal = tex.get_editor_property("compression_settings") == ue.TextureCompressionSettings.TC_NORMALMAP
            require(srgb == key.endswith("_Color") and flip == normal == key.endswith("_Normal"),
                    f"{key}: color space or green channel mismatch")
            textures[key] = dict(srgb=srgb, flip_green=flip, normal_map=normal)
    require(set(textures) == set(images), "Lost P-02 maps")
    return textures, wires


def import_panel():
    expected, images, bindings, digest = read_source(GLB)
    before = set(ACTORS.get_all_level_actors())
    manager = ue.InterchangeManager.get_interchange_manager_scripted()
    src = manager.create_source_data(str(GLB))
    params = ue.ImportAssetParameters()
    params.is_automated = True
    dest = "/Game/P07/Run_" + uuid.uuid4().hex[:8]
    require(manager.import_scene(dest, src, params), "Interchange ImportScene failed")
    ue.AutomationLibrary.finish_loading_before_screenshot()
    actors = [a for a in ACTORS.get_all_level_actors() if a not in before]
    by_name = {a.get_actor_label(): a.get_component_by_class(ue.SceneComponent) for a in actors}
    require(len(actors) == len(expected) + 1 and set(by_name) == set(expected) | {"Scene"},
            f"Unexpected scene hierarchy {list(by_name)}")
    editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
    for c in by_name.values():
        c.set_mobility(ue.ComponentMobility.MOVABLE)
    # A single world alignment keeps all authored parent and local pivot transforms.
    by_name["Scene"].set_relative_rotation(ue.Rotator(yaw=90), False, True)
    raw = GLB.read_bytes()
    nodes = json.loads(raw[20:20 + struct.unpack_from("<I", raw, 12)[0]])["nodes"]
    names = [n["name"].replace(" ", "_") for n in nodes]
    parents = {names[i]: names[j] for j, n in enumerate(nodes) for i in n.get("children", [])}
    info, controls, materials, parts = {}, {}, {}, {}
    for i, name in enumerate(names):
        c = by_name[name]
        row = expected[name]
        parent = parents.get(name, "Scene")
        require(isinstance(c, ue.StaticMeshComponent) and c.get_attach_parent() == by_name[parent],
                f"{name}: missing imported mesh or attachment")
        mesh = c.static_mesh
        source = mesh.get_editor_property("asset_import_data")
        require(isinstance(source, ue.InterchangeAssetImportData)
                and Path(source.get_first_filename()).resolve() == GLB, f"{name}: wrong source")
        options = editor.get_nanite_settings(mesh)
        if options.enabled:
            options.enabled = False
            editor.set_nanite_settings(mesh, options, True)
        # Keep the imported bodies and visibility responses, including occluders.
        slots = [c.get_material(j) for j in range(c.get_num_materials())]
        labels = [m.get_name() for m in slots]
        require(labels == row["slots"], f"{name}: incorrect slots {labels}")
        materials.update(zip(labels, slots))
        user = c.get_asset_user_data_of_class(ue.InterchangeUserData)
        require(user, f"{name}: no Interchange user data")
        fields = {str(k): str(v) for k, v in user.get_editor_property("metadata").items()
                  if str(k).startswith("ocs_")}
        tags = {str(k): str(v) for k, v in ASSETS.get_metadata_tag_values(mesh).items()
                if ".ocs_" in str(k)}
        require(tags == {f"INTERCHANGE.{name}.{k}": v for k, v in fields.items()},
                f"{name}: mesh and component metadata differ")
        require(fields.keys() == row["extras"].keys(), f"{name}: field mismatch")
        for key, original in row["extras"].items():
            value = fields[key] if isinstance(original, str) else float(fields[key])
            require(value == original, f"{name}: {key} changed")
        x, y, z = nodes[i]["translation"]
        local = pose(c)
        err = math.dist(local["local_cm"], [100*x, 100*z, 100*y])
        require(err < .0001 and xyz(c.relative_scale3d) == [1, 1, 1], f"{name}: pivot drift")
        parts[name] = dict(parent=parent, mesh=mesh.get_name(), component=c.get_path_name(),
                           slots=labels, pivot_error_cm=round(err, 8), **local)
        if fields:
            key = fields["ocs_control_id"]
            require(key not in controls, f"Duplicate control {key}")
            controls[key] = c
            info[key] = dict(node=name, user_data=fields, mesh_tags=tags,
                             sound_profile=fields.get("ocs_sound_profile", fields["ocs_control_kind"]))
    textures, wires = audit_materials(materials, images, bindings)
    report = dict(source=GLB.name, sha256=digest, method="InterchangeManager.import_scene",
                  frame="Local (x,z,y) cm scaled from glTF meters at 100 UU/m. Scene yaw +90 for world (-z,x,y).",
                  parts=parts, bindings=info, textures=textures, material_maps=wires)
    return controls, report


def camera_for(key):
    focus, yaw, pitch, distance = VIEWS[key]
    direction = (math.cos(pitch)*math.sin(yaw), math.sin(pitch), math.cos(pitch)*math.cos(yaw))
    eye = to_ue(*(v + d*distance for v, d in zip(focus, direction)))
    return eye, ue.MathLibrary.find_look_at_rotation(eye, to_ue(*focus))


class Studio:
    def __init__(self):
        for direction, strength, color, spec in [
            ((.55, .80, .52), 2.0, (1., .95, .86), 1.),
            ((-.60, .50, .82), .85, (.67, .83, 1.), .25),
            ((.45, -.54, -.68), .60, (.84, .93, 1.), .16),
        ]:
            rot = ue.MathLibrary.find_look_at_rotation(to_ue(*direction), ue.Vector())
            actor = ACTORS.spawn_actor_from_class(ue.DirectionalLight, ue.Vector(), rot, transient=True)
            comp = actor.get_component_by_class(ue.DirectionalLightComponent)
            comp.set_mobility(ue.ComponentMobility.MOVABLE)
            comp.set_intensity(strength)
            comp.set_light_color(ue.LinearColor(*color, 1.))
            comp.set_specular_scale(spec)
            comp.set_cast_shadows(False)
        self.camera = ACTORS.spawn_actor_from_class(ue.SceneCapture2D, ue.Vector(), transient=True)
        self.capture = self.camera.get_component_by_class(ue.SceneCaptureComponent2D)
        self.capture.capture_every_frame = self.capture.capture_on_movement = False
        self.capture.capture_source = ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR
        self.capture.fov_angle = 59
        self.target = ue.RenderingLibrary.create_render_target2d(
            WORLD, 960, 800, ue.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        self.capture.texture_target = self.target
        ue.SystemLibrary.execute_console_command(WORLD, "r.Tonemapper.Quality 2")
        ue.AutomationLibrary.finish_loading_before_screenshot()
        self.frames = {}

    def capture_stop(self, key, value, tick):
        label = f"{key}_{tick}"
        if label in self.frames:
            return
        eye, rot = camera_for(key)
        self.camera.set_actor_location_and_rotation(eye, rot, False, True)
        self.capture.capture_scene()
        ue.RenderingLibrary.read_render_target_pixel(WORLD, self.target, 0, 0)
        ue.AutomationLibrary.finish_loading_before_screenshot()
        self.capture.capture_scene()
        options = ue.ImageWriteOptions()
        options.format = ue.DesiredImageFormat.JPG
        options.compression_quality = 96
        options.async_ = False
        ue.ImageWriteBlueprintLibrary.export_to_disk(self.target, str(OUT / f"{label}.jpg"), options)
        self.frames[label] = dict(file=f"{label}.jpg", tick=tick, value=value, eye_cm=xyz(eye))


def make_lens(c):
    index, = [i for i in range(c.get_num_materials()) if c.get_material(i).get_name().endswith("_LensMat")]
    return c.create_dynamic_material_instance(index, c.get_material(index))


def sample(bridge, controls, info, lamps, neutral, apply):
    values = {k: bridge.read_switch(k) for k in AIM}
    gear = bridge.read_gear_gauge()
    require(gear in (0, 1), "Invalid gear gauge")
    if apply:
        # Only this block may move controls or drive a material. No request is an input.
        for key, value in values.items():
            fields = info[key]["user_data"]
            throw = float(fields["ocs_range_deg"])
            c = controls[key]
            require(value in range(2 if key == GEAR else 3), f"Invalid readback {key}: {value}")
            if key == THUMB:
                c.set_relative_location(neutral + ue.Vector(0, -.42, -.122)*(value-1), False, True)
            elif fields["ocs_axis"] == "x":
                roll = (value-1)*throw if key == GEAR else (1-value)*throw/2
                c.set_relative_rotation(ue.Rotator(roll=roll), False, True)
            elif fields["ocs_axis"] == "y":
                c.set_relative_rotation(ue.Rotator(yaw=(1-value)*throw/2), False, True)
            else:
                raise ValueError(f"Unknown hinge {key}")
        for mid in lamps:
            mid.set_vector_parameter_value("EmissiveFactor", ue.LinearColor(.012*gear, .72*gear, .13*gear, 1.))
    colors = [mid.get_vector_parameter_value("EmissiveFactor") for mid in lamps]
    return dict(switches=values, gear_down=gear, poses={k: pose(controls[k]) for k in AIM},
                hub_cm=xyz(controls["gear_warning_lamp"].get_world_location()),
                emissive_rgb=[[round(v, 4) for v in (rgb.r, rgb.g, rgb.b)] for rgb in colors])


def main():
    controls, scene = import_panel()
    info = scene["bindings"]
    ue.log(f"P07 Imported {len(controls)} controls")
    pos = controls[THUMB].relative_location
    neutral = ue.Vector(pos.x, pos.y, pos.z)
    lamps = [make_lens(controls[k]) for k in LAMPS]
    studio = Studio()
    bridge = ue.new_object(ue.OCSPivotBridge)
    try:
        seat, = {int(info[k]["user_data"]["ocs_seat_id"]) for k in (*AIM, *LAMPS)}
        # The default F-16 drops unknown IDs. This CI host keeps generic switch entries.
        platform = "A-10C"
        entity = bridge.open_panel(seat, platform)
        require(entity, "Cannot open Rust simulation")
        initial = {k: bridge.read_switch(k) for k in AIM}
        for key in AIM:
            fields = info[key]["user_data"]
            stops = {"toggle_2pos": 2, "toggle_3pos": 3}[fields["ocs_control_kind"]]
            require(bridge.bind_pivot(controls[key], fields["ocs_control_id"], stops), f"Cannot bind {key}")
        setup_hash = bridge.step_panel()
        require(setup_hash, "Cannot initialize detents")
        args = bridge, controls, info, lamps, neutral
        before = sample(*args, apply=True)
        events = []
        for trial, key in enumerate([None, GEAR, GEAR, *([LEVER]*3), *([THUMB]*3), *([BRAKE]*3)]):
            tick = trial + 2
            if key:
                studio.capture_stop(key, before["switches"][key], tick)
                eye, _ = camera_for(key)
                aim = ue.MathLibrary.transform_location(controls[key].get_world_transform(), ue.Vector(*AIM[key]))
                end = eye + (aim-eye)*1.25
            else:
                eye, end = ue.Vector(), ue.Vector(0, 100, 0)
            ray = json.loads(bridge.click_ray(eye, end))
            ue.log(f"P07 Trial {trial} {key} {ray}")
            require(ray["sent"] == (key or "") and ray["callbacks"] == int(bool(key)), "Wrong ray result")
            pending = sample(*args, apply=False)
            require(pending == before, "Premature movement or readback")
            step_hash = bridge.step_panel()
            require(step_hash, "Rust step failed")
            after = sample(*args, apply=True)
            if key:
                studio.capture_stop(key, after["switches"][key], tick+1)
            events.append(dict(control=key, start_cm=xyz(eye), end_cm=xyz(end), ray=ray,
                               before=before, queued=pending, applied=after, step_hash=step_hash))
            before = after
    finally:
        bridge.close_panel()
        ue.RenderingLibrary.release_render_target2d(studio.target)
    result = dict(task="P-07", engine=ue.SystemLibrary.get_engine_version(), scene=scene,
                  manifest="data/theaters/fulda_corridor_ci/TheaterManifest.toml", seed=2026801,
                  platform=platform, entity=entity, seat=seat, initial=initial, setup_hash=setup_hash, events=events,
                  frames=studio.frames)
    (OUT / "measured.json").write_text(json.dumps(result, allow_nan=False), encoding="utf-8")
    ue.log("P07_MEASURED")


if __name__ == "__main__":
    main()
