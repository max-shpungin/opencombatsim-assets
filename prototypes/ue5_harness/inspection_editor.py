# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Offscreen UE editor only. All source assets and P-11 helpers stay read-only."""
import json
import math
import os
from pathlib import Path
import sys
import traceback

import unreal as ue

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(next(HERE.parent.glob("p11_*")))]
from inspect_f5 import fixtures
import import_scene as scene
from ue_materials import Graph
from ue_mirrors import Mirrors

out = Path(os.environ["OCS_INSPECT"])
scene.OUT = out
mode = out.name
world = scene.world
actors = scene.actors
token = out.parent.name
data = dict(engine=ue.SystemLibrary.get_engine_version(), frames={}, imports={}, costs={})
sizes = [(1920, 1080), (2560, 1440), (3440, 1440)]


def command(s):
    ue.SystemLibrary.execute_console_command(world, s)


def meshes(components):
    return {k: c for k, c in components.items() if isinstance(c, ue.StaticMeshComponent) and c.static_mesh}


def describe(components):
    bounds = {}
    for name, c in meshes(components).items():
        box = c.static_mesh.get_bounding_box()
        points = [scene.position(ue.MathLibrary.transform_location(c.get_world_transform(), ue.Vector(x, y, z)))
                  for x in (box.min.x, box.max.x) for y in (box.min.y, box.max.y) for z in (box.min.z, box.max.z)]
        bounds[name] = [fn(axis) for fn in (min, max) for axis in zip(*points)]
        c.set_visible_in_scene_capture_only(True)
    return dict(meshes=len(bounds), bounds_cm=[fn(row[i] for row in bounds.values())
                for fn, indices in [(min, range(3)), (max, range(3, 6))] for i in indices],
                gear={k: v for k, v in bounds.items() if k.startswith("LandingGear_")})


def import_kit(key, source=None):
    manager = ue.InterchangeManager.get_interchange_manager_scripted()
    params = ue.ImportAssetParameters()
    params.is_automated = True
    pipeline = scene.lod0_stack(params)
    before = set(actors.get_all_level_actors())
    src = manager.create_source_data(str(source if source is not None else fixtures()[key]))
    assert manager.import_scene(f"/Game/P11/{token}_{mode}_{key}", src, params)
    del pipeline
    ue.AutomationLibrary.finish_loading_before_screenshot()
    parts = {a.get_actor_label(): a.get_component_by_class(ue.SceneComponent)
             for a in actors.get_all_level_actors() if a not in before}
    for c in parts.values():
        c.set_mobility(ue.ComponentMobility.MOVABLE)
    root, = [c for c in parts.values() if not c.get_attach_parent()]
    root.set_relative_rotation(ue.Rotator(yaw=90), False, True)
    data["imports"][key] = describe(parts)
    return list(meshes(parts).values())


def ground():
    plane = actors.spawn_actor_from_object(ue.load_asset("/Engine/BasicShapes/Plane"),
                                            ue.Vector(0, 0, -6000), transient=True)
    c = plane.get_component_by_class(ue.StaticMeshComponent)
    c.set_mobility(ue.ComponentMobility.MOVABLE)
    plane.set_actor_scale3d(ue.Vector(24000, 24000, 1))
    g = Graph(two_sided=False)
    g.assign(g.node("Constant3Vector", constant=ue.LinearColor(.135, .146, .155, 1.)), "BASE_COLOR")
    g.assign(g.node("Constant", r=.96), "ROUGHNESS")
    g.inputs["Pos"] = g.node("WorldPosition")
    g.param("Day", 1.)
    g.assign(g.custom("""
        float2 m=Pos.xy*.01;
        if(Pos.z > -100.) return float3(0.,0.,0.);
        float x=m.x-1000., y=abs(m.y);
        float3 grass=float3(.060,.087,.046)*(.97+.03*cos(m.y*.04));
        float3 col=grass;
        if (x>=0. && x<2400. && y<30.) {
            col=float3(.052,.058,.067);
            bool paint=(y<1. && frac(x/60.)<.5) || abs(y-28.)<.65 ||
                (x<41. && y>3. && y<26. && frac(y/4.)<.55) ||
                (x>275. && x<325. && y>9. && y<15.);
            if(paint) col=.66;
            if(abs(y-28.)<1.3 && frac(x/50.)<.09) col+=.58;
        }
        return col*(.043+.957*Day)+float3(.19,.25,.32)*smoothstep(200.,5000.,length(m))*(.04+.96*Day);
    """, "Pos Day"), "EMISSIVE_COLOR")
    mid = c.create_dynamic_material_instance(0, g.compile())
    c.set_visible_in_scene_capture_only(True)
    return plane, mid


def initialize(assembly=None):
    global cockpit, models, camera, lens, target, asphalt, lights, exterior, plane
    if assembly is None:
        cockpit = scene.audit(render_images=False)
        report = json.loads((out / "editor.json").read_bytes())
        assert not report["errors"], report["errors"][:3]
        data["imports"]["p11"] = describe(cockpit)
        models = meshes(cockpit)
        exterior = import_kit("p12a") + import_kit("p12b")
    else:
        cockpit, models = {}, {}
        exterior = import_kit("assembly", assembly)
    from ue_illumination import place
    air = place(scene, ue.SkyAtmosphere, ue.SkyAtmosphereComponent, ue.Vector(0, 0, -180000))
    air.set_editor_property("transform_mode", ue.SkyAtmosphereTransformMode.PLANET_TOP_AT_COMPONENT_TRANSFORM)
    lights = []
    for direction, power, tint, spec in [
            ((-460, 320, 840), 2.4, (1., .96, .89), 1.),
            ((450, -850, 330), 1., (.85, .92, 1.), .15),
            ((-400, -350, -650), .55, (.8, .87, 1.), 0.)]:
        rot = ue.MathLibrary.find_look_at_rotation(scene.cm(direction), ue.Vector())
        c = place(scene, ue.DirectionalLight, ue.DirectionalLightComponent, rot=rot)
        c.set_atmosphere_sun_light(spec == 1.)
        c.set_light_color(ue.LinearColor(*tint, 1.))
        c.set_specular_scale(spec)
        c.set_cast_shadows(False)
        lights.append((c, power))
    plane, asphalt = ground()
    plane.set_actor_location(ue.Vector(), False, True)
    lights[0][0].set_cast_shadows(True)
    lights[0][0].set_dynamic_shadow_distance_movable_light(5000.)
    lights[0][0].set_dynamic_shadow_cascades(4)
    for c in models.values():
        c.set_visibility(False)
    camera, lens, target = scene.setup_camera()
    command("r.ScreenPercentage 100")
    command("r.DynamicRes.OperationMode 0")
    command("r.VSync 0")
    command("t.MaxFPS 0")
    ue.AutomationLibrary.finish_loading_before_screenshot()


def light(level):
    for source, intensity in lights:
        source.set_intensity(level * intensity)
    asphalt.set_scalar_parameter_value("Day", 0. if level < .25 else 1.)
    data["light"] = level


def view(key, seat, offset=(0, 0, 0), pitch=-14., hfov=76., size=sizes[0], yaw=0., hide=()):
    global target
    w, h = size
    if (target.size_x, target.size_y) != size:
        # Keep the original gamma-configured target. Editing a property on
        # a large target triggers the unattended editor's 2048 px clamp.
        ue.RenderingLibrary.resize_render_target2d(target, w, h)
    assert (target.size_x, target.size_y) == size
    fov = math.degrees(2*math.atan(math.tan(math.radians(hfov/2))*w/h*9/16))
    lens.fov_angle = fov
    base = (0, -1430, 130) if seat == 1 else (0, 0, 0)
    eye = [v+d for v, d in zip(base, offset)]
    camera.set_actor_location_and_rotation(scene.cm(eye), ue.Rotator(pitch=pitch, yaw=yaw), False, True)
    lens.clear_hidden_components()
    for c in (models.values() if seat is None else exterior):
        lens.hide_component(c)
    for c in hide:
        lens.hide_component(c)
    data["frames"][key] = dict(seat=seat, eye_rfu_mm=eye, offset_rfu_mm=offset, pitch=pitch, yaw=yaw,
                               hfov=round(fov, 5), size=size, light=data["light"])


def snap(key):
    for _ in range(5):
        lens.capture_scene()
        ue.RenderingLibrary.read_render_target_pixel(world, target, 0, 0)
        yield
    scene.export_png(world, target, out / (key + ".png"))
    import struct
    with (out / (key + ".png")).open("rb") as stream:
        assert struct.unpack(">II", stream.read(24)[16:]) == tuple(data["frames"][key]["size"])
    ue.log("UE1 captured " + key)


def run():
    initialize()
    focused = mode in ("check", "clearance")
    for level, suffix in ([] if focused else [(1., "neutral"), (2.2, "sun")]):
        light(level)
        for key, eye, pitch, yaw, angle in [
                ("quarter", (-10500, 12800, 4400), -9., 140.64, 52.),
                ("side", (-21000, 0, 2100), 0., 90., 45.)]:
            name = key + "_" + suffix
            view(name, None, eye, pitch, angle, yaw=yaw)
            yield from snap(name)
    for c in exterior:
        c.set_visibility(False)
    for c in models.values():
        c.set_visibility(True)
    lights[0][0].set_cast_shadows(False)
    plane.set_actor_location(ue.Vector(0, 0, -6000), False, True)
    light(1.)
    for seat in ([] if focused else (0, 1)):
        key = f"static{seat}"
        view(key, seat)
        yield from snap(key)
    if mode != "setup":
        yield from diagnostics()
    command("ListTextures")
    for _ in range(8):
        yield
    ue.RenderingLibrary.release_render_target2d(target)


def diagnostics():
    from inspection_displays import Samples
    rig = Mirrors(scene, cockpit)
    samples = Samples(scene, cockpit)
    data["states"] = {}
    if mode == "clearance":
        for state in ("A", "B", "C"):
            light(1. if state == "A" else .095)
            data["states"][state] = samples.apply(state)
            for size in (sizes if state!="C" else sizes[:1]):
                key = f"station_{state}_{size[0]}"
                view(key, 1, (0, 0, 85), -16., 74., size)
                rig.update(lens)
                yield from snap(key)
        rig.release()
        return
    if mode == "check":
        yield from corroborate(rig, samples)
        rig.release()
        return
    for state in ("day", "night", "track", "manual", "dark"):
        light(.095 if state == "night" else 1.)
        data["states"][state] = samples.apply(state)
        for seat in (0, 1):
            if state in ("day", "night"):
                for size in sizes:
                    name = f"{state}{seat}_{size[0]}"
                    view(name, seat, size=size)
                    rig.update(lens)
                    yield from snap(name)
                for pose, offset, pitch, hfov in [
                        ("provisional", (0,-85,25) if seat==0 else (0,-60,20), -8 if seat==0 else -7, 60),
                        ("aft", (0,-100,-18) if seat==0 else (0,-75,55), -12, 70),
                        ("limit", (0,-150,-27) if seat==0 else (0,-75,90), -14, 76),
                        ("lean", (28,55,-20) if seat==0 else (80,45,30), -14, 80)]:
                    name = f"{state}{seat}_{pose}"
                    view(name, seat, offset, pitch, hfov)
                    rig.update(lens)
                    yield from snap(name)
            else:
                name = f"{state}{seat}"
                view(name, seat)
                rig.update(lens)
                yield from snap(name)
        if state in ("day", "track"):
            for seat, offset in [(0, (16, 160, -95)), (1, (80, 90, -55))]:
                name = f"{state}{seat}_scope"
                view(name, seat, offset, -24, 35)
                rig.update(lens)
                yield from snap(name)
    if mode == "measure":
        samples.apply("day")
        yield from profile(rig)
    rig.release()


def corroborate(rig, samples):
    """Retest rear framing and time balanced capture pairs without editor ticks between samples."""
    import time
    for state in ("night", "day"):
        light(.095 if state=="night" else 1.)
        data["states"][state] = samples.apply(state)
        for size in sizes:
            key = f"raised_{state}1_{size[0]}"
            view(key, 1, (0, -75, 90), -16., 70., size)
            rig.update(lens)
            yield from snap(key)
    for seat in (0, 1):
        for pose, pitch, yaw in [("normal", -14, 0), ("console", -52, -51)]:
            key = f"s{seat}_{pose}"
            view(key, seat, pitch=pitch, yaw=yaw)
            active = sorted(rig.update(lens))
            row = data["costs"][key] = dict(active=active, fixed=[], live=[])
            for group in range(10):
                for variant in ("fixed", "live", "live", "fixed"):
                    start = time.perf_counter_ns()
                    if variant=="live":
                        assert sorted(rig.update(lens)) == active
                    lens.capture_scene()
                    ue.RenderingLibrary.read_render_target_pixel(world, target, 0, 0)
                    if group >= 2:
                        row[variant].append(round((time.perf_counter_ns()-start)/1e6, 4))
            yield


def profile(rig):
    command("csv.CompressionMode 0")
    command("CsvCategory RHI enable")
    command("CsvCategory DrawCall enable")
    for seat in (0, 1):
        other = []
        for node in scene.doc["nodes"]:
            e = node.get("extras", {})
            station = e.get("ocs_seat_id", e.get("ocs_instrument_seat"))
            if station == 1-seat and "mesh" in node:
                other.append(models[node["name"]])
        for pose, pitch, yaw in [("normal", -14, 0), ("console", -52, -51)]:
            label = f"s{seat}_{pose}"
            row = data["costs"][label] = {"hidden": len(other)}
            for variant in ("base", "fixed", "live", "culled"):
                key = label + "_" + variant
                hide = list(models.values()) if variant=="base" else other if variant=="culled" else []
                view(key, seat, pitch=pitch, yaw=yaw, hide=hide)
                if variant != "base":
                    active = rig.update(lens)
                    row[variant] = sorted(active)
                    yield from snap(key)
                if variant in ("fixed", "culled", "base"):
                    command("r.MeshDrawCommands.Stats 1")
                    for i in range(8):
                        if i == 3:
                            command(f"r.MeshDrawCommands.DumpStats {token}_{key}")
                        lens.capture_scene()
                        ue.RenderingLibrary.read_render_target_pixel(world, target, 0, 0)
                        yield
                    command("r.MeshDrawCommands.Stats 0")
                for i in range(24 + 48 + 10):
                    if i == 24:
                        command(f"CsvProfile STARTFILE={token}_{key}")
                        command("CsvProfile START")
                    if i == 72:
                        command("CsvProfile STOP")
                    if variant == "live":
                        assert sorted(rig.update(lens)) == row[variant]
                    lens.capture_scene()
                    yield


def execute():
    if mode == "maps":
        from inspection_maps import probe
        data["maps"] = probe(out, token)
        command("ListTextures")
        for _ in range(10):
            yield
    else:
        yield from run()
    (out / "run.json").write_text(json.dumps(data, indent=2))


def tick(_dt):
    try:
        next(iterator)
        return
    except StopIteration:
        pass
    except Exception:
        ue.log_error(traceback.format_exc())
    ue.unregister_slate_post_tick_callback(handle)
    script.set_keep_python_script_alive(False)


script = getattr(ue, "EditorPythonScripting", None) or ue.EditorPythonScriptingLibrary
script.set_keep_python_script_alive(True)
iterator = execute()
handle = ue.register_slate_post_tick_callback(tick)
