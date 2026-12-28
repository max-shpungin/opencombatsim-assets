"""Exercise publication against real local Git objects without network access.

SPDX-License-Identifier: LGPL-3.0-only
Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""

import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import check_publication as publication


class PublicationTest(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
             "-c", "commit.gpgSign=false", "-c", "core.autocrlf=false", *args],
            cwd=self.repo, text=True).strip()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git("init", "-q", "-b", "main")
        (self.repo / "queue.toml").write_text(
            '[[tasks]]\nid="sample"\ndir="prototypes/sample"\nrequires_asset_manifest=true\n'
            'pass_review_owner="Max"\nmax_passes=1\n')
        self.git("add", "queue.toml")
        self.git("commit", "-qm", "base")
        self.git("switch", "-qc", "proto/sample")
        self.root = self.repo / "prototypes/sample"
        (self.root / "evidence").mkdir(parents=True)
        (self.root / "asset_manifest.toml").write_text('primary_file="model.glb"')
        (self.root / "model.glb").write_bytes(b"asset")
        (self.root / "evidence/view.png").write_bytes(b"view")
        digest = hashlib.sha256(b"asset").hexdigest()
        shot = hashlib.sha256(b"view").hexdigest()
        self.review = dict(task_id="sample", decision="accepted",
                           sha256={"model.glb": digest, "evidence/view.png": shot},
                           pass_approvals=[{"pass": 1, "owner": "Max", "decision": "approved",
                                            "candidate_sha256": digest, "ue_captures": {"evidence/view.png": shot}}])
        self.receipt = dict(task_id="sample", status="completed", production_review=self.review,
                            manifest_validated=True, branch="proto/sample", base_main_sha=self.git("rev-parse", "main"))

    def commit(self):
        (self.root / "production_review.json").write_text(json.dumps(self.review))
        (self.root / "RECEIPT.md").write_text("Receipt")
        (self.root / "RECEIPT.json").touch()
        self.git("add", ".")
        self.receipt.setdefault("touched_files", self.git("diff", "--cached", "--name-only").splitlines())
        (self.root / "RECEIPT.json").write_text(json.dumps(self.receipt))
        self.git("add", "prototypes/sample/RECEIPT.json")
        self.git("commit", "-qm", "candidate")

    def check(self):
        return publication.check(self.repo, "sample", "HEAD")

    def test_single_commit_and_exact_size_boundary(self):
        self.commit()
        result = self.check()
        self.assertEqual(result["files"], 6)
        with patch.object(publication, "LIMIT", result["largest_bytes"]):
            with self.assertRaisesRegex(ValueError, "50 MiB"):
                self.check()

    def test_history(self):
        self.commit()
        self.git("commit", "--allow-empty", "-qm", "pass")
        with self.assertRaisesRegex(ValueError, "only parent"):
            self.check()

    def test_unreviewed_render(self):
        (self.root / "evidence/obsolete.png").write_bytes(b"old")
        self.commit()
        with self.assertRaisesRegex(ValueError, "Unreviewed"):
            self.check()

    def test_foreign_path(self):
        (self.repo / "unrelated").touch()
        self.commit()
        with self.assertRaisesRegex(ValueError, "one task"):
            self.check()

    def test_stale_receipt(self):
        self.receipt["touched_files"] = []
        self.commit()
        with self.assertRaisesRegex(ValueError, "inventory"):
            self.check()

    def test_checkpoint(self):
        (self.root / "CHECKPOINT.md").touch()
        self.commit()
        with self.assertRaisesRegex(ValueError, "Local work"):
            self.check()

    def test_unapproved(self):
        self.review["pass_approvals"][0]["decision"] = "pending"
        self.commit()
        with self.assertRaisesRegex(ValueError, "pass approval"):
            self.check()

    def test_changed_bytes(self):
        (self.root / "model.glb").write_bytes(b"replacement")
        self.commit()
        with self.assertRaisesRegex(ValueError, "Stale digest"):
            self.check()
