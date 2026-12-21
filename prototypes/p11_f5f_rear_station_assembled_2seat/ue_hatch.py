"""Supplement the ordinary F-2 opening series with one overcast setup.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
import math
from pathlib import Path
import sys


def record(scene,camera,lens,target,rig,out):
    """Use the unchanged editor camera, optics and grade at all poses."""
    import unreal as ue
    from ue_evidence import capture

    meshes=[v for v in rig.components.values() if isinstance(v,ue.StaticMeshComponent)]
    assert len(meshes)==len(rig.driver["datum"])
    assert not lens.get_editor_property("override_custom_near_clipping_plane")
    result=dict(input_sha256=rig.version,sha256=rig.driver["model"],views={})
    for name,entry in rig.driver["views"].items():
        assert name.replace("_","").isalnum() and entry["light"]=="overcast"
        rig.apply(name)
        geometry=rig.check_frame(name)
        key=entry["key"]
        scene.frame_view(camera,lens,key)
        _,eye,aim,fov=scene.VIEWS[key]
        p=scene.position(lens.get_world_location())
        d=scene.position(lens.get_forward_vector())
        axis=scene.position(scene.cm(aim)-scene.cm(eye))
        assert math.dist(p,scene.position(scene.cm(eye)))<.0001
        assert math.dist(d,[v/math.hypot(*axis) for v in axis])<.00001
        vertical=math.degrees(2.*math.atan(math.tan(math.radians(lens.fov_angle/2))/1.5))
        assert abs(vertical-fov)<.00002
        pose=dict(eye_cm=p,forward=d,vertical_deg=vertical,near="project")
        digest=capture(scene,camera,lens,target,rig,name,out/(name+".png"))
        result["views"][name]=dict(signature=entry["signature"],camera=pose,
                                   geometry=geometry,sha256=digest)
        if name=="crank_head_open":
            # Render a separate frame without cockpit actors. Keep the
            # lighting, exposure, sample phase, projection and sky.
            for mesh in meshes:
                lens.hide_component(mesh)
            try:
                blank="crank_head_sky"
                result["empty_sha256"]=capture(scene,camera,lens,target,rig,blank,out/(blank+".png"))
                assert result["empty_sha256"]==digest
            finally:
                lens.clear_hidden_components()
    rig.apply("pilot")
    result["home"]=rig.check_frame("pilot")
    (out/"physical.json").write_text(json.dumps(result,indent=1)+"\n","utf8")


def main():
    here=Path(__file__).resolve().parent
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(here))
    import unreal as ue
    import import_scene as scene
    from ue_surfaces import Studio
    bench=here/"_renders"/"p5bench"
    scene.OUT=bench/"hatch_ue"
    components=scene.audit(render_images=False)
    assert not json.loads((scene.OUT/"editor.json").read_bytes())["errors"]
    camera,lens,target=scene.setup_camera()
    rig=Studio(scene,components,bench/"hatch"/"driver.json")
    try:
        record(scene,camera,lens,target,rig,scene.OUT)
    finally:
        rig.release()
        ue.RenderingLibrary.release_render_target2d(target)


if __name__=="__main__":
    main()
