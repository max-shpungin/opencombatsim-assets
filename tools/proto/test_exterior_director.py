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
from unittest.mock import patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".agents/skills/exterior-director/scripts"))
import director
import evidence
import exterior_project as ep
import exterior_review
from test_exterior_preflight import cite_details, detail_fixture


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
        if cmd == "submit" and len(data.get("ue_captures", [])) >= 8:
            doc = self.read()
            generated, self.details = detail_fixture(
                self.task, data["files"][0], data["ue_captures"], {},
                doc["quality_tier"], doc["slug"] == "mig21")
            data["files"] = data["files"] + generated
            # These disposable workflow fixtures use text for mesh data.
            # Run all metadata gates and isolate only the Blender subprocess.
            with patch("exterior_preflight.rescan") as scan:
                result = director.run(self.task, cmd, data, self.rev)
            if data["slice_id"] == "pass1-clay-silhouette":
                scan.assert_not_called()
            else:
                scan.assert_called_once()
                self.assertEqual(scan.call_args.args[0], (self.task / data["files"][0]).resolve())
        else:
            result = director.run(self.task, cmd, data, self.rev)
        self.rev += 1
        self.assertEqual(result["revision"], self.rev)
        self.assertEqual(ep.validate_project_document(self.read()), [])
        self.current = result
        return result

    def ready(self):
        proposal = self.step("propose", **self.proposal)
        self.step("approve-plan", plan_sha256=proposal["plan_sha256"], message="fixture decision")

    def exterior_views(self):
        shots = []
        for label in ("side-before", "side-after", "grazing-before", "grazing-after", "belly", "gear", "nose", "rear"):
            name = f"evidence/{label}.png"
            buf = io.BytesIO()
            image = Image.new("RGB", (8, 4), (len(shots) * 20, 0, 0))
            image.putpixel((1, 1), (0, 255, 0))
            image.save(buf, "PNG")
            self.put(name, buf.getvalue())
            shots.append(name)
        return shots

    def accept_exterior(self):
        self.assertEqual(self.current["slice_id"], "exterior-refinement")
        return self.accept("exterior.glb", ue_captures=self.exterior_views())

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

    def exterior_coverage(self, clay=False):
        doc = self.read()
        areas = exterior_review.areas(doc["quality_tier"], clay=clay, mig21=doc["slug"] == "mig21")
        views = {"gear_bay": "gear", "gear_doors": "gear", "glazing": "grazing-after",
                 "intakes": "nose", "exhaust": "rear", "belly": "belly", "wing_hinges": "belly",
                 "ventral_fin": "belly", "pylons": "belly"}
        rows = {area: dict(status="accepted", capture=f"evidence/{views.get(area, 'side-after')}.png",
                           crosscheck="evidence/gear.png" if views.get(area) == "belly" else "evidence/belly.png",
                           reference="fixture", observation=f"Fixture observation for {area}") for area in areas}
        if not clay:
            cite_details(rows, self.details)
        return rows

    def review(self, candidate, verdict="passed"):
        extra = {}
        sid = candidate["slice_id"]
        sl = next(s for s in self.read()["slices"] if s["slice_id"] == sid)
        if self.current["next"] == director.VISUAL and verdict == "passed" and sl["slice_kind"] in (
                "airframe_pass", "finalization"):
            extra["coverage"] = self.exterior_coverage(clay=sid == "pass1-clay-silhouette")
        self.step("review", **self.lease(), candidate_id=candidate["candidate_id"],
                  message="fixture", verdict=verdict, **extra)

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
        slices = self.current["slices"]
        self.assertEqual([s["slice_id"] for s in slices], [
            "exterior-refinement", "cockpit-reconstruction-periscope", "warsaw-pact-pilot",
            "occupied-aircraft-integration", "animation-exports-final-qa",
        ])
        sid, cockpit, pilot, install, _ = [s["slice_id"] for s in slices]
        self.assertEqual([s["depends_on"] for s in slices], [[], [sid], [], [sid, cockpit, pilot], [install]])
        self.assertEqual([s["worker_policy"]["reasoning_effort"] for s in slices],
                         ["xhigh", "xhigh", "xhigh", "high", "high"])
        self.assertTrue(all(s["reviewer_policy"]["reasoning_effort"] == "high" for s in slices))
        self.assertEqual(slices[2]["promotion_target"], "aircrew-nato-pact")
        self.assertTrue(slices[3]["requires_integration_review"])
        for cmd, data in [("start", dict(slice_id=sid, role=director.WORK)),
                          ("approve-plan", dict(plan_sha256="0"*64, message="wrong"))]:
            with self.assertRaises(ValueError):
                self.step(cmd, **data)
        with self.assertRaises(ValueError):
            director.run(self.task, "sync", apply=0)
        self.assertEqual(self.read()["state_revision"], 1)

    def test_existing_four_slice_state_keeps_its_order_until_reproposed(self):
        # Simulate an unstarted v1 record in the disposable sandbox.
        legacy = json.loads((ROOT / "tools/proto/schemas/fixtures/exterior_project_adopted_mig21.json").read_bytes())
        ep.atomic_write_project(self.state, legacy, expected_revision=0, writer="exterior-director")
        self.rev = legacy["state_revision"]
        before = self.state.read_bytes()
        old = director.run(self.task)
        self.assertEqual(old["slices"][0]["slice_id"], "cockpit-reconstruction-periscope")
        self.assertEqual(self.state.read_bytes(), before)
        new = self.step("propose", preset="mig21")
        self.assertNotEqual(new["plan_sha256"], old["plan_sha256"])
        self.assertEqual(new["slices"][0]["slice_id"], "exterior-refinement")
        with self.assertRaisesRegex(ValueError, "Wrong plan"):
            self.step("approve-plan", plan_sha256=old["plan_sha256"], message="old decision")

    def test_exterior_comparisons_and_approval_gate(self):
        self.ready()
        worker = self.lease()
        self.assertEqual(worker["slice_id"], "exterior-refinement")
        self.put("exterior.glb", "revised shell")
        shots = self.exterior_views()
        submission = dict(**worker, passes=1, files=["exterior.glb"])
        self.put("copy.png", (self.task / shots[0]).read_bytes())
        for incomplete in ([], shots[:2], shots[:3] + ["copy.png"]):
            with self.assertRaisesRegex(ValueError, "before/after UE capture pairs"):
                self.step("submit", **submission, ue_captures=incomplete)
        Image.new("RGB", (4, 4)).save(self.task / "wrong_size.png")
        with self.assertRaisesRegex(ValueError, "resolution"):
            self.step("submit", **submission, ue_captures=shots[:3] + ["wrong_size.png"])
        self.step("submit", **submission, ue_captures=shots)
        self.assertEqual(self.current["next"], director.VISUAL)
        art = self.read()["slices"][0]["artifacts"]
        self.assertEqual(art["ue_captures"], shots)
        self.assertTrue(set(shots).issubset(art["candidate_sha256"]))
        self.review(self.current["slices"][0])
        self.assertEqual(self.current["next"], "approve")
        with self.assertRaisesRegex(ValueError, "Expected exterior-refinement"):
            self.step("start", role=director.WORK, slice_id="cockpit-reconstruction-periscope")
        self.put(shots[1], "changed view")
        self.assertTrue(director.run(self.task)["refresh_pending"])

    def test_sandbox_rebuild_keeps_rejection_and_freezes_every_internal_stage(self):
        self.ready()
        old_plan = self.current["plan_sha256"]
        rejected = self.submit("reject.glb", passes=3, ue_captures=self.exterior_views())
        self.review(rejected)
        self.step("revise", **rejected, message="test rejection")
        self.assertEqual(self.current["next"], "blocked")
        old = self.read()["slices"][0]
        prior = old["artifacts"]["candidate_sha256"]
        proposal = dict(**rejected, prior_plan_sha256=old_plan, reasoning_effort="max",
                        stages=["Gear", "Controls", "Integration"], message="test scope")
        before = self.state.read_bytes()
        for key, value in (("candidate_id", "0"*64), ("prior_plan_sha256", "0"*64),
                           ("stages", []), ("stages", ["extra"]*4)):
            with self.assertRaises(ValueError):
                self.step("propose-rebuild", **{**proposal, key: value})
        self.assertEqual(before, self.state.read_bytes())
        proposed = self.step("propose-rebuild", **proposal)
        self.assertEqual(proposed["next"], "approve-plan")
        self.assertNotEqual(old_plan, proposed["plan_sha256"])
        with self.assertRaises(ValueError):
            self.step("approve-plan", plan_sha256=old_plan, message="old")
        self.step("approve-plan", plan_sha256=proposed["plan_sha256"], message="test acceptance")
        with self.assertRaisesRegex(ValueError, "prior rebuild input"):
            self.lease(external=[])
        for n in (4, 5):
            lease = self.lease(**({"external": list(prior)} if n == 4 else {}))
            self.assertEqual(self.current["active_worker"]["requested_reasoning_effort"], "max")
            names = [f"stage{n}/{p}" for p in ("new.glb", "build.py", "CHECKPOINT.md")]
            for name in names:
                self.put(name, name)
            data = dict(**lease, passes=1, files=names, message="internal")
            with self.assertRaisesRegex(ValueError, "internal rebuild"):
                self.step("submit", **data)
            for files in (names[:2], names+["reject.glb"]):
                with self.assertRaises(ValueError):
                    self.step("handoff", **{**data, "files": files})
            self.step("handoff", **data)
            self.assertEqual(self.current["next"], director.WORK)
            current = self.read()["slices"][0]
            self.assertEqual(current["execution_limits"]["completed_passes"], n)
            self.assertEqual(current["artifacts"]["candidate_sha256"], prior)
            self.assertEqual(current["revisions"], old["revisions"])
            self.assertEqual(current["owner_approval"]["status"], "pending")
            self.assertTrue(set(names) <= current["input_digests"]["external_inputs"].keys())
            with self.assertRaises(ValueError):
                self.lease(external=list(prior))
        lease = self.lease()
        with self.assertRaisesRegex(ValueError, "final pass"):
            self.step("handoff", **lease, passes=1, files=names, message="premature")
        self.put("integrated.glb", "integrated")
        self.step("submit", **lease, passes=1, files=["integrated.glb"], ue_captures=self.exterior_views())
        self.assertEqual(self.current["next"], director.VISUAL)
        candidate = self.current["slices"][0]
        self.assertEqual(candidate["execution_limits"]["completed_passes"], 6)
        self.review(candidate)
        self.assertEqual(self.current["next"], "approve")
        self.step("revise", slice_id=candidate["slice_id"], candidate_id=candidate["candidate_id"],
                  message="test final rejection")
        self.assertEqual(self.current["next"], "blocked")
        with self.assertRaisesRegex(ValueError, "replanned once"):
            self.step("propose-rebuild", **{**proposal, "candidate_id": candidate["candidate_id"],
                                           "prior_plan_sha256": proposed["plan_sha256"]})

    def test_rejected_preflight_preserves_worker_and_revision(self):
        self.ready()
        worker = self.lease()
        model = "rejected.glb"
        self.put(model, "simulated mesh")
        shots = self.exterior_views()
        files, details = detail_fixture(self.task, model, shots, {}, mig21=True)
        data = dict(**worker, passes=1, files=[model, *files], ue_captures=shots)
        state = self.state.read_bytes()
        contact = "rejected.contacts.json"
        report = json.loads((self.task / contact).read_bytes())
        report["hits"] = {"coplanar_overlap": [{"point_m": [0, 0, 0]}]}
        self.put(contact, json.dumps(report))
        with self.assertRaisesRegex(ValueError, "coincident"):
            director.run(self.task, "submit", data, self.rev)
        self.assertEqual(state, self.state.read_bytes())
        report["hits"] = {}
        self.put(contact, json.dumps(report))
        with self.assertRaisesRegex(ValueError, "contact check failed"):
            with patch("exterior_preflight.rescan", side_effect=ValueError("contact check failed")):
                director.run(self.task, "submit", data, self.rev)
        self.assertEqual(state, self.state.read_bytes())
        key = details["targets"]["nose_gear"]["capture"]
        details["frames"][key]["eye_cm"] = [313, 0, 0]
        self.put("rejected.details.json", json.dumps(details))
        with patch("exterior_preflight.rescan"), self.assertRaisesRegex(ValueError, "within 2 m"):
            director.run(self.task, "submit", data, self.rev)
        self.assertEqual(state, self.state.read_bytes())

    def test_exterior_review_requires_current_assembly_evidence(self):
        self.ready()
        candidate = self.submit("exterior.glb", ue_captures=self.exterior_views())
        data = dict(**self.lease(), candidate_id=candidate["candidate_id"], message="fixture", verdict="passed")
        before = self.state.read_bytes()
        with self.assertRaisesRegex(ValueError, "coverage by assembly"):
            self.step("review", **data)
        incomplete = self.exterior_coverage()
        del incomplete["ventral_fin"]
        with self.assertRaisesRegex(ValueError, "ventral_fin"):
            self.step("review", **data, coverage=incomplete)
        for field, value in (("capture", "evidence/side-before.png"), ("capture", "other.png"),
                             ("status", "unverified"), ("status", "rejected"), ("observation", "  "),
                             ("observation", "fixture observation for gear_bay")):
            rows = self.exterior_coverage()
            rows["pylons"][field] = value
            with self.assertRaisesRegex(ValueError, "pylons"):
                self.step("review", **data, coverage=rows)
        rows = self.exterior_coverage()
        for area in exterior_review.UNDERSIDE:
            rows[area]["capture"] = "evidence/belly.png"
            rows[area]["crosscheck"] = "evidence/gear.png"
        with self.assertRaisesRegex(ValueError, "two distinct"):
            self.step("review", **data, coverage=rows)
        self.assertEqual(self.state.read_bytes(), before)
        self.step("review", **data, coverage=self.exterior_coverage())
        self.assertEqual(self.current["next"], "approve")
        summary = self.read()["slices"][0]["independent_review"]["summary"]
        self.assertIn("gear_bay [accepted] (evidence/exterior_gear_bay.png", summary)

    def test_five_slices_preview_and_independent_invalidations(self):
        self.ready()
        self.accept_exterior()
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
                  review_packet="review_packet.html", ue_captures=["evidence/ue5.png"] + self.exterior_views(),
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
        self.assertEqual([s["status"] for s in self.current["slices"]],
                         ["approved", "stale", "approved", "stale", "stale"])
        self.accept("seat.glb")
        self.assertEqual(self.current["slice_id"], "occupied-aircraft-integration")

    def test_reopening_exterior_preserves_independent_pilot(self):
        self.ready()
        shell = self.accept_exterior()
        self.accept("seat.glb")
        pilot = self.accept("pilot.glb")
        self.accept("installed.glb")
        exterior, cockpit, crew, installed, _ = self.read()["slices"]
        frozen = exterior["artifacts"]["candidate_sha256"]
        self.assertEqual(cockpit["input_digests"]["upstream_slices"], {shell["slice_id"]: frozen})
        self.assertEqual(installed["input_digests"]["upstream_slices"][shell["slice_id"]], frozen)
        self.assertEqual(crew["input_digests"]["upstream_slices"], {})
        self.step("revise", **shell, message="Revisit the wing root")
        self.assertEqual([s["status"] for s in self.current["slices"][:4]],
                         ["revision_requested", "stale", "approved", "stale"])
        self.assertEqual(self.current["slices"][2]["candidate_id"], pilot["candidate_id"])
        self.accept_exterior()
        self.assertEqual(self.current["slice_id"], "cockpit-reconstruction-periscope")
        self.accept("seat.glb")
        self.assertEqual(self.current["slice_id"], "occupied-aircraft-integration")

    def test_edited_candidate_rejects_in_flight_verdict(self):
        self.ready()
        candidate = self.submit("exterior.glb", ue_captures=self.exterior_views())
        review = self.lease()
        self.put("exterior.glb", "changed while under review")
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
        candidate = self.submit("exterior.glb", ue_captures=self.exterior_views())
        self.review(candidate, "changes_requested")
        # Reviewer changes_requested must NOT fabricate an owner_approval decision by Max
        oa = self.read()["slices"][0]["owner_approval"]
        self.assertEqual(oa["status"], "pending")
        self.assertIsNone(oa["message"])
        self.assertIsNone(oa["decided_at"])
        again = self.submit("exterior.glb", ue_captures=self.exterior_views())
        self.review(again)
        with self.assertRaises(ValueError):
            self.step("approve", **candidate, message="wrong candidate")
        self.step("revise", **again, message="change fairing")
        self.assertEqual(self.read()["slices"][0]["owner_approval"]["status"], "revision_requested")
        last = self.submit("exterior.glb", ue_captures=self.exterior_views())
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
        self.put("exterior.glb", "new")
        shots = self.exterior_views()
        with self.assertRaises(ValueError):
            self.step("submit", **worker, files=["exterior.glb"], passes=1, ue_captures=shots)
        self.step("submit", **replacement, files=["exterior.glb"], passes=1, ue_captures=shots)
        self.put("exterior.glb", "changed")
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
        self.accept("clay.glb", ue_captures=self.exterior_views())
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
            self.assertEqual(len(out["slices"]), 5)
            self.assertEqual(out["slices"][0]["slice_id"], "exterior-refinement")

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
        self.accept_exterior()
        self.accept("seat.glb")
        self.accept("pilot.glb")
        cand3 = self.submit("installed.glb")
        self.put("reviews/visual.json", '{"verdict":"passed"}')
        self.step("review", **self.lease(), candidate_id=cand3["candidate_id"],
                  message="visual passed", verdict="passed", review_ref="reviews/visual.json")
        self.assertEqual(self.current["next"], director.FIT)
        self.step("review", **self.lease(), candidate_id=cand3["candidate_id"],
                  message="integration passed", verdict="passed")
        self.assertEqual(self.read()["slices"][3]["artifacts"]["independent_review_ref"], "reviews/visual.json")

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
        self.accept("pass1.glb", ue_captures=self.exterior_views())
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
                    ue_captures=["evidence/ue5.png"] + self.exterior_views(),
                    preview=dict(lod0="kc135_lod0.glb", textures=["skin.ktx2"]))
        self.assertEqual(self.current["next"], "completed")

        # Reopening at exhausted queue pass cap transitions directly to blocked without incrementing revision_attempts
        final_cid = self.current["slices"][1]["candidate_id"]
        self.step("revise", slice_id=self.current["slices"][1]["slice_id"], candidate_id=final_cid, message="tweak")
        self.assertEqual(self.read()["slices"][1]["status"], "blocked")
        self.assertEqual(self.read()["slices"][1]["execution_limits"]["revision_attempts"], 0)

    def test_skipped_slice_reaches_completed(self):
        self.ready()
        self.accept_exterior()
        # Skipping an upstream dependency (`warsaw-pact-pilot`) lets downstream `occupied-aircraft-integration` start & complete
        self.accept("seat.glb")
        doc = self.read()
        doc["slices"][2]["status"] = "skipped"
        doc["state_revision"] += 1
        doc["writer_authority"]["last_writer"] = "exterior-director"
        ep.atomic_write_project(self.state, doc, expected_revision=self.rev, writer="exterior-director")
        self.rev += 1
        self.current = director.run(self.task)
        self.assertEqual(self.current["next"], director.WORK)
        self.assertEqual(self.current["slice_id"], "occupied-aircraft-integration")
        self.accept("installed.glb")
        doc2 = self.read()
        doc2["slices"][4]["status"] = "skipped"
        doc2["state_revision"] += 1
        doc2["writer_authority"]["last_writer"] = "exterior-director"
        ep.atomic_write_project(self.state, doc2, expected_revision=self.rev, writer="exterior-director")
        status = director.run(self.task)
        self.assertEqual(status["next"], "completed")
        self.assertEqual(status["status"], "completed")


if __name__ == "__main__":
    unittest.main()
