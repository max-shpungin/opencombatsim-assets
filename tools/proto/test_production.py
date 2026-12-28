"""Offline regression tests for the Track B production loop, using isolated temporary files.

SPDX-License-Identifier: LGPL-3.0-only
Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""

import contextlib
import hashlib
import io
from itertools import product
import json
import os
from pathlib import Path
import runpy
import struct
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from PIL import Image

import finish_task
import scratch_hygiene
import start_next_task as start
import verify_exterior
from ocs_mil_std import ASSET_COPYRIGHT
from production import FIDELITY, branch_for, check_family_candidates, check_review, matches_task_id, queue_errors


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sample_record(root):
    (root / "evidence").mkdir(parents=True)
    frame = root / "evidence/ue5.png"
    Image.linear_gradient("L").save(frame)
    return dict(task_id="P-Test", decision="accepted", passes=1, independent_review="Test review",
                ue_method="Mock", limitations="Synthetic fixture", findings=[], ue_captures=["evidence/ue5.png"],
                sha256={"evidence/ue5.png": digest(frame.read_bytes())})


class TestProduction(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def test_seat_specific_packet_limits(self):
        builder = Path(__file__).resolve().parents[1] / "asset_review/build_review_packet.py"
        limits = runpy.run_path(str(builder))["packet_limits"]
        for tier in ("hero_cockpit", "hero_airframe", None):
            for count in (None, 0, 1, 2, 3, "2", 2.0, True):
                with self.subTest(tier=tier, count=count):
                    task = {"quality_tier": tier}
                    if count is not None:
                        task["seat_count"] = count
                    dual = tier == "hero_cockpit" and type(count) is int and count == 2
                    size, budget = limits(tier, count)
                    self.assertEqual(size, (28 if dual else 20) * 1024**2)
                    self.assertEqual(size, finish_task.review_packet_limit(task))
                    if tier == "hero_cockpit":
                        self.assertEqual(budget["lod_tris"], [400_000 if dual else 250_000])
                        self.assertEqual(budget["lod_prims"], [800 if dual else 480])

    def test_cockpit_packet_boundary_and_scorecard(self):
        builder = Path(__file__).resolve().parents[1] / "asset_review/build_review_packet.py"
        main = runpy.run_path(str(builder))["main"]
        manifest, model, out = (self.root / f for f in ("asset_manifest.toml", "test.glb", "review.html"))
        model.write_bytes(b"fixture")
        argv = [str(builder), "--manifest", str(manifest), "--out", str(out)]
        meta = dict(triangle_count=360_000, copyright="", copyright_ok=True, displays=[], controls=[])
        payload = {}

        def generate(size, settings):
            manifest.write_text('primary_file = "test.glb"\nquality_tier = "hero_cockpit"\n' + settings)
            def render(data):
                payload.update(data)
                return "x" * size
            with patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()), \
                    patch.dict(main.__globals__, inspect_glb_header=lambda raw: meta, build_html=render):
                self.assertEqual(main(), 0)
            return payload["budget_scorecard"]

        dual = "seat_count = 2\n"
        for settings, mib in (("", 20), (dual, 28)):
            generate(mib * 1024**2, settings)
            self.assertEqual(out.stat().st_size, mib * 1024**2)
            with self.assertRaisesRegex(RuntimeError, f"{mib} MiB ceiling"):
                generate(mib * 1024**2 + 1, settings)
        self.assertFalse(generate(1, dual)["headroom_warn"])
        self.assertEqual(payload["seat_count"], 2)
        meta["triangle_count"] += 1
        self.assertTrue(generate(1, dual)["headroom_warn"])
        self.assertTrue(generate(1, dual)["tris_ok"])
        self.assertFalse(generate(1, dual + "max_triangles = 250000")["tris_ok"])
        self.assertFalse(generate(1, "max_triangles = 400000")["tris_ok"])
        with model.open("wb") as f:
            f.truncate(20 * 1024**2 + 1)
        with self.assertRaisesRegex(RuntimeError, "GLB exceeds 20 MiB"):
            generate(1, dual)

    def test_review_packet_camera_controls(self):
        builder = Path(__file__).resolve().parents[1] / "asset_review/build_review_packet.py"
        page = runpy.run_path(str(builder))["build_html"]({"title": "Camera test"})
        guide = page.split('<div class="viewport-help">', 1)[1].split("</div>", 1)[0]
        for binding in ("WASD", "Q/E", "C/V", "Z/X", "Shift/Alt"):
            self.assertIn(binding, guide)

        # Run the generated keyboard handlers and frame loop with a level camera facing -Z.
        navigation = page[page.index("const FLY_KEYS"):page.index("function lightingParams(")]
        loop = page[page.index("function loop(now)"):page.index("function defaultControlValue(")]
        script = """
const assert = require("node:assert/strict");
const handlers = {};
const window = { addEventListener(type, fn) { handlers[type] = fn; } };
const document = { addEventListener() {} }, dialog = { open: false };
const activeScene = () => ({ radius: 2 });
const requestAnimationFrame = () => {};
let state, draws;
function drawFrame() { draws++; }
""" + navigation + loop + """
function press(key, modifiers = {}) {
    state = { target: [0, 0, 0], orbitDist: 1, orbitPitch: 0, orbitYaw: 0 };
    draws = 0;
    const event = { code: "Key" + key, preventDefault() {}, ...modifiers };
    handlers.keydown(event);
    loop(lastLoopMs + 20);
    handlers.keyup(event);
    loop(lastLoopMs + 20);
    assert.equal(draws, 1, key + " should move only while held");
    return [...state.target, state.orbitYaw, state.orbitPitch];
}
for (const [keys, axis, sign] of [["WS", 2, -1], ["AD", 0, -1], ["QE", 3, 1],
                                  ["CV", 4, -1], ["ZX", 1, 1]]) {
    assert.equal(Math.sign(press(keys[0])[axis]), sign, keys[0]);
    assert.equal(Math.sign(press(keys[1])[axis]), -sign, keys[1]);
    const speed = mods => Math.abs(press(keys[0], mods)[axis]);
    assert.ok(speed({shiftKey: true}) > speed() && speed() > speed({altKey: true}), keys);
}
"""
        subprocess.run(["node", "-"], input=script, text=True, encoding="utf-8", check=True)

    def test_queue(self):
        repo = Path(__file__).resolve().parents[2]
        queue = tomllib.loads((repo / "queue.toml").read_text(encoding="utf-8"))
        self.assertEqual(queue_errors(queue), [])
        tasks = {task["id"]: task for task in queue["tasks"]}
        self.assertEqual(len(tasks), 96)
        for tid in tasks:
            self.assertFalse(tid.upper().startswith("P-"), f"Unmigrated P-number slug: {tid}")
        self.assertEqual(branch_for(tasks["f5e-exterior-assembly"]), "proto/p-12c-production")
        self.assertEqual(branch_for(tasks["f5f-cockpit-batch"]), "proto/p-11b")
        self.assertEqual(branch_for(tasks["f5f-cockpit-polish"]), "proto/f5f-cockpit-polish")
        self.assertTrue(matches_task_id(tasks["f5e-exterior"], "f5e-exterior"))
        self.assertTrue(matches_task_id(tasks["f5e-exterior"], "P-12e"))
        self.assertIn("ue5-f5-baseline", tasks["f5f-cockpit-batch"]["depends_on_proto"])
        for audit in ("f5-cockpit-audit", "f5-exterior-audit"):
            self.assertEqual(tasks[audit]["depends_on_proto"], ["ue5-f5-baseline"])
            for followup in ("f5f-cockpit-batch", "f5e-exterior-assembly"):
                self.assertIn(audit, tasks[followup]["depends_on_proto"])
        self.assertNotIn("f5f-cockpit-batch", tasks["f5e-exterior-assembly"]["depends_on_proto"])
        rebuild = "f5f-b8-grip-rebuild"
        self.assertEqual(tasks[rebuild]["depends_on_proto"], ["f5f-cockpit-polish"])
        self.assertEqual(tasks[rebuild]["owner_approval"], {"owner": "Max", "master": "b8_grip.glb"})
        self.assertEqual(tasks[rebuild]["profile"], "signature")
        refined = "f5f-cockpit-hero-refinement"
        self.assertEqual(tasks[refined]["depends_on_proto"], [rebuild])
        self.assertEqual(tasks[refined]["pass_review_owner"], "Max")
        self.assertEqual(tasks[refined]["max_passes"], 4)
        for field in ("profile", "seat_count", "quality_tier", "required_display_materials"):
            self.assertEqual(tasks[refined][field], tasks[rebuild][field])
        start_index = list(tasks).index(rebuild)
        self.assertEqual(list(tasks)[start_index:start_index + 3], [rebuild, refined, "f5e-cockpit"])
        for consumer in ("f5e-cockpit", "f5f-exterior", "ue5-vr-renderer-shootout", "ue5-packaged-ktx2-loader"):
            self.assertIn(refined, tasks[consumer]["depends_on_proto"])
        candidates = {"f5e-cockpit", refined, "f5e-exterior", "f5f-exterior"}
        self.assertEqual(set(tasks["f5-family-fit"]["depends_on_proto"]), candidates)
        # Preserve the historical receipts without selecting them for family delivery.
        self.assertEqual({tid for tid, t in tasks.items() if t.get("stage") == "candidate"},
                         candidates | {"f5f-cockpit-polish", rebuild})
        for followup in ("ue5-fulda-scenery-slice", "f16c-exterior", "aircrew-nato-pact"):
            self.assertIn("f5-family-fit", tasks[followup]["depends_on_proto"])
        tasks["f5f-cockpit-batch"]["depends_on_proto"].append("f5f-cockpit-batch")
        self.assertTrue(queue_errors(queue))

    def test_measurement_and_acceptance_are_distinct(self):
        root = self.root
        task = dict(id="P-Test", max_passes=2, requires_asset_manifest=False, stage="baseline",
                    quality_tier="ue5_inspection", report="run.json", measurements=["monitor"])
        review = sample_record(root)
        review["result"] = "Hood obstructs the scope"
        report = dict(inputs={"fixture": True}, settings={"test": True}, measurements={"other": 1})

        def inspect():
            (root / "production_review.json").write_text(json.dumps(review), encoding="utf-8")
            (root / "run.json").write_text(json.dumps(report), encoding="utf-8")
            return check_review(root, task)

        with self.assertRaisesRegex(ValueError, "monitor"):
            inspect()
        report["measurements"]["monitor"] = {"verdict": "fail"}
        with self.assertRaisesRegex(ValueError, "TRACK_A"):
            inspect()
        (root / "TRACK_A.md").write_text(review["result"], encoding="utf-8")
        self.assertEqual(inspect()[1], [])
        task.update(stage="source")
        (root / "preview.glb").write_bytes(b"draft")
        with self.assertRaisesRegex(ValueError, "intermediate"):
            inspect()
        (root / "_renders").mkdir()
        (root / "preview.glb").rename(root / "_renders/preview.glb")
        self.assertEqual(inspect()[1], [])
        task.update(stage="acceptance", measurements=["F-5E", "F-5F", "monitor"])
        report["measurements"].update({"F-5E": {"verdict": "pass"}, "F-5F": {"verdict": "fail"}})
        with self.assertRaisesRegex(ValueError, "integration_review"):
            inspect()
        review["integration_review"] = "Test"
        with self.assertRaisesRegex(ValueError, "F-5F"):
            inspect()
        report["measurements"]["F-5F"]["verdict"] = "pass"
        with self.assertRaisesRegex(ValueError, "monitor"):
            inspect()
        report["measurements"]["monitor"]["verdict"] = "pass"
        self.assertEqual(inspect()[1], [])

    def test_station_specific_cockpit_contract(self):
        root = self.root
        task = dict(id="P-Test", max_passes=2, requires_asset_manifest=True, quality_tier="hero_cockpit",
                    asset_class="cockpit", inventory=["tandem"], seat_count=2,
                    required_display_materials=["OCS_HUD", "OCS_RADAR_SCOPE", "OCS_RADAR_REPEATER"])
        review = sample_record(root)
        (root / "SOURCES.md").write_text("Fixture", encoding="utf-8")
        (root / "test.glb").write_bytes(b"test")
        review["sha256"]["test.glb"] = digest(b"test")
        review.update(checks={k: "Fixture" for k in FIDELITY}, integration_review="Fixture",
                      members={"tandem": dict(observation="Fixture", manifests=["asset_manifest.toml"])})
        (root / "production_review.json").write_text(json.dumps(review), encoding="utf-8")

        def inspect(seats, displays):
            (root / "asset_manifest.toml").write_text(
                'asset_class="cockpit"\nquality_tier="hero_cockpit"\nprimary_file="test.glb"\n'
                f'seat_count={seats}\nrequired_display_materials={json.dumps(displays)}\n', encoding="utf-8")
            return check_review(root, task)

        displays = task["required_display_materials"]
        with self.assertRaisesRegex(ValueError, "seat count"):
            inspect(1, displays)
        with self.assertRaisesRegex(ValueError, "display materials"):
            inspect(2, displays[:-1])
        self.assertTrue(inspect(2, displays)[1])

        task["owner_approval"] = dict(owner="Max", master="grip.glb")
        master = root / "grip.glb"
        master.write_bytes(b"isolated")
        review["sha256"]["grip.glb"] = digest(master.read_bytes())

        def check_approval():
            (root / "production_review.json").write_text(json.dumps(review), encoding="utf-8")
            return inspect(2, displays)

        with self.assertRaisesRegex(ValueError, "explicit owner approval"):
            check_approval()
        approval = review["owner_approval"] = dict(owner="Max", decision="rejected",
                                                  message="Fixture", master_sha256=digest(b"isolated"))
        with self.assertRaisesRegex(ValueError, "explicit owner approval"):
            check_approval()
        approval["decision"] = "approved"
        self.assertTrue(check_approval()[1])
        master.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "stale review digest"):
            check_approval()
        review["sha256"]["grip.glb"] = digest(master.read_bytes())
        with self.assertRaisesRegex(ValueError, "does not cover"):
            check_approval()

    def test_owner_review_after_each_pass(self):
        root = self.root
        task = dict(id="P-Test", max_passes=4, requires_asset_manifest=True, quality_tier="hero_cockpit",
                    asset_class="cockpit", inventory=["tandem"], pass_review_owner="Max", stage="candidate",
                    dir=".", depends_on_proto=["grip"])
        review = sample_record(root)
        review.update(checks={k: "Fixture" for k in FIDELITY}, integration_review="Fixture",
                      members={"tandem": dict(observation="Fixture", manifests=["asset_manifest.toml"])})
        (root / "SOURCES.md").write_text("Fixture", encoding="utf-8")
        (root / "asset_manifest.toml").write_text(
            'asset_class="cockpit"\nquality_tier="hero_cockpit"\nprimary_file="tandem.glb"\n', encoding="utf-8")
        (root / "tandem.glb").write_bytes(b"final")
        review["sha256"]["tandem.glb"] = digest(b"final")

        def inspect():
            (root / "production_review.json").write_text(json.dumps(review), encoding="utf-8")
            return check_review(root, task)

        with self.assertRaisesRegex(ValueError, "4 pass approvals"):
            inspect()
        review["passes"] = 4
        approvals = review["pass_approvals"] = []
        for number in range(1, 5):
            shot = f"evidence/pass{number}.png"
            Image.linear_gradient("L").rotate(10 * number).save(root / shot)
            review["ue_captures"].append(shot)
            review["sha256"][shot] = digest((root / shot).read_bytes())
            approvals.append({"pass": number, "owner": "Max", "decision": "approved", "message": "Fixture",
                              "candidate_sha256": digest(b"final" if number == 4 else bytes([number])),
                              "ue_captures": {shot: review["sha256"][shot]}})
        self.assertTrue(inspect()[1])
        for field, bad in (("pass", 1), ("owner", "Other"), ("decision", "pending"), ("message", " "),
                           ("candidate_sha256", "invalid"), ("ue_captures", {}),
                           ("ue_captures", {"evidence/pass2.png": digest(b"old")})):
            with self.subTest(field=field), patch.dict(approvals[1], {field: bad}), self.assertRaises(ValueError):
                inspect()
        (root / "tandem.glb").write_bytes(b"revised")
        review["sha256"]["tandem.glb"] = digest(b"revised")
        with self.assertRaisesRegex(ValueError, "Final pass approval"):
            inspect()
        approvals[-1]["candidate_sha256"] = digest(b"revised")
        inspect()
        receipt = dict(task_id=task["id"], status="completed", delivery_stage="candidate",
                       production_review=review, manifest_validated=True)
        (root / "RECEIPT.json").write_text(json.dumps(receipt), encoding="utf-8")
        grip = dict(id="grip", dir="grip", owner_approval={"owner": "Max", "master": "grip.glb"})
        with self.assertRaisesRegex(ValueError, "RECEIPT.json"):
            check_family_candidates(root, {"tasks": [task, grip]}, {"depends_on_proto": ["P-Test"]})

    def test_review_requires_frozen_member_evidence(self):
        root = self.root
        task = dict(id="P-Test", max_passes=2, requires_asset_manifest=True,
                    quality_tier="silhouette_proxy", asset_class="prop", inventory=["one"])
        review = sample_record(root)
        review.update(checks={k: "Test observation" for k in FIDELITY},
                      members={"one": dict(observation="Test variant", manifests=["asset_manifest.toml"])})
        (root / "SOURCES.md").write_text("Test scope", encoding="utf-8")
        manifest = root / "asset_manifest.toml"
        header = 'asset_class="prop"\nquality_tier="silhouette_proxy"\nprimary_file="model.glb"\n'
        manifest.write_text(header, encoding="utf-8")
        for name in ("model.glb", "far.glb"):
            (root / name).write_bytes(name.encode())
            review["sha256"][name] = digest(name.encode())

        def inspect():
            (root / "production_review.json").write_text(json.dumps(review), encoding="utf-8")
            return check_review(root, task)

        with self.assertRaisesRegex(ValueError, "LOD"):
            inspect()
        manifest.write_text(header + 'lod_screen_sizes=[1.0,0.1]\n[[lods]]\nlevel=1\nfile="far.glb"\n', encoding="utf-8")
        self.assertEqual(inspect()[1], [manifest])
        review["findings"] = [dict(status="unresolved", observation="Bad silhouette")]
        with self.assertRaisesRegex(ValueError, "Open finding"):
            inspect()
        review["findings"] = []
        task["inventory"].append("missing")
        with self.assertRaisesRegex(ValueError, "Inventory"):
            inspect()
        task["inventory"].pop()
        task.update(stage="candidate", dir=".")
        receipt = dict(task_id=task["id"], status="completed", delivery_stage="candidate",
                       production_review=review, manifest_validated=True)
        (root / "RECEIPT.json").write_text(json.dumps(receipt), encoding="utf-8")
        family = {"depends_on_proto": [task["id"]]}
        check_family_candidates(root, {"tasks": [task]}, family)
        (root / "model.glb").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "stale"):
            check_family_candidates(root, {"tasks": [task]}, family)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True, stderr=subprocess.STDOUT).strip()

    def call(self, tool, *args, code=0):
        out = io.StringIO()
        with patch.object(sys, "argv", ["test", "--repo", str(self.root), *args]), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            self.assertEqual(tool.main(), code, out.getvalue())
        return out.getvalue()

    def test_handoffs_task_limits_output_and_requires_read_only_mode(self):
        self.git("init", "-b", "main")
        (self.root / "queue.toml").write_text("tasks=[]", encoding="utf-8")
        (self.root / "DECISIONS.md").write_text("Ledger", encoding="utf-8")
        statuses = []
        for slug, legacy in (("test-one", "P-1"), ("test-two", "P-2")):
            directory = "prototypes/" + slug.replace("-", "_")
            (self.root / directory).mkdir(parents=True)
            (self.root / directory / "TRACK_A.md").write_text(slug, encoding="utf-8")
            statuses.append(dict(task=dict(id=slug, legacy_id=legacy, dir=directory), existing=[]))
        self.git("add", "queue.toml", "DECISIONS.md", "prototypes")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "-m", "Fixture")
        with patch.object(start, "evaluate_queue", return_value=(statuses, {})):
            args = ("--handoffs", "--json")
            notes = json.loads(self.call(start, *args))
            self.assertEqual([n["text"] for n in notes], ["Ledger", "test-one", "test-two"])
            for query in ("test-one", "p-1", "test_one", "prototypes/test_one", "unknown"):
                with self.subTest(query=query):
                    result = json.loads(self.call(start, *args, "--handoffs-task", query))
                    self.assertEqual(result, [] if query == "unknown" else [notes[1]])
            linked = self.root / "linked"
            self.git("worktree", "add", "-b", "proto/test-one", str(linked))
            statuses[0]["existing"] = ["refs/heads/proto/test-one"]
            (linked / "prototypes/test_one/TRACK_A.md").write_text("Pending", encoding="utf-8")
            result = json.loads(self.call(start, *args, "--handoffs-task", "P-1"))
            self.assertEqual([n["text"] for n in result], ["test-one", "Pending"])
        with self.assertRaises(SystemExit) as error:
            self.call(start, "--handoffs-task", "test-one")
        self.assertEqual(error.exception.code, 2)

    @unittest.skipUnless(sys.platform == "win32", "Windows redirected CLI output")
    def test_redirected_handoff_preserves_unicode(self):
        self.git("init", "-b", "main")
        note = "Monitor test ≈ 14% → verify in UE"
        (self.root / "DECISIONS.md").write_text(note, encoding="utf-8")
        (self.root / "queue.toml").write_text("tasks=[]", encoding="utf-8")
        self.git("add", "DECISIONS.md", "queue.toml")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "-m", "Fixture")
        output = subprocess.check_output(
            [sys.executable, str(Path(start.__file__).resolve()), "--repo", str(self.root), "--handoffs"],
            env=dict(os.environ, PYTHONIOENCODING="cp1252"), cwd=self.root)
        self.assertIn(note, output.decode("utf-8"))

    @patch.object(start, "resolve_ue5_root", return_value={"found": True})
    def test_local_claim_resume_finish_and_handoff(self, _):
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Track B test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.git("commit", "--allow-empty", "-m", "baseline")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        (self.root / "queue.toml").write_text('''[[tasks]]
id="P-Test"
phase=1
title="Temporary exercise"
dir="prototypes/ptest"
profile="experiment"
asset_class="prop"
quality_tier="ue5_inspection"
stage="baseline"
measurements=["monitor"]
requires_asset_manifest=false
requires_review_packet=false
requires_ue5=true
ue5_scope="interchange_python_only"
max_passes=2
report="test.json"
summary="Check isolated workflow"
signature="Test"
deliverables=["Test"]
acceptance_criteria=["Test"]
''', encoding="utf-8")
        self.git("add", "queue.toml")
        self.git("commit", "-m", "local governance")
        self.assertIn("Extra High", self.call(start, "--advice"))
        self.assertEqual(self.git("branch", "--show-current"), "main")
        self.assertEqual(json.loads(self.call(start, "--no-fetch", "--json", "--id", "p-test"))["status"], "CLAIMED")
        root = self.root / "prototypes/ptest"
        (root / "TRACK_A.md").write_text("Test question", encoding="utf-8")
        self.git("add", "prototypes")
        self.git("commit", "-m", "checkpoint")
        checkpoint = self.git("rev-parse", "HEAD")
        self.git("switch", "main")
        self.assertIn("Test question", self.call(start, "--handoffs"))
        self.assertIn("Resume", self.call(start, "--no-fetch", code=3))
        self.assertEqual(checkpoint, self.git("rev-parse", "proto/p-test"))
        self.git("switch", "proto/p-test")
        args = ("--id", "P-test", "--summary", "Test only")
        self.assertIn("Incomplete production review", self.call(finish_task, *args, code=4))
        review = sample_record(root)
        review["result"] = "Test result"
        (root / "production_review.json").write_text(json.dumps(review), encoding="utf-8")
        (root / "test.json").write_text('{"fixture":true}', encoding="utf-8")
        self.assertIn("Missing experiment inputs", self.call(finish_task, *args, code=4))
        report = dict(inputs={"fixture": True}, settings={"test": True}, measurements={"monitor": {"test_count": 1}})
        (root / "test.json").write_text(json.dumps(report), encoding="utf-8")
        self.assertIn("accepted", self.call(finish_task, *args, "--dry-run"))
        self.assertFalse((root / "RECEIPT.json").exists())
        self.assertIn("COMPLETED", self.call(finish_task, *args))
        task = tomllib.loads((self.root / "queue.toml").read_text(encoding="utf-8"))["tasks"][0]
        self.assertTrue(start.completed_receipt(self.root, "HEAD", task))
        self.assertFalse(start.completed_receipt(self.root, "HEAD", dict(task, stage="candidate")))
        self.git("switch", "main")
        self.assertIn("QUEUE_IDLE", self.call(start, "--advice"))


class TestRigidGeometry(unittest.TestCase):
    """Run the real specification audit against one synthetic batched triangle."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "asset_manifest.toml").write_text('primary_file="part.glb"')
        spec = self.root / "tools/proto/ref_specs/fixture/SPEC_SHEET.toml"
        spec.parent.mkdir(parents=True)
        spec.write_text('[[controls]]\nid="part"\ninteractivity_tier="articulated_structural"\n'
                        'required_node_names=["Panel", "Pivot"]\n')

    @staticmethod
    def batch(joint_type=5121, weight_type=5121, index_type=5123, slots=(0, 0, 0, 1),
              indices=(0, 1, 2), weights=None, third=(0, 1, 0)):
        # Joint slot 0 maps to node 4, independent of the mesh index and the weight lane.
        codes = {5121: "B", 5123: "H", 5125: "I", 5126: "f"}
        unity = {5121: 255, 5123: 65535, 5126: 1.0}[weight_type]
        vertex = struct.Struct("<3f4" + codes[joint_type] + "4" + codes[weight_type])
        data = bytearray(8)
        for point, slot in zip(((0, 0, 0), (1, 0, 0), third, (0, 0, 1)), slots, strict=True):
            data.extend(vertex.pack(*point, 0, slot, 0, 0, *(weights or (0, unity, 0, 0))))
        start = len(data)
        data.extend(struct.pack("<" + codes[index_type] * len(indices), *indices))
        views = [dict(buffer=0, byteOffset=4, byteLength=start - 4, byteStride=vertex.size),
                 dict(buffer=0, byteOffset=start, byteLength=len(data) - start)]
        accessors = [
            dict(bufferView=0, byteOffset=4, count=4, type="VEC3", componentType=5126, min=[0] * 3, max=[1] * 3),
            dict(bufferView=0, byteOffset=16, count=4, type="VEC4", componentType=joint_type),
            dict(bufferView=0, byteOffset=16 + struct.calcsize("<4" + codes[joint_type]),
                 count=4, type="VEC4", componentType=weight_type, normalized=weight_type != 5126),
            dict(bufferView=1, count=len(indices), type="SCALAR", componentType=index_type),
        ]
        prim = dict(attributes=dict(POSITION=0, JOINTS_0=1, WEIGHTS_0=2), indices=3)
        doc = dict(asset=dict(version="2.0", copyright=ASSET_COPYRIGHT), scene=0, scenes=[dict(nodes=[0, 3])],
                   nodes=[dict(children=[1, 2]), dict(name="Pivot", children=[4]), dict(name="Other"),
                          dict(mesh=0, skin=0), dict(name="Panel")], skins=[dict(joints=[4, 2], skeleton=0)],
                   meshes=[dict(primitives=[prim])], accessors=accessors, bufferViews=views,
                   buffers=[dict(byteLength=len(data))])
        data.extend(b"\0" * (-len(data) % 4))
        return doc, data

    def audit(self, doc, data, asset_class="airframe"):
        payload = json.dumps(doc).encode()
        payload += b" " * (-len(payload) % 4)
        header = struct.pack("<4sIII4s", b"glTF", 2, 28 + len(payload) + len(data), len(payload), b"JSON")
        (self.root / "part.glb").write_bytes(header + payload + struct.pack("<I4s", len(data), b"BIN\0") + data)
        task = dict(ref_packs=["fixture"], asset_class=asset_class)
        return finish_task.audit_spec_sheet_completeness(self.root, task, self.root, False)

    def assert_missing(self, doc, data):
        errors = self.audit(doc, data)
        self.assertEqual(len(errors), 2, errors)
        for name in ("Panel", "Pivot"):
            self.assertTrue(any(f"sub-part node `{name}`" in e for e in errors), errors)

    def test_rigid_joint_and_parent(self):
        for formats in product((5121, 5123), (5121, 5123, 5126), (5121, 5123, 5125)):
            with self.subTest(formats=formats):
                self.assertEqual(self.audit(*self.batch(*formats)), [])
        doc, data = self.batch(slots=(1, 1, 1, 0))
        doc["skins"][0]["joints"].reverse()
        doc["meshes"][0]["primitives"][0]["mode"] = 4
        self.assertEqual(self.audit(doc, data), [])

    def test_legacy_mesh_and_child(self):
        doc, data = self.batch()
        del doc["nodes"][3]["skin"]
        self.assert_missing(doc, data)
        doc["nodes"][4]["mesh"] = False
        self.assert_missing(doc, data)
        doc["nodes"][4]["mesh"] = 0
        self.assertEqual(self.audit(doc, data), [])

    def test_rigid_evidence_is_scoped_to_articulated_parts(self):
        doc, data = self.batch()
        spec = self.root / "tools/proto/ref_specs/fixture/SPEC_SHEET.toml"
        spec.write_text('[[controls]]\nid="knob"\ninteractivity_tier="interactive_bound"\n'
                        '[[controls]]\nid="trim"\ninteractivity_tier="static_detail_mandatory"\n'
                        'required_node_name="Panel"\n')
        doc["nodes"][4]["extras"] = dict(ocs_control_id="knob")
        errors = self.audit(doc, data, asset_class="cockpit")
        self.assertEqual(len(errors), 2, errors)
        self.assertIn("interactive", errors[0])
        self.assertIn("Panel", errors[1])
        doc["nodes"][4]["mesh"] = 0
        self.assertEqual(self.audit(doc, data, asset_class="cockpit"), [])

    def test_no_rigid_surface(self):
        for change in (
            dict(slots=(1, 1, 1, 0)),  # Only padding and the unused vertex mention the required joint.
            dict(slots=(0, 1, 0, 0)), dict(slots=(0, 0, 2, 1)), dict(weights=(0, 0, 0, 0)),
            dict(weights=(1, 254, 0, 0)), dict(weight_type=5126, weights=(0, float("nan"), 0, 0)),
            dict(third=(2, 0, 0)), dict(third=(0, float("inf"), 0)), dict(indices=(0, 1, 0)),
            dict(indices=(0, 1, 2, 0, 1, 4)), dict(indices=(0, 1, 2, 3)),
        ):
            with self.subTest(change=change):
                self.assert_missing(*self.batch(**change))

    def test_inverse_bind_matrices(self):
        identity = [float(i % 5 == 0) for i in range(16)]
        collapsed = [0.0] * 15 + [1.0]
        for matrices, valid in (([identity], False), ([identity, identity], True), ([identity] * 3, True),
                                ([collapsed, identity], False), ([identity, [float("nan")] * 16], False)):
            with self.subTest(matrices=matrices):
                doc, data = self.batch()
                doc["bufferViews"].append(dict(buffer=0, byteOffset=len(data), byteLength=64 * len(matrices)))
                doc["accessors"].append(dict(bufferView=2, count=len(matrices), type="MAT4", componentType=5126))
                doc["skins"][0]["inverseBindMatrices"] = 4
                for matrix in matrices:
                    data.extend(struct.pack("<16f", *matrix))
                doc["buffers"][0]["byteLength"] = len(data)
                if valid:
                    self.assertEqual(self.audit(doc, data), [])
                else:
                    self.assert_missing(doc, data)

    def test_primitive_order_does_not_hide_a_valid_rigid_surface(self):
        doc, data = self.batch()
        primitives = doc["meshes"][0]["primitives"]
        # Both siblings draw a complete triangle, but only one uses an index buffer.
        for acc in doc["accessors"][:3]:
            acc["count"] = 3
        doc["accessors"][0]["max"] = [1, 1, 0]
        primitives.append(dict(attributes=primitives[0]["attributes"]))
        self.assertEqual(self.audit(doc, data), [])
        primitives.reverse()
        self.assertEqual(self.audit(doc, data), [])

    def test_skin_requires_a_common_root_even_without_skeleton_hint(self):
        doc, data = self.batch()
        del doc["skins"][0]["skeleton"]
        self.assertEqual(self.audit(doc, data), [])
        doc["nodes"][0]["children"].remove(2)
        doc["scenes"][0]["nodes"].append(2)
        self.assert_missing(doc, data)

    def test_reserved_index_is_not_a_vertex(self):
        doc, data = self.batch(index_type=5121, slots=(0, 0, 0, 0), indices=(0, 1, 255))
        vertices, indices = doc["bufferViews"]
        end = indices["byteOffset"]
        extra = data[end - vertices["byteStride"]:end] * 252
        data[end:end] = extra
        vertices["byteLength"] += len(extra)
        indices["byteOffset"] += len(extra)
        doc["buffers"][0]["byteLength"] += len(extra)
        for acc in doc["accessors"][:3]:
            acc["count"] = 256
        self.assert_missing(doc, data)

    def test_missing_or_invalid_binding(self):
        for change in (
            lambda d: d.update(scene=-1),
            lambda d: d["scenes"][0].update(nodes=[0]),
            lambda d: d["nodes"][3].update(skin=-1),
            lambda d: d["nodes"][3].update(mesh=False),
            lambda d: d["skins"][0].update(skeleton=1),
            lambda d: d["skins"][0].update(joints=[-1, 2]),
            lambda d: d["skins"][0].update(joints=[4, 4]),
            lambda d: d["skins"][0].update(inverseBindMatrices=0),
            lambda d: d["meshes"][0]["primitives"][0].update(mode=1),
            lambda d: d["meshes"][0]["primitives"][0].pop("indices"),
            lambda d: d["meshes"][0]["primitives"][0]["attributes"].pop("WEIGHTS_0"),
            lambda d: d["meshes"][0]["primitives"][0]["attributes"].update(WEIGHTS_1=2, JOINTS_1=1),
            lambda d: d["accessors"][1].update(componentType=5120),
            lambda d: d["accessors"][1].update(sparse={}),
            lambda d: d["accessors"][2].update(count=3),
            lambda d: d["accessors"][2].pop("normalized"),
            lambda d: d["accessors"][3].update(bufferView=-1),
            lambda d: d["bufferViews"][0].update(byteStride=4),
            lambda d: d["bufferViews"][0].update(buffer=1),
            lambda d: d["bufferViews"][1].update(byteLength=5),
            lambda d: d["buffers"][0].update(byteLength=4),
            lambda d: d["buffers"][0].update(uri="elsewhere.bin"),
        ):
            with self.subTest(line=change.__code__.co_firstlineno):
                doc, data = self.batch()
                change(doc)
                self.assert_missing(doc, data)
        doc, data = self.batch()
        doc["skins"].append(dict(joints=[2, 4]))
        doc["nodes"][3]["skin"] = 1
        self.assert_missing(doc, data)
        self.assert_missing(doc, b"")


class TestExteriorPreflightAndScratchHygiene(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    @staticmethod
    def _make_glb(doc: dict, bin_blob: bytes) -> bytes:
        jbytes = json.dumps(doc, separators=(",", ":")).encode("utf-8")
        jpad = (4 - (len(jbytes) % 4)) % 4
        jbytes += b" " * jpad
        bpad = (4 - (len(bin_blob) % 4)) % 4
        bbytes = bin_blob + (b"\x00" * bpad)
        total = 12 + 8 + len(jbytes) + 8 + len(bbytes)
        return (
            struct.pack("<4sII", b"glTF", 2, total)
            + struct.pack("<II", len(jbytes), 0x4E4F534A)
            + jbytes
            + struct.pack("<II", len(bbytes), 0x004E4942)
            + bbytes
        )

    @staticmethod
    def _make_ktx2(vk_format: int = 146, width: int = 64, height: int = 64, levels: int = 4) -> bytes:
        hdr = verify_exterior.KTX2_MAGIC + struct.pack("<9I", vk_format, 1, width, height, 0, 0, 1, levels, 0)
        return hdr + (b"\x00" * 64)

    def _build_airframe_fixture(self, *, bone_parent_tire: bool = False) -> Path:
        (self.root / "maps").mkdir(parents=True, exist_ok=True)
        (self.root / "maps/skin.ktx2").write_bytes(self._make_ktx2())
        (self.root / "gen.py").write_text("# generator\n", encoding="utf-8")

        for lvl, tri_cnt in ((0, 4), (1, 2)):
            verts = struct.pack("<9f", 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0)
            uvs = struct.pack("<6f", 0.0, 0.0, 1.0, 0.0, 0.0, 1.0)
            idxs = struct.pack(f"<{tri_cnt * 3}H", *([0, 1, 2] * tri_cnt))
            blob = verts + uvs + idxs
            nodes = [
                {"name": "Root", "children": [1, 2, 3, 4]},
                {"name": "PilotSocket_0"},
                {"name": "Station_1"},
                {"name": "GearBone", "translation": [0.0, -1.5, 0.2], "children": [5] if bone_parent_tire else []},
                {"name": "Body", "mesh": 0, "skin": 0},
                {"name": "Tire", "mesh": 0},
            ]
            if not bone_parent_tire:
                nodes[0]["children"].append(5)
            doc = {
                "asset": {"version": "2.0", "copyright": ASSET_COPYRIGHT},
                "scene": 0,
                "scenes": [{"nodes": [0]}],
                "nodes": nodes,
                "skins": [{"joints": [3]}],
                "images": [{"uri": "maps/skin.ktx2"}],
                "meshes": [{
                    "name": "AirframeMesh",
                    "primitives": [{
                        "attributes": {"POSITION": 0, "TEXCOORD_0": 1},
                        "indices": 2,
                        "mode": 4,
                    }],
                }],
                "bufferViews": [
                    {"buffer": 0, "byteOffset": 0, "byteLength": len(verts)},
                    {"buffer": 0, "byteOffset": len(verts), "byteLength": len(uvs)},
                    {"buffer": 0, "byteOffset": len(verts) + len(uvs), "byteLength": len(idxs)},
                ],
                "accessors": [
                    {"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3", "min": [0, 0, 0], "max": [1, 1, 0]},
                    {"bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC2"},
                    {"bufferView": 2, "componentType": 5123, "count": tri_cnt * 3, "type": "SCALAR"},
                ],
                "buffers": [{"byteLength": len(blob)}],
            }
            (self.root / f"lod{lvl}.glb").write_bytes(self._make_glb(doc, blob))

        manifest = self.root / "asset_manifest.toml"
        manifest.write_text(
            'asset_id = "test_jet"\n'
            'asset_class = "airframe"\n'
            'quality_tier = "fleet_airframe"\n'
            'primary_file = "lod0.glb"\n'
            'generator_script = "gen.py"\n'
            'max_texture_dim = 4096\n'
            '[[lods]]\nlevel = 1\nfile = "lod1.glb"\n',
            encoding="utf-8",
        )
        return manifest

    def test_verify_exterior_catches_bone_parent_and_generator_gaps(self):
        manifest = self._build_airframe_fixture(bone_parent_tire=False)
        ok_res = verify_exterior.verify_exterior_manifest(manifest, repo_root=self.root)
        self.assertTrue(ok_res["ok"], ok_res["errors"])
        self.assertGreater(ok_res["summary"]["lod0_planar_islands"], 0)
        self.assertTrue(any("planar LOD0" in w for w in ok_res["warnings"]))
        self.assertEqual(ok_res["summary"]["unique_external_ktx2_count"], 1)
        self.assertGreater(ok_res["summary"]["external_ktx2_bcn_vram_mib"], 0.0)

        bad_bone = self._build_airframe_fixture(bone_parent_tire=True)
        res_bone = verify_exterior.verify_exterior_manifest(bad_bone, repo_root=self.root)
        self.assertFalse(res_bone["ok"])
        self.assertTrue(any("EXT-02" in e for e in res_bone["errors"]))

        (self.root / "gen.py").unlink()
        res_gen = verify_exterior.verify_exterior_manifest(manifest, repo_root=self.root)
        self.assertFalse(res_gen["ok"])
        self.assertTrue(any("EXT-01" in e for e in res_gen["errors"]))

    def test_scratch_hygiene_prunes_media_and_protects_refs_and_scripts(self):
        renders = self.root / "prototypes/f5f_exterior/_renders"
        (renders / "pass1").mkdir(parents=True)
        (renders / "owner_refs").mkdir(parents=True)
        (renders / "preserve").mkdir(parents=True)
        (renders / "pass1/frame_0001.png").write_bytes(b"x" * 4096)
        (renders / "pass1/sweep.mp4").write_bytes(b"y" * 8192)
        (renders / "pass1/helper.py").write_text("# keep\n", encoding="utf-8")
        (renders / "owner_refs/photo.png").write_bytes(b"z" * 2048)
        (renders / "preserve/master.glb").write_bytes(b"w" * 2048)

        scan = scratch_hygiene.scan_repo_renders(self.root, warn_gib=0.000001)
        self.assertEqual(len(scan["over_budget"]), 1)

        stats = scratch_hygiene.prune_completed_task_renders(self.root / "prototypes/f5f_exterior")
        self.assertEqual(stats["deleted_files"], 2)
        self.assertFalse((renders / "pass1/frame_0001.png").exists())
        self.assertFalse((renders / "pass1/sweep.mp4").exists())
        self.assertTrue((renders / "pass1/helper.py").is_file())
        self.assertTrue((renders / "owner_refs/photo.png").is_file())
        self.assertTrue((renders / "preserve/master.glb").is_file())


if __name__ == "__main__":
    unittest.main()
