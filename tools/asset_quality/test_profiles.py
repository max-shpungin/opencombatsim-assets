# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Cross-section relief tests on curved and planar supports."""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_stations import measure


def profile(ridge=(0., 12., 4.), sign=-1, skip=None, extra_owner=False, **opts):
    low, high = sorted((110*sign, 170*sign))
    row = dict(name="test", reference="side and reverse", node="skin",
               axis=0, profile_axis=1, low_mm=[low, -100, 1], high_mm=[high, 100, 1],
               outward=sign, degree=2, min_rise_mm=2., min_run_mm=8.,
               max_fit_error_mm=.2)
    row.update(opts)
    for key in [k for k in row if row[k] is None]:
        del row[key]
    v, f, owners = [], [], []

    def add(surface, y1, y2, lift):
        start = len(v)
        for y, z in ((y1, -5), (y2, -5), (y2, 5), (y1, 5)):
            v.append((sign*(150 + .06*y - y*y*.002 + lift), y, z))
        f.extend([(start, start+1, start+2), (start, start+2, start+3)])
        owners.extend([(surface, 0, 0, 0)]*2)

    for y in range(-100, 100, 2):
        if y != skip:
            add("skin", y, y+2, 0.)
    if ridge:
        center, width, lift = ridge
        add("other" if extra_owner else "skin", center-width/2, center+width/2, lift)
    reg = dict(schema="ocs.stations.v1", expected_checks=1, stations=[row])
    return measure(np.array(v), np.array(f), owners, reg)["checks"][0]


class ProfileTests(unittest.TestCase):
    def test_oblique_pylon_end_comparison(self):
        def compare(outward=-1, front=45., rear=5., include_rear=True, **overrides):
            vertices = []
            triangles = []
            for x, dx in [(-80, front), (80, -rear)][:2 if include_rear else 1]:
                start = len(vertices)
                vertices.extend([(x, 0, -5), (x, 0, 5), (x+dx, 100, 5), (x+dx, 100, -5)])
                triangles.extend([(start, start+1, start+2), (start+2, start+3, start)])
            row = dict(name="rake", reference="side and reverse", node="skin", axis=0,
                       profile_axis=1, low_mm=[-100, 0, 0], high_mm=[100, 100, 0],
                       outward=outward, min_rake_difference_mm=15.)
            row.update(overrides)
            reg = dict(schema="ocs.stations.v1", expected_checks=1, stations=[row])
            labels = [("skin",)]*len(triangles)
            return measure(np.array(vertices), np.array(triangles), labels, reg)["checks"][0]

        self.assertFalse(compare()["flag"])
        self.assertTrue(compare(outward=1)["flag"])
        self.assertTrue(compare(front=25, rear=25)["flag"])
        self.assertTrue(compare(front=10, rear=45)["flag"])
        self.assertEqual(compare(include_rear=False)["failed"], ["registration"])
        with self.assertRaises(ValueError):
            compare(min_rake_difference_mm=-1.)
        with self.assertRaises(ValueError):
            compare(min_rise_mm=3.)

    def test_curved_skin_at_both_flanks(self):
        for side in (-1, 1):
            hit = profile(sign=side)
            self.assertEqual(hit["samples"], hit["hits"])
            self.assertFalse(hit["flag"])
            self.assertAlmostEqual(hit["peak_mm"], 4., delta=.1)

    def test_plain_skin_and_unrelated_fitting(self):
        for row in (profile(ridge=None), profile(extra_owner=True)):
            self.assertTrue(row["flag"])
            self.assertEqual(row["failed"], ["raised_run"])

    def test_isolated_peak_cannot_pass_a_run(self):
        hit = profile(ridge=(2, 2, 9))
        self.assertTrue(hit["flag"])
        self.assertGreater(hit["peak_mm"], 7)
        self.assertLess(hit["run_mm"], 4)

    def test_control_side(self):
        config = dict(min_rise_mm=None, min_run_mm=None, max_rise_mm=1.5)
        self.assertFalse(profile(ridge=None, **config)["flag"])
        self.assertEqual(profile(**config)["failed"], ["max_rise_mm"])

    def test_gap_and_contaminated_datum(self):
        self.assertEqual(profile(skip=-22)["failed"], ["registration"])
        self.assertEqual(profile(ridge=(85., 4., 7.))["failed"], ["datum"])
        self.assertTrue(profile(degree=1)["inconclusive"])

    def test_reject_ambiguous_bounds(self):
        for rule in [dict(profile_axis=0), dict(outward=True), dict(degree=3),
                     dict(min_run_mm=None), dict(min_run_mm=0), dict(min_run_mm=201),
                     dict(low_mm=[-161,-70,2]), dict(node="missing"), dict(max_fit_error_mm=-1),
                     dict(max_rise_mm=1.), dict(min_rise_mm=float("nan"))]:
            with self.subTest(rule=rule), self.assertRaises(ValueError):
                profile(**rule)
