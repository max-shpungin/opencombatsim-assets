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
    scene.audit(render_images=False)
    assert not json.loads((out / "editor.json").read_bytes())["errors"]
    # Keep the editor's own perspective view out of the measurement. A
    # sky-only capture below must have zero cockpit commands.
    for actor in scene.actors.get_all_level_actors():
        mesh = actor.get_component_by_class(ue.StaticMeshComponent)
        if mesh and mesh.static_mesh and mesh.static_mesh.get_name().startswith("SM_"):
            mesh.set_visible_in_scene_capture_only(True)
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
                if frame == WARMUP:
                    command(f"r.MeshDrawCommands.DumpStats {token}_{key}")
                start = time.perf_counter_ns()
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
        command("ListTextures")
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
                       env=dict(os.environ, P11_PROFILE_OUTPUT=str(out)),
                       check=True, timeout=900, stdout=log, stderr=subprocess.STDOUT)
    report(out)


if "P11_PROFILE_OUTPUT" in os.environ:
    editor_measure()
elif __name__ == "__main__":
    launch()
