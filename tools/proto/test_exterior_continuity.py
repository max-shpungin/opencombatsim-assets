# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Exercise actual gaps, projection drift and path bounds."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image, ImageDraw

from inspect_exterior_continuity import CAMERA, inspect, measure


class TestContinuity(unittest.TestCase):
    def test_cut_relief_crossing_zero_degrees(self):
        im = Image.new("RGB", (64, 64), (128, 128, 255))
        pen = ImageDraw.Draw(im)
        pen.ellipse((12, 12, 52, 52), outline=(128, 95, 245), width=2)
        row = dict(name="cover", circle=[32, 32, 20], sectors=32, tolerance_px=2,
                   signal="normal_xy", minimum=15, allowed_gap=2)
        self.assertEqual(measure(im, row)["hits"], 32)
        pen.rectangle((32, 0, 63, 63), fill=(128, 128, 255))
        self.assertEqual(measure(im, row)["longest_gap"], 17)

    def test_buried_seal(self):
        im = Image.new("RGB", (50, 50), "white")
        pen = ImageDraw.Draw(im)
        row = dict(name="seal", line=[[3, 25], [46, 25]], signal="red_minus_green",
                   minimum=25, tolerance_px=2, allowed_gap=2)
        pen.line((3, 24, 46, 24), fill=(179, 95, 53))
        self.assertEqual(measure(im, row)["result"], "clear")
        pen.rectangle((21, 22, 28, 26), fill="white")
        self.assertEqual(measure(im, row)["longest_gap"], 8)
        row["line"][0] = [3, 0]
        with self.assertRaisesRegex(ValueError, "outside"):
            measure(im, row)

    def test_registered_capture(self):
        with tempfile.TemporaryDirectory() as where:
            root = Path(where)
            path = root / "joint.png"
            Image.new("RGB", (10, 10), "white").save(path)
            camera = dict.fromkeys(CAMERA, 0)
            frame = dict(camera, subject="refined", sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            (root/"inspection.json").write_text(json.dumps(dict(frames=dict(joint=frame))))
            row = dict(name="lip", line=[[2, 5], [7, 5]], signal="green",
                       minimum=80, tolerance_px=1, allowed_gap=1)
            spec = dict(sources=[dict(path=path.name, size=[10, 10], camera=camera, checks=[row])])
            self.assertEqual(inspect(root, spec)[0]["result"], "clear")
            camera["hfov"] = 30
            with self.assertRaisesRegex(ValueError, "camera"):
                inspect(root, spec)


if __name__ == "__main__":
    unittest.main()
