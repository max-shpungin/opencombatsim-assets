# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Supplement P-UE1 with the missing stock Interchange detail angles."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
SOURCE = next(HERE.parent.glob("p11_*/f5f_2seat.glb"))
EXPECTED = "8a5af764269d8dbd1db22a9c2d42e30318c67389ef43a770401a93007789d23c"
VIEWS = ("b8_hand", "b8_port", "rear_b8_reverse", "headbox", "seat", "hero",
         "mag_card", "engines", "aft_hood", "seat_load", "camera_head")


def launch():
    sys.path.insert(0, str(HERE.parents[1] / "tools/proto"))
    from ue5_env import resolve_ue5_root
    project = HERE.parent / "ue5_harness/OCSParity.uproject"
    out = HERE / "_renders" / ("audit_" + uuid.uuid4().hex[:10])
    out.mkdir(parents=True)
    print(out, flush=True)
    cmd = [resolve_ue5_root()["editor_cmd"], str(project), "-ExecutePythonScript=" + str(Path(__file__).resolve()),
           "-RenderOffscreen", "-unattended", "-nop4", "-nosplash", "-nosound", "-NoLiveCoding",
           "-NoCrashDialog", "-stdout", "-FullStdOutLogOutput", "-NoTextureStreaming", "-NoAnalytics"]
    with (out / "editor.log").open("wb") as log:
        subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True,
                       env=dict(os.environ, OCS_AUDIT_OUT=str(out)), timeout=1200)
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == EXPECTED
    assert b"Failed to compile Material" not in (out / "editor.log").read_bytes()
    assert set(json.loads((out / "views.json").read_text())) == set(VIEWS)


def capture():
    import unreal as ue
    sys.path.insert(0, str(SOURCE.parent))
    import import_scene as scene
    out = scene.OUT = Path(os.environ["OCS_AUDIT_OUT"])
    scene.audit(render_images=False)
    report = json.loads((out / "editor.json").read_bytes())
    assert not report["errors"] and report["sha256"] == EXPECTED
    assert len(report["bindings"]) == 456
    for command in ("r.ScreenPercentage 100", "r.DynamicRes.OperationMode 0"):
        ue.SystemLibrary.execute_console_command(scene.world, command)
    scene.reference_lighting()
    camera, lens, target = scene.setup_camera()
    views = {}
    for name in VIEWS:
        scene.frame_view(camera, lens, name)
        for _ in range(5):
            lens.capture_scene()
            ue.RenderingLibrary.read_render_target_pixel(scene.world, target, 0, 0)
        scene.export_png(scene.world, target, out / (name + ".png"))
        views[name] = dict(pose=scene.VIEWS[name], hfov_deg=lens.fov_angle,
                           size=[target.size_x, target.size_y])
    ue.RenderingLibrary.release_render_target2d(target)
    (out / "views.json").write_text(json.dumps(views, indent=2))


if __name__ == "__main__":
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == EXPECTED
    if "OCS_AUDIT_OUT" in os.environ:
        capture()
    else:
        launch()
