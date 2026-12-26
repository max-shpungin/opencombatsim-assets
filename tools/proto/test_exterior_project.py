#!/usr/bin/env python3
"""Unit tests for B08 exterior_project.json schema, fixtures, staleness propagation,
preview integrity, single-writer atomic persistence, study-pack discovery, and adoption.

SPDX-License-Identifier: LGPL-3.0-only — Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors (https://github.com/max-shpungin/opencombatsim-assets).
"""

from __future__ import annotations

import copy
import importlib.util
import json
import py_compile
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROTO_DIR = Path(__file__).resolve().parent
REPO_ROOT = PROTO_DIR.parent.parent
SCHEMA_PATH = PROTO_DIR / "schemas" / "exterior_project.schema.json"
FIXTURES_DIR = PROTO_DIR / "schemas" / "fixtures"
SANDBOX_SCRIPT = REPO_ROOT / ".agents" / "skills" / "new-exterior" / "scripts" / "setup_exterior_sandbox.py"

if str(PROTO_DIR) not in sys.path:
    sys.path.insert(0, str(PROTO_DIR))

import exterior_project as ep  # noqa: E402


def _load_sandbox_module():
    spec = importlib.util.spec_from_file_location("setup_exterior_sandbox", SANDBOX_SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _approve_plan(doc: dict) -> dict:
    out = copy.deepcopy(doc)
    plan_hash = ep.compute_plan_sha256(out)
    out["plan_approval"]["current_plan_sha256"] = plan_hash
    out["plan_approval"]["approved_plan_sha256"] = plan_hash
    out["plan_approval"]["status"] = "approved"
    out["plan_approval"]["message"] = "Approved by Max"
    out["plan_approval"]["decided_at"] = "2026-12-26T20:20:00Z"
    out["project_status"] = "in_progress"
    return out


def _mark_slice_approved(
    sl: dict,
    cands: dict[str, str],
    *,
    input_upstream: dict[str, dict[str, str]] | None = None,
    completed_passes: int = 1,
) -> None:
    sl["status"] = "approved"
    sl["stale_reason"] = None
    sl["execution_limits"]["completed_passes"] = completed_passes
    sl["artifacts"]["candidate_sha256"] = dict(cands)
    if input_upstream is not None:
        sl["input_digests"]["upstream_slices"] = copy.deepcopy(input_upstream)
    sl["independent_review"]["status"] = "passed"
    sl["independent_review"]["reviewed_sha256"] = dict(cands)
    sl["independent_review"]["summary"] = "Independent read-only check passed."
    sl["independent_review"]["reviewed_at"] = "2026-12-26T20:30:00Z"
    if isinstance(sl.get("integration_review"), dict):
        sl["integration_review"]["status"] = "passed"
        sl["integration_review"]["reviewed_sha256"] = dict(cands)
        sl["integration_review"]["summary"] = "Integration check passed."
        sl["integration_review"]["reviewed_at"] = "2026-12-26T20:32:00Z"
    sl["owner_approval"]["status"] = "approved"
    sl["owner_approval"]["approved_sha256"] = dict(cands)
    sl["owner_approval"]["message"] = "Approved."
    sl["owner_approval"]["decided_at"] = "2026-12-26T20:35:00Z"


class TestB08ExteriorProject(unittest.TestCase):
    def _load_fixture(self, name: str) -> dict:
        return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))

    def test_schema_fixtures_and_sandbox_script_hygiene(self) -> None:
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertEqual(schema["properties"]["schema_version"]["const"], 1)
        self.assertEqual(schema["properties"]["interface_version"]["const"], ep.INTERFACE_VERSION)

        for fname in ("exterior_project_new.json", "exterior_project_adopted_mig21.json"):
            raw = (FIXTURES_DIR / fname).read_text(encoding="utf-8")
            self.assertNotIn("reference_docs/", raw)
            doc = json.loads(raw)
            errs = ep.validate_project_document(doc)
            self.assertEqual(errs, [], f"{fname} errors: {errs}")
            self.assertEqual(doc["plan_approval"]["current_plan_sha256"], ep.compute_plan_sha256(doc))

        # Check sandbox initializer SPDX and syntax
        hdr = "\n".join(SANDBOX_SCRIPT.read_text(encoding="utf-8").splitlines()[:15])
        self.assertIn("SPDX-License-Identifier: LGPL-3.0-only", hdr)
        self.assertIn("Max Shpungin & OpenCombatSim Contributors", hdr)
        py_compile.compile(str(SANDBOX_SCRIPT), doraise=True)

    def test_refinement1_worker_reviewer_policies_and_telemetry(self) -> None:
        doc = self._load_fixture("exterior_project_adopted_mig21.json")
        sl0 = doc["slices"][0]
        sl0["worker_policy"]["last_execution"] = {
            "requested_model": "gpt-6.3-astra",
            "requested_reasoning_effort": "xhigh",
            "actual_model": "gpt-6.3-astra",
            "actual_reasoning_effort": "xhigh",
            "substituted": False,
            "substitution_note": None,
            "recorded_at": "2026-12-26T20:25:00Z",
        }
        self.assertEqual(ep.validate_project_document(doc), [])

        bad = copy.deepcopy(doc)
        bad["slices"][0]["worker_policy"]["isolated_worker"] = False
        errs = ep.validate_project_document(bad)
        self.assertTrue(any("isolated_worker must be true" in e for e in errs))

        bad2 = copy.deepcopy(doc)
        bad2["slices"][0]["reviewer_policy"]["isolated_reviewer"] = False
        errs2 = ep.validate_project_document(bad2)
        self.assertTrue(any("isolated_reviewer must be true" in e for e in errs2))

        # Differing observable model/effort without substituted=True or substitution_note must fail
        bad_sub = copy.deepcopy(doc)
        bad_sub["slices"][0]["worker_policy"]["last_execution"] = {
            "requested_model": "gpt-6.3-astra",
            "requested_reasoning_effort": "xhigh",
            "actual_model": "gpt-6.3-astra",
            "actual_reasoning_effort": "high",
            "substituted": False,
            "substitution_note": None,
            "recorded_at": "2026-12-26T20:25:00Z",
        }
        self.assertTrue(any("substituted must be true" in e for e in ep.validate_project_document(bad_sub)))

        bad_note = copy.deepcopy(bad_sub)
        bad_note["slices"][0]["worker_policy"]["last_execution"]["substituted"] = True
        self.assertTrue(any("substitution_note must be non-empty" in e for e in ep.validate_project_document(bad_note)))

    def test_refinement2_separate_pass_limits_and_cumulative_preservation(self) -> None:
        doc = _approve_plan(self._load_fixture("exterior_project_adopted_mig21.json"))
        sl0 = doc["slices"][0]
        sl0["execution_limits"]["completed_passes"] = 2
        sl0["execution_limits"]["revision_attempts"] = 1
        self.assertEqual(ep.validate_project_document(doc), [])

        # Exceeding max_passes must fail validation
        over_pass = copy.deepcopy(doc)
        over_pass["slices"][0]["execution_limits"]["completed_passes"] = 4
        self.assertTrue(any("completed_passes exceeds max_passes" in e for e in ep.validate_project_document(over_pass)))

        # Exceeding max_revision_attempts must fail validation
        over_rev = copy.deepcopy(doc)
        over_rev["slices"][0]["execution_limits"]["revision_attempts"] = 4
        self.assertTrue(any("revision_attempts exceeds max_revision_attempts" in e for e in ep.validate_project_document(over_rev)))

        # Recovering an interrupted worker preserves cumulative completed_passes
        doc["recovery"]["active_worker"] = {
            "worker_id": "w-001",
            "role": "slice_worker",
            "slice_id": sl0["slice_id"],
            "status": "running",
            "started_at": "2026-12-26T20:22:00Z",
            "expected_state_revision": 1,
            "requested_model": "gpt-6.3-astra",
            "requested_reasoning_effort": "xhigh",
            "actual_model": "gpt-6.3-astra",
            "actual_reasoning_effort": "xhigh",
            "substitution_approved_by": None,
        }
        self.assertIsNotNone(ep.detect_interrupted_worker(doc))
        recovered = ep.recover_interrupted_worker(doc)
        self.assertIsNone(recovered["recovery"]["active_worker"])
        self.assertEqual(len(recovered["recovery"]["interrupted_runs"]), 1)
        self.assertEqual(recovered["recovery"]["interrupted_runs"][0]["status"], "interrupted")
        self.assertEqual(recovered["slices"][0]["execution_limits"]["completed_passes"], 2)
        self.assertEqual(recovered["slices"][0]["execution_limits"]["revision_attempts"], 1)
        self.assertEqual(recovered["state_revision"], 2)
        self.assertEqual(ep.validate_project_document(recovered), [])

    def test_refinement3_dependency_aware_staleness_ejection_seat_scenario(self) -> None:
        doc = _approve_plan(self._load_fixture("exterior_project_adopted_mig21.json"))
        by_id = {s["slice_id"]: s for s in doc["slices"]}

        cockpit_sha = {"cockpit_bay.glb": "a" * 64}
        pilot_sha = {"pact_pilot.glb": "b" * 64}
        integ_sha = {"mig21bis_lod0.glb": "c" * 64}
        final_sha = {"mig21bis_lod0.glb": "c" * 64, "mig21bis_lod1.glb": "d" * 64}

        _mark_slice_approved(by_id["cockpit-reconstruction-periscope"], cockpit_sha, completed_passes=2)
        _mark_slice_approved(by_id["warsaw-pact-pilot"], pilot_sha, completed_passes=2)
        _mark_slice_approved(
            by_id["occupied-aircraft-integration"],
            integ_sha,
            input_upstream={
                "cockpit-reconstruction-periscope": cockpit_sha,
                "warsaw-pact-pilot": pilot_sha,
            },
            completed_passes=1,
        )
        _mark_slice_approved(
            by_id["animation-exports-final-qa"],
            final_sha,
            input_upstream={"occupied-aircraft-integration": integ_sha},
            completed_passes=1,
        )

        pe = doc["preview_exports"][0]
        pe["freshness_status"] = "fresh"
        pe["preview_sha256"] = "e" * 64
        pe["bytes"] = 18_500_000
        pe["copyright_verified"] = True
        pe["source_lod0_sha256"] = "c" * 64
        pe["source_texture_sha256"] = {"Fishbed_Color.ktx2": doc["baseline"]["candidate_sha256"]["Fishbed_Color.ktx2"]}
        pe["component_input_sha256"] = {"cockpit_bay.glb": "a" * 64, "pact_pilot.glb": "b" * 64}
        pe["animation_def_sha256"] = {"anim_schedule.py": "f" * 64}
        pe["exported_at"] = "2026-12-26T20:40:00Z"
        self.assertEqual(ep.validate_project_document(doc), [])

        # Request a revision on the ejection seat inside cockpit-reconstruction-periscope
        by_id["cockpit-reconstruction-periscope"]["status"] = "revision_requested"
        by_id["cockpit-reconstruction-periscope"]["owner_approval"]["status"] = "revision_requested"
        by_id["cockpit-reconstruction-periscope"]["execution_limits"]["revision_attempts"] = 1
        by_id["cockpit-reconstruction-periscope"]["revisions"].append({
            "revision_index": 1,
            "requested_by": "Max",
            "requested_at": "2026-12-26T20:45:00Z",
            "feedback": "Adjust KM-1M headrest angle and face-curtain handles.",
            "prior_candidate_sha256": cockpit_sha,
            "prior_completed_passes": 2,
        })

        updated, invalidated = ep.propagate_staleness(doc)
        self.assertEqual(ep.validate_project_document(updated), [])
        u_by_id = {s["slice_id"]: s for s in updated["slices"]}

        # Exterior fuselage baseline preserved
        self.assertEqual(updated["baseline"]["git_commit"], "a6b4365")
        # Independent pilot slice preserved as approved
        self.assertEqual(u_by_id["warsaw-pact-pilot"]["status"], "approved")
        self.assertEqual(u_by_id["warsaw-pact-pilot"]["owner_approval"]["status"], "approved")
        # Downstream integration & finalization invalidated to stale
        self.assertEqual(u_by_id["occupied-aircraft-integration"]["status"], "stale")
        self.assertEqual(u_by_id["occupied-aircraft-integration"]["owner_approval"]["status"], "stale")
        self.assertEqual(u_by_id["occupied-aircraft-integration"]["independent_review"]["status"], "stale")
        self.assertEqual(u_by_id["animation-exports-final-qa"]["status"], "stale")
        self.assertEqual(u_by_id["animation-exports-final-qa"]["owner_approval"]["status"], "stale")
        # Preview invalidated to stale
        self.assertEqual(updated["preview_exports"][0]["freshness_status"], "stale")
        self.assertIn("slice:occupied-aircraft-integration", invalidated)
        self.assertIn("slice:animation-exports-final-qa", invalidated)
        self.assertIn("preview:mig21bis-final-preview", invalidated)

    def test_refinement4_preview_freshness_invalidation_all_inputs(self) -> None:
        doc = _approve_plan(self._load_fixture("exterior_project_adopted_mig21.json"))
        by_id = {s["slice_id"]: s for s in doc["slices"]}
        _mark_slice_approved(by_id["cockpit-reconstruction-periscope"], {"cockpit_bay.glb": "a" * 64})
        _mark_slice_approved(by_id["warsaw-pact-pilot"], {"pact_pilot.glb": "b" * 64})
        _mark_slice_approved(
            by_id["occupied-aircraft-integration"],
            {"mig21bis_lod0.glb": "c" * 64},
            input_upstream={
                "cockpit-reconstruction-periscope": {"cockpit_bay.glb": "a" * 64},
                "warsaw-pact-pilot": {"pact_pilot.glb": "b" * 64},
            },
        )
        _mark_slice_approved(
            by_id["animation-exports-final-qa"],
            {"mig21bis_lod0.glb": "c" * 64},
            input_upstream={"occupied-aircraft-integration": {"mig21bis_lod0.glb": "c" * 64}},
        )

        pe = doc["preview_exports"][0]
        pe["freshness_status"] = "fresh"
        pe["preview_sha256"] = "e" * 64
        pe["bytes"] = 14_000_000
        pe["copyright_verified"] = True
        pe["source_lod0_sha256"] = "c" * 64
        pe["source_texture_sha256"] = {"Fishbed_Color.ktx2": doc["baseline"]["candidate_sha256"]["Fishbed_Color.ktx2"]}
        pe["component_input_sha256"] = {"cockpit_bay.glb": "a" * 64}
        pe["animation_def_sha256"] = {"anim.py": "2" * 64}
        pe["exported_at"] = "2026-12-26T20:40:00Z"

        # Changing any single input dimension invalidates the preview even while LOD0 GLB is unchanged
        cases = [
            ("source_lod0_sha256", {"source_lod0_sha256": "9" * 64}),
            ("source_texture_sha256", {"source_texture_sha256": {"Fishbed_Color.ktx2": "8" * 64}}),
            ("component_input_sha256", {"component_input_sha256": {"cockpit_bay.glb": "7" * 64}}),
            ("animation_def_sha256", {"animation_def_sha256": {"anim.py": "6" * 64}}),
            (
                "export_config",
                {
                    "export_config": {
                        "texture_format": "webp",
                        "max_texture_dim": 1024,
                        "include_animations": True,
                        "animations": ["gear_cycle"],
                    }
                },
            ),
            ("preview_sha256", {"preview_sha256": "5" * 64}),
        ]
        for label, delta in cases:
            upd, inv = ep.propagate_staleness(doc, current_preview_inputs={"mig21bis-final-preview": delta})
            self.assertEqual(upd["preview_exports"][0]["freshness_status"], "stale", f"Failed to invalidate on {label}")
            self.assertIn("preview:mig21bis-final-preview", inv, f"Missing invalidation tag for {label}")
            self.assertEqual(ep.validate_project_document(upd), [])

        # Path outside _renders/preview/ or non_shipping=False must fail schema validation
        bad_path = copy.deepcopy(doc)
        bad_path["preview_exports"][0]["path"] = "mig21bis_preview.glb"
        self.assertTrue(any("_renders/preview/" in e for e in ep.validate_project_document(bad_path)))

        # Fresh preview requires bytes > 0 and non-null exported_at
        zero_bytes = copy.deepcopy(doc)
        zero_bytes["preview_exports"][0]["bytes"] = 0
        self.assertTrue(any("bytes>0" in e for e in ep.validate_project_document(zero_bytes)))

        # Preview stays fresh while owning slice awaits owner approval or independent review
        awaiting = copy.deepcopy(doc)
        awaiting["slices"][3]["status"] = "awaiting_owner_approval"
        awaiting["slices"][3]["owner_approval"]["status"] = "pending"
        awaiting["slices"][3]["owner_approval"]["approved_sha256"] = {}
        awaiting["slices"][3]["owner_approval"]["decided_at"] = None
        upd_aw, inv_aw = ep.propagate_staleness(awaiting)
        self.assertEqual(upd_aw["preview_exports"][0]["freshness_status"], "fresh")
        self.assertEqual(inv_aw, [])
        self.assertEqual(ep.validate_project_document(upd_aw), [])

        # Baseline texture change invalidates preview even without explicit current_preview_inputs
        upd_bl, inv_bl = ep.propagate_staleness(
            doc,
            current_baseline_sha256={"Fishbed_Color.ktx2": "0" * 64},
        )
        self.assertEqual(upd_bl["preview_exports"][0]["freshness_status"], "stale")
        self.assertIn("preview:mig21bis-final-preview", inv_bl)

        # Owner slice LOD0 change invalidates preview even without explicit current_preview_inputs
        lod0_changed = copy.deepcopy(doc)
        lod0_changed["slices"][3]["artifacts"]["candidate_sha256"]["mig21bis_lod0.glb"] = "4" * 64
        upd_l0, inv_l0 = ep.propagate_staleness(lod0_changed)
        self.assertEqual(upd_l0["preview_exports"][0]["freshness_status"], "stale")
        self.assertIn("preview:mig21bis-final-preview", inv_l0)

    def test_refinement5_single_writer_and_atomic_revision_enforcement(self) -> None:
        doc1 = self._load_fixture("exterior_project_new.json")
        with tempfile.TemporaryDirectory() as td:
            state_path = Path(td) / "exterior_project.json"
            ep.atomic_write_project(state_path, doc1, expected_revision=0, allow_create=True)
            self.assertTrue(state_path.is_file())

            doc2 = _approve_plan(doc1)
            doc2["state_revision"] = 2
            doc2["writer_authority"]["last_writer"] = "exterior-director"
            doc2["writer_authority"]["last_written_at"] = "2026-12-26T20:20:00Z"

            # Omitting writer on an existing file must be rejected
            with self.assertRaises(ep.WriterAuthorityError):
                ep.atomic_write_project(state_path, doc2, expected_revision=1)

            # Non-director writer must be rejected after initialization
            with self.assertRaises(ep.WriterAuthorityError):
                ep.atomic_write_project(state_path, doc2, expected_revision=1, writer="slice_worker")

            # Mutating sole_writer or initialized_by must be rejected
            doc_mut = copy.deepcopy(doc2)
            doc_mut["writer_authority"]["initialized_by"] = "exterior-director"
            with self.assertRaises(ep.WriterAuthorityError):
                ep.atomic_write_project(state_path, doc_mut, expected_revision=1, writer="exterior-director")

            # Mismatched last_writer at rev > 1 must fail validation
            doc_bad_lw = copy.deepcopy(doc2)
            doc_bad_lw["writer_authority"]["last_writer"] = "new-exterior"
            self.assertTrue(any("last_writer must equal sole_writer" in e for e in ep.validate_project_document(doc_bad_lw)))

            # Stale expected_revision must be rejected
            with self.assertRaises(ep.StateRevisionConflictError):
                ep.atomic_write_project(state_path, doc2, expected_revision=99, writer="exterior-director")

            # Non-monotonic state_revision (+2 jump) must be rejected
            doc_jump = copy.deepcopy(doc2)
            doc_jump["state_revision"] = 3
            with self.assertRaises(ep.StateRevisionConflictError):
                ep.atomic_write_project(state_path, doc_jump, expected_revision=1, writer="exterior-director")

            # Valid director write at rev 2 succeeds atomically
            ep.atomic_write_project(state_path, doc2, expected_revision=1, writer="exterior-director")
            on_disk = json.loads(state_path.read_text(encoding="utf-8"))
            self.assertEqual(on_disk["state_revision"], 2)
            self.assertEqual(on_disk["project_status"], "in_progress")
            self.assertEqual(on_disk["writer_authority"]["last_writer"], "exterior-director")

    def test_refinement6_plan_approval_gate_and_hash_invalidation(self) -> None:
        doc = self._load_fixture("exterior_project_new.json")
        # Executing before plan approval must fail validation
        premature = copy.deepcopy(doc)
        premature["project_status"] = "in_progress"
        errs = ep.validate_project_document(premature)
        self.assertTrue(any("plan_approval is not `approved`" in e for e in errs))

        # Editing slice policy after approval invalidates plan_approval and keeps document schema-valid
        approved = _approve_plan(doc)
        self.assertEqual(ep.validate_project_document(approved), [])
        approved["slices"][0]["worker_policy"]["reasoning_effort"] = "high"
        upd, inv = ep.propagate_staleness(approved)
        self.assertEqual(upd["plan_approval"]["status"], "stale")
        self.assertEqual(upd["project_status"], "awaiting_plan_approval")
        self.assertIn("plan_approval", inv)
        self.assertEqual(ep.validate_project_document(upd), [])

    def test_gate_bypasses_deleted_inputs_and_malformed_document_safety(self) -> None:
        doc = _approve_plan(self._load_fixture("exterior_project_adopted_mig21.json"))

        # Integration slice cannot enter awaiting_owner_approval without passed isolated integration_review
        integ = copy.deepcopy(doc)
        sl_int = integ["slices"][2]
        sl_int["status"] = "awaiting_owner_approval"
        sl_int["artifacts"]["candidate_sha256"] = {"mig21bis_lod0.glb": "c" * 64}
        sl_int["independent_review"]["status"] = "passed"
        sl_int["independent_review"]["reviewed_sha256"] = {"mig21bis_lod0.glb": "c" * 64}
        sl_int["independent_review"]["reviewed_at"] = "2026-12-26T20:30:00Z"
        self.assertTrue(any("integration_review" in e for e in ep.validate_project_document(integ)))

        # Empty slices list must still reject bogus recovery.active_slice_id
        empty_sl = copy.deepcopy(self._load_fixture("exterior_project_new.json"))
        empty_sl["slices"] = []
        empty_sl["preview_exports"] = []
        empty_sl["plan_approval"]["current_plan_sha256"] = ep.compute_plan_sha256(empty_sl)
        empty_sl["recovery"]["active_slice_id"] = "nonexistent-slice"
        self.assertTrue(any("active_slice_id `nonexistent-slice` not found" in e for e in ep.validate_project_document(empty_sl)))

        # Project marked completed with pending slices or running worker must fail
        bad_done = copy.deepcopy(doc)
        bad_done["project_status"] = "completed"
        self.assertTrue(any("project_status `completed` invalid" in e for e in ep.validate_project_document(bad_done)))

        # Deleted baseline or external input marks slice stale
        del_doc = copy.deepcopy(doc)
        _mark_slice_approved(del_doc["slices"][0], {"cockpit_bay.glb": "a" * 64})
        del_doc["slices"][0]["input_digests"]["baseline"] = {"mig21bis_lod0.glb": del_doc["baseline"]["candidate_sha256"]["mig21bis_lod0.glb"]}
        del_doc["slices"][0]["input_digests"]["external_inputs"] = {"seat_spec.toml": "7" * 64}
        upd_del, inv_del = ep.propagate_staleness(del_doc, current_baseline_sha256={}, current_external_sha256={})
        self.assertEqual(upd_del["slices"][0]["status"], "stale")
        self.assertIn("slice:cockpit-reconstruction-periscope", inv_del)

        # Schema parity: boolean schema_version, trailing newline, pack_rel mismatch, and malformed shapes never crash
        bad_bool = copy.deepcopy(doc)
        bad_bool["schema_version"] = True
        self.assertTrue(any("schema_version must be integer 1" in e for e in ep.validate_project_document(bad_bool)))

        bad_nl = copy.deepcopy(doc)
        bad_nl["slug"] = "mig21\n"
        bad_nl["task_dir"] = "prototypes/sandbox_mig21\n"
        bad_nl["study_pack"]["pack_rel"] = "packs/mig21bis_exterior"
        nl_errs = ep.validate_project_document(bad_nl)
        self.assertTrue(any("slug must match" in e for e in nl_errs))
        self.assertTrue(any("task_dir must be" in e for e in nl_errs))
        self.assertTrue(any("study_pack.pack_rel" in e for e in nl_errs))

        malformed = copy.deepcopy(doc)
        malformed["baseline"] = "not-a-dict"
        malformed["study_pack"] = ["not-a-dict"]
        malformed["slices"][0]["depends_on"] = [{}]
        malformed["slices"][0]["artifacts"] = "bad"
        malformed["slices"][0]["worker_policy"] = 123
        malformed["preview_exports"][0]["export_config"]["animations"] = "not-a-list"
        mal_errs = ep.validate_project_document(malformed)
        self.assertGreater(len(mal_errs), 0)

    def test_study_pack_discovery_prefers_populated_exterior_packs(self) -> None:
        sb = _load_sandbox_module()
        with tempfile.TemporaryDirectory() as td:
            vroot = Path(td)
            # MiG-21bis exterior pack (slug mig21 must resolve mig21bis_exterior)
            m21 = vroot / "owner_study" / "mig21bis_exterior"
            (m21 / "views").mkdir(parents=True)
            for i in range(18):
                (m21 / "views" / f"{i:02d}.png").write_bytes(b"png")
            (m21 / "PROVENANCE.json").write_text('{"pack":"mig21bis_exterior"}\n', encoding="utf-8")
            (m21 / "SPEC_SHEET.toml").write_text("schema_version = 1\n", encoding="utf-8")

            # F-5E: empty owner_study dir, populated official pack, and unrelated cockpit pack
            (vroot / "owner_study" / "f5e_f2_exterior_stores").mkdir(parents=True)
            f5_pack = vroot / "packs" / "f5e_f2_exterior_stores"
            (f5_pack / "views").mkdir(parents=True)
            for i in range(15):
                (f5_pack / "views" / f"{i:02d}.png").write_bytes(b"png")
            (f5_pack / "SPEC_SHEET.toml").write_text("schema_version = 1\n", encoding="utf-8")

            f5_cockpit = vroot / "owner_study" / "f5e_f2_full_cockpit_2seat"
            (f5_cockpit / "views").mkdir(parents=True)
            for i in range(20):
                (f5_cockpit / "views" / f"{i:02d}.png").write_bytes(b"png")

            # Potential false-match distractors & non-slug uppercase dir
            for dname in ("f14_exterior", "f15_exterior", "su27_exterior", "MiG-21bis_exterior"):
                dp = vroot / "owner_study" / dname / "views"
                dp.mkdir(parents=True)
                (dp / "01.png").write_bytes(b"png")

            fake_repo = Path(td) / "dummy_repo"
            fake_repo.mkdir()
            m_packs = sb.discover_study_packs(fake_repo, "mig21", extra_roots=[vroot])
            self.assertEqual(len(m_packs), 1)
            self.assertEqual(m_packs[0]["pack_id"], "mig21bis_exterior")
            self.assertEqual(m_packs[0]["pack_rel"], "owner_study/mig21bis_exterior")
            self.assertEqual(m_packs[0]["view_count"], 18)

            f_packs = sb.discover_study_packs(fake_repo, "f5e", extra_roots=[vroot])
            self.assertFalse(any("cockpit" in p["pack_id"] for p in f_packs))
            self.assertEqual(f_packs[0]["pack_kind"], "official_pack")
            self.assertEqual(f_packs[0]["view_count"], 15)

            # Hyphenated slugs must NOT false-match unrelated numeric airframes
            self.assertEqual(sb.discover_study_packs(fake_repo, "f-4", extra_roots=[vroot]), [])
            self.assertEqual(sb.discover_study_packs(fake_repo, "f-5", extra_roots=[vroot]), [f_packs[0], f_packs[1]])
            self.assertFalse(any(p["pack_id"] == "f15_exterior" for p in sb.discover_study_packs(fake_repo, "f-5", extra_roots=[vroot])))
            self.assertEqual(sb.discover_study_packs(fake_repo, "su-7", extra_roots=[vroot]), [])

    def test_non_destructive_sandbox_adoption_and_existing_state_preservation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            wt = Path(td) / "ocs-assets-sandbox-mig21"
            tdir = wt / "prototypes" / "sandbox_mig21_exterior"
            (tdir / "evidence").mkdir(parents=True)
            (wt / "reference_docs").mkdir(parents=True)
            (wt / ".gitignore").write_text("reference_docs/\n", encoding="utf-8")
            subprocess.run(["git", "init", "-b", "sandbox/mig21-exterior"], cwd=wt, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=wt, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=wt, check=True, capture_output=True)

            glb_p = tdir / "mig21bis_lod0.glb"
            ue_p = tdir / "evidence" / "ue5.png"
            glb_p.write_bytes(b"synthetic-glb-bytes")
            ue_p.write_bytes(b"synthetic-ue-png")
            (tdir / "asset_manifest.toml").write_text('display_name = "1986 MiG-21bis Fishbed-N"\n', encoding="utf-8")
            (tdir / "SOURCES.md").write_text("# Sources\n", encoding="utf-8")
            (tdir / "CHECKPOINT.md").write_text("# Checkpoint\n", encoding="utf-8")
            pr = {
                "task_id": "mig21-fishbed-exterior",
                "passes": 3,
                "sha256": {
                    "mig21bis_lod0.glb": ep.sha256_file(glb_p),
                    "evidence/ue5.png": ep.sha256_file(ue_p),
                },
            }
            (tdir / "production_review.json").write_text(json.dumps(pr, indent=2) + "\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=wt, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "Baseline checkpoint"], cwd=wt, check=True, capture_output=True)

            # 1. Dry-run adoption must write nothing
            cmd_base = [
                sys.executable,
                str(SANDBOX_SCRIPT),
                "--repo", str(REPO_ROOT),
                "--existing-worktree", str(wt),
                "--slug", "mig21",
                "--tier", "fleet_airframe",
                "--mode", "directed_production",
                "--adopt-existing",
            ]
            res_dry = subprocess.run([*cmd_base, "--dry-run"], check=True, capture_output=True, text=True)
            dry_out = json.loads(res_dry.stdout)
            self.assertEqual(dry_out["project_state_status"], "would_adopt")
            self.assertEqual(dry_out["project_state_summary"]["baseline_verified_hashes"], 2)
            self.assertFalse((tdir / "exterior_project.json").exists())

            # 2. Live non-destructive adoption creates exterior_project.json without modifying existing files
            res_live = subprocess.run(cmd_base, check=True, capture_output=True, text=True)
            live_out = json.loads(res_live.stdout)
            self.assertEqual(live_out["project_state_status"], "adopted")
            self.assertTrue((tdir / "exterior_project.json").is_file())
            st = subprocess.run(["git", "status", "--porcelain"], cwd=wt, check=True, capture_output=True, text=True).stdout.splitlines()
            self.assertEqual(st, ["?? prototypes/sandbox_mig21_exterior/exterior_project.json"])

            # 3. Re-running initializer preserves existing exterior_project.json (sole-writer protection)
            res_again = subprocess.run(cmd_base, check=True, capture_output=True, text=True)
            again_out = json.loads(res_again.stdout)
            self.assertEqual(again_out["project_state_status"], "already_exists_preserved")


if __name__ == "__main__":
    unittest.main()
