"""Build the static P-01 cockpit directly as a glTF 2.0 binary with Python 3.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""

import json
import math
import struct
from collections import defaultdict
from math import cos, pi, sin
from pathlib import Path

ASSET_COPYRIGHT = (
    "Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). "
    "Licensed under Creative Commons Attribution-NonCommercial 4.0 International "
    "(CC BY-NC 4.0, https://creativecommons.org/licenses/by-nc/4.0/, provided AS-IS "
    "without warranties per Section 5); commercial use requires a separate written "
    "commercial license from Max Shpungin."
)

# Author in metres relative to the pilot eye, +Y forward, +Z up.
EYE = (0, .4, .9)
FINISH = {  # Linear RGB, roughness, metallic
    "Graphite": ((.038, .052, .064), .48, .36),
    "Rubber": ((.009, .012, .016), .84, 0),
    "Satin": ((.12, .147, .16), .35, .78),
    "Leather": ((.024, .029, .035), .81, 0),
    "Enamel": ((.073, .097, .104), .56, .1),
    "Brass": ((.64, .315, .055), .39, .44),
    "Ivory": ((.76, .805, .72), .48, .04),
    "Ink": ((.003, .006, .009), .65, 0),
}


def gltf(p):
    return (p[0], p[2], -p[1])


def face_normal(a, b, c):
    x, y, z = (v - u for u, v in zip(a, b))
    i, j, k = (v - u for u, v in zip(a, c))
    n = (y*k - z*j, z*i - x*k, x*j - y*i)
    length = math.hypot(*n)
    return tuple(t / length for t in n)


def bevel(w, h, r):
    a, b = w/2, h/2
    return [(-a+r, -b), (a-r, -b), (a, -b+r), (a, b-r),
            (a-r, b), (-a+r, b), (-a, b-r), (-a, -b+r)]


def sweep(mesh, finish, sections):
    """Connect convex CCW sections along a path. Preserve flat facet normals."""
    rings = list(sections)
    faces = mesh[finish]
    faces.extend([rings[0][::-1], rings[-1]])
    for a, b in zip(rings, rings[1:]):
        for i in range(len(a)):
            faces.append([a[i-1], a[i], b[i], b[i-1]])


def plate(mesh, finish, x, y, z, w, d, h, angle=0, radius=0):
    # Extrude toward the pilot. Rotate in the panel plane.
    outline = bevel(w, h, radius) if radius else [
        (-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2)]
    sweep(mesh, finish, [
        [(x + u*cos(angle) - v*sin(angle), depth, z + u*sin(angle) + v*cos(angle))
         for u, v in outline] for depth in (y+d/2, y-d/2)])


def disk(mesh, finish, x, y, z, r, depth, sides=16):
    # y is the exposed face. The last ring breaks the sharp front edge.
    angles = [2*pi*i/sides for i in range(sides)]
    sweep(mesh, finish, [
        [(x+size*cos(t), f, z+size*sin(t)) for t in angles]
        for f, size in [(y+depth, r), (y+depth*.19, r), (y, r*.94)]])


def bolt(mesh, x, y, z, angle):
    disk(mesh, "Rubber", x, y, z, .0058, .003, 12)
    disk(mesh, "Satin", x, y-.0015, z, .0044, .002, 12)
    plate(mesh, "Ink", x, y-.0017, z, .006, .0005, .0011, angle)


def bow_center(t):
    return .414*cos(t), .59 - .118*sin(t), -.238 + .415*sin(t)


def canopy(mesh):
    # The bow rakes back towards the pilot at its crown.
    def arch(finish, radial, forward, width, depth, bevel_r):
        outline = bevel(width, depth, bevel_r)
        def section(t):
            x, f, z = bow_center(t)
            return [(x+(u+radial)*cos(t), f+v+forward, z+(u+radial)*sin(t))
                    for u, v in outline]
        sweep(mesh, finish, (section(pi*i/96) for i in range(97)))

    arch("Graphite", 0, 0, .036, .058, .005)
    arch("Rubber", -.019, .005, .011, .042, .003)
    arch("Satin", .017, .001, .005, .051, .0016)
    arch("Rubber", .021, .006, .006, .037, .002)
    arch("Enamel", 0, -.029, .022, .004, .001)
    for i in range(1, 24):
        t = pi*i/24
        x, y, z = bow_center(t)
        bolt(mesh, x, y-.032, z, i*.81)
    for side in (-1, 1):
        plate(mesh, "Graphite", side*.404, .56, -.197, .073, .106, .164, -side*.10, .014)
        plate(mesh, "Satin", side*.399, .505, -.185, .051, .008, .105, -side*.10, .009)
        for h in (-.21, -.15):
            bolt(mesh, side*.399, .499, h, side*.3)
        plate(mesh, "Leather", side*.423, .48, -.273, .085, .49, .079, radius=.015)


def shield(mesh):
    # Separate sloping cheeks leave a broad, low, level reference in the centre.
    stations = [(-.46, -.31), (-.397, -.266), (-.297, -.246), (-.231, -.216),
                (-.195, -.186), (-.169, -.177), (0, -.177),
                (.169, -.177), (.195, -.186), (.231, -.216),
                (.297, -.246), (.397, -.266), (.46, -.31)]
    for finish, profile in [
        ("Graphite", [(.495, -.045), (.72, -.072), (.755, -.043), (.731, -.01),
                      (.68, 0), (.521, 0), (.495, -.009)]),
        ("Leather", [(u+.491, v-.023) for u, v in bevel(.043, .051, .009)]),
        ("Rubber", [(u+.47, v-.025) for u, v in bevel(.006, .021, .002)]),
        ("Satin", [(u+.486, v-.048) for u, v in bevel(.015, .005, .001)]),
    ]:
        sweep(mesh, finish, [[(x, y+.16*abs(x), z+v) for y, v in profile]
                             for x, z in stations])
    for side in (-1, 1):
        for x in (.055, .155, .248, .34):
            z = -.202 if x < .2 else (-.249 if x < .3 else -.28)
            bolt(mesh, side*x, .465+.16*x, z, side*x*9)
        for i in range(10):
            plate(mesh, "Ink", side*(.047+.011*i), .596, -.177, .006, .068, .001,
                  radius=.0004)
    plate(mesh, "Brass", 0, .465, -.202, .005, .005, .019)


def instruments(mesh):
    # Static contrast and scale references, no simulated instrument bindings.
    plate(mesh, "Graphite", 0, .628, -.399, .84, .162, .265, radius=.052)
    plate(mesh, "Enamel", 0, .548, -.357, .477, .028, .279, radius=.022)
    for column in range(-2, 3):
        x = .151*column
        z = -.309 - .049*max(0, abs(column)-1)
        plate(mesh, "Graphite", x, .531, z, .147, .024, .158, radius=.012)
        for sx in (-1, 1):
            for sz in (-1, 1):
                bolt(mesh, x+.061*sx, .517, z+.066*sz, sx*sz*.69)
        for finish, f, r in [("Rubber", .51, .068), ("Satin", .505, .064),
                             ("Graphite", .501, .061), ("Ink", .498, .055)]:
            disk(mesh, finish, x, f, z, r, .012, 64)
        for i in range(51):
            a = math.radians(215-i*5)
            major = i % 5 == 0
            r = .045 if major else .048
            plate(mesh, "Ivory", x+r*cos(a), .4977, z+r*sin(a),
                  .011 if major else .005, .0008, .002 if major else .001, a)
        angle = 1.2+column*.82
        plate(mesh, "Brass" if column == 0 else "Ivory",
              x+.015*cos(angle), .496, z+.015*sin(angle), .063, .003, .0035, angle)
        disk(mesh, "Satin", x, .493, z, .008, .005)
        plate(mesh, "Enamel", x, .4976, z-.027, .033, .001, .007)
        for i in (-1, 0, 1):
            plate(mesh, "Ivory", x+.009*i, .4968, z-.027, .004, .001, .0014)


def build():
    doc = dict(asset=dict(version="2.0", generator=Path(__file__).name,
                          copyright=ASSET_COPYRIGHT),
               scene=0, scenes=[dict(nodes=[])], nodes=[], meshes=[],
               materials=[], accessors=[], bufferViews=[])
    data = bytearray()
    for name, (rgb, rough, metal) in FINISH.items():
        doc["materials"].append(dict(name=name, pbrMetallicRoughness=dict(
            baseColorFactor=[*rgb, 1], roughnessFactor=rough, metallicFactor=metal)))

    def accessor(values, kind):
        start = len(data)
        indices = kind == "SCALAR"
        if indices:
            data.extend(struct.pack(f"<{len(values)}H", *values))
        else:
            for p in values:
                data.extend(struct.pack("<3f", *p))
        view = dict(buffer=0, byteOffset=start, byteLength=len(data)-start,
                    target=34963 if indices else 34962)
        data.extend(bytes(-len(data) % 4))
        acc = dict(bufferView=len(doc["bufferViews"]), type=kind, count=len(values),
                   componentType=5123 if indices else 5126)
        if not indices:
            # Use the stored float32 values for exact bounds.
            points = list(struct.iter_unpack("<3f", data[start:]))
            acc.update(min=list(map(min, zip(*points))), max=list(map(max, zip(*points))))
        doc["bufferViews"].append(view)
        doc["accessors"].append(acc)
        return len(doc["accessors"])-1

    for name, make in (("CanopyBow", canopy), ("Glareshield", shield),
                       ("InstrumentDeck", instruments)):
        mesh = defaultdict(list)
        make(mesh)
        primitives = []
        for finish, faces in mesh.items():
            pos, normals, indices = [], [], []
            for face in faces:
                normal = gltf(face_normal(*face[:3]))
                start = len(pos)
                for p in face:
                    pos.append(gltf(tuple(a+b for a, b in zip(p, EYE))))
                    normals.append(normal)
                for i in range(1, len(face)-1):
                    indices.extend((start, start+i, start+i+1))
            primitives.append(dict(material=list(FINISH).index(finish),
                                   attributes=dict(POSITION=accessor(pos, "VEC3"),
                                                   NORMAL=accessor(normals, "VEC3")),
                                   indices=accessor(indices, "SCALAR")))
        doc["nodes"].append(dict(name=name, mesh=len(doc["meshes"])))
        doc["meshes"].append(dict(name=name, primitives=primitives))
    doc["nodes"].append(dict(name="PilotEye", translation=gltf(EYE), extras={"ocs_seat_id": 0}))
    doc["scenes"][0]["nodes"] = list(range(len(doc["nodes"])))
    doc["buffers"] = [dict(byteLength=len(data))]
    meta = json.dumps(doc, separators=(",", ":")).encode()
    meta += b" " * (-len(meta) % 4)
    return (struct.pack("<4sIII4s", b"glTF", 2, 28+len(meta)+len(data), len(meta), b"JSON")
            + meta + struct.pack("<I4s", len(data), b"BIN\0") + data)


if __name__ == "__main__":
    target = Path(__file__).with_name("cockpit_sightline_blockout.glb")
    print(target.name, target.write_bytes(build()), "bytes")
