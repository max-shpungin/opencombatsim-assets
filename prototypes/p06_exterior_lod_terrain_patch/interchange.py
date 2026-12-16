"""Interchange import, signed per-mesh bounds and offscreen UE5 captures.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
from math import atan, degrees, radians, tan
from pathlib import Path
import struct
import uuid

import unreal as ue

HERE = Path(__file__).resolve().parent
OUT = HERE / "_renders"
manager = ue.InterchangeManager.get_interchange_manager_scripted()
actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
assets = ue.get_editor_subsystem(ue.EditorAssetSubsystem)
editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
report = {"version":ue.SystemLibrary.get_engine_version(),"maps":{}, "meshes":0, "tagged":0,
          "max_delta_uu":{}, "tags":{}}


def to_ue(point):
    x,y,z = point
    return ue.Vector(-100*z,100*x,100*y)


def contract(path):
    buf = path.read_bytes()
    doc = json.loads(buf[20:20+struct.unpack_from("<I",buf,12)[0]])
    bounds = {}
    for node in doc["nodes"]:
        assert not any(k in node for k in ("scale","matrix","rotation","children"))
        prims = doc["meshes"][node["mesh"]]["primitives"]
        pos = [doc["accessors"][p["attributes"]["POSITION"]] for p in prims]
        origin = node.get("translation",[0,0,0])
        points = [to_ue([v+t for v,t in zip(a[edge],origin)]) for a in pos for edge in ("min","max")]
        bounds[node["name"]] = [fn(getattr(p,k) for p in points) for fn in (min,max) for k in "xyz"]
    return bounds, {n["name"]:n["extras"] for n in doc["nodes"] if "ocs_part" in n.get("extras",{})}


def load(path):
    expected, motion = contract(path)
    params = ue.ImportAssetParameters()
    params.is_automated = True
    source = manager.create_source_data(str(path))
    items = manager.import_asset("/Game/Pass_"+uuid.uuid4().hex[:8],source,params)
    delta = {}
    for item in items:
        name = item.get_name()
        if isinstance(item,ue.Texture2D) and name.startswith("Skin_"):
            report["maps"][name] = {k:item.get_editor_property(k) for k in ("srgb","flip_green_channel")}
        if not isinstance(item,ue.StaticMesh):
            continue
        assert isinstance(item.get_editor_property("asset_import_data"),ue.InterchangeAssetImportData)
        box = item.get_bounding_box()
        coords = [-box.max.y,box.min.x,box.min.z,-box.min.y,box.max.x,box.max.z]
        delta[name] = max(abs(a-b) for a,b in zip(expected[name],coords))
        tags = {str(k).split(".")[-1]:str(v) for k,v in assets.get_metadata_tag_values(item).items()
                if ".ocs_" in str(k)}
        if name in motion:
            assert tags["ocs_part"]==name
            assert json.loads(tags["ocs_motion"])==json.loads(motion[name]["ocs_motion"])
            report["tagged"] += 1
            report["tags"][name] = sorted(tags)
        report["meshes"] += 1
        options = editor.get_nanite_settings(item)
        if options.enabled:
            options.enabled = False
            editor.set_nanite_settings(item,options,True)
        actors.spawn_actor_from_object(item,ue.Vector(),ue.Rotator(yaw=90),transient=True)
    assert delta.keys()==expected.keys(), str(expected.keys()-delta.keys())
    report["max_delta_uu"][path.stem] = max(delta.values())
    assert max(delta.values())<.1, str(delta)


load(HERE/"fighter_proxy_lod0.glb")
load(OUT/"corridor.glb")
assert report["tagged"]==14 and report["meshes"]==25
for key in ("Color","ORM","Normal"):
    flags = report["maps"]["Skin_"+key]
    assert flags["srgb"]==(key=="Color") and flags["flip_green_channel"]==(key=="Normal")
for direction,energy,c,spec in [([.46,.84,.32],1.82,(1,.96,.90,1),1),
                                 ([-.9,.42,-.7],.88,(.74,.86,1,1),.18),
                                 ([.4,-.68,-.59],.47,(.77,.89,1,1),0)]:
    rotation = ue.MathLibrary.find_look_at_rotation(to_ue(direction),ue.Vector())
    sun = actors.spawn_actor_from_class(ue.DirectionalLight,ue.Vector(),rotation,transient=True)
    light = sun.get_component_by_class(ue.DirectionalLightComponent)
    light.set_mobility(ue.ComponentMobility.MOVABLE)
    light.set_intensity(energy)
    light.set_light_color(ue.LinearColor(*c))
    light.set_specular_scale(spec)
    light.set_cast_shadows(False)

camera = actors.spawn_actor_from_class(ue.SceneCapture2D,ue.Vector(),transient=True)
cam = camera.get_component_by_class(ue.SceneCaptureComponent2D)
cam.capture_every_frame = False
cam.capture_on_movement = False
cam.capture_source = ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR
cam.fov_angle = degrees(2*atan(1.6*tan(radians(25))))
tex = ue.RenderingLibrary.create_render_target2d(world,1280,800,ue.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
cam.texture_target = tex
ue.AutomationLibrary.finish_loading_before_screenshot()
for name,view in json.loads((HERE/"views.json").read_text()).items():
    eye = to_ue(view["eye"])
    look = ue.MathLibrary.find_look_at_rotation(eye,to_ue(view["focus"]))
    camera.set_actor_location_and_rotation(eye,look,False,True)
    cam.capture_scene()
    ue.RenderingLibrary.read_render_target_pixel(world,tex,0,0)
    ue.AutomationLibrary.finish_loading_before_screenshot()
    cam.capture_scene()
    path = OUT/f"ue_{name}.png"
    ue.RenderingLibrary.export_render_target(world,tex,str(OUT),path.name)
    png = path.read_bytes()
    end = png.index(b"IEND\xaeB\x60\x82")+8
    path.write_bytes(png[:end])
ue.RenderingLibrary.release_render_target2d(tex)
(OUT/"ue.json").write_text(json.dumps(report,indent=2))
