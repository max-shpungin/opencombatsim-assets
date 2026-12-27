# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np

from tools.asset_quality import check_normals
from tools.asset_quality.interface_checks import affine_error, fit


class InterfaceTest(unittest.TestCase):
    def test_support_asymmetry_and_edge_breakthrough(self):
        supports = ((0, 14, 10), (78, 92, 9))
        bad = fit((7, 96), supports, 13)
        self.assertEqual((bad["front_inset"], bad["rear_inset"]), (7, -4))
        self.assertFalse(bad["rear_seated"])
        self.assertEqual(bad["face_overhang"], [3, 4])
        good = fit((7, 85), supports, 9)
        self.assertTrue(good["front_seated"] and good["rear_seated"])
        self.assertLessEqual(max(good["face_overhang"]), 0)
        self.assertFalse(fit((7, 71), supports, 9)["rear_seated"])
        with self.assertRaises(ValueError):
            fit((7, 85), supports[::-1], 9)

    def test_uv_distortion_and_controls(self):
        plane = np.array([[0, 0], [0, 10], [24, 10], [24, 0], [12, 5]])
        good = np.column_stack([plane[:, 1]*2+10, plane[:, 0]*-3+20])
        self.assertLess(affine_error(plane, good), 1e-8)
        good[4] += [3, 0]
        self.assertGreater(affine_error(plane, good), 1.)
        with self.assertRaises(ValueError):
            affine_error(plane, np.zeros_like(good))

    def test_glb_corner_opposition_with_positive_mean(self):
        # Use the real dense accessor reader with a tiny in-memory triangle.
        data = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]] + [[0, 0, 1]]*3, dtype="<f4")
        g = dict(meshes=[dict(primitives=[dict(attributes={"POSITION": 0, "NORMAL": 1})])],
                 buffers=[dict(byteLength=data.nbytes)],
                 bufferViews=[dict(buffer=0, byteLength=36, byteOffset=i*36) for i in range(2)],
                 accessors=[dict(type="VEC3", componentType=5126, bufferView=i, count=3)
                            for i in range(2)])
        def audit():
            with patch.object(check_normals, "parse_glb", return_value=(g, data.tobytes())):
                return check_normals.inspect(Path(__file__))
        self.assertEqual(audit()["flags"], [])
        data[5, 2] = -1
        self.assertEqual(audit()["counts"]["opposed_corner"], 1)
        self.assertEqual(audit()["counts"]["nonpositive_mean"], 0)
        data[5, 2] = .9
        self.assertEqual(audit()["counts"]["non_unit_corners"], 1)
        data[2] = data[1]
        self.assertEqual(audit()["counts"]["degenerate"], 1)


if __name__ == "__main__":
    unittest.main()
