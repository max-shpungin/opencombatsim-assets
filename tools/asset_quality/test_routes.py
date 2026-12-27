# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""M21-022 through M21-024. Synthetic rigid interfaces in mesh-local mm."""
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_routes import identify, islands, measure, terminal


END = dict(part="line", seat="block", center_mm=[0, 0, 0], radius_mm=1,
           rim_count=4, axis=[0, 0, 1], max_gap_mm=1)
RIM = np.array([[1., 0, 0], [0, 1, 0], [-1, 0, 0], [0, -1, 0]])


def fixture(gap):
    # A perpendicular crossing through the end face, a clear adjacent run
    # and a seat larger than the end's diameter.
    pts = np.vstack((RIM, [[-2, -2, gap], [2, -2, gap], [0, 4, gap],
                           [0, -.5, -1], [0, .5, -1], [0, .2, 1],
                           [3, -.5, -1], [3, .5, -1], [3, .2, 1]]))
    faces = np.array([[0, 1, 2], [2, 3, 0], [4, 5, 6], [7, 8, 9], [10, 11, 12]])
    config = dict(landmarks_mm={name: [*pts[i], .01] for name, i in
                  (("line", 0), ("block", 4), ("cross", 7), ("clear", 10))},
                  separate=[["line", "cross"], ["line", "clear"]], ends=[END])
    return pts, faces, config


class RouteTest(unittest.TestCase):
    def test_reject_lost_or_ambiguous_landmarks(self):
        points, faces, cfg = fixture(35)
        unique, parent, _ = islands(points, faces)
        parts = cfg["landmarks_mm"]
        self.assertEqual(len(identify(unique, parent, parts)), 4)
        for sample in ([200, 0, 0, 1], [0, 0, 0, 2], [0, -1, 0, .1]):
            with self.assertRaises(ValueError):
                identify(unique, parent, dict(parts, extra=sample))

    def test_changed_ring_or_mid_run_is_unmeasured(self):
        self.assertEqual(terminal(RIM, END).shape, (5, 3))
        for bad in (RIM[:-1], RIM+1, np.vstack((RIM, [0, 0, 1]))):
            with self.assertRaises(ValueError):
                terminal(bad, END)

    @unittest.skipUnless(shutil.which("blender"), "Needs Blender BVH")
    def test_crossing_clear_and_seat_controls(self):
        result = subprocess.run(["blender", "-b", "--factory-startup", "--disable-autoexec",
                                 "--python-exit-code", "2", "-P", str(Path(__file__).resolve()),
                                 "--", "route-fixture"], capture_output=True, text=True, errors="replace", timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Checked route controls", result.stdout)


if __name__ == "__main__":
    if sys.argv[-1] == "route-fixture":
        for gap, expected in ((.5, False), (35., True)):
            cross, clear, end = measure(*fixture(gap))
            if not cross["flag"] or clear["flag"] or end["flag"] != expected or end["center_mm"] != gap:
                raise AssertionError((cross, clear, end))
        print("Checked route controls")
    else:
        unittest.main()
