"""Offline regression tests for the Track B production loop, using isolated temporary files.

SPDX-License-Identifier: LGPL-3.0-only
Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""

import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from PIL import Image

import finish_task
import start_next_task as start
from production import FIDELITY, branch_for, check_family_candidates, check_review, queue_errors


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

    def test_queue(self):
        repo = Path(__file__).resolve().parents[2]
        queue = tomllib.loads((repo / "queue.toml").read_text(encoding="utf-8"))
        self.assertEqual(queue_errors(queue), [])
        tasks = {task["id"]: task for task in queue["tasks"]}
        self.assertEqual(branch_for(tasks["P-12c"]), "proto/p-12c-production")
        self.assertIn("P-UE1", tasks["P-11b"]["depends_on_proto"])
        for audit in ("P-11a", "P-12-audit"):
            self.assertEqual(tasks[audit]["depends_on_proto"], ["P-UE1"])
            for followup in ("P-11b", "P-12c"):
                self.assertIn(audit, tasks[followup]["depends_on_proto"])
        self.assertNotIn("P-11b", tasks["P-12c"]["depends_on_proto"])
        candidates = {"P-11s", "P-11c", "P-12e", "P-13"}
        self.assertEqual(set(tasks["P-11d"]["depends_on_proto"]), candidates)
        self.assertEqual({tid for tid, t in tasks.items() if t.get("stage") == "candidate"}, candidates)
        for followup in ("P-14", "P-20", "P-43a"):
            self.assertIn("P-11d", tasks[followup]["depends_on_proto"])
        tasks["P-11b"]["depends_on_proto"].append("P-11b")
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


if __name__ == "__main__":
    unittest.main()
