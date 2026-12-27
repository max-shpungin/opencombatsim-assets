# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Reference stations for omitted wing hardware, wrong stations and daylight gaps."""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_stations import measure, runs


def patch(start, end, offset=0.):
    return [[offset-5, 0, start], [offset+5, 0, start],
            [offset+5, 0, end], [offset-5, 0, end]]


def fixture(*surfaces):
    v, f, owners = [], [], []
    for owner, points in surfaces:
        i = len(v)
        v.extend(points)
        f.extend([(i, i+1, i+2), (i, i+2, i+3)])
        owners.extend([(owner, 0, 0, k) for k in range(2)])
    return np.asarray(v, dtype=float), np.asarray(f), owners


def station(**opts):
    params = dict(reference="profile and underside", name="test", axis=2,
                  nodes=["leaf"], low_mm=[-1, -3, 0], high_mm=[1, 3, 100])
    return dict(schema="ocs.stations.v1", expected_checks=1, stations=[{**params, **opts}])


class Stations(unittest.TestCase):
    def test_missing_projection_and_wrong_owner(self):
        check = station(min_solid_mm=70)
        mesh = fixture(("leaf", patch(-40, -20)), ("fixed", patch(0, 100)))
        self.assertEqual(measure(*mesh, check)["flags"], 1)
        # All vertices are outside the box and the blade still crosses it.
        report = measure(*fixture(("leaf", patch(-40, 130))), check)
        self.assertEqual(report["checks"][0]["solid_mm"], 100.)
        self.assertEqual(report["flags"], 0)

    def test_slot_between_panels(self):
        check = station(max_clear_mm=8, nodes=["leaf", "fixed"])
        for gap in (3, 20.5):
            mesh = fixture(("leaf", patch(40+gap, 140)), ("fixed", patch(-50, 40)))
            row = measure(*mesh, check)["checks"][0]
            self.assertEqual(row["flag"], gap > 8)
            self.assertEqual(row["largest_gap_mm"], [40, 40+gap])

    def test_disconnected_runs_are_not_a_stem(self):
        mesh = fixture(("leaf", patch(-60, 42)), ("leaf", patch(51, 105)))
        row = measure(*mesh, station(min_solid_mm=80))["checks"][0]
        self.assertEqual(row["failed"], ["min_solid_mm"])
        self.assertEqual(row["solid_mm"], 49)

    def test_triangles_cannot_pass_on_bounds_or_edges_alone(self):
        # Bounding box overlaps but the plane inside the box does not.
        quad = [[-3, 2, 0], [3, 8, 0], [3, 8, 120], [-3, 2, 120]]
        for points in [quad, patch(-40, 120, 6)]:
            self.assertEqual(measure(*fixture(("leaf", points)),
                                     station(min_solid_mm=1))["flags"], 1)

    def test_vacated_site_and_coverage(self):
        old = fixture(("leaf", patch(-10, 20)))
        new = fixture(("leaf", patch(101, 190)))
        self.assertEqual(measure(*old, station(max_solid_mm=0))["flags"], 1)
        self.assertEqual(measure(*new, station(max_solid_mm=0))["flags"], 0)
        self.assertEqual(runs([(104, 128), (90, 104)], 60, 130), (38, 30, (60, 90)))

    def test_invalid_registration(self):
        mesh = fixture(("leaf", patch(0, 100)))
        invalid = [station(), station(max_clear_mm=-1), station(max_clear_mm=float("nan")),
                   station(axis=3, min_solid_mm=20), station(nodes=["old"], min_solid_mm=8),
                   station(low_mm=[0, 40, 1], min_solid_mm=1),
                   station(max_solid_mm=1, min_solid_mm=2), station(max_clear_mm=1, typo=1)]
        count = station(min_solid_mm=5)
        count["expected_checks"] = 2
        dup = station(min_solid_mm=3)
        dup["stations"] *= 2
        dup["expected_checks"] = 2
        for wrong in [*invalid, count, dup]:
            with self.assertRaises(ValueError):
                measure(*mesh, wrong)
