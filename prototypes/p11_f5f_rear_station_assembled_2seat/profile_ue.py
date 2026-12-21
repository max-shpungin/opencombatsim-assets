"""Optional offscreen UE 5.9 measurement. Run with Python outside the editor.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import statistics
import subprocess
import sys
import time
import traceback
import uuid

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
HARNESS = HERE.parent / "ue5_harness"
CAMERAS = ("pilot", "wso", "hero", "main", "aft_main")
WARMUP = 5
SAMPLES = 12
ENGINE_WARMUP = 24
ENGINE_FRAMES = 48


def import_formats(scene, models, out):
    """Query the assembled LOD0 build settings without changing them."""
    rows = {}
    for mesh in models:
        item = mesh.static_mesh
        key = mesh.get_owner().get_actor_label()
        settings = scene.editor.get_lod_build_settings(item, 0)
        full_uv = next((name for name in dir(settings)
                        if name.replace("_", "") == "usefullprecisionuvs"), "use_full_precision_u_vs")
        rows[key] = {
            "mesh": item.get_name(),
            "full_precision_uvs": bool(settings.get_editor_property(full_uv)),
            "high_precision_tangents": bool(settings.get_editor_property("use_high_precision_tangent_basis")),
            "recompute_tangents": bool(settings.get_editor_property("recompute_tangents")),
            "recompute_normals": bool(settings.get_editor_property("recompute_normals")),
        }
    assert len(rows) == len(models)
    (out / "lod0.json").write_text(json.dumps(rows, indent=2, sort_keys=True) + "\n")


def editor_measure():
    import unreal as ue
    sys.path.insert(0, str(HERE))
    import import_scene as scene

    out = Path(os.environ["P11_PROFILE_OUTPUT"])
    token = out.name
    scene.OUT = out
    scene.source = out / "f5f_2seat.glb"
    scene.raw = scene.source.read_bytes()
    scene.doc = json.loads(scene.raw[20:20+int.from_bytes(scene.raw[12:16], "little")])
    components=scene.audit(render_images=False)
    assert not json.loads((out / "editor.json").read_bytes())["errors"]
    # Keep the editor's own perspective view out of the measurement. A
    # sky-only capture below must have zero cockpit commands.
    models = []
    for actor in scene.actors.get_all_level_actors():
        mesh = actor.get_component_by_class(ue.StaticMeshComponent)
        if mesh and mesh.static_mesh and mesh.static_mesh.get_name().startswith("SM_"):
            mesh.set_visible_in_scene_capture_only(True)
            models.append(mesh)
    import_formats(scene, models, out)
    if os.environ.get('P11_REFERENCE_CAPTURE')=='1':
        # Comparison of an archived assembly. Use its imported materials
        # and three original lights, on the same 5.9 full-precision import.
        scene.reference_lighting()
        rig=None
    else:
        from ue_surfaces import Studio
        rig=Studio(scene,components)
    camera, lens, target = scene.setup_camera()
    world = scene.world
    script = getattr(ue, "EditorPythonScripting", None) or ue.EditorPythonScriptingLibrary

    def command(value):
        ue.SystemLibrary.execute_console_command(world, value)

    def frames():
        # DumpStats waits for a render. Submit a view facing away from
        # the cockpit to distinguish an empty draw list from an idle editor tick.
        command("r.MeshDrawCommands.Stats 1")
        camera.set_actor_location_and_rotation(ue.Vector(5000, 0, 0), ue.Rotator(), False, True)
        for frame in range(10):
            if frame == 3:
                command(f"r.MeshDrawCommands.DumpStats {token}_idle")
            lens.capture_scene()
            ue.RenderingLibrary.read_render_target_pixel(world, target, 0, 0)
            yield
        samples = {}
        for key in CAMERAS:
            scene.frame_view(camera, lens, key)
            times = []
            for frame in range(WARMUP + SAMPLES):
                start = time.perf_counter_ns()
                if rig:
                    rig.update(lens,key)
                if frame == WARMUP:
                    command(f"r.MeshDrawCommands.DumpStats {token}_{key}")
                lens.capture_scene()
                ue.RenderingLibrary.read_render_target_pixel(world, target, 0, 0)
                elapsed = (time.perf_counter_ns() - start) / 1e6
                if frame >= WARMUP:
                    times.append(round(elapsed, 3))
                yield
            samples[key] = times
            scene.export_png(world, target, out / f"profile_{key}.png")
            for _ in range(3):
                yield
        command("r.MeshDrawCommands.Stats 0")
        # Separate captures isolate UE's end-of-pipe RHI counters. Each
        # frame has the active reflective captures followed by the eye.
        # No readback, texture export or draw dump. Sky hides the imported
        # actors. Fixed retains the same lit, stationary scene and centre
        # image with exactly one mirror update before the sample.
        assert models, "Missing cockpit mesh actors in control sample"
        command("csv.CompressionMode 0")
        command("CsvCategory RHI enable")
        command("CsvCategory DrawCall enable")
        for seat in ("pilot", "wso"):
            variants=[("sky",0.),("centre",0.),("left",-3.2),("right",3.2)]
            if rig:
                variants.append(("fixed",0.))
            for variant,shift in variants:
                scene.frame_view(camera, lens, seat)
                if shift:
                    camera.set_actor_location(camera.get_actor_location()+ue.Vector(0,shift,0), False, True)
                lens.clear_hidden_components()
                if variant=="sky":
                    for mesh in models:
                        lens.hide_component(mesh)
                name=seat+'_'+variant
                if rig and variant=='fixed':
                    rig.update(lens,name)
                def render():
                    if rig and variant not in ('sky','fixed'):
                        rig.update(lens,name)
                    lens.capture_scene()
                for _ in range(ENGINE_WARMUP):
                    render()
                    yield
                command(f"CsvProfile STARTFILE={token}_{seat}_{variant}")
                command("CsvProfile START")
                for _ in range(ENGINE_FRAMES):
                    render()
                    yield
                command("CsvProfile STOP")
                for _ in range(10):
                    render()
                    yield
        command("ListTextures")
        if rig:
            (out/'reflectors.json').write_text(json.dumps(rig.activity,indent=2)+'\n')
            rig.release()
        ue.RenderingLibrary.release_render_target2d(target)
        (out / "timings.json").write_text(json.dumps(samples, indent=2))
        for _ in range(5):
            yield

    generator = frames()

    def tick(_dt):
        try:
            next(generator)
            return
        except StopIteration:
            pass
        except Exception:
            ue.log_error(traceback.format_exc())
        ue.unregister_slate_post_tick_callback(handle)
        script.set_keep_python_script_alive(False)

    script.set_keep_python_script_alive(True)
    handle = ue.register_slate_post_tick_callback(tick)


def read_rhi(out):
    """Aggregate the stable inner frames and retain original engine data."""
    import shutil
    results = {}
    for seat in ("pilot", "wso"):
        samples = results[seat] = {}
        for variant in ("sky","centre","left","right")+(("fixed",) if (out/'reflectors.json').exists() else ()):
            prefix = f"{out.name}_{seat}_{variant}"
            path, = (HARNESS/"Saved"/"Profiling").rglob(prefix + ".csv")
            shutil.copy2(path, out/f"engine_{seat}_{variant}.csv")
            with path.open(encoding="utf-8-sig", errors="replace") as stream:
                rows = list(csv.reader(stream))
            # The profiler writes metadata and a second, final list of
            # columns after the samples. Categories can start mid-capture.
            titles = [i for i,r in enumerate(rows) if "RHI/DrawCalls" in r]
            head = rows[titles[-1]]
            idx = head.index("RHI/DrawCalls")
            data = rows[1:titles[-1]]
            assert all(len(r)>idx and re.fullmatch(r"\d+(\.\d+)?",r[idx]) for r in data)
            # Exclude only boundary frames. Keep all inner-frame variation,
            # even if the editor does unrelated work during a sample.
            assert len(data)==ENGINE_FRAMES, (prefix,len(data))
            stable = data[8:-8]

            def summary(name):
                index = head.index(name)
                v = [float(r[index]) for r in stable if index<len(r) and r[index]]
                if v:
                    return dict(n=len(v),median=round(statistics.median(v),4),
                                min=min(v),max=max(v))

            metrics = {}
            for title in head:
                if title not in ("RHI/DrawCalls","RHI/PrimitivesDrawn","GPUTime","FrameTime",
                                 "GPUMem/LocalUsedMB","GPUMem/SystemUsedMB") and not title.startswith("DrawCall/"):
                    continue
                value = summary(title)
                if value and (value["max"]>0 or title=="RHI/DrawCalls"):
                    metrics[title] = value
            assert metrics["RHI/DrawCalls"]["median"]>0, metrics
            assert metrics["RHI/DrawCalls"]["n"]==len(stable)
            samples[variant] = dict(frames=len(data), retained=len(stable), stats=metrics)
            if variant=="sky":
                assert all(metrics.get(k,{}).get("median",0)==0 for k in
                           ("DrawCall/Basepass","DrawCall/Prepass","DrawCall/Translucency"))
            else:
                ctrl = samples["sky"]["stats"]
                samples[variant]["estimated_added_draws"] = (
                    metrics["RHI/DrawCalls"]["median"] - ctrl["RHI/DrawCalls"]["median"])
                assert samples[variant]["estimated_added_draws"]>0, samples
    (out/"rhi.json").write_text(json.dumps(results,indent=2)+"\n")
    return {s:{k: v["stats"]["RHI/DrawCalls"]["median"] for k,v in samples.items()} for s,samples in results.items()}


def report(out):
    import shutil
    metadata = json.loads((out / "editor.json").read_bytes())
    times = json.loads((out / "timings.json").read_bytes())
    assert metadata["sha256"] == hashlib.sha256((out / "f5f_2seat.glb").read_bytes()).hexdigest()
    result = dict(engine=metadata["engine"], sha256=metadata["sha256"],
                  captures="SceneCapture2D, 1200x800, editor, offscreen, texture streaming disabled",
                  timing="Wall ms including synchronous RHI pixel readback, no VR runtime",
                  count="Mesh Draw Command CSV rows, across passes. Excludes non-cockpit resources.",
                  measurements={})
    for key in ("idle", *CAMERAS):
        path = next((HARNESS / "Saved" / "Profiling").rglob(f"*{out.name}_{key}-*.csv"), None)
        row = result["measurements"][key] = {}
        if path:
            shutil.copy2(path, out / f"commands_{key}.csv")
            with path.open(encoding="utf-8-sig", errors="replace") as stream:
                items = list(csv.DictReader(stream))
            active = [r for r in items if r["ResourceName"].strip().startswith("SM_")]
            row.update(all_rows=len(items), mesh_rows=len(active),
                       visible_rows=sum(int(r["VisibleInstances"]) > 0 for r in active),
                       by_pass={p: sum(r["Pass"] == p for r in active)
                                for p in sorted({r["Pass"] for r in active})})
        if key != "idle":
            values = times[key]
            assert len(values) == SAMPLES
            row.update(samples=len(values), median_ms=round(statistics.median(values), 3),
                       min_ms=min(values), max_ms=max(values))
    # ListTextures records the size of the loaded mip chain per UE texture.
    # Exclude all editor, UI and atmosphere resources.
    textures = {}
    log = (out / "profile.log").read_text("utf-8", errors="replace")
    for line in log.splitlines():
        match = re.search(r"(\d+x\d+) \((\d+) KB\), (PF_\w+), [^,]+, /Game/P11/[^,]+/Textures/([^.]+)\.", line)
        if match:
            size, kb, fmt, name = match.groups()
            textures[name] = dict(size=size, kb=int(kb), format=fmt)
    result["rhi_draws"] = read_rhi(out)
    result["reflectors"] = (json.loads((out/'reflectors.json').read_bytes())
                              if (out/'reflectors.json').exists() else None)
    result["capture_mode"] = ("current materials, lights and live reflections" if result["reflectors"]
                              else "historic materials and lights, matched full-precision import")
    result["rhi_scope"] = ("Medians of UE whole-frame RHI draw counts. Each eye rendered separately. "
                           "See rhi.json for paired sky controls and GPUTime in ms.")
    result["texture_count"] = len(textures)
    result["texture_mib"] = sum(t["kb"] for t in textures.values()) / 1024
    (out / "textures.json").write_text(json.dumps(textures, indent=2) + "\n")
    (out / "profile.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    print(out)
    assert result["measurements"]["idle"].get("mesh_rows") == 0
    assert all(result["measurements"][k]["by_pass"]["BasePass"] > 0 for k in CAMERAS)
    assert textures


def launch():
    sys.path.insert(0, str(HERE.parents[1] / "tools/proto"))
    from ue5_env import resolve_ue5_root
    from revision_check import at
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--revision", help="Commit hash. Otherwise profile the working GLB.")
    args = parser.parse_args()
    model = at(args.revision, "f5f_2seat.glb")
    token = "P11" + uuid.uuid4().hex[:10]
    out = HERE / "_renders" / "profiles" / token
    out.mkdir(parents=True)
    (out / "f5f_2seat.glb").write_bytes(model)
    engine = resolve_ue5_root()
    print("Running UE profile in", out, flush=True)
    with (out / "profile.log").open("wb") as log:
        subprocess.run([engine["editor_cmd"], HARNESS / "OCSParity.uproject",
                        f"-ExecutePythonScript={Path(__file__).resolve()}", "-RenderOffscreen",
                        "-unattended", "-nop4", "-nosplash", "-nosound", "-NoLiveCoding",
                        "-NoCrashDialog", "-stdout", "-FullStdOutLogOutput",
                        "-NoTextureStreaming", "-NoAnalytics"],
                       env=dict(os.environ, P11_PROFILE_OUTPUT=str(out),
                                P11_REFERENCE_CAPTURE='1' if args.revision else '0'),
                       check=True, timeout=900, stdout=log, stderr=subprocess.STDOUT)
    if not (out/"timings.json").is_file():
        raise RuntimeError(f"UE did not finish the measurement, check {out / 'profile.log'}")
    report(out)


if "P11_PROFILE_OUTPUT" in os.environ:
    editor_measure()
elif __name__ == "__main__":
    launch()
