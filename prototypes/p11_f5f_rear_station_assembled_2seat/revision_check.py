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
    if "portable_controls" in report:
        mapped = report["portable_controls"]
        press = {name:extras["ocs_travel_m"] for name,extras in ids.items() if "ocs_travel_m" in extras}
        assert len(press)>=4
        for name,vector in press.items():
            assert mapped[name]["ocs_travel_m"]==vector
        assert mapped["stick_trigger_Rear"]["ocs_inoperative"] is True
    if not revision or "followers" in report:
        # Count the ten non-canopy mechanisms and all three additional
        # rigid links driven by the opening hoods. Each driven component
        # must retain its full metadata and point to an existing control.
        drivers = ("ocs_slide_driver","ocs_grip_driver","ocs_canopy_driver")
        followers = {name:{k:v for k,v in n["extras"].items() if k.startswith("ocs_")}
                     for name,n in nodes.items()
                     if name not in ids and any(k in n.get("extras",{}) for k in drivers)}
        # The two cams are themselves controls. A pull first slides each
        # cam before its own twist can act, so both imported records matter.
        cams = {name:{k:v for k,v in e.items() if k.startswith("ocs_")}
                for name,e in ids.items() if "ocs_slide_driver" in e}
        assert set(cams)=={"DragChute_Cam","Rear_DragChute_Cam"}
        assert len(followers)==13 and not followers.keys() & cams.keys()
        assert report["followers"]==followers|cams
        for name,cam in cams.items():
            prefix = "rear_" if name.startswith("Rear_") else ""
            assert cam==report["bindings"][name] and cam["ocs_chute_stage"]==2
            assert cam["ocs_control_id"]==prefix+"drag_chute_twist"
            assert cam["ocs_slide_driver"]==prefix+"drag_chute_handle"
            assert cam["ocs_slide_driver"] in controls
        assert sum("ocs_slide_driver" in f for f in followers.values())==8
        assert sum("ocs_grip_driver" in f for f in followers.values())==2
        assert sum("ocs_canopy_law" in f for f in followers.values())==3
        for name,detail in followers.items():
            driver, = [detail[k] for k in drivers if k in detail]
            assert driver in controls, (name,driver)
        canopy = [f for f in (*followers.values(),*controls.values()) if "ocs_canopy_law" in f]
        assert len(canopy)==6
        for detail in canopy:
            assert detail["ocs_canopy_driver"] in controls
            assert len(json.loads(detail["ocs_canopy_law"])) in (6,10)
        assert len(report["normal_maps"])==8 and len(model["images"])==24
        assert all(n["flip_green"] and not n["srgb"] for n in report["normal_maps"].values())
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
    if revision is None:
        assert len(model["textures"])==len(model["images"])==24
        assert sum(name.startswith("F2_hardware_") for name in
                   (entry["name"] for entry in model["images"]))==3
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
                expected = info[engine]["embedded_sha256"]
                assert digest(png) == expected, (key, engine)
                source = path.read_bytes()
                assert len(source) == info[engine]["png_bytes"]
                assert len(png) == info[engine]["embedded_bytes"] <= len(source)
                before, after = Image.open(io.BytesIO(source)), Image.open(io.BytesIO(png))
                assert before.size == after.size == (1200, 800) and before.mode == after.mode
                assert before.info == after.info
                assert before.tobytes() == after.tobytes() and (
                    before.convert("RGBA").tobytes() == after.convert("RGBA").tobytes()
                ), (key, engine, "embedded pixels")
            count += 1
    from views import HATCH_POSES
    study = report["hatch_study"]
    assert study["max_origin_uu"]<=.001 and study["max_up_vector_error"]<=.00001
    expected = {f"{key}_{suffix}":(key,fore,aft) for suffix,fore,aft,keys in HATCH_POSES
                for key in keys.split()}
    assert len(expected)>=29 and study["captures"].keys()==expected.keys()
    pin = study["crank"]
    assert pin["triangles"]==stats["triangles"] and pin["outside_mm"]>30
    assert len(pin["path"])>=39 and max(p["joint_error_mm"] for p in pin["path"])<.004
    assert len(pin["changes"])==12
    assert all(x["pixels"]>=220 and x["contrast"]>5 for x in pin["changes"].values())
    assert len(pin["noon_changes"])==12
    assert all(x["rgb_rms_pixels"]>=220 and x["contrast"]>5 for x in pin["noon_changes"].values())
    from hatch_photometry import sources,mechanical_test
    out=HERE/"_renders"
    derived=sources(out,stats["hash"],json.loads((out/"instruments.json").read_bytes()))
    assert derived==study["diffuse"]
    measured=dict(path=pin["path"])
    mechanical_test(out,measured)
    assert all(value==pin[k] for k,value in measured.items())
    assert digest((out/"web_crank_head_sky.png").read_bytes())==pin["empty_sha256"]
    root=out/"p5bench"/"hatch"
    replay=json.loads((root/"replay.json").read_bytes())
    assert replay["packet"]==digest(raw) and replay["preview"]==derived["preview"]
    assert replay["renderer"]==derived["renderer"] and replay["views"].keys()==derived["captures"].keys()
    assert replay["empty_sha256"]==derived["web_empty_sha256"]
    assert all(shot["sha256"]==derived["captures"][k]["web_sha256"] for k,shot in replay["views"].items())
    for name,sample in study["captures"].items():
        assert (sample["camera"],sample["front_deg"],sample["rear_deg"])==expected[name]
        for engine in ("web","ue"):
            frame = HERE / "_renders" / f"{engine}_{name}.png"
            assert digest(frame.read_bytes())==sample[engine+"_sha256"], frame
    return dict(packet_bytes=len(raw), checked_pngs=count, hatch_pngs=2*len(expected),
                diffuse_pngs=2*len(derived["captures"])+2,
                embedded_pngs=len(embedded)*2,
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
