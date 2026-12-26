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
import struct
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from PIL import Image

import finish_task
import start_next_task as start
from ocs_mil_std import ASSET_COPYRIGHT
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


if __name__ == "__main__":
    unittest.main()
