# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Disposable close-view and construction regression fixtures."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from PIL import Image

import exterior_preflight as pre
from inspect_exterior_geometry import tapered_spans


def detail_fixture(root, model, shots, hashes, tier="fleet_airframe", mig21=False):
    """Metadata-only fixtures for workflow tests. Geometry is exercised separately in Blender."""
    stem = Path(model).with_suffix("")
    digest = hashlib.sha256((root / model).read_bytes()).hexdigest()
    detail = dict(frames={}, targets={}, investigations=[], lettering=[])
    generated = []

    def put(name, content):
        (root / name).write_bytes(content)
        hashes[name] = hashlib.sha256(content).hexdigest()
        generated.append(name)

    tex = stem.as_posix()+".ktx2"
    put(tex, b"simulated atlas")
    detail["lettering"].append(dict(legend="Danger", native_rows=24, texture_sha256=hashes[tex]))
    areas = pre.COMMON + (pre.ROTARY if tier == "fleet_rotorcraft" else pre.FIXED) + (pre.MIG if mig21 else ())
    for index, area in enumerate(areas):
        key = stem.name + "_" + area
        detail["targets"][area] = dict(capture=key, crosscheck=key+"_back")
        for j, suffix in enumerate(("", "_back")):
            name = (stem.parent / "evidence" / (key+suffix+".png")).as_posix()
            path = root / name
            path.parent.mkdir(exist_ok=True)
            im = Image.new("RGB", (320, 180), (index*8, j*128, int(digest[:2], 16)))
            im.putpixel((1, 1), (0, 100, index))
            im.save(path)
            if name not in shots:
                shots.append(name)
            hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
            detail["frames"][key+suffix] = dict(eye_cm=[150, 0, 0] if not j else [0, 150, 0],
                aim_cm=[0, 0, 0], hfov=12, resolution=[320, 180], pose="static",
                level=0, sha256=hashes[name], glb_sha256=digest)
    put(stem.as_posix()+".contacts.json", json.dumps(dict(version=1, glb_sha256=digest,
                                                         opaque_triangles=100, hits={})).encode())
    put(stem.as_posix()+".details.json", json.dumps(detail).encode())
    return generated, detail


def cite_details(rows, details, prefix=""):
    for name, item in details["targets"].items():
        for field in ("capture", "crosscheck"):
            rows[name][field] = prefix+"evidence/"+item[field]+".png"


class TestPreflight(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.shots = []
        self.path = self.root / "air.glb"
        self.path.write_bytes(b"fixture")
        self.digest = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.hashes = {"air.glb": self.digest}
        _, self.details = detail_fixture(self.root, "air.glb", self.shots, self.hashes, mig21=True)

    def check(self, groups=None):
        pre.check_details(self.root, self.details, groups or {}, "fleet_airframe", True,
                          self.digest, self.shots, self.hashes, (), None)

    def test_registration(self):
        pre.check_preflight(self.root, "air.glb", "fleet_airframe", self.shots, self.hashes, mig21=True)
        self.path.write_bytes(b"another mesh")
        with self.assertRaisesRegex(ValueError, "Stale"):
            pre.check_preflight(self.root, "air.glb", "fleet_airframe", self.shots, self.hashes, mig21=True)
        self.hashes["air.glb"] = hashlib.sha256(self.path.read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError, "Stale"):
            pre.check_preflight(self.root, "air.glb", "fleet_airframe", self.shots, self.hashes, mig21=True)

    def test_close_views_and_text(self):
        self.check()
        frames = self.details["frames"]
        for which, field, value in [
            ("muzzle", "glb_sha256", "a"*64), ("nose_gear", "level", 1),
            ("tail_hinges", "eye_cm", [340, 0, 0]), ("pylons", "hfov", 90),
            ("wheel_hubs_back", "eye_cm", [150, 10, 0]), ("side_probe_back", "aim_cm", [90, 20, 0]),
            ("main_gear", "resolution", [4096, 2160]), ("gear_lines_back", "pose", "other")]:
            with self.subTest(which=which):
                which = "air_" + which
                original = frames[which][field]
                frames[which][field] = value
                with self.assertRaises(ValueError):
                    self.check()
                frames[which][field] = original
        self.details["lettering"][0]["native_rows"] = 7
        with self.assertRaisesRegex(ValueError, "native lettering"):
            self.check()

    def test_long_reflective_taper_with_continuous_normals(self):
        # The first intake cone had two chords 23 times apart in width.
        # Test even with split UV vertices and a smooth shared diagonal.
        def strip(widths):
            points, normals = [], []
            for j, (a, b) in enumerate(zip(widths, widths[1:])):
                quad = [(0, a, j), (.1*a, a, j), (.1*b, b, j+1), (0, b, j+1)]
                for k in (0, 1, 2, 0, 2, 3):
                    points.append(quad[k])
                    normals.append((.1 if k in (1, 2) else 0, 1, -.25))
            return list(tapered_spans(points, range(len(points)), normals, .06))

        hits = strip([.01, .23])
        self.assertEqual(len(hits), 1)
        self.assertAlmostEqual(hits[0][0], 23.)
        self.assertFalse(strip([.01, .03, .09, .23]))
        self.assertFalse(strip([.11, .11]))

    def test_intersections(self):
        scan = dict(version=1, glb_sha256=self.digest, opaque_triangles=6,
                    hits={"coplanar_overlap": [dict(point_m=[0, 0, 0])]})
        with self.assertRaisesRegex(ValueError, "coincident"):
            pre.verify_scan(scan, self.digest)
        scan["hits"] = {"smoothed_fold": [dict(point_m=[0, 0, 0], face=["rim", 0, 1, 2])]}
        groups = pre.verify_scan(scan, self.digest)
        with self.assertRaisesRegex(ValueError, "investigations"):
            self.check(groups)
        self.details["investigations"].append(dict(kind="smoothed_fold", part="rim",
                status="intentional", construction="Study 3 shows a rounded lip",
                **self.details["targets"]["muzzle"]))
        self.check(groups)
        # Two valid cameras looking at an unrelated region are insufficient.
        # Each view below can see one point but the views share neither.
        groups["smoothed_fold", "rim"] = [[0, 0, -.5], [.5, 0, 0]]
        with self.assertRaisesRegex(ValueError, "same measured contact"):
            self.check(groups)
        # The aircraft nose is along glTF -Z and UE +X.
        frames = self.details["frames"]
        for key in self.details["targets"]["muzzle"].values():
            frames[key]["aim_cm"][0] += 50
            frames[key]["eye_cm"][0] += 50
        self.check(groups)
        self.assertFalse(pre.in_frame(frames["air_muzzle"], [0, 0, -3]))
        self.assertFalse(pre.in_frame(frames["air_muzzle_back"], [0, .14, -.5]))
        self.assertTrue(pre.in_frame(frames["air_muzzle"], [0, 0, 3]))
        self.assertFalse(pre.in_frame(frames["air_muzzle"], [0, 0, 3], close=True))

    @unittest.skipUnless(shutil.which("blender"), "Blender required for actual geometry tests")
    def test_triangle_scanner(self):
        # Include split vertices, hard edges, overlap and a clean adjacent pair.
        code = r"""
import sys
sys.path.insert(0, sys.argv[-1])
import scan_exterior_contacts as s
import numpy as np
def run(a,b,smooth=False):
    xyz=np.array(a+b,dtype=float)
    faces=np.array([[0,1,2],[3,4,5]])
    norm=np.cross(xyz[faces[:,1]]-xyz[faces[:,0]],xyz[faces[:,2]]-xyz[faces[:,0]])
    norm=norm/np.linalg.norm(norm,axis=1)[:,None]
    if smooth:norm[:]=[0.,0.,1.]
    return s.inspect(xyz,faces,np.repeat(norm,3,axis=0),[('one',0,0,0),('two',1,0,0)])
a=[(0,0,0),(1,0,0),(0,1,0)]
assert "duplicate" in run(a,a)
assert "coplanar_overlap" in run(a,[(.2,.1,0),(1,.1,0),(.2,1,0)])
assert "coplanar_overlap" not in run(a,[(1,0,0),(1,1,0),(0,1,0)])
assert "shallow_crossing" in run(a,[(.2,.1,-.01),(1,.1,.04),(.2,1,.04)])
side=[(1,0,0),(0,0,0),(0,0,1)]
assert "smoothed_fold" in run(a,side,True)
assert "smoothed_fold" not in run(a,side)
assert "open_edge" in run(a,side)
# A screen between both cameras and the measured point must block
# acceptance even when the target projects to the centre of both shots.
screen=s.BVHTree.FromPolygons([(-1,-1,-.5),(1,-1,-.5),(0,1,-.5)],[(0,1,2)],all_triangles=True)
def camera(eye):
    return dict(eye_cm=eye,aim_cm=[0,0,0],hfov=35,resolution=[1600,900])
pair=dict(frames={"a":camera([150,0,0]),"b":camera([150,70,0])},
          investigations=[dict(kind="open_edge",part="rim",capture="a",crosscheck="b")])
contacts={"open_edge":[dict(face=["rim"],point_m=[0,0,0])]}
try:
    s.check_sightlines(screen,contacts,pair)
except ValueError as exc:
    assert "sightline" in str(exc)
else:
    raise AssertionError("Completely hidden contact was accepted")
pair["frames"]["b"]=camera([-150,0,0])
s.check_sightlines(screen,contacts,pair)
# Regression from the rejected nose wheel. Twelve octagons touch only when
# the radius borrowed from the larger wheel exceeds the available pitch.
def seats(radius):
    angle = np.arange(12)*np.pi/6
    ring = .25*.381*np.column_stack((np.cos(angle),np.sin(angle)))
    side = np.arange(8)*np.pi/4
    offsets = radius*np.column_stack((np.cos(side),np.sin(side)))
    xy = (ring[:,None,:]+offsets[None,:,:]).reshape(-1,2)
    vertices = np.column_stack((xy,np.zeros(len(xy))))
    faces = np.array([(o,o+i,o+i+1) for o in range(0,96,8) for i in range(1,7)])
    return s.inspect(vertices,faces,np.tile([0.,0.,1.],(96,1)),[('hub',0,0,i) for i in range(len(faces))])
assert "coplanar_overlap" in seats(.028)
assert "coplanar_overlap" not in seats(.022)
world=s.transforms(dict(nodes=[dict(translation=[1,0,0],children=[1]),dict(translation=[-1,2,0])],
                       scenes=[dict(nodes=[0])]))
assert tuple(world[1].translation)==(0.,2.,0.)
"""
        result = subprocess.run(["blender", "-b", "--factory-startup", "--python-exit-code", "1",
                                 "--python-expr", code, "--", str(Path(__file__).resolve().parent)],
                                capture_output=True, text=True, errors="replace")
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)


if __name__ == "__main__":
    unittest.main()
