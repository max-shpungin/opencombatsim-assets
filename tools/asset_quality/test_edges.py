# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Tests for independent angle checks across coincident chart copies."""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_edges import survey


def split_patch(jumps=(16., 16.), fold=0., offset=0., other="skin"):
    p = np.array([[0, 0, 0], [10, 0, 0], [4, 4, 0], [10+offset, 0, 0],
                  [offset, 0, 0], [4, -4, 4*np.tan(np.radians(fold))]], dtype=float)
    n = np.tile([0., 0., 1.], (6, 1))
    rad = np.radians(jumps)
    n[3:5, 1], n[3:5, 2] = np.sin(rad), np.cos(rad)
    return p, np.array([[0, 1, 2], [3, 4, 5]]), n, [("skin", 0, 0, 2), (other, 0, 0, 8)]


class EdgeNormals(unittest.TestCase):
    def test_smooth_faces_with_chart_break(self):
        r = survey(*split_patch(offset=.0002))
        self.assertEqual(r["flags"], 1)
        self.assertEqual(r["suspects"][0]["midpoint_mm"], [5., 0., 0.])
        self.assertEqual(r["suspects"][0]["jumps_degrees"], [16., 16.])
        self.assertEqual(r["suspects"][0]["triangles"], [2, 8])

    def test_coplanar_single_corner_retained(self):
        result = survey(*split_patch(jumps=(22, 0)))
        self.assertFalse(result["flags"])
        self.assertEqual(len(result["isolated_corners"]), 1)

    def test_intentional_fold_separate_owners_or_gap(self):
        for options in (dict(fold=20), dict(other="door"), dict(offset=.02)):
            r = survey(*split_patch(**options))
            self.assertEqual(r["tested"], 0)
            self.assertFalse(r["flags"])

    def test_matched_normals_and_reversed_order(self):
        p, f, n, a = split_patch(jumps=(0., 0.))
        self.assertEqual(survey(p, f[::-1], n, a[::-1])["tested"], 1)
        self.assertEqual(survey(p, f, n, a)["flags"], 0)

    def test_ambiguous_edges_and_bad_winding_excluded(self):
        p, f, n, a = split_patch()
        self.assertEqual(survey(p, np.vstack([f, f[1]]), n, a+[a[1]])["tested"], 0)
        f[1] = f[1, ::-1]
        self.assertEqual(survey(p, f, n, a)["tested"], 0)

    def test_invalid_geometry(self):
        p, f, n, a = split_patch()
        n[2] = np.nan
        with self.assertRaises(ValueError):
            survey(p, f, n, a)
