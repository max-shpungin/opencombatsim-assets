"""Tiger II shared airframe datums, +Y forward, +Z ground clearance, metres.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

All builders take F-5E master distances aft of the probe. The tandem insert
is ahead of the inlets. Keep the same aft tooling, recenter at half length,
and locate the nose axle independently from the wheelbase.
"""
from dataclasses import dataclass
from pathlib import Path
import tomllib

from f5e_cockpit import SEAT_SRP_FRONT_M

SPEC = tomllib.loads((Path(__file__).resolve().parents[2] / "proto/ref_specs" /
                      "f5e_f2_exterior_stores/SPEC_SHEET.toml").read_text(encoding="utf8"))
PROFILE = SPEC["loft_profiles"][0]
HULL = PROFILE["f5e_ortho_stations"]
FIN = PROFILE["vertical_fin_stations"]
WING = PROFILE["wing_planform_stations"]
STAB = PROFILE["stabilator_planform_stations"]
MAIN_AXLE_D = 9.40
NOZZLE_D = 14.30
NOZZLE_X = .222
NOZZLE_Z = 1.66
NOZZLE_EXIT_RADIUS = .218
STAB_AXIS_D = 13.01
RUDDER_AXIS_D = 13.17
BOW_D = 5.06
BAY_END_D = 6.40
EYE_D = 5.65
# 1.960 m windscreen foot minus the P-10a sill ordinate (-218 mm).
EYE_Z = 2.178


@dataclass(frozen=True)
class Airframe:
    tandem: bool = False

    @property
    def stretch(self):
        return PROFILE["f5f_stretch_forward_m"] if self.tandem else 0.

    @property
    def length(self):
        return PROFILE["length_f5e_m"] + self.stretch

    @property
    def nose_axle_d(self):
        return MAIN_AXLE_D + self.stretch - PROFILE["wheelbase_f5f_m" if self.tandem else "wheelbase_f5e_m"]

    def y(self, d):
        insert = min(1., max(0., (d - BOW_D) / (6.10 - BOW_D)))
        return self.length / 2 - d - self.stretch * insert

    def point(self, x, d, z):
        return (x, self.y(d), z)

    @property
    def eye(self):
        return (0., self.length / 2 - EYE_D, EYE_Z)

    @property
    def h_point(self):
        return tuple(a + b for a, b in zip(self.eye, SEAT_SRP_FRONT_M))


F5E = Airframe()
F5F = Airframe(tandem=True)
