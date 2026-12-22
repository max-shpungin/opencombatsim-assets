# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Measure the exact inspection GLB and bind it to one editor run. Python 3.11+."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tomllib

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "_renders"
MODEL = OUT / "F5E.glb"
AUDIT = HERE.parent / "p12audit_exterior_audit"
COCKPIT = HERE.parent / "p11a_cockpit_audit/cockpit_audit.json"
sys.path.insert(0, str(AUDIT))
from measure import bounds, crossings, digest, load, motion, PACK, primitives, section

KEEP = ("ue5", "side", "open", "return_closed", "splitter", "nosegear", "transit",
        "racks", "brakes", "loaded", "unloaded", "pitch", "aperture")


def read(path):
    return json.loads(path.read_bytes())


def measure_aircraft(parts, profile):
    bare = [(n, mat, v, t) for n, mat, v, t in parts if not n.startswith("Gauge_")]

    def vertices(name):
        return np.vstack([v for n, _, v, _ in bare if n == name])

    def triangles(*names, materials=None):
        return np.vstack([v[t] for n, mat, v, t in bare
                          if n in names and (materials is None or mat in materials)])

    limits = bounds(np.vstack([v for _, _, v, _ in bare]))
    span, height, length = np.subtract(limits[1], limits[0])
    contacts = {}
    for name in ("NoseSlider", "LandingGear_Main_L", "LandingGear_Main_R"):
        v = vertices(name)
        assert abs(v[:, 1].min()) < 1e-6
        contacts[name] = v[abs(v[:, 1]) < .0001].mean(axis=0).round(6).tolist()
    nose, left, right = contacts.values()
    measured = dict(length_f5e_m=length, height_f5e_m=height, wingspan_with_rails_m=span,
                    stabilator_span_m=vertices("Stabilator_R")[:, 0].max()-vertices("Stabilator_L")[:, 0].min(),
                    main_gear_tread_m=right[0]-left[0], wheelbase_f5e_m=(right[2]+left[2])/2-nose[2])
    delta = {key: round(float(value-profile[key])*1000, 4) for key, value in measured.items()}
    assert max(map(abs, delta.values())) < .25, delta

    hull = triangles("Airframe")
    skin = triangles("Airframe", "Duct_L", "Duct_R", materials={"Boot", "Weathered alloy"})
    glass = triangles("Glazing", "Canopy", materials={"Optical"})
    sections = {}
    for d, _, width, keel, crown, _ in profile["f5e_ortho_stations"]:
        if not .59 <= d <= 14:
            continue
        plane = np.vstack((section(skin, d), section(glass, d)))
        v = np.array([plane[:, 0].max(), plane[:, 1].min(), plane[:, 1].max()])
        sections[str(d)] = dict(measured_m=v.round(5).tolist(),
                                delta_mm=((v-[width, keel, crown])*1000).round(2).tolist())
    inlet_width = max(vertices("Duct_R")[:, 0])-min(vertices("Duct_L")[:, 0])
    assert abs(inlet_width-1.76) < .001
    dimensions = dict(axes="right, height, d aft of probe in metres", bare_limits=limits,
                      maximum_inlet_width_m=round(float(inlet_width), 6),
                      tyre_contact_m=contacts, measured_m={k: round(float(v), 6) for k, v in measured.items()},
                      delta_from_spec_mm=delta, sections=sections,
                      columns="Starboard extent, keel and crown. Barrel and ducts in Boot and Weathered alloy plus "
                              "Optical panes. Excludes doors, rim hardware and fin on separate nodes.",
                      bare_source=dict(triangles=sum(len(t) for _, _, _, t in bare), primitives=len(bare),
                                       materials=len({mat for _, mat, _, _ in bare})))
    belly = {}
    for name, x, d in [("nose", .061, 3.517), ("main", .531, 9.403), ("brake", .487, 8.532)]:
        heights = [crossings(hull, 1, s*x, d) for s in (-1, 1)]
        assert all(v and min(v) > 1.7 for v in heights)
        belly[name] = dict(abs_x_m=x, d_m=d, hull_heights_lr_m=heights)
    axial = {}
    for s, side in [(-1, "L"), (1, "R")]:
        x = s*.225
        end = [d for d in crossings(triangles("J85_"+side), 2, x, 1.664) if d > 13]
        inlet = [d for d in crossings(triangles("Fittings"), 2, s*.568, 1.497) if 5 < d < 8.1]
        assert end and inlet and not any(d > 13 for d in crossings(hull, 2, x, 1.664))
        assert not any(5 < d < min(inlet) for d in crossings(hull, 2, s*.568, 1.497))
        split = min(abs(vertices("Aileron_"+side)[:, 0])) - max(abs(vertices("TrailingEdgeFlap_"+side)[:, 0]))
        assert split > 0
        axial[side] = dict(j85_x_height_m=[x, 1.664], j85_hits_d_m=end,
                           inlet_x_height_m=[s*.568, 1.497], fittings_d_m=inlet,
                           flap_aileron_gap_mm=round(float(split)*1000, 4))
    # Physical eye and binocular offsets at level gaze. Both faces of the
    # combiner precede the windscreen, with no opaque obstruction.
    sight = {}
    for x in (-.032, 0, .032):
        hits = {}
        for name, _, v, indices in bare:
            d = [q for q in crossings(v[indices], 2, x, 2.178) if q < 5.65]
            if d:
                hits.setdefault(name, []).extend(d)
        assert set(hits) == {"OpticalSight_CombinerGlass", "Glazing"}, hits
        assert max(hits["Glazing"]) < min(hits["OpticalSight_CombinerGlass"])
        sight[str(x)] = hits
    return dimensions, dict(open_belly=belly, open_ducts=axial, level_sight_d_m_by_x=sight)


def interfaces(nodes, checks, spec):
    mapping = read(AUDIT/"measurements.json")["interfaces"]
    ids = {n["extras"]["ocs_control_id"]: k for k, n in nodes.items() if "ocs_control_id" in n.get("extras", {})}
    assert set(mapping) == {name for c in spec["controls"] for name in c["required_node_names"]}
    assert all(ids[c["id"]] in c["required_node_names"] for c in spec["controls"])
    assert not motion(nodes["TailplanePivot"]) and "NozzleBlanks" not in nodes
    axes = {}
    for name, audit in mapping.items():
        n = nodes[name]
        origin = nodes["TailplanePivot" if name.startswith("Stabilator_") else name]["translation"]
        assert np.linalg.norm(np.subtract(origin, audit["p12_m"])) < 1e-6, name
        law = motion(n)
        row = dict(origin_m=origin, **law)
        if not name.startswith("Station_"):
            meta = n["extras"]
            assert meta["ocs_part"] == name and meta["ocs_hinge"] == law["axis"]
            assert meta["ocs_limits_deg"] == law["travel"]
            assert meta["ocs_range_deg"] == abs(law["travel"][0]-law["travel"][1])
            row["ocs_part"] = meta["ocs_part"]
        axes[name] = row
    for name, angle in [("LandingGear_Nose", 94), ("LandingGear_Main_L", -107), ("LandingGear_Main_R", 107),
                        ("SpeedBrake_L", 45), ("SpeedBrake_R", 45)]:
        assert axes[name]["travel"] == [0, angle]
    doors = {k: dict(rest_xyzw=n["rotation"], **motion(n)) for k, n in nodes.items()
             if motion(n).get("group") == "NoseDoors"}
    assert len(doors) == 6
    datums = read(COCKPIT)["measurements"]["interfaces"]["P-11b"]["datums_mm"]
    expected = dict(DesignEye_0=datums["eyes"][0], PilotSocket_0=datums["seat_reference"][0],
                    EjectionSeat_Front=datums["seat_reference"][0], Canopy=[0, -300, -218],
                    OpticalSight_CombinerGlass=datums["combiner_origin"])
    def rfu(key):
        f, r, u = checks["landmarks"][key]
        return np.array([r, f, u])*10
    eye = rfu("DesignEye_0")
    assert np.linalg.norm(eye-[0, 1690.5, 2178]) < .001
    cockpit = {}
    for name, target in expected.items():
        relative = rfu(name)-eye
        assert np.linalg.norm(relative-target) < .001, name
        cockpit[name] = dict(expected=target, measured=relative.round(5).tolist())
    return dict(frame="Origins and axes in glTF right, up, aft metres. Unity parent frames except the "
                      "stabilators at the shared static hinge. UE landmarks in world forward, right, up cm.",
                audited_origins=axes, control_ids=ids, late_doors=doors, canopy=motion(nodes["Canopy"]),
                front_eye_rfu_mm=eye.tolist(), relative_to_eye_rfu_mm=cockpit, editor_import=checks)


def compare_build(gltf, original):
    path = OUT/"reproduce/F5E.glb"
    rebuilt, other = load(path)
    assert gltf == rebuilt and len(original) == len(other)
    changed = np.frombuffer(original, "u1") != np.frombuffer(other, "u1")
    result = dict(sha256=digest(path), binary_bytes_changed=int(changed.sum()), tangent_changes=[])
    for mesh in gltf["meshes"]:
        for prim in mesh["primitives"]:
            accessor = prim["attributes"].get("TANGENT")
            if accessor is None:
                continue
            a = gltf["accessors"][accessor]
            view = gltf["bufferViews"][a["bufferView"]]
            assert a["componentType"] == 5126 and a["type"] == "VEC4" and "byteStride" not in view
            start = view.get("byteOffset", 0)+a.get("byteOffset", 0)
            stop = start+16*a["count"]
            if changed[start:stop].any():
                vectors = [np.frombuffer(b[start:stop], "<f4").reshape(-1, 4) for b in (original, other)]
                diff = vectors[0]-vectors[1]
                assert not diff[:, 3].any() and np.isfinite(diff).all()
                result["tangent_changes"].append(dict(mesh=mesh["name"], accessor=accessor,
                    vertices=int(np.any(diff, axis=1).sum()), max_vector_delta=float(np.linalg.norm(diff, axis=1).max())))
                changed[start:stop] = False
    assert not changed.any(), "Unexpected differences outside TANGENT data"
    return result


def collect(folder, compare):
    gltf, buf = load(MODEL)
    run, sweep = read(folder/"run.json"), read(OUT/"motion.json")
    assert digest(MODEL) == run["sha256"] == sweep["sha256"] == read(OUT/"poses.json")["sha256"]
    assert not sweep["contacts"]
    checks = run["checks"]
    nodes = {n["name"]: n for n in gltf["nodes"]}
    assert checks["nodes"] == len(nodes) == len(gltf["nodes"])
    assert not checks["differences"] and not checks["missing"] and checks["keys"] == 14
    assert checks["motion"] == sum(bool(motion(n)) for n in nodes.values())
    assert len(run["poses"]) == 10 and all(v["checked"] == 130 and v["max_cm"] < .002
                                            for v in run["poses"].values())
    spec = tomllib.loads((PACK/"SPEC_SHEET.toml").read_text(encoding="utf8"))
    normals = {}
    dimensions, joints = measure_aircraft(list(primitives(gltf, buf, normals)), spec["loft_profiles"][0])
    dimensions["editor_including_gauges"] = run["imports"]["assembly"]
    joints.update(brake_normals=normals, installed_intersections=sweep.pop("junctions"))
    sweep.update(ue_poses=run["poses"], aperture_sample="Radial +X intercept at d=14.65 m, not a circular bore.",
                 stations="Gauge offsets and centres in Blender right, forward, up metres. Ground at z=0.",
                 pin_error="Brake rod endpoint to plate pin. Lengths in metres. Nose hike resets before retraction.")
    files = [COCKPIT, AUDIT/"measurements.json", PACK/"SPEC_SHEET.toml", PACK/"CONTROL_INVENTORY.md",
             *sorted(HERE.parent.glob("p12[ab]_*/*.glb"))]
    source = [*sorted(HERE.glob("*.py")), HERE.parent/"ue5_harness/inspection_editor.py",
              *sorted((ROOT/"tools/blender/f5e_exterior").glob("*.py"))]
    images = {}
    for image in gltf["images"]:
        view = gltf["bufferViews"][image["bufferView"]]
        pos = view.get("byteOffset", 0)
        images[image["name"]] = hashlib.sha256(buf[pos:pos+view["byteLength"]]).hexdigest()
    inputs = dict(base="2035737 with P-UE1 f041307, P-12-audit 386a126 and P-11a 520e1cc",
                  track_a="6ad30e1 B04", reference_record="SOURCES.md",
                  repo_sha256={f.relative_to(ROOT).as_posix(): digest(f) for f in files},
                  source_lf_sha256={f.relative_to(ROOT).as_posix(): hashlib.sha256(
                      f.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for f in source},
                  working_export_sha256=run["sha256"], embedded_images_sha256=images,
                  editor_png_sha256={key+".png": digest(folder/(key+".png")) for key in run["frames"]})
    if compare:
        inputs["rebuild"] = compare_build(gltf, buf)
    settings = dict(engine=run["engine"], system="Windows 11 26H2, Ryzen 7 9800X3D, RTX 5090, D3D12",
                    replay="README.md, Blender 5.3.1 then python -B prototypes/p12c_f5e_hero_exterior/inspect_ue.py",
                    scene="Interchange scene, 100 cm/m, root yaw 90 deg. P-UE1 lights, 100% screen percentage, "
                          "five ticks per capture, offscreen with texture streaming disabled.",
                    cameras=run["frames"])
    return dict(inputs=inputs, settings=settings, measurements=dict(dimensions=dimensions, joints=joints,
                interfaces=interfaces(nodes, checks, spec), motion=sweep),
                limitations="Single editor assembly. See production_review.json for limitations and independent retests.",
                recommendation="Preserve the installation for P-12d. Recheck P-11s fit in P-11d and all LODs in P-12e.")


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("detail", type=Path)
    args.add_argument("--compare-build", action="store_true", help="Check the separate repeat.py export")
    mode = args.add_mutually_exclusive_group()
    mode.add_argument("--freeze", action="store_true", help="Copy original evidence and write the measured report")
    mode.add_argument("--check", action="store_true", help="Require the exact reviewed editor run and evidence")
    options = args.parse_args()
    result = collect(options.detail, options.compare_build)
    output = HERE/"exterior_assembly.json"
    if options.freeze:
        (HERE/"evidence").mkdir(exist_ok=True)
        for name in KEEP:
            shutil.copyfile(options.detail/(name+".png"), HERE/"evidence"/(name+".png"))
        output.write_bytes((json.dumps(result, indent=2)+"\n").encode())
    elif options.check:
        assert read(output) == result
        review = read(HERE/"production_review.json")
        assert set(review["ue_captures"]) == {"evidence/"+key+".png" for key in KEEP}
        for name, sha in review["sha256"].items():
            assert digest(HERE/name) == sha, name
        for name in review["ue_captures"]:
            assert digest(HERE/name) == result["inputs"]["editor_png_sha256"][Path(name).name]
    else:
        (options.detail/"replay.json").write_text(json.dumps(result, indent=2))
    print(result["inputs"]["working_export_sha256"], result["measurements"]["dimensions"]["measured_m"])


if __name__ == "__main__":
    main()
