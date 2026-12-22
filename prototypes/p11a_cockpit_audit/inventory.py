# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Read the six frozen GLBs. Emit an ID-keyed source inventory for the audit."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import tomllib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PACK = "f5e_f2_full_cockpit_2seat"
TASKS = {t["id"]: t for t in tomllib.loads((ROOT / "queue.toml").read_text("utf8"))["tasks"]}


def read(task):
    folder = ROOT / TASKS[task]["dir"]
    manifest = tomllib.loads((folder / "asset_manifest.toml").read_text("utf8"))
    path = folder / manifest["primary_file"]
    raw = path.read_bytes()
    assert struct.unpack_from("<4sII", raw) == (b"glTF", 2, len(raw))
    end = 20 + struct.unpack_from("<I", raw, 12)[0]
    gltf = json.loads(raw[20:end])
    nodes = gltf["nodes"]
    parent = {i: n["name"] for n in nodes for i in n.get("children", [])}
    parts = {}
    bindings = {}
    triangles = primitives = backfaces = 0
    for i, n in enumerate(nodes):
        name = n["name"]
        assert name not in parts and "scale" not in n and "matrix" not in n
        slots = []
        if "mesh" in n:
            for prim in gltf["meshes"][n["mesh"]]["primitives"]:
                assert prim.get("mode", 4) == 4
                mat = gltf["materials"][prim["material"]]
                slots.append(mat["name"])
                primitives += 1
                triangles += gltf["accessors"][prim["indices"]]["count"] // 3
                if mat.get("alphaMode", "OPAQUE") != "BLEND" and mat.get("doubleSided"):
                    backfaces += 1
        item = dict(parent=parent.get(i), direct=bool(slots))
        for field in ("translation", "rotation", "extras"):
            if field in n:
                item[field] = n[field]
        parts[name] = item
        cid = n.get("extras", {}).get("ocs_control_id")
        if cid:
            assert cid not in bindings
            bindings[cid] = name

    def geometry(i):
        node = nodes[i]
        return parts[node["name"]]["direct"] or any(geometry(j) for j in node.get("children", []))

    backed = {n["name"] for i, n in enumerate(nodes) if geometry(i)}
    assert set(manifest.get("required_node_names", [])) <= backed
    assert set(manifest.get("required_control_ids", [])) <= bindings.keys()
    assert set(bindings.values()) <= backed
    meta = dict(path=path.relative_to(HERE.parent).as_posix(), bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest(), binary_sha256=hashlib.sha256(raw[end+8:]).hexdigest(),
                triangles=triangles, primitive_uses=primitives, double_sided_nonblend_uses=backfaces,
                materials=len(gltf["materials"]), images=len(gltf.get("images", [])),
                controls=len(bindings), needles=sum("Needle_" in n for n in parts))
    return meta, bindings, parts, backed


def inventory():
    summary, ids, nodes, backed = read("P-11")
    spec = tomllib.loads((ROOT / "tools/proto/ref_specs" / PACK / "SPEC_SHEET.toml").read_text("utf8"))
    for entry in spec["controls"]:
        assert set(entry.get("required_node_names", [])) <= backed
        if entry["interactivity_tier"] == "interactive_bound":
            extras = nodes[ids[entry["id"]]]["extras"]
            for key, value in entry.items():
                if key.startswith("ocs_"):
                    assert extras[key] == value, (entry["id"], key)

    files = {"P-11": summary}
    early, changed, indirect = {}, {}, []
    for task in ("P-08", "P-09", "P-10a", "P-10b", "P-10c"):
        files[task], original, parts, _ = read(task)
        for cid, name in original.items():
            assert cid not in early
            early[cid] = task
            current = nodes[ids[cid]]
            assert current["extras"]["ocs_seat_id"] == 0
            if parts[name]["direct"] and not current["direct"]:
                indirect.append(cid)
            for k, v in parts[name]["extras"].items():
                now = current["extras"].get(k)
                if v != now:
                    changed.setdefault(cid, {})[k] = [v, now]
    by_seat = [sorted(k for k, name in ids.items() if nodes[name]["extras"]["ocs_seat_id"] == i)
               for i in (0, 1)]
    assert len(early) == 208 and list(map(len, by_seat)) == [267, 189]
    assert summary["needles"] == 59 and len(ids) == 456
    return dict(files=files, early_shared=early, early_field_changes=changed, now_indirect=sorted(indirect),
                added_front=sorted(set(by_seat[0]) - early.keys()), rear=by_seat[1], controls=ids,
                needles=sorted(k for k in nodes if "Needle_" in k), nodes=nodes)


def render(data):
    # One line per node keeps controls, links and instrument calibration together in a diff.
    blocks = []
    for key, values in data.items():
        if isinstance(values, list):
            body = json.dumps(values, indent=2)
        else:
            body = "{\n    " + ",\n    ".join(json.dumps(k) + ": " + json.dumps(v, sort_keys=True)
                                               for k, v in sorted(values.items())) + "\n  }"
        blocks.append(json.dumps(key) + ": " + body)
    return "{\n  " + ",\n  ".join(blocks) + "\n}\n"


if __name__ == "__main__":
    result = inventory()
    if sys.argv[1:] == ["--check"]:
        assert result == json.loads((HERE / "protected.json").read_bytes())
        print("Frozen controls, transforms, instrument calibration and source comparison match.")
    elif not sys.argv[1:]:
        sys.stdout.buffer.write(render(result).encode("utf8"))
    else:
        raise SystemExit("Use --check or no arguments.")
