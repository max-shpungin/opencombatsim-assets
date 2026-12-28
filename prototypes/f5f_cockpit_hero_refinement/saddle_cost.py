# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Guard the asset budget and pilot seat after the targeted restorations."""
import rebalance as rb


def apply(a,sheet,repack):
    assert len(a.unpack(('EjectionSeat_Front','Northrop_Albedo_PBR'))[3])==18817
    assert rb.count(a)<=250000,rb.count(a)
