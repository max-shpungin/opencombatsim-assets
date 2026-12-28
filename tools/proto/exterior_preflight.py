# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Construction checks for the exported LOD0, before an exterior goes to review."""
import argparse
import json
import math
from pathlib import Path, PurePosixPath
import subprocess
import tempfile
import tomllib

from exterior_review import TIERS, frozen, require


# Dedicated targets supplement the broad spectator walk. A target is the
# primary UE camera's aim, in cm in a consistent, stationary aircraft frame.
COMMON = ("sensors", "fairings", "gear_bay", "gear_doors", "gear_lines", "nose_gear",
          "main_gear", "wheel_hubs", "pylons", "markings")
FIXED = ("wing_hinges", "stabilizers", "tail_hinges")
ROTARY = ("rotor_hub", "anti_torque")
MIG = ("muzzle", "speed_brakes", "side_probe", "intake_deflector", "aft_body", "fin_tip")
HARD = {"coplanar_overlap", "duplicate"}
RISKS = {"open_edge", "smoothed_fold", "shallow_crossing"}


def primary(root, hashes, manifest=None):
    if manifest is None:
        candidates = [p for p in hashes if p.endswith(".toml") and
                      "primary_file" in tomllib.loads(frozen(root, p, hashes).read_text(encoding="utf-8"))]
        if len(candidates) == 1:
            manifest = candidates[0]
    if manifest:
        spec = tomllib.loads(frozen(root, manifest, hashes).read_text(encoding="utf-8"))
        return str(PurePosixPath(manifest).parent / spec["primary_file"])
    models = [p for p in hashes if p.lower().endswith(".glb")]
    require(len(models) == 1, "Submit the LOD0 with its manifest for multi-GLB review")
    return models[0]


def vector(values):
    require(isinstance(values, list) and len(values) == 3 and
            all(type(x) in (int, float) and math.isfinite(x) for x in values), "Invalid UE eye or aim")
    return values


def direction(eye, aim):
    dist = math.dist(eye, aim)
    require(dist > 0, "Zero camera distance")
    return [(b-a)/dist for a, b in zip(eye, aim)]


def angle(a, b):
    return math.degrees(math.acos(max(-1., min(1., sum(x*y for x, y in zip(a, b))))))


def check_pair(name, a, b):
    target = vector(a["aim_cm"])
    eye, other = vector(a["eye_cm"]), vector(b["eye_cm"])
    dist = math.dist(eye, target) / 100
    for frame in (a, b):
        require(0 < frame["hfov"] < 180 and min(frame["resolution"]) > 0, f"{name}: bad lens")
    density = a["resolution"][0] / (2 * dist * math.tan(math.radians(a["hfov"]/2))) if dist else 0
    require(dist <= 2.0 and density >= 800, f"{name}: need a close LOD0 view within 2 m and at least 800 px/m")
    primary, reverse = direction(eye, target), direction(other, target)
    require(angle(primary, reverse) >= 20, f"{name}: second sightline is too similar")
    w, h = b["resolution"]
    half = math.atan(math.tan(math.radians(b["hfov"]/2))*min(1., h/w))
    require(angle(reverse, direction(other, vector(b["aim_cm"]))) <= math.degrees(half)*.9,
            f"{name}: target outside the second view's central field")


def in_frame(frame, point, *, close=False):
    """Project a parked glTF witness into an aircraft-relative UE camera."""
    x, y, z = point
    ray = [p - e for p, e in zip((-100*z, 100*x, 100*y), frame["eye_cm"])]
    if close:
        distance = math.hypot(*ray)
        # A distant part behind the target can share its image coordinates.
        if distance > 200 or frame["resolution"][0] < 16*distance*math.tan(math.radians(frame["hfov"]/2)):
            return False
    forward = direction(frame["eye_cm"], frame["aim_cm"])
    fx, fy, _ = forward
    length = math.hypot(fx, fy)
    # The editor camera has zero roll. Vertical shots default to zero yaw.
    right = [-fy/length, fx/length, 0] if length else [0, 1, 0]
    up = [forward[1]*right[2] - forward[2]*right[1],
          forward[2]*right[0] - forward[0]*right[2],
          forward[0]*right[1] - forward[1]*right[0]]
    def dot(axis):
        return sum(a*b for a, b in zip(ray, axis))
    depth = dot(forward)
    width, height = frame["resolution"]
    extent = .95 * depth * math.tan(math.radians(frame["hfov"]/2))
    return depth > 0 and abs(dot(right)) <= extent and abs(dot(up)) <= extent * height / width


def verify_scan(report, digest):
    require(report["version"] == 1 and report["glb_sha256"] == digest and report["opaque_triangles"] > 0,
            "Stale or empty exterior contact scan")
    hits = report["hits"]
    require(isinstance(hits, dict) and hits.keys() <= HARD | RISKS, "Unknown contact findings")
    failures = {k: len(hits[k]) for k in HARD if hits.get(k)}
    require(not failures, f"Exposed coincident opaque faces {failures}. Fix before inspection.")
    groups = {}
    for kind, rows in hits.items():
        require(isinstance(rows, list), "Invalid scan results")
        for row in rows:
            groups.setdefault((kind, row["face"][0]), []).append(vector(row["point_m"]))
    return groups


def rescan(model, report, details):
    # Run the current scanner on the actual candidate. Never rely on a
    # self-declared empty hit list in place of a geometry check.
    script = Path(__file__).with_name("scan_exterior_contacts.py")
    with tempfile.TemporaryDirectory() as scratch:
        path = Path(scratch) / "check.json"
        run = subprocess.run(["blender", "-b", "--factory-startup", "--python-exit-code", "1",
                              "-P", str(script), "--", str(model.resolve()), "--out", str(path),
                              "--details", str(details.resolve())],
                             capture_output=True, text=True, errors="replace")
        require(run.returncode == 0, "LOD0 contact check failed. " + (run.stdout + run.stderr)[-800:])
        require(json.loads(path.read_bytes()) == report, "LOD0 scan differs. Regenerate the contact report.")


def check_details(root, details, groups, tier, mig21, digest, shots, hashes, before, coverage):
    from PIL import Image

    frames, targets = details["frames"], details["targets"]
    by_hash = {hashes[p]: p for p in shots if p not in before and not any(
        word in PurePosixPath(p).stem.lower() for word in ("original", "baseline", "before"))}
    seen = {}
    def view(key):
        if key not in seen:
            frame = frames[key]
            require(frame["level"] == 0 and frame["glb_sha256"] == digest and frame["sha256"] in by_hash,
                    f"{key}: need a current registered LOD0 capture")
            name = by_hash[frame["sha256"]]
            with Image.open(frozen(root, name, hashes)) as image:
                require(image.format == "PNG" and list(image.size) == frame["resolution"],
                        f"{name}: wrong format or resolution")
                require(image.convert("RGB").getcolors(1) is None, f"{name}: blank capture")
            seen[key] = (name, frame)
        return seen[key]

    required = COMMON + (ROTARY if tier == "fleet_rotorcraft" else FIXED) + (MIG if mig21 else ())
    used = set()
    for area in required:
        target = targets.get(area)
        require(isinstance(target, dict), f"Missing close construction target: {area}")
        absent = target.get("not_fitted")
        if absent:
            from exterior_review import OPTIONAL
            require(area in OPTIONAL and not mig21 and isinstance(absent, str) and absent.strip(),
                    f"{area}: cannot omit close view")
        if coverage is not None:
            require(bool(absent) == (coverage[area]["status"] == "not_fitted"), f"{area}: inconsistent fit")
        if absent:
            continue
        first, a = view(target["capture"])
        second, b = view(target["crosscheck"])
        require(first != second and a["pose"] == b["pose"] and a["pose"], f"{area}: need matched pose")
        require(first not in used, f"{area}: reused primary detail crop")
        used.add(first)
        check_pair(area, a, b)
        if coverage is not None:
            require((coverage[area]["capture"], coverage[area]["crosscheck"]) == (first, second),
                    f"{area}: review did not assess the registered close pair")
    # Require a specific investigation per observed risk and mesh. This is
    # not an override for duplicate or coincident outward-facing surfaces.
    recorded = set()
    notes = set()
    for row in details["investigations"]:
        key = row["kind"], row["part"]
        reason = row["construction"].strip().casefold()
        require(reason and reason not in notes and key not in recorded and row["status"] == "intentional",
                f"{key}: unresolved or repeated construction explanation")
        a, b = view(row["capture"]), view(row["crosscheck"])
        require(a[0] != b[0] and a[1]["pose"] == b[1]["pose"], f"{key}: need two current angles")
        check_pair(str(key), a[1], b[1])
        require(key in groups, f"{key}: stale contact investigation")
        require(any(in_frame(a[1], p, close=True) and in_frame(b[1], p) for p in groups[key]),
                f"{key}: both views must frame the same measured contact location")
        notes.add(reason)
        recorded.add(key)
    require(set(groups) == recorded, f"Missing or stale contact investigations: {sorted(set(groups) ^ recorded)}")
    lettering = details["lettering"]
    if isinstance(lettering, dict):
        require(not mig21 and str(lettering.get("not_fitted") or "").strip(), "Explain absence of service text")
    else:
        require(isinstance(lettering, list) and lettering, "Missing lettering inventory")
        textures = {digest: p for p, digest in hashes.items() if p.lower().endswith(".ktx2")}
        for item in lettering:
            # Count independent rows before any upscaling.
            require(item["legend"].strip() and item["texture_sha256"] in textures
                    and type(item["native_rows"]) is int and item["native_rows"] >= 16,
                    "Insufficient native lettering detail or missing texture")
            frozen(root, textures[item["texture_sha256"]], hashes)


def check_preflight(root, model, tier, shots, hashes, *, mig21=False, before=(), coverage=None, rerun=False):
    path = frozen(root, model, hashes)
    digest = hashes[model]
    def sidecar(tag):
        name = str(PurePosixPath(model).with_suffix("." + tag + ".json"))
        return frozen(root, name, hashes)

    report = json.loads(sidecar("contacts").read_bytes())
    groups = verify_scan(report, digest)
    details = sidecar("details")
    check_details(root, json.loads(details.read_bytes()), groups, tier, mig21, digest, shots, hashes, before, coverage)
    if rerun:
        rescan(path, report, details)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", type=Path, required=True)
    parser.add_argument("--tier", choices=sorted(TIERS), required=True)
    parser.add_argument("--lod0", required=True, help="GLB path relative to the task")
    parser.add_argument("--register", type=Path, required=True, help="JSON containing ue_captures and sha256")
    parser.add_argument("--mig21", action="store_true")
    args = parser.parse_args()
    try:
        register = json.loads(args.register.read_bytes())
        check_preflight(args.task, args.lod0, args.tier, register["ue_captures"], register["sha256"],
                        mig21=args.mig21, rerun=True)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print("Export and detail evidence checked. Independent inspection is still required.")
