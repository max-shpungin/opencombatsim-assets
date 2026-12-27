# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""M21-028/029. Negative examples include an inset pin and a transverse stem."""
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_heads import classify, profile, sweep


def fixture(gap, slope=0, support=None):
    angle = np.arange(8)*np.pi/4
    ring = np.column_stack((6*np.cos(angle), 6*np.sin(angle), np.zeros(8)))
    points = np.vstack((ring, ring+[0, 0, 4], [[-25, -20, -gap-25*slope],
                         [25, -20, -gap+25*slope], [0, 25, -gap]]))
    faces = []
    for i in range(8):
        k = (i+1) % 8
        faces.extend(((i, k, k+8), (i, k+8, i+8)))
    faces.extend((8, 8+i, 9+i) for i in range(1, 7))
    faces.append((16, 17, 18))
    if support:
        # A centre pin inside the open base, or a side stem which misses
        # the centre and all eight samples but crosses the outer wall.
        end = ([[-2, -2, 1], [2, -2, 1], [0, 2, 1]] if support == "pin"
               else [[4, 2, 1], [7, 2, 1], [6, 2, 3]])
        points = np.vstack((points, end))
        faces.append((19, 20, 21))
    # Exercise a non-axis-aligned part with an artificial UV split.
    points = points @ np.array([[.8, .6, 0], [0, 0, 1], [.6, -.8, 0]]) + [1200, 600, -2750]
    points = points[np.asarray(faces)].reshape(-1, 3)
    return points, np.arange(len(points)).reshape(-1, 3), [("Door", 3, 2, k) for k in range(len(faces))]


class HeadTest(unittest.TestCase):
    def test_short_rings_only(self):
        p, _, _ = fixture(3)
        points = np.unique(p[:-3], axis=0)
        self.assertIsNotNone(profile(points))
        for shape in (points[:-1], points*[3, 1, 1], points*0):
            self.assertIsNone(profile(shape))

    def test_unresolved_and_side_contact(self):
        good = [2]*9
        clear = [None]*9
        self.assertIsNone(classify([2, None]+[2]*7, clear, 6, False))
        self.assertIsNone(classify(good, clear, 6, True))
        self.assertIsNone(classify(good, good, 6, False))
        self.assertIsNone(classify([.01]*9, clear, 6, False))

    @unittest.skipUnless(shutil.which("blender"), "Needs Blender BVH")
    def test_actual_rays(self):
        run = subprocess.run(["blender", "-b", "--factory-startup", "--disable-autoexec",
                              "--python-exit-code", "2", "-P", str(Path(__file__).resolve()),
                              "--", "head-fixtures"], capture_output=True, text=True, errors="replace", timeout=60)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("Checked head controls", run.stdout)


if __name__ == "__main__":
    if sys.argv[-1] == "head-fixtures":
        for config, expected in (((3,), ["detached"]), ((.47,), ["detached"]), ((.7, .35), ["partial"]),
                                 ((.001,), []), ((-.2,), []), ((3, 0, "pin"), []), ((3, 0, "side"), [])):
            result = sweep(*fixture(*config))
            if result["tested"] != 1 or [s["kind"] for s in result["suspects"]] != expected:
                raise AssertionError((config, result))
        print("Checked head controls")
    else:
        unittest.main()
