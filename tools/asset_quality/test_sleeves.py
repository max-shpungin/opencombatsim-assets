# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""M21-031 and M21-032. Alternating flats and bends under straight fittings."""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_sleeves import survey


def tube(n, radius, sections):
    theta = 2*np.pi*np.arange(n)/n
    rings = [np.column_stack((x+radius*np.cos(theta), radius*np.sin(theta), np.full(n, z)))
             for z, x in sections]
    faces = []
    for k in range(len(rings)-1):
        for j in range(n):
            a = k*n+j
            b = k*n+(j+1) % n
            faces.extend([(a, b, a+n), (a+n, b, b+n)])
    return np.vstack(rings), np.asarray(faces)


def pair_survey(first, second):
    v, f = first
    u, g = second
    # Rotate and offset the assembly. GlTF axes need not align with the fitting.
    vertices = np.vstack((v, u)) @ np.array([[.8, .6, 0], [0, 0, 1], [.6, -.8, 0]]) + [350, -500, 712]
    faces = np.vstack((f, g+len(v)))
    labels = np.repeat([22, 54], [len(f), len(g)])
    owners = [("Shell", 1, 0, i) for i in range(len(faces))]
    return survey(vertices, faces, owners, labels)


class SleeveTest(unittest.TestCase):
    def test_two_crossing_sections_and_sound_control(self):
        hexagon = tube(6, 10.176, [(0, 0), (12, 0)])
        bad = pair_survey(hexagon, tube(8, 10., [(6, 0), (13, 0)]))
        self.assertEqual((bad["profiles"], bad["coaxial_pairs"], bad["flags"]), (2, 1, 1))
        self.assertLess(bad["suspects"][0]["margin_mm"], -.1)
        sound = pair_survey(hexagon, tube(8, 11.95, [(6, 0), (13, 0)]))
        self.assertEqual((sound["coaxial_pairs"], sound["flags"]), (1, 0))
        spaced = pair_survey(hexagon, tube(8, 10., [(13, 0), (20, 0)]))
        self.assertEqual((spaced["coaxial_pairs"], spaced["flags"]), (0, 0))

    def test_bend_under_fitting(self):
        nut = tube(6, 10., [(-5, 0), (5, 0)])
        for shift, expected in [(0, 0), (1, 0), (5, 1)]:
            pipe = tube(7, 6., [(-12, 0), (0, shift), (12, 0)])
            result = pair_survey(nut, pipe)
            self.assertGreater(result["through_checks"], 0)
            self.assertEqual(result["flags"], expected, result)
            if expected:
                self.assertEqual(result["suspects"][0]["kind"], "tube through sleeve")

    def test_offset_mount_and_flat_parts(self):
        nut = tube(8, 10., [(-5, 0), (5, 0)])
        bracket = tube(6, 5., [(-10, 11), (10, 11)])
        result = pair_survey(nut, bracket)
        self.assertEqual((result["flags"], result["through_checks"]), (0, 0))
        flat = tube(6, 5., [(0, 0), (0, 1)])
        self.assertEqual(pair_survey(flat, flat)["profiles"], 0)
