"""Offline regression tests for the Track B production loop, using isolated temporary files.

SPDX-License-Identifier: LGPL-3.0-only
Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""

import contextlib
import hashlib
import io
import json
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
from production import FIDELITY, branch_for, check_review, queue_errors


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
        tasks["P-11b"]["depends_on_proto"].append("P-11b")
        self.assertTrue(queue_errors(queue))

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
        (root / "model.glb").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "stale"):
            inspect()

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True, stderr=subprocess.STDOUT).strip()

    def call(self, tool, *args, code=0):
        out = io.StringIO()
        with patch.object(sys, "argv", ["test", "--repo", str(self.root), *args]), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            self.assertEqual(tool.main(), code, out.getvalue())
        return out.getvalue()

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
        report = dict(inputs={"fixture": True}, settings={"test": True}, measurements={"test_count": 1})
        (root / "test.json").write_text(json.dumps(report), encoding="utf-8")
        self.assertIn("accepted", self.call(finish_task, *args, "--dry-run"))
        self.assertFalse((root / "RECEIPT.json").exists())
        self.assertIn("COMPLETED", self.call(finish_task, *args))
        self.git("switch", "main")
        self.assertIn("QUEUE_IDLE", self.call(start, "--advice"))


if __name__ == "__main__":
    unittest.main()
