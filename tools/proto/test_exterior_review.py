# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Fleet construction coverage tests on disposable models and images."""

import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image

import exterior_review as audit
from inspect_exterior_geometry import planar_parts
from production import FIDELITY, check_review
from test_exterior_preflight import cite_details, detail_fixture


class TestConstruction(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "evidence").mkdir()
        self.shots = [f"evidence/{v}.png" for v in ("ue5", "side", "nose", "rear", "belly", "gear")]
        self.hashes = {}
        for n, path in enumerate(self.shots):
            im = Image.new("RGB", (16, 16))
            im.putpixel((n, 0), (255, 255, 255))
            im.save(self.root / path)
            self.hashes[path] = hashlib.sha256((self.root / path).read_bytes()).hexdigest()

    def rows(self, tier="fleet_airframe", **kwargs):
        return {area: dict(status="accepted", capture=self.shots[n % 6], crosscheck=self.shots[(n+1) % 6],
                           observation=f"Checked {area}", reference="fixture 01")
                for n, area in enumerate(audit.areas(tier, **kwargs))}

    def check(self, rows, tier="fleet_airframe", **kwargs):
        return audit.check_coverage(self.root, tier, rows, self.shots, self.hashes, **kwargs)

    def test_rotorcraft_and_airplane_differ(self):
        rotor = self.rows("fleet_rotorcraft")
        (self.root / "rotor.glb").write_bytes(b"rotor")
        self.hashes["rotor.glb"] = hashlib.sha256(b"rotor").hexdigest()
        _, details = detail_fixture(self.root, "rotor.glb", self.shots, self.hashes, "fleet_rotorcraft")
        cite_details(rotor, details)
        rotor["pylons"] = dict(status="not_fitted", reference="variant fit", observation="Clean transport")
        details["targets"]["pylons"] = {"not_fitted": "Clean transport"}
        content = json.dumps(details).encode()
        (self.root / "rotor.details.json").write_bytes(content)
        self.hashes["rotor.details.json"] = hashlib.sha256(content).hexdigest()
        self.check(rotor, "fleet_rotorcraft")
        with self.assertRaisesRegex(ValueError, "wing_tips"):
            self.check(rotor)
        with self.assertRaisesRegex(ValueError, "rotor_hub"):
            self.check(self.rows(), "fleet_rotorcraft")
        with self.assertRaisesRegex(ValueError, "muzzle"):
            self.check(self.rows(), mig21=True)
        rotor["rotor_blades"]["status"] = "not_fitted"
        with self.assertRaisesRegex(ValueError, "cannot omit"):
            self.check(rotor, "fleet_rotorcraft")

    def test_clay_needs_a_fix_and_does_not_clear_construction(self):
        rows = self.rows("hero_airframe")
        rows["fairings"].update(status="planned")
        with self.assertRaisesRegex(ValueError, "missing fix"):
            self.check(rows, "hero_airframe", clay=True)
        rows["fairings"].update(fix="Close raised lip and check side view")
        self.check(rows, "hero_airframe", clay=True)
        with self.assertRaisesRegex(ValueError, "changes_requested"):
            self.check(rows, "hero_airframe")
        rows["skin_roots"].update(status="planned", fix="Later")
        with self.assertRaisesRegex(ValueError, "skin_roots"):
            self.check(rows, "hero_airframe", clay=True)

    def test_images_and_references(self):
        rows = self.rows()
        rows["skin_roots"]["reference"] = ""
        with self.assertRaisesRegex(ValueError, "reference"):
            self.check(rows)
        with self.assertRaisesRegex(ValueError, "previous version"):
            self.check(self.rows(), before=self.shots[:1])
        Image.open(self.root / self.shots[0]).save(self.root / self.shots[1], compress_level=0)
        with self.assertRaisesRegex(ValueError, "Stale"):
            self.check(self.rows())
        self.hashes[self.shots[1]] = hashlib.sha256((self.root / self.shots[1]).read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError, "two distinct"):
            self.check(self.rows())

    def test_production_requires_each_aircraft_even_without_director(self):
        task = dict(id="fleet-test", quality_tier="fleet_airframe", asset_class="airframe",
                    inventory=["pair"], max_passes=2, requires_asset_manifest=True)
        manifests = ["asset_manifest.toml", "second/asset_manifest.toml"]
        review = dict(task_id="fleet-test", decision="accepted", passes=2, independent_review="fixture",
                      limitations="fixture", ue_method="fixture", findings=[], ue_captures=self.shots,
                      members={"pair": dict(manifests=manifests, observation="fixture")},
                      sha256=self.hashes, checks=dict.fromkeys(FIDELITY, "fixture"))
        (self.root / "SOURCES.md").write_text("fixture")
        for manifest in manifests:
            folder = (self.root / manifest).parent
            folder.mkdir(exist_ok=True)
            spec = 'quality_tier="fleet_airframe"\nasset_class="airframe"\nprimary_file="0.glb"\n'
            spec += 'lod_screen_sizes=[1.0,0.5,0.1,0.01]\n'
            for n in range(4):
                glb = folder / f"{n}.glb"
                glb.write_bytes(str(glb).encode())
                self.hashes[glb.relative_to(self.root).as_posix()] = hashlib.sha256(glb.read_bytes()).hexdigest()
                if n:
                    spec += f'[[lods]]\nlevel={n}\nfile="{n}.glb"\n'
            (self.root / manifest).write_text(spec)

        def validate():
            (self.root / "production_review.json").write_text(json.dumps(review))
            return check_review(self.root, task)

        with self.assertRaisesRegex(ValueError, "exterior_coverage"):
            validate()
        review["exterior_coverage"] = {"0.glb": self.rows()}
        with self.assertRaisesRegex(ValueError, "each LOD0"):
            validate()
        review["exterior_coverage"]["second/0.glb"] = self.rows()
        with self.assertRaisesRegex(ValueError, "duplicated"):
            validate()
        review["exterior_coverage"]["second/0.glb"]["tail"]["observation"] = "Second variant tail"
        with self.assertRaisesRegex(ValueError, "contacts.json"):
            validate()
        for model, rows in review["exterior_coverage"].items():
            _, details = detail_fixture(self.root, model, self.shots, self.hashes)
            cite_details(rows, details, "second/" if model.startswith("second/") else "")
        self.assertEqual(len(validate()[1]), 2)

    def test_mesh_islands_ignore_solid_shell_and_weld_uv_splits(self):
        points = [(0,0,0), (1,0,0), (0,1,0), (0,0,1), (1,0,0), (0,1,0)]
        closed = [0,1,2, 0,4,3, 0,5,3, 1,2,3]
        self.assertEqual(list(planar_parts(points, closed, .06)), [])
        sheet = list(planar_parts(points, [0,1,2, 5,4,0], .06))
        self.assertEqual(len(sheet), 1)
        self.assertTrue(sheet[0][-1])


if __name__ == "__main__":
    unittest.main()
