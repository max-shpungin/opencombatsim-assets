"""Offline paired controls for reference checks in locked packets, GLBs and UE evidence.

SPDX-License-Identifier: LGPL-3.0-only
Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""

import base64
import hashlib
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest

from PIL import Image, ImageDraw, PngImagePlugin

import finish_task as gate
import reference_scan


def encoded(image, fmt="PNG", **options):
    stream = io.BytesIO()
    image.save(stream, format=fmt, **options)
    return stream.getvalue()


def fixture():
    # Deterministic multi-scale content without any third-party imagery.
    im = Image.new("RGB", (640, 480), (28, 40, 75))
    draw = ImageDraw.Draw(im)
    for i in range(25):
        x, y = 23 * i, (i * 73) % 386
        draw.ellipse((x, y, x + i * 4 + 35, y + 81),
                     fill=(55 + i * 8, 244 - i * 8, 240 - i * 7))
    draw.polygon([(200, 30), (70, 240), (600, 395), (450, 100)], fill="#b95321")
    draw.polygon([(40, 420), (250, 230), (180, 435)], fill="#cccccc")
    return im


def make_glb(png):
    meta = json.dumps(dict(asset=dict(version="2.0"), images=[dict(bufferView=0)],
                           bufferViews=[dict(buffer=0, byteLength=len(png))])).encode()
    meta += b" " * (-len(meta) % 4)
    data = png + b"\0" * (-len(png) % 4)
    return (struct.pack("<4sIIII", b"glTF", 2, 28 + len(meta) + len(data), len(meta), 0x4E4F534A)
            + meta + struct.pack("<II", len(data), 0x004E4942) + data)


class ReferenceScan(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name).resolve()
        self.root = self.repo / "deliverable"
        self.root.mkdir()
        self.vault = self.repo / "reference_docs/visual_refs"
        self.study = self.vault / "owner_study/test"
        self.study.mkdir(parents=True)
        self.im = fixture()
        self.path = self.study / "source.png"
        self.im.save(self.path)

    def audit(self):
        return gate.audit_zero_reference_photo_leak(self.repo, self.root)

    def test_exact_marker_and_duplicate_labels(self):
        (self.root / "copy.png").write_bytes(self.path.read_bytes())
        (self.root / "again.png").write_bytes(self.path.read_bytes())
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text("OCS_REF_COMPARISON_SHEET", "1")
        Image.new("L", (80, 80)).save(self.root / "tag.png", pnginfo=metadata)
        result = self.audit()
        self.assertEqual(len(result), 3)
        self.assertEqual(sum("verbatim" in s for s in result), 2)
        self.assertTrue(any("OCS_REF_COMPARISON_SHEET" in s for s in result))

    def test_reencoded_in_glb_and_html_and_rescaled(self):
        self.im.resize((250, 285)).save(self.root / "scaled.png")
        jpg = encoded(self.im.resize((300, 240)), "JPEG", quality=42)
        uri = base64.b64encode(jpg).decode("ascii")
        (self.root / "packet.html").write_text(f'<img src="data:image/jpeg;base64,{uri}">')
        (self.root / "instrument.glb").write_bytes(make_glb(jpg))
        result = self.audit()
        self.assertEqual(len(result), 3, result)
        self.assertTrue(all("perceptually" in s for s in result))
        for name in ("#image[0", "#data_uri[0]", "scaled.png"):
            self.assertTrue(any(name in s for s in result))

    def test_recompressed_sheet_tiles_and_letterbox(self):
        for cols in (2, 4):
            sheet = Image.new("RGB", (1280, 720), "black")
            w = 1280 // cols
            sheet.paste(self.im.resize((w, 360)), (w, 360))
            sheet.save(self.root / f"tile{cols}.jpg", quality=65)
        framed = Image.new("RGB", (1280, 720), "black")
        framed.paste(self.im.resize((256, 240)), (352, 425))
        framed.save(self.root / "framed.png")
        result = self.audit()
        for tag in ("grid_2x2", "grid_4x2", "tile_unboxed_4x2"):
            self.assertTrue(any(tag in s for s in result), result)

    def test_same_horizontal_profile_unrelated_vertical_structure(self):
        # Identical horizontal gradients in every row, orthogonal vertical detail.
        def strips(vertical):
            image = Image.new("L", (288, 256))
            image.putdata([110 + (x % 72) // 2 + vertical[y // 32]
                           for y in range(256) for x in range(288)])
            return image
        a = strips([60, 60, 60, 60, -60, -60, -60, -60])
        b = strips([60, -60, 60, -60, 60, -60, 60, -60])
        ah, std = gate.compute_dhash_and_luma_std(a)
        self.assertTrue(gate._is_informative_dhash(ah, std))
        self.assertEqual(ah, gate.compute_dhash_and_luma_std(b)[0])
        a.save(self.path)
        b.save(self.root / "panel.png")
        self.assertEqual(self.audit(), [])
        a.resize((144, 128)).save(self.root / "leak.png")
        self.assertIn("leak.png", self.audit()[0])

    def test_shared_horizontal_lighting_is_not_independent_corroboration(self):
        # Same bright side strips. One surface is shaded, the other checkered.
        source = Image.new("L", (256, 256))
        panel = source.copy()
        profile = [135 if x < 80 or x > 208 else 0 for x in range(256)]
        source.putdata([30 + base + (y // 32) * 4 for y in range(256) for base in profile])
        panel.putdata([70 + base + (40 if (x // 16 + y // 16) % 2 else -40)
                       for y in range(256) for x, base in enumerate(profile)])
        h1, h2 = [int(gate.compute_dhash_and_luma_std(im)[0], 16) for im in (source, panel)]
        self.assertLessEqual((h1 ^ h2).bit_count(), 4)
        a, b = map(reference_scan.sample, (source, panel))
        self.assertGreater(reference_scan._correlation(a, b), 0.85)
        source.save(self.path)
        panel.save(self.root / "unrelated.png")
        source.resize((192, 192)).save(self.root / "copy.jpg", quality=63)
        result = self.audit()
        self.assertEqual(len(result), 1, result)
        self.assertIn("copy.jpg", result[0])

    def test_locked_photo_and_missing_or_modified_source(self):
        path = self.vault / "locked.png"
        self.path.rename(path)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        dh, std = gate.compute_dhash_and_luma_std(self.im)
        entry = dict(source_id="test", sha256=digest, local_rel_path="locked.png",
                     source_kind="photo", dhash_hex=dh, luma_std=std)
        (self.vault / "MANIFEST.json").write_text(json.dumps(dict(sources=[entry])))
        self.im.resize((330, 210)).save(self.root / "picture.png")
        self.assertIn("perceptually", self.audit()[0])
        Image.new("L", self.im.size).save(path)
        self.assertIn("perceptually", self.audit()[0])
        path.unlink()
        self.assertIn("perceptually", self.audit()[0])

    def test_uncertain_match_and_extended_radius(self):
        sample = reference_scan.sample(self.im)
        self.assertTrue(reference_scan.confirm(sample, None, near_hash=True))
        self.assertTrue(reference_scan.confirm(sample, bytes(len(sample)), near_hash=True))
        self.assertTrue(reference_scan.confirm(sample, sample, near_hash=False))
        dh, _ = gate.compute_dhash_and_luma_std(self.im)
        photos = [("nearby", int(dh, 16) ^ 31, sample)]
        result = gate._scan_reference_blob("", encoded(self.im), ({}, photos))
        self.assertIn("distance=5", result)

    def test_parallel_matches_serial_and_bad_data_blocks_delivery(self):
        blobs = [(str(i), encoded(Image.new("L", (8, 8), i))) for i in range(18)]
        blobs += [("leak1", self.path.read_bytes()), ("leak2", self.path.read_bytes())]
        refs = ({hashlib.sha256(self.path.read_bytes()).hexdigest(): "fixture"}, [])
        def scan(n):
            return list(reference_scan.scan_unique(blobs, gate._scan_reference_blob, refs, workers=n))
        self.assertEqual([label for label, _ in scan(2)], ["leak1", "leak2"])
        self.assertEqual(scan(1), scan(2))
        (self.root / "corrupt.png").write_bytes(b"corrupt")
        self.assertIn("could not complete", self.audit()[0])


if __name__ == "__main__":
    unittest.main()
