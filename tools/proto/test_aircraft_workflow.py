# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Read-only workflow regressions with temporary task fixtures."""
import hashlib
import json
from pathlib import Path
import runpy
import struct
import tempfile
import unittest

from PIL import Image
import aircraft_workflow as workflow

SKILLS = Path(__file__).resolve().parents[2] / ".agents/skills"
evidence = runpy.run_path(str(SKILLS / "inspect-unreal/scripts/evidence.py"))
cockpit = runpy.run_path(str(SKILLS / "review-cockpit/scripts/review.py"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def event(**changes):
    item = dict(task="example", case_id="one", family="surface-continuity", area="socket",
                build="trial", first_detector="artist", finding="Faceted round rim",
                evidence=["view.png"], check="silhouette", check_outcome="missed",
                escape_reason="One angle hid the rim", retest="Inspect both sides",
                state="open", skill_version="test")
    return dict(item, **changes)


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def log(self, folder, *events):
        path = self.root / folder / "prototypes/task/defects.jsonl"
        path.parent.mkdir(parents=True)
        path.write_text("".join(json.dumps(item) + "\n" for item in events), encoding="utf-8")
        return path

    def test_routes_respect_audits_and_other_asset_classes(self):
        def route(kind, slug="example", stage=None):
            return workflow.skills_for(dict(id=slug, asset_class=kind, stage=stage))
        self.assertEqual(route("cockpit"), ["prepare-cockpit", "aircraft-modeling",
                         "aircraft-texturing", "inspect-unreal", "review-cockpit"])
        self.assertEqual(route("airframe")[-1], "review-exterior")
        self.assertEqual(route("prop", "f5-cockpit-audit", "audit"), ["inspect-unreal", "review-cockpit"])
        self.assertEqual(route("ground"), [])
        for name in set(route("cockpit") + route("airframe")):
            doc = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("name: " + name + "\n", doc)
            self.assertNotIn("[TODO", doc)

    def test_worktree_copies_do_not_inflate_recurrence(self):
        self.log("old", event())
        updated = self.log("new", event(), event(build="revision", state="verified", check_outcome="passed"))
        self.log("other", event(task="other"))
        report = workflow.history([self.root / part for part in ("new", "old", "other")])
        self.assertEqual(report["cases"], 2)
        self.assertEqual(report["logs"]["example"], str(updated))
        self.assertEqual(report["states"], {"verified": 1, "open": 1})
        self.assertEqual(report["recurring_families"], ["surface-continuity"])

    def test_conflict_and_invalid_history_are_visible(self):
        self.log("a", event())
        self.log("b", event(build="unrelated"))
        self.log("c", event(state="verified"))
        report = workflow.history(self.root.iterdir())
        self.assertEqual(report["cases"], 0)
        self.assertEqual(len(report["errors"]), 2)

    def fixture(self):
        root = self.root
        (root / "asset_manifest.toml").write_text(
            'asset_class="cockpit"\nseat_count=1\nprimary_file="test.glb"\n', encoding="utf-8")
        model = root / "test.glb"
        doc = dict(nodes=[{"mesh": 0}], meshes=[{"primitives": [
            {"material": 0, "attributes": {"POSITION": 0}},
            {"material": 1, "attributes": {"POSITION": 0}}]}],
            accessors=[{"count": 3}], materials=[{"name": "Silvered mirror"},
            {"name": "Paint", "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}}])
        data = json.dumps(doc).encode()
        data += b" " * (-len(data) % 4)
        model.write_bytes(struct.pack("<4sIII4s", b"glTF", 2, 20 + len(data), len(data), b"JSON") + data)
        return model

    def test_opaque_material_and_missing_uv_are_distinct_leads(self):
        self.fixture()
        result = cockpit["inventory"](self.root)
        flags = result["review_signals"]
        self.assertEqual(flags["no_base_map"], {"Silvered mirror": 1})
        self.assertEqual(flags["check_uv_channel"], {"Paint": 1})
        self.assertEqual(cockpit["survey"](self.root, None, result["sha256"])["status"], "unverified")

    def test_survey_index_is_task_local_and_bound_to_model_and_targets(self):
        model = sha(self.fixture())
        index = self.root / "detail_review.json"
        index.write_text(json.dumps({"candidate_sha256": model}), encoding="utf-8")
        scratch = self.root / "_renders/pass2"
        scratch.mkdir(parents=True)
        targets = scratch / "surface_targets.csv"
        targets.write_text("risk\nfacet\n", encoding="utf-8")
        data = dict(candidate_sha256=model, index_sha256=sha(index),
                    targets_sha256=sha(targets), stations={})
        (scratch / "surface_summary.json").write_text(json.dumps(data), encoding="utf-8")
        for path in (None, index.name, index):
            self.assertEqual(cockpit["survey"](self.root, path, model)["status"], "matched")
        with self.assertRaisesRegex(ValueError, "task directory"):
            cockpit["survey"](self.root, "../other.json", model)
        targets.write_text("risk\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Stale"):
            cockpit["survey"](self.root, index.name, model)

    def test_identical_pose_does_not_increase_coverage_and_tampering_fails(self):
        model = self.fixture()
        folder = self.root / "evidence/detail"
        folder.mkdir(parents=True)
        frames = {}
        digests = {}
        hashes = {"test.glb": sha(model)}
        for name in ("day", "night"):
            png = folder / (name + ".png")
            Image.linear_gradient("L").save(png)
            frames[name] = dict(seat=0, eye_rfu_mm=[0, 0, 0], pitch=1, yaw=2, hfov=3, size=[256, 256])
            digests[name] = hashes["evidence/detail/" + png.name] = sha(png)
        index = self.root / "detail_review.json"
        doc = dict(candidate_sha256=sha(model), run=dict(frames=frames), frames=digests)
        index.write_text(json.dumps(doc), encoding="utf-8")
        review = self.root / "production_review.json"
        record = dict(sha256=hashes, ue_captures=list(hashes)[1:])
        review.write_text(json.dumps(record), encoding="utf-8")
        result = evidence["check"](self.root, review.name, index.name)
        self.assertEqual(result["unique_cameras_by_seat"], {"0": 1})
        self.assertEqual(len(result["identical_views_to_investigate"]), 1)
        doc["candidate_sha256"] = "0" * 64
        index.write_text(json.dumps(doc), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "another export"):
            evidence["check"](self.root, review.name, index.name)
        model.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "stale"):
            evidence["check"](self.root, review.name)

    def test_matching_hash_cannot_clear_blank_frame(self):
        model = self.fixture()
        shot = self.root / "blank.png"
        Image.new("RGB", (16, 16)).save(shot)
        record = dict(sha256={model.name: sha(model), shot.name: sha(shot)}, ue_captures=[shot.name])
        review = self.root / "production_review.json"
        review.write_text(json.dumps(record), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Blank"):
            evidence["check"](self.root, review.name)


if __name__ == "__main__":
    unittest.main()
