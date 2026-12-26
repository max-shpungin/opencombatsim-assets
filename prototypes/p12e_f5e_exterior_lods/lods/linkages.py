# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Check the moving pins against the reviewed trajectories using installed pivots."""
import argparse
from geometry import WORK, TASK, STAGE, File, np, product, digest, dump
from inspection import sequence
from states import prescription
from scipy.spatial.transform import Rotation, Slerp


def check(path):
    air = File(path)
    laws = prescription(air.doc)
    channels = sequence().clips[0]
    result = {"sha256":digest(path)}

    def rotation(n, t):
        keys, q = channels[n, "rotation"]
        return Slerp(keys, Rotation.from_quat(q))(t)

    def position(n, t=None):
        if t is None:
            return np.array(air.nodes[n]["translation"])
        keys, xyz = channels[n, "translation"]
        return np.column_stack([np.interp(t, keys, axis) for axis in np.array(xyz).T])

    def error_mm(d):
        return float(1000.*np.linalg.norm(d, axis=1).max())

    for side in "LR":
        plate, jack, rod = (prefix+side for prefix in ("SpeedBrake_", "BrakeJack_", "BrakeRod_"))
        t = np.linspace(29.65,34.35,1129)
        data = laws[jack]["jack"]
        assert air.parent[jack] == air.parent[rod] == air.parent[plate]
        pin = position(plate) + rotation(plate,t).apply(data["pin"])
        length = np.linalg.norm(np.array(data["origin"])+data["pin"])
        direction = rotation(rod,t).apply([0.,0.,1.])
        shaft = position(rod,t)
        miss = error_mm(shaft+length*direction-pin)
        coax = error_mm(np.cross(shaft-position(jack), direction))
        assert max(miss,coax) < .1
        result[jack] = dict(hz=240, samples=len(t), pin_mm=miss, coaxial_mm=coax, length_mm=float(1000*length))
        t = np.linspace(5.,11.5,781)
        petals, pins, axes, parallel = [], [], [], []
        for i in range(32):
            suffix = f"{side}_{i:02}"
            name = "J85_Feather_"+suffix
            assert laws[name]["group"] == "Nozzle_"+side
            q = rotation(name,t)
            angles = np.rad2deg(q.as_rotvec() @ laws[name]["axis"])
            assert abs(angles.min()+7.5)<.0001 and abs(angles[0])+abs(angles[-1])<.00001
            petals.append(angles)
            if i % 2:
                continue
            jack, rod = "PetalJack_"+suffix, "PetalRod_"+suffix
            assert air.parent[jack] == air.parent[rod] == air.parent[name]
            target = position(name)+q.apply(position(rod)-position(name))
            unit = rotation(rod,t).apply([0.,0.,1.])
            pins.append(error_mm(target-position(rod,t)))
            axes.append(error_mm(np.cross(target-position(jack), unit)))
            parallel.append(error_mm(rotation(jack,t).apply([0.,0.,1.])-unit))
        spread = float(np.ptp(petals, axis=0).max())
        assert spread < .001 and max(pins+axes+parallel)<.1
        result["Nozzle_"+side] = dict(hz=120, samples=len(t), leaves=len(petals), jacks=len(pins),
                                      spread_deg=spread, pin_mm=max(pins), coaxial_mm=max(axes),
                                      divergence_mm_per_m=max(parallel))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--installed", action="store_true")
    root = TASK if parser.parse_args().installed else STAGE
    report = [check(product(i, root)) for i in range(4)]
    print(report[-1])
    dump(WORK/"linkages.json", report)
