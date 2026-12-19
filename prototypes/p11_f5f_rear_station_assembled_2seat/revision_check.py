"""Compare a rebuilt P-11 with its contract, reviewed baseline and incoming revision.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import argparse
import base64
from collections import Counter
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import re
import struct
import subprocess
import tomllib

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "042b780"
BASE_HASH = "4b46f4615fe57f99f5a4ba76751a6aa5fbe4b2a7abdc1b98cc4a2eb20c7d269e"
MODEL = "f5f_2seat.glb"
REPORT = "ue5_import_report.json"
PACKET = "review_packet.html"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def warning_windows(doc, blob):
    """Read the actual blank and deployed cells, including the dark gutter.

    The corners of the rotated OFF window on the AoA indicator resolve the
    adjacent white cell if only its UV centre or nearest texels are checked.
    The oxygen windows on the two deck atlases have a printed border.
    """
    sheets = {}
    checked = set()
    for node in doc["nodes"]:
        drive = json.loads(node.get("extras",{}).get("ocs_instrument","{}"))
        if "v" not in drive:
            continue
        key, step, _, _ = drive["v"]
        if key not in {"alpha_off", "pneumatic", "hsi_df", "oxygen_off", "no_film"}:
            continue
        primitive, = doc["meshes"][node["mesh"]]["primitives"]
        surface = doc["materials"][primitive["material"]]["pbrMetallicRoughness"]
        sheet = doc["textures"][surface["baseColorTexture"]["index"]]["source"]
        if sheet not in sheets:
            view = doc["bufferViews"][doc["images"][sheet]["bufferView"]]
            offset = view.get("byteOffset",0)
            raw = blob[offset:offset+view["byteLength"]]
            sheets[sheet] = Image.open(io.BytesIO(raw)).convert("RGB")
        page = sheets[sheet]
        uv = doc["accessors"][primitive["attributes"]["TEXCOORD_0"]]
        assert uv["type"]=="VEC2" and uv["componentType"]==5126
        view = doc["bufferViews"][uv["bufferView"]]
        start = view.get("byteOffset",0)+uv.get("byteOffset",0)
        x, y = zip(*(struct.unpack_from("<2f", blob, start+i*view.get("byteStride",8))
                     for i in range(uv["count"])))
        def peaks(cell, pad):
            box = (math.floor(min(x)*page.width)-pad,
                   math.floor((min(y)+cell*step)*page.height)-pad,
                   math.ceil(max(x)*page.width)+pad,
                   math.ceil((max(y)+cell*step)*page.height)+pad)
            assert 0<=box[0]<box[2]<=page.width and 0<=box[1]<box[3]<=page.height
            return [high for _,high in page.crop(box).getextrema()]
        datum = drive["inputs"][key][2]
        assert datum==(1 if key=="no_film" else 0)
        assert max(peaks(-datum,2 if key=="oxygen_off" else 4))<48, node["name"]
        if key=="no_film":
            red, green, blue = peaks(1-datum,0)
            assert red>160 and red>green>blue, node["name"]
        else:
            assert min(peaks(1-datum,0))>160, node["name"]
        if key=="hsi_df":
            red, green, blue = peaks(2,0)
            assert red>160 and max(green,blue)<100, node["name"]
        checked.add((node["extras"]["ocs_instrument_seat"],key))
    assert len(checked)==9, checked


def at(revision, name):
    if not revision:
        return (HERE / name).read_bytes()
    assert re.fullmatch("[a-f0-9]{7,40}", revision), "Use a commit hash"
    key = f"{revision}:{HERE.relative_to(ROOT).as_posix()}/{name}"
    return subprocess.check_output(["git", "show", key], cwd=ROOT)


def measure(revision=None):
    data = at(revision, MODEL)
    magic, version, length, size, kind = struct.unpack_from("<4sIII4s", data)
    assert (magic, version, length, kind) == (b"glTF", 2, len(data), b"JSON")
    model = json.loads(data[20:20+size])
    blob = memoryview(data)[28+size:]
    nodes = {n["name"]: n for n in model["nodes"]}
    assert len(nodes) == len(model["nodes"])
    ids = {name: nd["extras"] for name, nd in nodes.items()
           if "ocs_control_id" in nd.get("extras", {})}
    controls = {e["ocs_control_id"]: e for e in ids.values()}
    assert len(ids) == len(controls)
    needles = {name for name in nodes if "Needle_" in name and "mesh" in nodes[name]}
    report = json.loads(at(revision, REPORT))
    assert digest(data) == report["sha256"]
    assert not report["errors"] and report["source_nodes"] == len(nodes)
    assert report["engine"].startswith("5.9") and report["uu_per_m"] == 100
    assert report["actors"] == len(nodes) + 1
    assert report["bindings"].keys() == ids.keys()
    for name, extras in ids.items():
        for key in ("ocs_control_id", "ocs_control_kind", "ocs_seat_id", "ocs_sound_profile"):
            assert report["bindings"][name][key] == extras[key], (name, key)
    instruments = {name:digest(nd["extras"]["ocs_instrument"].encode()) for name, nd in nodes.items()
                   if "ocs_instrument" in nd.get("extras", {})}
    if instruments:
        warning_windows(model,blob)
        assert report["instrument_sha256"] == instruments
        assert report["instrument_seats"] == {
            name:nodes[name]["extras"]["ocs_instrument_seat"] for name in instruments}
        assert set(report["instrument_seats"].values()) == {0,1}
        for name, extras in ids.items():
            for key, value in extras.items():
                if key.startswith("ocs_") and not isinstance(value,(bool,list)):
                    assert report["bindings"][name][key] == value, (name,key)
    for shell, ref in (("Shell_Front", (0, 0, 0)), ("Shell_Rear", (-143, 0, 13))):
        assert all(abs(a - b) < .001 for a, b in zip(report["design_eye_uu"][shell], ref, strict=True))
    assert report["combiner_materials"].get("0") == "OCS_HUD"
    mats = model["materials"]
    prims = [p for n in nodes.values() if "mesh" in n
             for p in model["meshes"][n["mesh"]]["primitives"]]
    assert all(p.get("mode", 4) == 4 for p in prims)
    triangles = sum(model["accessors"][p["indices"]]["count"] // 3 for p in prims)
    batches = {(p["indices"], tuple(sorted(p["attributes"].items())), p["material"]) for p in prims}
    sizes, texels = Counter(), 0
    for entry in model["images"]:
        chunk = model["bufferViews"][entry["bufferView"]]
        start = chunk.get("byteOffset", 0)
        with Image.open(io.BytesIO(blob[start:start + chunk["byteLength"]])) as image:
            w, h = image.size
            image.verify()
        sizes[f"{w}x{h}"] += 1
        assert max(w, h) <= 2048
        while True:
            texels += w * h
            if (w, h) == (1, 1):
                break
            w, h = max(w // 2, 1), max(h // 2, 1)
    assert triangles <= 250000 and len(model["textures"]) <= 24 and length <= 14*1024**2
    clear = report["clearance"]
    assert not clear["unintended"] and not clear["closed_canopy"]["overlaps"]
    assert sum(clear["poses"].values()) == clear["total"] >= 2947
    stats = dict(hash=report["sha256"], triangles=triangles, bytes=length,
                 textures=len(model["textures"]), images=dict(sizes),
                 rgba8_full_mips_estimate_MiB=round(texels * 4 / 1024**2, 2),
                 materials=len(mats), meshes=len(model["meshes"]), nodes=len(nodes),
                 primitives=len(prims), unique_index_stream_material_sets=len(batches),
                 two_sided=sum(bool(mats[p["material"]].get("doubleSided")) for p in prims),
                 controls=len(controls), needles=len(needles), poses=clear["total"],
                 closure_rays=sum(clear["closure_rays"].values()),
                 ue_warnings=report.get("mesh_diagnostics", []))
    return stats, controls, needles, report, model


def cameras(page):
    return json.JSONDecoder().raw_decode(page.split("const views=", 1)[1].lstrip())[0]


def verify_delivery(stats, controls, report):
    raw = at(None, PACKET)
    page = raw.decode("utf-8")
    assert len(raw) <= 20000000 and "<select" not in page.lower()
    assert "default-src 'none'" in page and "base-uri 'none'" in page
    for tag in ["style", "script"]:
        body = page.split(f"<{tag}>", 1)[1].split(f"</{tag}>", 1)[0].encode()
        expected = base64.b64encode(hashlib.sha256(body).digest()).decode()
        assert f"{tag}-src 'sha256-{expected}'" in page
    payload = json.loads(page.split('id="ocs-review-payload" type="application/json">', 1)[1].split("</script>", 1)[0])
    assert payload["displays"] == ["OCS_HUD"] and payload["copyright_ok"]
    assert len(payload["controls"]) == len(controls)
    assert {c["control_id"] for c in payload["controls"]} == set(controls)
    assert len(payload["lods"]) == 1
    lod = payload["lods"][0]
    assert lod["triangles"] == stats["triangles"]
    assert digest(gzip.decompress(base64.b64decode(lod["b64"], validate=True))) == stats["hash"]
    views = cameras(page)
    embedded = json.JSONDecoder().raw_decode(page.split("const pairs = ", 1)[1])[0]
    assert set(embedded) == set(report["captures"])
    count = 0
    for key, info in (report["captures"] | report["panel_details"]).items():
        assert info["view"] == views[key], key
        for i, engine in enumerate(("web", "ue")):
            path = HERE / "_renders" / f"{engine}_{key}.png"
            assert digest(path.read_bytes()) == info[engine]["png_sha256"], path
            if key in embedded:
                png = base64.b64decode(embedded[key][i].split(",", 1)[1], validate=True)
                assert digest(png) == info[engine]["png_sha256"], (key, engine)
            count += 1
    return dict(packet_bytes=len(raw), checked_pngs=count, embedded_pngs=len(embedded)*2,
                views=len(views)), views


def compare(previous):
    manifest = tomllib.loads((HERE / "asset_manifest.toml").read_text("utf-8"))
    assert manifest["seat_count"] == 2 and manifest["required_display_materials"] == ["OCS_HUD"]
    current, bindings, needles, report, model = measure()
    result, views = verify_delivery(current, bindings, report)
    current.update(result)
    print(json.dumps(current, indent=2))
    for ref in dict.fromkeys([BASE, previous]):
        old, tags, hands, prior, original = measure(ref)
        if ref == BASE:
            assert old["hash"] == BASE_HASH and len(hands) == 47 and len(tags) == 354
        assert original["asset"]["copyright"] == model["asset"]["copyright"]
        assert hands <= needles, hands - needles
        assert set(tags) <= set(bindings), set(tags) - set(bindings)
        for cid, extras in tags.items():
            for key, value in extras.items():
                assert bindings[cid].get(key) == value, (cid, key, value, bindings[cid].get(key))
        for kind in ["poses", "closure_rays"]:
            for test, samples in prior["clearance"][kind].items():
                assert report["clearance"][kind][test] >= samples, test
        for kind in ["captures", "panel_details"]:
            assert prior[kind].keys() <= report[kind].keys()
        prior_views = cameras(at(ref, PACKET).decode("utf-8"))
        for name, view in prior_views.items():
            assert views[name][1:] == view[1:], name
        print(ref, "unchanged bindings", len(tags), "needles", len(hands),
              "protected camera poses", len(prior_views), "new IDs", sorted(set(bindings)-set(tags)))
    print("P-11 revision comparison passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--previous", default=BASE, help="Incoming validated commit hash")
    compare(parser.parse_args().previous)
