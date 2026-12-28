# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Build a compact owner PDF from frozen B08 UE captures. Read-only on the project."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys

from PIL import Image
from reportlab import rl_config
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from director import candidate_id
from evidence import local, require


W, H = 1120, 756
M, GAP = 34, 16
COL = (W - M * 2 - GAP) / 2
INK, TEAL, GRAY = "#142C39", "#006C67", "#49616C"


def read_image(raw):
    with Image.open(BytesIO(raw)) as source:
        require(source.format == "PNG", "Use original UE PNG captures")
        size = source.size
        source.thumbnail((1600, 1200), Image.Resampling.LANCZOS)
        data = BytesIO()
        source.convert("RGB").save(data, "JPEG", quality=87, optimize=True, subsampling=0)
        data.seek(0)
        return ImageReader(data), size


def picture(c, image, x, top, height, focus):
    """Use one JPEG twice. A PDF clip selects the same detail in each view."""
    iw, ih = image.getSize()
    cx, cy, zoom = focus
    scale = min(COL / iw, 292 / ih) * zoom
    dw, dh = iw * scale, ih * scale
    y = H - top - height
    dx = max(COL - dw, min(0, COL / 2 - cx * dw)) if dw >= COL else (COL - dw) / 2
    dy = max(height - dh, min(0, height / 2 - (1 - cy) * dh)) if dh >= height else (height - dh) / 2
    c.saveState()
    path = c.beginPath()
    path.rect(x, y, COL, height)
    c.clipPath(path, stroke=0)
    c.drawImage(image, x + dx, y + dy, dw, dh)
    c.restoreState()


def page(c, spec, pair, images, frame, index, stage, n_pass):
    def bar(x, top, w, h, color):
        c.setFillColor(HexColor(color))
        c.rect(x, H - top - h, w, h, fill=1, stroke=0)

    def label(x, top, value, size, ink=INK, font="Helvetica", right=False, limit=W-2*M):
        require(c.stringWidth(value, font, size) <= limit, f"Shorten label: {value}")
        c.setFont(font, size)
        c.setFillColor(HexColor(ink))
        (c.drawRightString if right else c.drawString)(x, H - top, value)

    bold = "Helvetica-Bold"
    count = len(spec["pairs"])
    bar(0, 0, W, H, "#F6F8F7")
    bar(0, 0, W, 56, INK)
    for i in (0, 1):
        x = M + i * 10
        c.setFillColor(HexColor("#64DDC4"))
        c.drawPath(_fin(c, x, H - 37), stroke=0, fill=1)
    label(M + 34, 35, "OCS", 18, "#FFFFFF", bold)
    bar(M + 92, 17, 1, 22, "#56747C")
    label(M + 113, 34, spec["aircraft"] + "   /   " + spec["component"], 16, "#FFFFFF", bold, limit=655)
    label(W - M, 33, f"SLICE {stage:02}    /    PASS {n_pass:02}        {index:02}  OF  {count:02}",
          13, "#D9E9E9", bold, True)
    label(M, 100, pair["title"], 31, INK, bold)
    label(M, 129, pair["caption"], 16, GRAY)
    cx, cy, zoom = pair["focus"]
    require(0 <= cx <= 1 and 0 <= cy <= 1 and zoom > 1, "Use a normalized focus and magnification > 1")
    for i, (img, caption, color) in enumerate(zip(images, ("BEFORE", "AFTER"), (INK, TEAL))):
        x = M + i * (COL + GAP)
        bar(x, 151, COL, 30, color)
        label(x + 13, 171, caption, 13, "#FFFFFF", bold)
        tag = spec.get(caption.lower() + "_label")
        if tag:
            label(x + COL - 12, 171, tag, 12, "#FFFFFF", right=True, limit=COL-110)
        picture(c, img, x, 181, 292, (0.5, 0.5, 1))
        picture(c, img, x, 519, 171, (cx, cy, zoom))
    label(M, 501, f"{zoom:g}x  DETAIL", 13, TEAL, bold, limit=110)
    bar(M + 111, 489, 1, 15, "#B0C5C6")
    label(M + 126, 501, pair["detail"], 14, INK, bold, limit=W-2*M-126)
    bar(M, 709, W - M * 2, 1, "#C6D3D6")
    label(M, 735, "UNREAL ENGINE 5.9    /    EDITOR", 11, GRAY, bold)
    if frame:
        light = {"studio": "Studio light", "raking": "Grazing light"}.get(frame["lighting"], frame["lighting"])
        label(W-M, 735, f"{light}     /     {frame['aim_distance_m']:.2f} m     /     {frame['hfov']:g}° horizontal FOV",
              13, GRAY, right=True, limit=720)
    c.showPage()


def _fin(c, x, y):
    p = c.beginPath()
    p.moveTo(x, y)
    p.lineTo(x + 7, y)
    p.lineTo(x + 16, y + 18)
    p.lineTo(x + 9, y + 18)
    p.close()
    return p


def scope_page(c, spec, scope, image, stage, n_pass):
    """Pair the whole installation with the exact decision and exclusions."""
    from reportlab.lib.utils import simpleSplit
    bold = "Helvetica-Bold"

    def bar(x, top, w, h, color):
        c.setFillColor(HexColor(color))
        c.rect(x, H-top-h, w, h, fill=1, stroke=0)

    def line(x, y, value, size, ink=INK, font="Helvetica", width=680):
        require(isinstance(value, str) and value.strip() and "\n" not in value and
                c.stringWidth(value, font, size) <= width, f"Shorten review text: {value}")
        c.setFont(font, size)
        c.setFillColor(HexColor(ink))
        c.drawString(x, H-y, value)

    bar(0, 0, W, H, "#F6F8F7")
    bar(0, 0, W, 56, INK)
    c.setFillColor(HexColor("#64DDC4"))
    for x in (M, M+10):
        c.drawPath(_fin(c, x, H-37), stroke=0, fill=1)
    line(M+34, 35, "OCS", 18, "#FFFFFF", bold)
    bar(M+92, 17, 1, 22, "#56747C")
    line(M+113, 34, spec["aircraft"]+"   /   "+spec["component"], 16, "#FFFFFF", bold, 625)
    line(810, 34, f"SLICE {stage:02}    /    PASS {n_pass:02}    /    REVIEW SCOPE", 13, "#D9E9E9", bold, 276)
    line(M, 107, scope["decision"], 30, INK, bold, W-2*M)
    line(M, 137, scope["viewing"], 16, GRAY, width=W-2*M)
    bar(M, 164, 680, 382, "#E7EDEB")
    c.drawImage(image, M, H-546, 680, 382, preserveAspectRatio=True, anchor="c")
    line(M, 583, "Grade in this review", 21, TEAL, bold)
    require(1 <= len(scope["grade"]) <= 3, "List one to three acceptance criteria")
    for i, item in enumerate(scope["grade"]):
        bar(M, 602+29*i, 5, 14, TEAL)
        line(M+17, 615+29*i, item, 15, INK, width=663)
    line(742, 185, "What comes later", 21, INK, bold, 344)
    y = 222
    require(1 <= len(scope["defer"]) <= 4, "State each exclusion and why")
    for item in scope["defer"]:
        line(742, y, item["subject"], 16, TEAL, bold, 344)
        why = item["reason"].strip()
        require(why, "Explain each omission")
        for text in simpleSplit(why, "Helvetica", 15, 342):
            y += 21
            line(742, y+3, text, 15, INK, width=344)
        y += 39
    require(y <= 731, "Shorten exclusion explanations")
    bar(M, 709, W-2*M, 1, "#C6D3D6")
    line(M, 735, "UNREAL ENGINE 5.9    /    EDITOR", 11, GRAY, bold)
    line(742, 735, f"{len(spec['pairs'])} MATCHED COMPARISONS     /     {spec['candidate_id'][:12]}", 11, GRAY, bold, 344)
    c.showPage()


def build(task, spec):
    doc = json.loads((task / "exterior_project.json").read_bytes())
    index, sl = next((i, s) for i, s in enumerate(doc["slices"], 1) if s["slice_id"] == spec["slice_id"])
    require(sl["status"] in ("awaiting_owner_approval", "approved"), "Use a reviewed candidate")
    art = sl["artifacts"]
    require(spec["pairs"], "No comparisons supplied")
    require(spec["candidate_id"] == candidate_id(sl), "Candidate changed. Check the current review.")

    def frozen(name):
        data = local(task, name).read_bytes()
        require(sha256(data).hexdigest() == art["candidate_sha256"].get(name), f"Unfrozen or changed file: {name}")
        return data

    frames = json.loads(frozen(spec["inspection"]))["frames"] if spec.get("inspection") else None
    dest = BytesIO()
    rl_config.useA85 = False
    c = Canvas(dest, pagesize=(W, H), invariant=True, pageCompression=1)
    c.setAuthor("OpenCombatSim")
    c.setSubject("Exterior review " + candidate_id(sl))
    c.setTitle(f"{spec['aircraft']} - {spec['component']} - Before and after")
    scope = spec.get("scope")
    require(scope or not sl.get("director_meta", {}).get("rebuild"), "Include the rebuild approval scope")
    if scope:
        shot = scope["view"]
        require(frames and shot in art["ue_captures"] and shot not in {p["before"] for p in spec["pairs"]},
                "Use a registered current UE view for the review scope")
        frame = frames[Path(shot).stem]
        require(frame["sha256"] == art["candidate_sha256"][shot] and
                frame.get("subject") not in ("original", "before", "baseline") and
                frame.get("glb_sha256") in {v for k, v in art["candidate_sha256"].items() if k.endswith(".glb")},
                "Scope view does not match the reviewed aircraft")
        scope_page(c, spec, scope, read_image(frozen(shot))[0], index, sl["execution_limits"]["completed_passes"])
    for number, pair in enumerate(spec["pairs"], 1):
        paths = [pair["before"], pair["after"]]
        require(paths[0] != paths[1] and all(p in art["ue_captures"] for p in paths), "Choose two frozen UE views")
        require(art["candidate_sha256"][paths[0]] != art["candidate_sha256"][paths[1]], "Identical source captures")
        views = [read_image(frozen(p)) for p in paths]
        require(views[0][1] == views[1][1], "Mismatched capture size")
        frame = None
        if frames is not None:
            a, b = [frames[Path(p).stem] for p in paths]
            for item, path in zip((a, b), paths):
                require(item["sha256"] == art["candidate_sha256"][path], "Frame digest mismatch")
            if "subject" in a and "subject" in b:
                require((a["subject"], b["subject"]) != ("refined", "original"), "Swapped before and after")
            for key in ("eye_cm", "aim_cm", "hfov", "resolution", "pose", "lighting"):
                require(a[key] == b[key], f"Mismatched {key} on page {number}")
            frame = b
        page(c, spec, pair, [v[0] for v in views], frame, number, index,
             sl["execution_limits"]["completed_passes"])
    c.save()
    return dest.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, help="Main assets checkout, if outside the repository")
    parser.add_argument("--task", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True, help="Comparison JSON or - for stdin")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    spec = json.loads(sys.stdin.buffer.read() if str(args.data) == "-" else args.data.read_bytes())
    require(args.out.suffix.lower() == ".pdf", "Choose a new PDF path")
    payload = build(args.task.resolve(), spec)
    with args.out.open("xb") as dest:
        dest.write(payload)
    print(f"{len(spec['pairs'])} pages, {len(payload)} bytes, SHA-256 {sha256(payload).hexdigest()}")
