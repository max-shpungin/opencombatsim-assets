"""Render the reimported assets in a transient editor world.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from math import atan, cos, degrees, radians, sin, tan
import struct

import unreal as ue

VIEWS = {
    # P-02 viewer presets in glTF meters, yaw and pitch in radians
    "gear": ((-.245, -.225, -.700), .035, .04, .198),
    "groove": ((-.245, -.196, -.7125), 0, 0, .060),
    "hero": ((-.355, -.367, -.390), .79, .54, .365),
}


def to_ue(x, y, z):
    return ue.Vector(-100*z, 100*x, 100*y)


def export_png(world, target, path):
    # Some editor builds return a padded readback buffer. Keep only complete
    # PNG chunks through IEND. The compressed image data stays untouched.
    ue.RenderingLibrary.export_render_target(world, target, str(path.parent), path.name)
    raw = path.read_bytes()
    if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError(f"Invalid capture {path}")
    offset = 8
    while offset < len(raw):
        size, kind = struct.unpack_from(">I4s", raw, offset)
        offset += size + 12
        if kind == b"IEND" and offset <= len(raw):
            if offset < len(raw):
                path.write_bytes(raw[:offset])
            return
    raise ValueError(f"Incomplete capture {path}")


def render(meshes, groups, out):
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
    placed = {}
    for name, mesh in meshes.items():
        # Keep the imported LOD0 for this SM5 comparison. Otherwise UE draws
        # the decimated Nanite fallback at the centimeter-scale close-up.
        options = editor.get_nanite_settings(mesh)
        if options.enabled:
            options.enabled = False
            editor.set_nanite_settings(mesh, options, True)
        # Interchange bakes the hierarchy in the mesh vertices, (x,z,y) in cm.
        actor = actors.spawn_actor_from_object(mesh, ue.Vector(), ue.Rotator(yaw=90), transient=True)
        placed[name] = actor
    for direction, intensity, color, specular in [
        ((.46, .84, .32), 1.45, (1., .96, .89, 1.), 1.),
        ((-.65, .55, .65), .56, (.72, .86, 1., 1.), .22),
        ((.35, -.65, -.4), .25, (.8, .87, 1., 1.), 0.)
    ]:
        rotation = ue.MathLibrary.find_look_at_rotation(to_ue(*direction), ue.Vector())
        light = actors.spawn_actor_from_class(ue.DirectionalLight, ue.Vector(), rotation, transient=True)
        component = light.get_component_by_class(ue.DirectionalLightComponent)
        component.set_mobility(ue.ComponentMobility.MOVABLE)
        component.set_intensity(intensity)
        component.set_light_color(ue.LinearColor(*color))
        component.set_specular_scale(specular)
        component.set_cast_shadows(False)

    camera = actors.spawn_actor_from_class(ue.SceneCapture2D, ue.Vector(), transient=True)
    capture = camera.get_component_by_class(ue.SceneCaptureComponent2D)
    capture.capture_every_frame = False
    capture.capture_on_movement = False
    capture.capture_source = ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    capture.fov_angle = degrees(2 * atan(1.2 * tan(radians(25))))
    target = ue.RenderingLibrary.create_render_target2d(
        world, 960, 800, ue.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    capture.texture_target = target
    ue.SystemLibrary.execute_console_command(world, "r.Tonemapper.Quality 2")
    ue.AutomationLibrary.finish_loading_before_screenshot()
    for key, (focus, yaw, pitch, distance) in VIEWS.items():
        root = "throttle_quadrant_e3" if key == "hero" else "landing_gear_subpanel"
        capture.clear_hidden_components()
        for name, actor in placed.items():
            if groups[name] != root:
                capture.hide_actor_components(actor)
        direction = (cos(pitch)*sin(yaw), sin(pitch), cos(pitch)*cos(yaw))
        eye = to_ue(*(c + d*distance for c, d in zip(focus, direction)))
        rotation = ue.MathLibrary.find_look_at_rotation(eye, to_ue(*focus))
        camera.set_actor_location_and_rotation(eye, rotation, False, True)
        # Resolve first-use shaders and render proxies before reading this view.
        capture.capture_scene()
        ue.RenderingLibrary.read_render_target_pixel(world, target, 0, 0)
        ue.AutomationLibrary.finish_loading_before_screenshot()
        capture.capture_scene()
        export_png(world, target, out / f"ue_{key}.png")
    ue.RenderingLibrary.release_render_target2d(target)
