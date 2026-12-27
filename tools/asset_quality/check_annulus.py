# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Find radial steps or thin lines in the interior of an unbroken optical ring.

For a registered near-normal view only. A highlight, printed mark or strut
can be radial too. These are inspection leads, never an acceptance test.
"""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import numpy as np
from PIL import Image


def inspect_ring(luma, center, radii, limits, min_span=1.0):
    """Screen-space coordinates. Radius interval [inner, outer) excludes both rims."""
    if luma.ndim != 2 or len(center) != 2 or len(radii) != 2 or len(limits) != 2:
        raise ValueError("Expected one luma image, a center, two radii and two limits")
    if (not np.isfinite([*center, *radii, *limits, min_span]).all()
            or not 0 < min(limits) <= max(limits) <= 255 or not 0 < min_span <= 255):
        raise ValueError("Invalid registration or display limits")
    x, y = center
    inner, outer = radii
    h, w = luma.shape
    if (not 8 <= inner <= outer-10 or outer+2 > min(x, y, w-1-x, h-1-y)
            or inner != int(inner) or outer != int(outer)):
        raise ValueError("Choose a complete annulus inside the frame")
    field = luma[int(y-outer-2):int(y+outer+3), int(x-outer-2):int(x+outer+3)]
    if not np.isfinite(field).all() or not 0 <= field.min() <= field.max() <= 255:
        raise ValueError("Need 8-bit display luma")
    r = np.arange(inner, outer)[:, None]
    # At least two rays per pixel at the outside of the registered band.
    angles = np.linspace(-180, 180, max(2880, int(np.ceil(4*np.pi*outer))), endpoint=False)
    rows = []
    for start in range(0, len(angles), 256):
        a = np.radians(angles[start:start+256])
        u, v = np.cos(a), np.sin(a)

        def sample(offset):
            px, py = x + r*u - offset*v, y + r*v + offset*u
            i, j = px.astype(int), py.astype(int)
            fx, fy = px-i, py-j
            return ((luma[j, i]*(1-fx)+luma[j, i+1]*fx)*(1-fy)
                    + (luma[j+1, i]*(1-fx)+luma[j+1, i+1]*fx)*fy)

        left, mid, right = sample(-1.25), sample(0), sample(1.25)
        # A signed median suppresses sparse flecks and changing gradients.
        rows.append(np.median(np.stack((right-left, (right+left)*.5-mid)), axis=1))
    step, line = np.abs(np.concatenate(rows, axis=1))

    def peak(signal, limit):
        i = int(signal.argmax())
        p99 = float(np.percentile(signal, 99))
        return dict(max_luma=round(float(signal[i]), 4), clockwise_from_right_deg=round(float(angles[i]), 3),
                    p99=round(p99, 4), flag=bool(signal[i] >= limit))

    # On the known missing-reflector control the same rays see only wing skin.
    # Check that the band has enough signal before interpreting its gradients.
    yy, xx = np.ogrid[int(y-outer):int(y+outer)+1, int(x-outer):int(x+outer)+1]
    radius = np.hypot(xx-x, yy-y)
    band = luma[yy, xx][(radius >= inner) & (radius < outer)]
    span = float(np.ptp(np.percentile(band, [5, 95])))
    edges, lines = peak(step, limits[0]), peak(line, limits[1])
    weak = span < min_span
    return dict(step=edges, line=lines, span_luma=round(span, 4), min_span_luma=min_span,
                inconclusive="Check framing, lighting and presence" if weak else None,
                flag=weak or edges["flag"] or lines["flag"])


def measure(file, center, radii, limits, min_span=1.0):
    raw = file.read_bytes()
    with Image.open(BytesIO(raw)) as im:
        if im.format != "PNG" or im.mode not in {"RGB", "RGBA"}:
            raise ValueError("Supply an original RGB or RGBA Unreal PNG")
        if im.mode == "RGBA" and im.getchannel("A").getextrema() != (255, 255):
            raise ValueError("Use an opaque frame")
        luma = np.asarray(im.convert("RGB"), float) @ [.2126, .7152, .0722]
    return dict(frame=file.name, sha256=sha256(raw).hexdigest(), resolution=[luma.shape[1], luma.shape[0]],
                center_px=center, radii_px=radii, limits_luma=limits,
                **inspect_ring(luma, center, radii, limits, min_span))


def inspect_registered(folder, file, index, model_sha256):
    """Bind optional probes to frozen UE frames, including their actual camera records."""
    raw = file.read_bytes()
    reg = json.loads(raw)
    entries = reg["rings"]
    if (reg["schema"] != "ocs.annulus.v1" or not isinstance(entries, list) or not entries
            or type(reg["expected_checks"]) is not int or reg["expected_checks"] != len(entries)):
        raise ValueError("Check ring inventory")
    hashes = index["sha256"]

    def bound(name):
        f = (folder/name).resolve(strict=True)
        if not f.is_relative_to(folder) or not f.is_file() or name not in hashes:
            raise ValueError(f"Unregistered ring evidence {name}")
        return f

    record = reg["camera_register"]
    captures = bound(record).read_bytes()
    if sha256(captures).hexdigest() != hashes[record]:
        raise ValueError("Camera record changed during inspection")
    frames = json.loads(captures)["frames"]
    checked, names = [], set()
    for row in entries:
        name, frame, camera = row["name"], row["capture"], row["camera"]
        if not isinstance(name, str) or not name.strip() or name in names:
            raise ValueError("Missing or repeated ring name")
        names.add(name)
        if frame not in index["ue_captures"]:
            raise ValueError(f"Ring image outside capture list {name}")
        desc = frames[Path(frame).stem]
        if (desc["sha256"] != hashes[frame] or desc["glb_sha256"] != model_sha256
                or set(camera) != {"eye_cm", "aim_cm", "resolution", "hfov", "pose", "lighting", "surface"}
                or any(desc[k] != v for k, v in camera.items())):
            raise ValueError(f"Recheck ring camera or model for {name}")
        m = measure(bound(frame), row["center_px"], row["radii_px"], row["limits_luma"], row["min_span_luma"])
        if m["resolution"] != camera["resolution"] or m["sha256"] != hashes[frame]:
            raise ValueError(f"Changed frame or image dimensions for {name}")
        checked.append(dict(name=name, capture=frame, **m))
    return dict(glb_sha256=model_sha256, register_sha256=sha256(raw).hexdigest(),
                tested=len(checked), flags=sum(r["flag"] for r in checked), checks=checked)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frames", nargs="+", type=Path)
    parser.add_argument("--center", nargs=2, type=float, metavar=("X", "Y"), required=True)
    parser.add_argument("--radii", nargs=2, type=int, metavar=("INNER", "OUTER"), required=True)
    parser.add_argument("--limits", nargs=2, type=float, metavar=("STEP", "LINE"), required=True)
    parser.add_argument("--min-span", type=float, required=True, help="Required P95 minus P5 luma in this band")
    args = parser.parse_args()
    try:
        result = [measure(file, args.center, args.radii, args.limits, args.min_span) for file in args.frames]
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))
    raise SystemExit(int(any(row["flag"] for row in result)))
