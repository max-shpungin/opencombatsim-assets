# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Synthetic measurements of closed optics, interrupted gradients and glints."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_annulus import inspect_registered, inspect_ring


class OpticalRing(unittest.TestCase):
    def setUp(self):
        self.y, self.x = np.mgrid[-110:111, -110:111]
        self.smooth = 80 + .06*self.x + .12*self.y + .15*np.hypot(self.x, self.y)

    def inspect(self, image):
        return inspect_ring(image, (110, 110), (34, 95), (4., 2.))

    def test_gradual_light_and_isolated_glint(self):
        m = self.smooth.copy()
        m[110, 160:171] = 255
        self.assertFalse(self.inspect(m)["flag"])

    def test_interrupted_wrap_and_direction(self):
        m = self.smooth + 18*(self.y > 0)*(self.x >= 0)
        out = self.inspect(m)
        self.assertTrue(out["step"]["flag"])
        angle = out["step"]["clockwise_from_right_deg"]
        self.assertLess(min(abs(angle), abs(90-angle)), 2)

    def test_thin_spoke(self):
        m = self.smooth + 9*(self.y == 0)*(self.x > 0)
        out = self.inspect(m)
        self.assertTrue(out["line"]["flag"])
        self.assertLess(abs(out["line"]["clockwise_from_right_deg"]), .3)

    def test_ring_excludes_hub_and_rim(self):
        mask = np.hypot(self.x, self.y)
        m = self.smooth + 75*((mask < 25) | (mask > 100))
        self.assertFalse(self.inspect(m)["flag"])

    def test_weak_signal_does_not_clear_a_missing_part(self):
        a = inspect_ring(self.smooth*.2, (110, 110), (34, 95), (4, 1), 16)
        self.assertTrue(a["flag"])
        self.assertTrue(a["inconclusive"])
        self.assertFalse(a["line"]["flag"])
        self.assertFalse(a["step"]["flag"])

    def test_bound_camera_and_glb(self):
        with TemporaryDirectory() as td:
            folder = Path(td).resolve()
            frame = "lens.png"
            model = "1"*64
            source = "2"*64
            # Only test binding here. The numerical tests above exercise sampling.
            (folder/frame).touch()
            camera = dict(eye_cm=[110, 0, 0], aim_cm=[0, 0, 0], resolution=[220, 220],
                          hfov=20, pose="parked", surface="native", lighting="studio")
            metadata = dict(frames={"lens": dict(**camera, glb_sha256=model, sha256=source)})
            record = folder/"cameras.json"
            raw = json.dumps(metadata).encode()
            record.write_bytes(raw)
            row = dict(name="L", capture=frame, camera=camera, radii_px=[32, 80],
                       center_px=[110, 110], limits_luma=[4, 2], min_span_luma=16)
            reg = folder/"probes.json"
            idx = {"sha256": {record.name: sha256(raw).hexdigest(), frame: source}, "ue_captures": [frame]}

            def check(shot=source, glb=model, n=1):
                reg.write_text(json.dumps(dict(schema="ocs.annulus.v1", camera_register=record.name,
                                               expected_checks=n, rings=[row])))
                result = dict(resolution=[220, 220], sha256=shot, flag=True)
                with patch("check_annulus.measure", return_value=result):
                    return inspect_registered(folder, reg, idx, glb)

            self.assertEqual(check()["flags"], 1)
            for wrong in [dict(shot="old"), dict(glb="other"), dict(n=2)]:
                with self.assertRaises(ValueError):
                    check(**wrong)
            camera["hfov"] = 27
            with self.assertRaisesRegex(ValueError, "camera"):
                check()
            camera["hfov"] = 20
            idx["ue_captures"] = []
            with self.assertRaisesRegex(ValueError, "capture list"):
                check()
            record.write_bytes(raw+b" ")
            with self.assertRaisesRegex(ValueError, "Camera record"):
                check()

    def test_invalid_registration(self):
        for c, r, lim in [((20, 20), (18, 80), (4, 2)), ((110, 110), (82, 84), (4, 2)),
                          ((110, 110), (30, 86), (0, 2)), ((100, 100), (30, 86), (4, np.nan))]:
            with self.assertRaises(ValueError):
                inspect_ring(self.smooth, c, r, lim)
