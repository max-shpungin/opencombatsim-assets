# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Reduce the two independent imports, editor CSVs, texture probe and camera retest."""
import argparse
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import median
import sys

import numpy as np
from PIL import Image

sys.dont_write_bytecode = True
from inspect_f5 import HERE, TASK, fixtures, inputs
sys.path.insert(0, str(fixtures()["p11"].parent))
from instrument_audit import Export


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rgb(path):
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB"), dtype=np.int16)


def compare(a, b):
    delta = abs(rgb(a)-rgb(b)).max(axis=2)
    y, x = np.where(delta > 60)
    return dict(max=int(delta.max()), over8=int((delta > 8).sum()), over60=len(x),
                bbox60=[int(f(v)) for f in (min, max) for v in (x, y)] if len(x) else None)


def sources(editor, imported):
    results = {}
    for key, file in fixtures().items():
        raw = file.read_bytes()
        doc = json.loads(raw[20:20+int.from_bytes(raw[12:16], "little")])
        model = Export(raw, False)
        xyz = np.concatenate([p.xyz for p in model.parts])[:, [2, 0, 1]] * [-.1, .1, .1]
        bounds = np.r_[xyz.min(0), xyz.max(0)]
        delta = max(abs(bounds - imported[key]["bounds_cm"]))
        assert delta < .001 and len(doc["meshes"]) == imported[key]["meshes"]
        row = results[key] = dict(triangles=sum(len(p.faces) for p in model.parts),
            primitive_uses=len(model.parts), materials=len(doc["materials"]),
            images=len(doc["images"]), nodes=len(model.nodes), ue=imported[key], bounds_error_cm=round(delta, 7))
        if key != "p11":
            continue
        cockpit = model
        controls = {n["name"]: n for n in model.nodes if "ocs_control_id" in n.get("extras", {})}
        hands = [n for n in model.nodes if "Needle_" in n["name"]]
        assert len(hands) == 59 and all("mesh" in n and n["name"] in editor["instrument_sha256"]
                                       and "angle" in json.loads(n["extras"]["ocs_instrument"]) for n in hands)
        assert len(controls) == len({n["extras"]["ocs_control_id"] for n in controls.values()}) == 456
        assert controls.keys() == editor["bindings"].keys() and not editor["errors"]
        assert editor["sha256"] == digest(file)
        row["controls"] = []
        for seat in (0, 1):
            group = [n for n in controls.values() if n["extras"]["ocs_seat_id"] == seat]
            backed = [n for n in group if "mesh" in n]
            lamps = [n for n in backed if n["extras"]["ocs_control_kind"] == "indicator_lamp"]
            row["controls"].append(dict(seat=seat, bindings=len(group), direct_mesh=len(backed),
                lamp_mesh=len(lamps), nonlamp_mesh=len(backed)-len(lamps),
                needles=sum(n["extras"]["ocs_instrument_seat"] == seat for n in hands)))
        row.update(translation_error_cm=editor["max_translation_error_uu"], eyes_cm=editor["design_eye_uu"],
                   displays=[m["name"] for m in doc["materials"] if m["name"].startswith("OCS_")],
                   sidedness_mismatches=len(editor["interchange_sides"]["mismatches"]))
    return results, cockpit


def lens(frame):
    w, h = frame["size"]
    x, y, z = frame["eye_rfu_mm"]
    scale = w/(2*math.tan(math.radians(frame["hfov"]*.5)))
    theta = math.radians(frame["pitch"])
    c, s = math.cos(theta), math.sin(theta)

    def project(right, forward, up):
        dx, dy, dz = right-x, forward-y, up-z
        k = scale/(dy*c+dz*s)
        return (w/2+dx*k, h/2-(dz*c-dy*s)*k)
    return project


def aperture(model, frame):
    """Project the actual opaque rubber triangles into the front CRT plane.

    Test the center column of the 82 mm graticule at 0.01 mm resolution.
    Each triangle's intersection with the column is a closed interval.
    """
    eye = np.array(frame["eye_rfu_mm"])
    hood, = [p for p in model.parts if p.node=="Pilot_Fittings" and p.material=="Folded rubber"]
    xyz = hood.xyz[:, [0, 2, 1]] * [1, -1, 1]
    assert np.linalg.norm(xyz-[16, 612, -269.1], axis=1).min() < .001
    screen = eye + (xyz-eye)*((660.83-eye[1])/(xyz[:, 1:2]-eye[1]))
    levels = np.arange(4101)*.01-320.
    blocked = np.zeros_like(levels, dtype=bool)
    for tri in screen[hood.faces]:
        cuts = []
        for a, b in zip(tri, np.roll(tri, 1, axis=0)):
            if (a[0]-16)*(b[0]-16) <= 0 and b[0] != a[0]:
                cuts.append(a[2]+(16-a[0])*(b[2]-a[2])/(b[0]-a[0]))
        if cuts:
            blocked |= (levels >= min(cuts)) & (levels <= max(cuts))
    assert not blocked[0] and blocked[-1] and np.all(np.diff(blocked.astype(int)) >= 0)
    lost = blocked.sum()*.01
    proj = lens(frame)
    pixels = proj(16, 660.83, -279-lost)[1] - proj(16, 660.83, -279)[1]
    return dict(mm=round(float(lost), 2), percent_of_height=round(float(lost/82*100), 2),
                projected_px=round(float(pixels), 2))


def marks(frame, file):
    seat = frame["seat"]
    proj = lens(frame)
    base = (127, -749.17, -162) if seat else (16, 660.83, -320)
    img = rgb(file)
    peaks = {}
    for label, dx, dz in [("center",0,0), ("top",0,40), ("bottom",0,-40), ("left",-40,0), ("right",40,0)]:
        px, py = proj(base[0]+dx, base[1], base[2]+dz)
        x, y = int(px), int(py)
        # Cyan test dot vs green traces and neutral glass. No OCR inference.
        patch = img[y-2:y+3,x-2:x+3]
        peaks[label] = int((patch[:,:,2]-patch[:,:,0]).max()) if patch.size else None
    return peaks


def clearance_mm(part, eye):
    """Minimum eye-point distance to a triangle face, edge or corner."""
    def dot(a, b):
        return np.sum(a*b, axis=1)

    pos = part.xyz[:, [0, 2, 1]] * [1, -1, 1] - eye
    a, b, c = pos[part.faces].transpose(1, 0, 2)
    n = np.cross(b-a, c-a)
    area2 = dot(n, n)
    projection = n * (dot(a, n)/np.maximum(1e-24, area2))[:, None]
    interior = area2 > 1e-12
    distances = []
    for start, end in ((a, b), (b, c), (c, a)):
        vec = end - start
        interior &= dot(np.cross(vec, projection-start), n) >= 0
        t = np.clip(-dot(start, vec)/np.maximum(1e-24, dot(vec, vec)), 0, 1)
        distances.append(np.linalg.norm(start + vec*t[:, None], axis=1).min())
    if interior.any():
        distances.append(np.linalg.norm(projection[interior], axis=1).min())
    return round(float(min(distances)), 2)


def series(path):
    with path.open(encoding="utf-8-sig", errors="replace") as stream:
        rows = list(csv.reader(stream))
    last = max(i for i, r in enumerate(rows) if "RHI/DrawCalls" in r)
    assert last==49
    metrics = {}
    for name in ("RHI/DrawCalls", "RHI/PrimitivesDrawn", "GPUTime", "FrameTime"):
        col = rows[last].index(name)
        values = [float(row[col]) for row in rows[9:last-8]]
        metrics[name] = [round(median(values), 5), min(values), max(values)]
    return metrics


def commands(path):
    with path.open(encoding="utf-8-sig", errors="replace") as stream:
        rows = [r for r in csv.DictReader(stream) if r["ResourceName"].strip().startswith("SM_")
                and int(r["VisibleInstances"]) > 0]
    return dict(visible_rows=dict(Counter(r["Pass"] for r in rows)),
                basepass_triangles=sum(int(r["VisiblePrimitiveCount"]) for r in rows if r["Pass"]=="BasePass"),
                translucent_triangles=sum(int(r["VisiblePrimitiveCount"]) for r in rows if r["Pass"].startswith("Translucency")))


def costs(folder, run, check):
    stats, mirrors = {}, {}
    prefix = folder.parent.name
    for label, row in run["costs"].items():
        draws = {}
        for kind in ("base", "fixed", "live", "culled"):
            key = prefix + "_" + label + "_" + kind
            root = HERE / "Saved/Profiling"
            path, = root.rglob(key+".csv")
            sample = draws[kind] = series(path)
            if kind != "live":
                path, = root.rglob(f"MeshDrawCommandStats-{key}-*.csv")
                sample.update(commands(path))
        assert not draws["base"]["visible_rows"]
        assert draws["fixed"]["basepass_triangles"] > 0
        fixed = folder / (label+"_fixed.png")
        for kind in ["live", "culled"]:
            draws[kind]["vs_fixed_RGB"] = compare(fixed, folder/(label+"_"+kind+".png"))
        draws["masked_components"] = row["hidden"]
        stats[label] = draws
        paired = check["costs"][label]
        assert paired["active"] == row["live"] == row["fixed"]
        assert check["frames"][label] == run["frames"][label+"_fixed"]
        def diff(k):
            return round(draws["live"][k][0]-draws["fixed"][k][0], 5)
        mirrors[label] = dict(active=row["live"], delta_draws=diff("RHI/DrawCalls"),
                              delta_gpu_ms=diff("GPUTime"), delta_editor_ms=diff("FrameTime"),
                              paired_wall_ms={k: round(median(paired[k]), 5) for k in ("fixed", "live")},
                              delta_wall_ms=round(median(paired["live"])-median(paired["fixed"]), 4))
    return stats, mirrors


def textures(folder):
    pattern = re.compile(r"(\d+x\d+) \((\d+) KB\), (PF_\w+), [^,]+, /Game/P11/([^,]+)/Textures/([^.]+)\..+?, (\d+), (?:NO|YES)")
    groups = {}
    for log in [folder/"measure/editor.log", folder/"maps/editor.log"]:
        for match in pattern.finditer(log.read_text("utf8", errors="replace")):
            dim, kb, fmt, name, item, mips = match.groups()
            kit = next((k for k in ["p12a", "p12b", "PNG"] if "_"+k+"/" in name), "p11")
            group = groups.setdefault(kit, dict(KiB=0, chains={}))
            group["KiB"] += int(kb)
            group["chains"][item] = [fmt, dim, int(mips), int(kb)]
    assert len(groups["p11"]["chains"])==24 and len(groups["PNG"]["chains"])==3
    probe = read(folder/"maps/run.json")["maps"]
    log = (folder/"maps/editor.log").read_text("utf8", errors="replace")
    assert "Unsupported extensions: KHR_texture_basisu" in log
    assert all(f"for texture Native{k} is not supported" in log for k in ("Color", "ORM", "Normal"))
    assert len(probe["PNG.glb"]["bindings"]) == 4 and not probe["Native.glb"]["bindings"]
    return dict(samples=probe, resident=groups,
                packet_bytes=(fixtures()["p11"].parent/"review_packet.html").stat().st_size,
                chain_4096_bytes=sum(16*max(1, (4096>>mip)//4)**2 for mip in range(13)))


def reduce(folder, extra, clearance):
    measured, repeated = folder/"measure", folder/"repeat"
    run = read(measured/"run.json")
    setup = read(repeated/"run.json")
    check = read(extra/"check/run.json")
    followup = read(clearance/"clearance/run.json")
    assert inputs() == read(clearance/"clearance/inputs.json")
    assert followup["imports"] == run["imports"] and followup["engine"] == run["engine"]
    assert inputs() == read(measured/"inputs.json") == read(repeated/"inputs.json")
    assert inputs() == read(extra/"check/inputs.json")
    assert setup["engine"] == run["engine"] == check["engine"]
    assert setup["imports"] == run["imports"] == check["imports"]
    assert setup["states"] == run["states"]
    for key, frame in setup["frames"].items():
        assert frame == run["frames"][key]
        assert digest(measured/(key+".png")) == digest(repeated/(key+".png")), key
    editor = read(measured/"editor.json")
    assert not read(repeated/"editor.json")["errors"]
    geometry, cockpit = sources(editor, run["imports"])
    stats, mirrors = costs(measured, run, check)
    monitor = {}
    for group, root in [(setup, measured), (check, extra/"check"), (followup, clearance/"clearance")]:
        for key, frame in group["frames"].items():
            if not re.match(r"((raised_)?(day|night)[01]|station_[ABC])_", key):
                continue
            sample = monitor[key] = dict(camera=frame)
            if frame["seat"] == 0:
                sample["loss"] = aperture(cockpit, frame)
            if key.split("_")[-1].isdigit():
                sample["cyan_B_minus_R"] = marks(frame, root/(key+".png"))
            if key.startswith("station_") and key.endswith("1920"):
                im = rgb(root/(key+".png"))
                sample["fire_mean_red_49x19_LR"] = []
                for x in (-143, 134):
                    u, v = map(int, lens(frame)(x, -737.37, -4))
                    mean = im[v-9:v+10, u-24:u+25, 0].mean()
                    sample["fire_mean_red_49x19_LR"].append(round(float(mean), 2))
    for key in ("station_A_1920", "raised_day1_1920", "day0_limit"):
        seat = "Rear" if monitor[key]["camera"]["seat"] else "Front"
        monitor[key]["eye_gap_mm"] = {
            part.node: clearance_mm(part, monitor[key]["camera"]["eye_rfu_mm"])
            for part in cockpit.parts if part.node == "EjectionSeat_"+seat or
            (part.node == ("InstructorCanopy_Frame" if seat=="Rear" else "PilotCanopy_Frame")
             and part.material == "Blown acrylic")}
    # First runs wrote inactive zero placeholders. Dark removes emission only.
    run["states"]["dark"].update(airspeed_kt=None, rpm_left_pct=None)
    return dict(inputs=inputs(), settings=dict(engine=run["engine"], repeat_pngs=len(setup["frames"]),
                states=run["states"] | followup["states"],
                poses=setup["frames"] | check["frames"] | followup["frames"]),
                measurements=dict(geometry=geometry, seat_cost=stats, mirrors=mirrors,
                                  textures=textures(folder), monitor=monitor))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--extra", type=Path)
    parser.add_argument("--clearance", type=Path)
    args = parser.parse_args()
    result = reduce(args.run, args.extra or args.run, args.clearance or args.run)
    (args.run / "metrics.json").write_text(json.dumps(result, indent=2)+"\n")
