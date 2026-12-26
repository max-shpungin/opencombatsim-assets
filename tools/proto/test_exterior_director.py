# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Disposable B08 director simulations. No real queue claims, approvals or model work."""

import base64
import io
import json
from pathlib import Path
import runpy
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".agents/skills/exterior-director/scripts"))
import director
import evidence
import exterior_project as ep


def preview_bytes(clips):
    buf = io.BytesIO()
    Image.new("RGB", (2, 2)).save(buf, "PNG")
    pixels = buf.getvalue()
    binary = pixels + b"\0" * (-len(pixels) % 4)
    gltf = dict(asset=dict(version="2.0", copyright=evidence.ASSET_COPYRIGHT),
                buffers=[dict(byteLength=len(binary))], meshes=[{}], textures=[dict(source=0)],
                bufferViews=[dict(buffer=0, byteLength=len(pixels))], images=[dict(bufferView=0, mimeType="image/png")],
                animations=[dict(name=name, channels=[{}], samplers=[{}]) for name in clips])
    chunk = json.dumps(gltf).encode()
    chunk += b" " * (-len(chunk) % 4)
    return (struct.pack("<4sIII4s", b"glTF", 2, 28 + len(chunk) + len(binary), len(chunk), b"JSON")
            + chunk + struct.pack("<I4s", len(binary), b"BIN\0") + binary)


class TestDirector(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q", "-b", "sandbox/mig21-exterior")
        self.task = self.root / "prototypes/sandbox_mig21_exterior"
        self.task.mkdir(parents=True)
        self.put("asset_manifest.toml", 'quality_tier="fleet_airframe"\nprimary_file="old_lod0.glb"\n')
        self.put("old_lod0.glb", "baseline")
        self.put("production_review.json", json.dumps(dict(passes=3, sha256={"old_lod0.glb": ep.sha256_bytes(b"baseline")})))
        self.git("add", ".")
        self.git("-c", "user.email=test@example.com", "-c", "user.name=Fixture", "commit", "-qm", "baseline")
        self.rev = 0
        self.proposal = dict(preset="mig21", slug="mig21", variant="1986 MiG-21bis")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def put(self, name, content):
        path = self.task / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode())

    @property
    def state(self):
        return self.task / ep.PROJECT_STATE_FILENAME

    def read(self):
        return json.loads(self.state.read_bytes())

    def step(self, cmd, **data):
        result = director.run(self.task, cmd, data, self.rev)
        self.rev += 1
        self.assertEqual(result["revision"], self.rev)
        self.assertEqual(ep.validate_project_document(self.read()), [])
        self.current = result
        return result

    def ready(self):
        proposal = self.step("propose", **self.proposal)
        self.step("approve-plan", plan_sha256=proposal["plan_sha256"], message="fixture decision")

    def lease(self, **opts):
        info = self.current
        lease = self.step("start", role=info["next"], slice_id=info["slice_id"], **opts)["active_worker"]
        return {k: lease[k] for k in ("slice_id", "worker_id")}

    def submit(self, name, passes=1, **opts):
        worker = self.lease()
        self.put(name, "candidate " + str(self.rev))
        self.step("submit", **worker, passes=passes, files=[name], **opts)
        self.assertEqual(self.current["next"], director.VISUAL)
        return dict(slice_id=worker["slice_id"], candidate_id=next(
            s["candidate_id"] for s in self.current["slices"] if s["slice_id"] == worker["slice_id"]))

    def review(self, candidate, verdict="passed"):
        self.step("review", **self.lease(), candidate_id=candidate["candidate_id"], message="fixture", verdict=verdict)

    def accept(self, name, **opts):
        candidate = self.submit(name, **opts)
        self.review(candidate)
        if self.current["next"] == director.FIT:
            with self.assertRaises(ValueError):
                self.step("approve", **candidate, message="premature")
            self.review(candidate)
        self.step("approve", **candidate, message="fixture decision")
        return candidate

    def test_read_only_and_guarded_adoption(self):
        before = {f: f.read_bytes() for f in self.task.iterdir()}
        proposal = director.run(self.task, "propose", self.proposal)
        self.assertFalse(proposal["written"])
        self.assertEqual(before, {f: f.read_bytes() for f in self.task.iterdir()})
        self.assertEqual(proposal["next"], "approve-plan")
        self.assertEqual(proposal["verified_hashes"], 1)
        self.assertEqual(proposal["plan_sha256"], self.step("propose", **self.proposal)["plan_sha256"])
        self.assertEqual(len(self.current["slices"]), 4)
        self.assertEqual(self.current["slices"][0]["worker_policy"]["reasoning_effort"], "xhigh")
        self.assertEqual(self.current["slices"][1]["promotion_target"], "aircrew-nato-pact")
        sid = self.current["slices"][0]["slice_id"]
        for cmd, data in [("start", dict(slice_id=sid, role=director.WORK)),
                          ("approve-plan", dict(plan_sha256="0"*64, message="wrong"))]:
            with self.assertRaises(ValueError):
                self.step(cmd, **data)
        with self.assertRaises(ValueError):
            director.run(self.task, "sync", apply=0)
        self.assertEqual(self.read()["state_revision"], 1)

    def test_four_slices_preview_and_independent_invalidations(self):
        self.ready()
        self.accept("seat.glb")
        self.accept("pilot.glb")
        self.accept("installed.glb")
        preview = self.read()["preview_exports"][0]
        self.put(preview["path"], preview_bytes(preview["export_config"]["animations"]))
        self.put("final.toml", 'primary_file="final_v2.glb"\n[[lods]]\nlevel=1\nfile="final_lod1.glb"\n')
        self.put("final_lod1.glb", "lod1")
        self.put("map.ktx2", "map")
        self.put("motion.json", "motion")
        ue_bytes = b"simulated shot"
        self.put("evidence/ue5.png", ue_bytes)
        builder = runpy.run_path(str(ROOT / "tools/asset_review/build_review_packet.py"))
        ue_uri = "data:image/png;base64," + base64.b64encode(ue_bytes).decode("ascii")
        packet_html = builder["build_html"]({"title": "Simulated packet", "ue5_data_uri": ue_uri})
        self.put("review_packet.html", packet_html)

        # Finalization must reject missing [[lods]], _renders/ paths, <select>, and stale UE captures
        worker = self.lease()
        self.put("final_v2.glb", "candidate " + str(self.rev))
        with self.assertRaisesRegex(ValueError, "Missing manifest LOD file"):
            director.run(self.task, "submit", dict(
                **worker, passes=1, files=["final_v2.glb"], manifest="final.toml",
                review_packet="review_packet.html", ue_captures=["evidence/ue5.png"],
                preview=dict(lod0="final_v2.glb", textures=["map.ktx2"], components=["installed.glb"], animation_defs=["motion.json"]),
            ))
        self.put("_renders/scratch/shot.png", ue_bytes)
        with self.assertRaisesRegex(ValueError, "_renders/"):
            director.run(self.task, "submit", dict(
                **worker, passes=1, files=["final_v2.glb", "final_lod1.glb"], manifest="final.toml",
                review_packet="review_packet.html", ue_captures=["_renders/scratch/shot.png"],
                preview=dict(lod0="final_v2.glb", textures=["map.ktx2"], components=["installed.glb"], animation_defs=["motion.json"]),
            ))
        self.put("bad_packet.html", packet_html + "<select></select>")
        with self.assertRaisesRegex(ValueError, "<select>"):
            director.run(self.task, "submit", dict(
                **worker, passes=1, files=["final_v2.glb", "final_lod1.glb"], manifest="final.toml",
                review_packet="bad_packet.html", ue_captures=["evidence/ue5.png"],
                preview=dict(lod0="final_v2.glb", textures=["map.ktx2"], components=["installed.glb"], animation_defs=["motion.json"]),
            ))
        self.put("stale_packet.html", builder["build_html"]({"title": "Stale packet"}))
        with self.assertRaisesRegex(ValueError, "submitted UE captures"):
            director.run(self.task, "submit", dict(
                **worker, passes=1, files=["final_v2.glb", "final_lod1.glb"], manifest="final.toml",
                review_packet="stale_packet.html", ue_captures=["evidence/ue5.png"],
                preview=dict(lod0="final_v2.glb", textures=["map.ktx2"], components=["installed.glb"], animation_defs=["motion.json"]),
            ))

        # Renamed LOD0 (`final_v2.glb`) must stay fresh without falsely matching baseline `old_lod0.glb`
        self.step("submit", **worker, passes=1, files=["final_v2.glb", "final_lod1.glb"], manifest="final.toml",
                  review_packet="review_packet.html", ue_captures=["evidence/ue5.png"],
                  preview=dict(lod0="final_v2.glb", textures=["map.ktx2"], components=["installed.glb"], animation_defs=["motion.json"]))
        self.assertEqual(self.current["preview_exports"][0]["freshness_status"], "fresh")
        cand = dict(slice_id=worker["slice_id"], candidate_id=next(
            s["candidate_id"] for s in self.current["slices"] if s["slice_id"] == worker["slice_id"]))
        self.review(cand)
        self.step("approve", **cand, message="fixture decision")
        self.assertEqual(self.current["next"], "completed")
        self.assertEqual(self.current["preview_exports"][0]["freshness_status"], "fresh")
        self.put("motion.json", "new motion")
        status = director.run(self.task)
        self.assertTrue(status["refresh_pending"])
        self.assertEqual(status["preview_exports"][0]["freshness_status"], "stale")
        self.assertEqual(self.read()["project_status"], "completed")
        self.put("seat.glb", "new seat")
        self.step("sync")
        self.assertEqual([s["status"] for s in self.current["slices"]], ["stale", "approved", "stale", "stale"])
        self.accept("seat.glb")
        self.assertEqual(self.current["slice_id"], "occupied-aircraft-integration")

    def test_edited_candidate_rejects_in_flight_verdict(self):
        self.ready()
        candidate = self.submit("seat.glb")
        review = self.lease()
        self.put("seat.glb", "changed while under review")
        before = self.state.read_bytes()
        self.assertTrue(director.run(self.task)["refresh_pending"])
        for verdict in ("passed", "changes_requested"):
            with self.assertRaisesRegex(ValueError, "Changed bytes"):
                self.step("review", **review, candidate_id=candidate["candidate_id"],
                          message="superseded", verdict=verdict)
        self.assertEqual(before, self.state.read_bytes())
        self.step("recover", **review, message="cancelled superseded review")
        self.assertEqual(self.current["next"], director.WORK)
        self.assertEqual(self.read()["slices"][0]["execution_limits"]["revision_attempts"], 0)

    def test_preview_license_and_clips(self):
        self.assertIn(evidence.ASSET_COPYRIGHT, (ROOT / "AGENTS.md").read_text(encoding="utf-8"))
        cfg = dict(texture_format="png", max_texture_dim=2048, animations=["gear"])
        path = self.task / "test.glb"
        path.write_bytes(preview_bytes(["gear"]))
        evidence.inspect_preview(path, cfg)
        with self.assertRaisesRegex(ValueError, "clips"):
            evidence.inspect_preview(path, dict(cfg, animations=["canopy"]))
        path.write_bytes(path.read_bytes().replace(b"ShareAlike", b"XXXXXXXXXX"))
        with self.assertRaisesRegex(ValueError, "Gate 1D"):
            evidence.inspect_preview(path, cfg)

    def test_feedback_and_limits(self):
        self.ready()
        candidate = self.submit("seat.glb")
        self.review(candidate, "changes_requested")
        # Reviewer changes_requested must NOT fabricate an owner_approval decision by Max
        oa = self.read()["slices"][0]["owner_approval"]
        self.assertEqual(oa["status"], "pending")
        self.assertIsNone(oa["message"])
        self.assertIsNone(oa["decided_at"])
        again = self.submit("seat.glb")
        self.review(again)
        with self.assertRaises(ValueError):
            self.step("approve", **candidate, message="wrong candidate")
        self.step("revise", **again, message="change headrest")
        self.assertEqual(self.read()["slices"][0]["owner_approval"]["status"], "revision_requested")
        last = self.submit("seat.glb")
        self.review(last)
        self.step("revise", **last, message="more changes")
        self.assertEqual(self.current["next"], "blocked")
        sl = self.read()["slices"][0]
        self.assertEqual(sl["execution_limits"]["completed_passes"], 3)
        self.assertEqual(sl["revisions"][-1]["prior_completed_passes"], 3)

    def test_recovery_and_policy(self):
        self.ready()
        worker = self.lease(baseline=["old_lod0.glb"])
        with self.assertRaises(ValueError):
            self.step("start", slice_id=worker["slice_id"], role=director.WORK)
        with self.assertRaises(ValueError):
            self.step("submit", **worker, files=["../other.glb"], passes=1)
        self.step("recover", **worker, passes=1, message="simulated interruption")
        self.assertEqual(len(self.read()["recovery"]["interrupted_runs"]), 1)
        self.assertEqual(self.read()["slices"][0]["status"], "pending")
        self.step("policy", slice_id=worker["slice_id"], model="test", reasoning_effort="high", role=director.WORK)
        self.assertEqual(self.current["next"], "approve-plan")
        self.step("approve-plan", plan_sha256=self.current["plan_sha256"], message="fixture revised plan")
        replacement = self.lease()
        self.assertNotEqual(replacement["worker_id"], worker["worker_id"])
        self.assertEqual(self.current["slices"][0]["execution_limits"]["completed_passes"], 1)
        self.put("seat.glb", "new")
        with self.assertRaises(ValueError):
            self.step("submit", **worker, files=["seat.glb"], passes=1)
        self.step("submit", **replacement, files=["seat.glb"], passes=1)
        self.put("seat.glb", "changed")
        with self.assertRaises(ValueError):
            self.lease()
        self.step("sync")
        self.assertEqual(self.current["slices"][0]["status"], "stale")

    def test_launcher_handoff_and_production_firewall(self):
        doc = ep.make_initial_project_document(
            project_id="fresh-sandbox", slug="mig21", variant="test", quality_tier="hero_airframe",
            workspace_mode="sandbox", workflow_mode="directed_production", queue_task_id=None,
            branch="sandbox/mig21-exterior", task_dir="prototypes/sandbox_mig21_exterior",
            finish_mode="test", study_pack=None)
        doc["director_meta"] = {"user_extension": 1}
        ep.atomic_write_project(self.state, doc, expected_revision=0)
        self.rev = 1
        self.step("propose", preset="airframe")
        self.assertEqual(self.read()["director_meta"], doc["director_meta"])
        self.assertTrue(self.current["slices"][-1]["requires_integration_review"])
        self.git("switch", "-qc", "proto/fake")
        with self.assertRaises(ValueError):
            director.run(self.task)
        self.task = self.root / "prototypes/fake"
        self.task.mkdir()
        (self.root / "queue.toml").write_text(
            '[[tasks]]\nid="fake"\nasset_class="airframe"\nquality_tier="fleet_airframe"\n'
            'dir="prototypes/fake"\nmax_passes=1\n', encoding="utf-8")
        self.rev = 0
        self.proposal.update(queue_task_id="fake", finish_mode="test")
        with self.assertRaises(ValueError):
            self.step("propose", **self.proposal)
        self.proposal.update(preset="airframe")
        self.ready()
        self.accept("clay.glb")
        self.assertEqual(self.current["next"], "blocked")
        self.assertFalse((self.task / "RECEIPT.json").exists())

    def test_out_of_repo_synced_skill_invocation(self):
        with tempfile.TemporaryDirectory() as skill_tmp, tempfile.TemporaryDirectory() as cwd_tmp:
            synced = Path(skill_tmp)
            shutil.copytree(ROOT / ".agents/skills/exterior-director", synced / "exterior-director")
            shutil.copytree(ROOT / ".agents/skills/new-exterior", synced / "new-exterior")
            script = synced / "exterior-director/scripts/director.py"
            proc = subprocess.run(
                [sys.executable, "-B", str(script), "propose", "--repo", str(ROOT), "--task", str(self.task), "--data", "-"],
                input=json.dumps(self.proposal),
                cwd=cwd_tmp,
                capture_output=True,
                text=True,
                check=True,
            )
            out = json.loads(proc.stdout)
            self.assertFalse(out["written"])
            self.assertEqual(out["next"], "approve-plan")
            self.assertEqual(len(out["slices"]), 4)

    def test_two_pass_queue_plan_review_ref_policy_validation_and_zero_pass_recovery(self):
        # Unknown policy keys must raise ValueError instead of silently falling back
        with self.assertRaisesRegex(ValueError, "Unknown policy role keys"):
            director.run(self.task, "propose", dict(
                **self.proposal,
                policies={"cockpit-reconstruction-periscope": {"slice_worker": {"model": "m"}}},
            ))
        with self.assertRaisesRegex(ValueError, "Unknown policy fields"):
            director.run(self.task, "propose", dict(
                **self.proposal,
                policies={"cockpit-reconstruction-periscope": {"worker_policy": {"effort": "high"}}},
            ))

        # 0-pass worker recovery restores slice to pending so propose is not locked out
        self.ready()
        w0 = self.lease()
        self.step("recover", **w0, passes=0, message="spawn failed before work")
        self.assertEqual(self.read()["slices"][0]["status"], "pending")
        self.step("propose", **self.proposal)

        # Integration slice preserves visual independent_review review_ref even when integration_reviewer omits it
        self.step("approve-plan", plan_sha256=self.current["plan_sha256"], message="reapproved")
        self.accept("seat.glb")
        self.accept("pilot.glb")
        cand3 = self.submit("installed.glb")
        self.put("reviews/visual.json", '{"verdict":"passed"}')
        self.step("review", **self.lease(), candidate_id=cand3["candidate_id"],
                  message="visual passed", verdict="passed", review_ref="reviews/visual.json")
        self.assertEqual(self.current["next"], director.FIT)
        self.step("review", **self.lease(), candidate_id=cand3["candidate_id"],
                  message="integration passed", verdict="passed")
        self.assertEqual(self.read()["slices"][2]["artifacts"]["independent_review_ref"], "reviews/visual.json")

        # Real max_passes=2 production_queue task collapses to 2 bounded slices and completes without deadlock
        self.git("switch", "-qc", "proto/kc135")
        self.task = self.root / "prototypes/kc135"
        self.task.mkdir()
        (self.root / "queue.toml").write_text(
            '[[tasks]]\nid="done-proxy"\nstatus="done"\nasset_class="airframe"\nquality_tier="hero_airframe"\ndir="prototypes/kc135"\n'
            '[[tasks]]\nid="kc135"\nasset_class="airframe"\nquality_tier="fleet_airframe"\ndir="prototypes/kc135"\nmax_passes=2\nrequires_asset_manifest=true\n',
            encoding="utf-8",
        )
        self.rev = 0
        with self.assertRaisesRegex(ValueError, "active airframe queue ID"):
            director.run(self.task, "propose", dict(preset="airframe", slug="kc135", variant="KC-135R", finish_mode="neutral", queue_task_id="done-proxy"))
        prop2 = self.step("propose", preset="airframe", slug="kc135", variant="KC-135R", finish_mode="neutral", queue_task_id="kc135")
        self.assertEqual(len(prop2["slices"]), 2)
        self.assertEqual([s["execution_limits"]["max_passes"] for s in prop2["slices"]], [1, 1])
        self.step("approve-plan", plan_sha256=prop2["plan_sha256"], message="approved 2-pass plan")
        self.accept("pass1.glb")
        preview = self.read()["preview_exports"][0]
        self.put(preview["path"], preview_bytes([]))
        self.put("asset_manifest.toml", 'primary_file="kc135_lod0.glb"\n')
        self.put("skin.ktx2", "ktx2")
        ue_bytes = b"kc135 shot"
        self.put("evidence/ue5.png", ue_bytes)
        builder = runpy.run_path(str(ROOT / "tools/asset_review/build_review_packet.py"))
        self.put("review_packet.html", builder["build_html"]({
            "title": "KC-135R",
            "ue5_data_uri": "data:image/png;base64," + base64.b64encode(ue_bytes).decode("ascii"),
        }))
        self.accept("kc135_lod0.glb", manifest="asset_manifest.toml", review_packet="review_packet.html",
                    ue_captures=["evidence/ue5.png"], preview=dict(lod0="kc135_lod0.glb", textures=["skin.ktx2"]))
        self.assertEqual(self.current["next"], "completed")

        # Reopening at exhausted queue pass cap transitions directly to blocked without incrementing revision_attempts
        final_cid = self.current["slices"][1]["candidate_id"]
        self.step("revise", slice_id=self.current["slices"][1]["slice_id"], candidate_id=final_cid, message="tweak")
        self.assertEqual(self.read()["slices"][1]["status"], "blocked")
        self.assertEqual(self.read()["slices"][1]["execution_limits"]["revision_attempts"], 0)

    def test_skipped_slice_reaches_completed(self):
        self.ready()
        # Skipping an upstream dependency (`warsaw-pact-pilot`) lets downstream `occupied-aircraft-integration` start & complete
        self.accept("seat.glb")
        doc = self.read()
        doc["slices"][1]["status"] = "skipped"
        doc["state_revision"] += 1
        doc["writer_authority"]["last_writer"] = "exterior-director"
        ep.atomic_write_project(self.state, doc, expected_revision=self.rev, writer="exterior-director")
        self.rev += 1
        self.current = director.run(self.task)
        self.assertEqual(self.current["next"], director.WORK)
        self.assertEqual(self.current["slice_id"], "occupied-aircraft-integration")
        self.accept("installed.glb")
        doc2 = self.read()
        doc2["slices"][3]["status"] = "skipped"
        doc2["state_revision"] += 1
        doc2["writer_authority"]["last_writer"] = "exterior-director"
        ep.atomic_write_project(self.state, doc2, expected_revision=self.rev, writer="exterior-director")
        status = director.run(self.task)
        self.assertEqual(status["next"], "completed")
        self.assertEqual(status["status"], "completed")


if __name__ == "__main__":
    unittest.main()
