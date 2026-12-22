# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Measure frozen GLBs without a DCC round trip. Python 3.11+ and NumPy."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import sys
import tomllib

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TRACK_A = ROOT.parent / "ocs-local"
PACK = ROOT / "reference_docs/visual_refs/packs/f5e_f2_exterior_stores"
HALF = 7.3405


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load(path):
    raw = path.read_bytes()
    size, = struct.unpack_from("<I", raw, 12)
    return json.loads(raw[20:20+size]), memoryview(raw)[28+size:]


def motion(n):
    return json.loads(n.get("extras", {}).get("ocs_motion", "{}"))


def primitives(doc, buf, brake_normals=None):
    """Positions in right, up, aft, with Z shifted to metres aft of probe."""
    def array(i):
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]
        assert "byteStride" not in v and "sparse" not in a
        width = {"VEC3": 3, "SCALAR": 1}[a["type"]]
        return np.frombuffer(buf, {5126: "<f4", 5121: "u1", 5123: "<u2", 5125: "<u4"}[a["componentType"]],
                             count=a["count"]*width, offset=v.get("byteOffset", 0) + a.get("byteOffset", 0))

    def visit(i, parent):
        n = doc["nodes"][i]
        assert "matrix" not in n
        x, y, z, w = n.get("rotation", (0, 0, 0, 1))
        m = np.eye(4)
        m[:3, 3] = n.get("translation", (0, 0, 0))
        m[:3, :3] = np.array([[1-2*y*y-2*z*z, 2*(x*y-z*w), 2*(x*z+y*w)],
                              [2*(x*y+z*w), 1-2*x*x-2*z*z, 2*(y*z-x*w)],
                              [2*(x*z-y*w), 2*(y*z+x*w), 1-2*x*x-2*y*y]]) * n.get("scale", 1.)
        m = parent @ m
        for child in n.get("children", []):
            yield from visit(child, m)
        if "mesh" in n:
            for p in doc["meshes"][n["mesh"]]["primitives"]:
                points = array(p["attributes"]["POSITION"]).reshape(-1, 3)
                verts = points @ m[:3, :3].T + m[:3, 3]
                indices = array(p["indices"]).reshape(-1, 3)
                if brake_normals is not None and n["name"].startswith("SpeedBrake_"):
                    # Compare in mesh-local space. Use the broad downward-facing
                    # skin, excluding bore walls and near-vertical webbing.
                    normals = array(p["attributes"]["NORMAL"]).reshape(-1, 3)
                    a, b, c = points[indices].astype(float).transpose(1, 0, 2)
                    face = np.cross(b-a, c-a)
                    face /= np.linalg.norm(face, axis=1)[:, None]
                    mask = face[:, 1] < -.85
                    dots = (face[mask, None, :] * normals[indices[mask]]).sum(axis=-1)
                    delta = np.degrees(np.arccos(dots.clip(-1, 1)))
                    brake_normals[n["name"]] = dict(downward_faces=len(delta),
                        max_corner_to_face_deg=round(float(delta.max()), 2),
                        faces_over_20_deg=int((delta.max(axis=1) > 20).sum()))
                yield n["name"], doc["materials"][p["material"]]["name"], verts, indices

    base = np.eye(4)
    base[2, 3] = HALF
    for i in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        yield from visit(i, base)


def section(tris, station):
    # Intersect edges, including those on the plane via the adjacent side.
    a = tris.reshape(-1, 3)
    b = np.roll(tris, 1, axis=1).reshape(-1, 3)
    hit = (a[:, 2] <= station) != (b[:, 2] <= station)
    a, b = a[hit], b[hit]
    return a + (b-a)*((station-a[:, 2])/(b[:, 2]-a[:, 2]))[:, None]


def crossings(tris, axis, p, q):
    """Axis-parallel line vs projected triangles. Inclusive with no face culling."""
    u, v = [i for i in range(3) if i != axis]
    a, b, c = tris.transpose(1, 0, 2)
    b, c = b-a, c-a
    det = b[:, u]*c[:, v]-b[:, v]*c[:, u]
    ok = abs(det) > 1e-13
    a, b, c, det = a[ok], b[ok], c[ok], det[ok]
    i = ((p-a[:, u])*c[:, v]-(q-a[:, v])*c[:, u])/det
    j = ((q-a[:, v])*b[:, u]-(p-a[:, u])*b[:, v])/det
    hits = (i >= -1e-8) & (j >= -1e-8) & (i+j <= 1+1e-8)
    return sorted(set((a[:, axis]+i*b[:, axis]+j*c[:, axis])[hits].round(6).tolist()))


def bounds(v):
    return [fn(v, axis=0).round(6).tolist() for fn in (np.min, np.max)]


def geometry(parts, profile):
    def points(name, mat=None):
        return np.vstack([v for k, m, v, _ in parts if k == name and (not mat or m == mat)])

    def tris(name, mats=None):
        return np.vstack([v[t] for k, m, v, t in parts if k == name and (not mats or m in mats)])

    hull = tris("Airframe")
    skin = tris("Airframe", ["Boot", "Weathered alloy"])
    glass = points("Glazing")
    cap = points("VerticalFin")
    rows = {}
    for d, _, w, low, high, _ in profile["f5e_ortho_stations"]:
        if d < .59 or d > 14:
            continue
        s = section(skin, d)
        if 4.30 <= d <= 6.40:
            s = np.vstack((s, section(tris("Glazing"), d)))
        b = bounds(s)
        measured = np.array([b[1][0], b[0][1], b[1][1]])
        rows[str(d)] = dict(metric_m=measured.tolist(), residual_mm=((measured-[w, low, high])*1000).round(2).tolist())

    contacts = {}
    for key in ("LandingGear_Nose", "LandingGear_Main_L", "LandingGear_Main_R"):
        v = points(key)
        foot = v[abs(v[:, 1]) < .0001]
        contacts[key] = dict(count=len(foot), center_m=foot.mean(axis=0).round(6).tolist(),
                             min_z_m=round(float(v[:, 1].min()), 7))

    belly = {}
    for label, x, d in (("nose", .061, 3.517), ("main", .531, 9.403), ("brake", .487, 8.532)):
        belly[label] = dict(abs_x_m=x, station_m=d,
                            hull_heights_m=[crossings(hull, 1, sign*x, d) for sign in (-1, 1)])
    axial = {}
    for sign, side in ((-1, "L"), (1, "R")):
        x = sign*.225
        axial[side] = dict(x_m=x, height_m=1.664,
                           intersections_d_m={k: [v for v in crossings(tris(k), 2, x, 1.664) if v > 13]
                                              for k in ("NozzleBlanks", "Airframe", "J85_"+side)})
        axial[side]["compressor_x_m"] = sign*.568
        axial[side]["compressor_height_m"] = 1.497
        axial[side]["intake_d_m"] = [v for v in crossings(hull, 2, sign*.568, 1.497) if 5 < v < 8.1]
    gaps, bores = {}, {}
    for side in ("L", "R"):
        flap, roll = [abs(points(k+"_"+side)[:, 0]) for k in ("TrailingEdgeFlap", "Aileron")]
        gaps[side] = round(float(1000*(roll.min()-flap.max())), 4)
        paddle = tris("SpeedBrake_"+side)
        probes = [(i, j) for i in range(4) for j in range(8)]
        bores[side] = {}
        for offset in (0., .019, .030):
            bores[side][str(offset)] = sum(not crossings(paddle, 1,
                (-1 if side == "L" else 1)*(.289+(i+.5)*.327/4+offset), 8.236+(j+.5)*.692/8)
                for i, j in probes)
    return dict(axes="right, height, distance d aft of pitot, metres",
                section_columns="half-width to starboard, keel, crown. Boot and Weathered alloy on Airframe plus Glazing in bay. Residual = measured minus SPEC. Includes local surface detail, excludes fin and fittings in other materials.",
                sections=rows, glass=bounds(glass), fin_top=bounds(cap[cap[:, 1] > 4.06399]),
                rail_to_rail=bounds(np.vstack([points("Station_Tip_"+s) for s in ("L", "R")])),
                contacts=contacts, flap_aileron_span_gap_mm=gaps, belly=belly, axial=axial,
                brake_clear_rays_of_32_by_outboard_offset_m=bores,
                bounds_m={k: bounds(points(k)) for k in ("NoseDoor_Forward", "NoseDoor_Aft",
                                                         "Stabilator_L", "Stabilator_R")})


def cockpit(p11):
    # P-11 is design-eye relative. Check actual stowed canopy bounds against
    # the proposed end of the tandem cutout, without posing or scaling a crew.
    caps = {}
    for name, mat, v, _ in primitives(*p11):
        if mat == "Blown acrylic" or name in ("CockpitTub_Front", "CockpitTub_Rear"):
            caps[name+" / "+mat] = bounds(v + [0, 2.178, 5.65-HALF])
    return caps


def compare():
    run = json.loads((HERE/"captures.json").read_bytes())
    for name, row in run["frames"].items():
        assert digest(HERE/"evidence"/(name+".png")) == row["sha256"]
    lock = tomllib.loads((TRACK_A/"assets.lock").read_text(encoding="utf8"))
    pinned = {a["dest"]: a for a in lock["assets"]}
    proxy = {}
    levels = {}
    for level in range(4):
        rel = f"assets/airframes/f5e_exterior_lod{level}.glb"
        path = next(HERE.parent.glob(f"p06_*/fighter_proxy_lod{level}.glb"))
        assert digest(path) == digest(ROOT/rel) == digest(TRACK_A/rel) == pinned[rel]["sha256"]
        doc, _ = load(path)
        if not level:
            proxy = {n["name"]: n for n in doc["nodes"]}
        assert doc["nodes"] == list(proxy.values())
        levels[rel] = dict(local=path.relative_to(ROOT).as_posix(), sha256=digest(path))
    kits = {}
    for k, row in run["inputs"].items():
        path = ROOT/row["path"]
        assert digest(path) == row["sha256"]
        kits[k] = load(path)
    spec = tomllib.loads((PACK/"SPEC_SHEET.toml").read_text(encoding="utf8"))
    records, counts, parts, normals = {}, {}, [], {}
    for key in ("p12a", "p12b"):
        doc, buf = kits[key]
        prims = list(primitives(doc, buf, normals))
        parts.extend(prims)
        mats = doc["materials"]
        motion_records = [n for n in doc["nodes"] if motion(n)]
        checks = run["imports"][key]["checks"]
        assert not checks["missing"] and not checks["differences"]
        assert len(motion_records) == checks["motion"]
        counts[key] = dict(triangles=sum(len(t) for _, _, _, t in prims), primitives=len(prims),
                           materials=len(mats), images=len(doc["images"]),
                           two_sided_opaque=[m["name"] for m in mats if m.get("doubleSided") and m.get("alphaMode") != "BLEND"],
                           ocs_part=sum("ocs_part" in n.get("extras", {}) for n in doc["nodes"]),
                           groups=dict(Counter(motion(n)["group"] for n in motion_records)))
        records.update({n["name"]: n for n in doc["nodes"]})
    required = [k for c in spec["controls"] for k in c["required_node_names"]]
    assert set(required) == set(proxy) - {"Airframe"} and len(required) == 21
    mapping = {}
    for name in required:
        n = proxy[name]
        ref = motion(n)
        station = name.startswith("Station_")
        if not station:
            e = n["extras"]
            assert e["ocs_part"] == name
            assert ref == dict(pivot_m=n["translation"], axis=e["ocs_hinge"], degrees=e["ocs_limits_deg"])
        driver = "TailplanePivot" if name.startswith("Stabilator_") else name
        target = records[driver]
        if driver != name:
            assert records[name] in [kits["p12a"][0]["nodes"][i] for i in target["children"]]
        mapping[name] = dict(p06_m=n["translation"], p12_driver=driver, p12_m=target["translation"])
        if not station:
            mapping[name].update(p06_axis=ref["axis"], p06_degrees=ref["degrees"], p12_motion=motion(target))
    return dict(pin_commit=lock["commit"], levels=levels, kits=counts, axes="glTF metres, right/up/aft. P-12 positions are driver origins, not all store centrelines.",
                interfaces=mapping, profile=geometry(parts, spec["loft_profiles"][0]), brake_normals=normals,
                tandem_bounds_right_height_d_from_F_probe_m=cockpit(kits["p11"]))


if __name__ == "__main__":
    report = HERE/"measurements.json"
    result = compare()
    if "--check" in sys.argv:
        assert result == json.loads(report.read_bytes())
        print("Verified input hashes, captures, P-06 pins, node maps and geometric measurements.")
    else:
        report.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf8")
