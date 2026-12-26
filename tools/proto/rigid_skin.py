"""Prove that a glTF joint owns surface area in an indexed rigid batch.

SPDX-License-Identifier: LGPL-3.0-only
Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""

import math
import struct


def _uint(value):
    if type(value) is not int or value < 0:
        raise ValueError("Expected unsigned integer")
    return value


def _item(items, index):
    item = items[_uint(index)]
    if not isinstance(item, dict):
        raise ValueError("Invalid glTF object")
    return item


def _rows(doc, blob, index, shape, types, *, weights=False):
    """Read a dense accessor from buffer 0, bounded by its view and the embedded BIN."""
    acc = _item(doc["accessors"], index)
    component = _uint(acc["componentType"])
    normalized = weights and component != 5126
    if (acc["type"] != shape or component not in types or "sparse" in acc
            or acc.get("normalized", False) is not normalized):
        raise ValueError("Unsupported accessor")
    view = _item(doc["bufferViews"], acc["bufferView"])
    buffer = _item(doc["buffers"], 0)
    if _uint(view["buffer"]) != 0 or "uri" in buffer:
        raise ValueError("External data cannot prove GLB geometry")
    base = _uint(view.get("byteOffset", 0))
    offset = _uint(acc.get("byteOffset", 0))
    length = _uint(view["byteLength"])
    count = _uint(acc["count"])
    width = {"SCALAR": 1, "VEC3": 3, "VEC4": 4, "MAT4": 16}[shape]
    row = struct.Struct(f"<{width}" + {5121: "B", 5123: "H", 5125: "I", 5126: "f"}[component])
    stride = _uint(view.get("byteStride", row.size))
    vertex = shape in ("VEC3", "VEC4")
    align = 4 if vertex else row.size // width
    if (not count or base % align or offset % align or stride < row.size
            or ("byteStride" in view and (not vertex or stride % 4 or stride > 252))
            or offset + (count - 1) * stride + row.size > length
            or not base + length <= _uint(buffer["byteLength"]) <= len(blob)):
        raise ValueError("Invalid accessor layout")
    return component, (row.unpack_from(blob, base + offset + i * stride) for i in range(count))


def _has_area(a, b, c):
    ux, uy, uz = (b[i] - a[i] for i in range(3))
    vx, vy, vz = (c[i] - a[i] for i in range(3))
    return ux * vy != uy * vx or uy * vz != uz * vy or uz * vx != ux * vz


def _primitive_joints(doc, blob, prim, joints):
    attrs = prim["attributes"]
    if not isinstance(attrs, dict) or _uint(prim.get("mode", 4)) != 4 or any(
        k.startswith(("JOINTS_", "WEIGHTS_")) and k not in ("JOINTS_0", "WEIGHTS_0") for k in attrs
    ):
        return set()
    _, positions = _rows(doc, blob, attrs["POSITION"], "VEC3", (5126,))
    _, slots = _rows(doc, blob, attrs["JOINTS_0"], "VEC4", (5121, 5123))
    kind, weights = _rows(doc, blob, attrs["WEIGHTS_0"], "VEC4", (5121, 5123, 5126), weights=True)
    index_kind, indices = _rows(doc, blob, prim["indices"], "SCALAR", (5121, 5123, 5125))
    restart = {5121: 255, 5123: 65535, 5125: 4294967295}[index_kind]
    unit = {5121: 255, 5123: 65535, 5126: 1.0}[kind]
    vertices = []
    for xyz, joint, weight in zip(positions, slots, weights, strict=True):
        if (not all(map(math.isfinite, xyz)) or max(joint) >= len(joints)
                or weight.count(unit) != 1 or weight.count(0) != 3):
            raise ValueError("Invalid or non-rigid vertex")
        vertices.append((xyz, joints[joint[weight.index(unit)]]))

    # Only publish evidence after consuming every index, including a possible bad tail.
    found = set()
    for (i,), (j,), (k,) in zip(indices, indices, indices, strict=True):
        if restart in (i, j, k):
            raise ValueError("Reserved primitive restart index")
        a, x = vertices[i]
        b, y = vertices[j]
        c, z = vertices[k]
        if x == y == z and x not in found and _has_area(a, b, c):
            found.add(x)
    return found


def _scene_roots(nodes, roots):
    """Map each active node to its tree root. A glTF node cannot have two parents."""
    pending = [(i, i) for i in roots]
    active = {}
    while pending:
        i, root = pending.pop()
        node = _item(nodes, i)
        if i in active:
            raise ValueError("Repeated scene node")
        active[i] = root
        pending.extend((child, root) for child in node.get("children", []))
    return active


def _valid_bind(matrix):
    # A singular transform can collapse a triangle even if its stored positions have area.
    if matrix is None or not all(map(math.isfinite, matrix)) or matrix[3::4] != (0, 0, 0, 1):
        return False
    a, b, c = matrix[:3]
    d, e, f = matrix[4:7]
    g, h, i = matrix[8:11]
    return a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g) != 0


def _skin_joints(doc, blob, skin, active):
    joints = [_uint(i) for i in skin["joints"]]
    if not joints or len(set(joints)) != len(joints) or len({active[i] for i in joints}) != 1:
        raise ValueError("Invalid joint list")
    if "skeleton" in skin:
        root = _uint(skin["skeleton"])
        if root not in active or not set(joints).issubset(_scene_roots(doc["nodes"], [root])):
            raise ValueError("Invalid skeleton root")
    if "inverseBindMatrices" in skin:
        _, matrices = _rows(doc, blob, skin["inverseBindMatrices"], "MAT4", (5126,))
        # glTF 2.0 §3.7.3.1 permits extra rows beyond the skin's joint count.
        for _ in joints:
            if not _valid_bind(next(matrices, None)):
                raise ValueError("Invalid inverse bind matrix")
    return joints


def rigid_joint_geometry(doc: dict, blob: bytes) -> set[int]:
    """Return node IDs, never names or skin-local slots. Unsupported data earns no credit."""
    if not doc.get("skins") or not blob:
        return set()
    invalid = (KeyError, IndexError, TypeError, ValueError, struct.error)
    try:
        scenes = doc["scenes"]
        scene = _item(scenes, doc.get("scene", 0 if len(scenes) == 1 else None))
        active = _scene_roots(doc["nodes"], scene["nodes"])
    except invalid:
        return set()

    found = set()
    for i in active:
        node = doc["nodes"][i]
        if "skin" not in node:
            continue
        try:
            primitives = _item(doc["meshes"], node["mesh"])["primitives"]
            skin = _item(doc["skins"], node["skin"])
            joints = _skin_joints(doc, blob, skin, active)
        except invalid:
            continue
        if not isinstance(primitives, list):
            continue
        for prim in primitives:
            try:
                found.update(_primitive_joints(doc, blob, prim, joints))
            except invalid:
                continue
    return found
