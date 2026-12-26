# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Check actual per-level GLB faces, material bindings, controls and datums."""
import argparse
import json
import tomllib
from functools import lru_cache

from geometry import (TASK, STAGE, WORK, BATCH, File, digest, dump, master, product, np, verified_source,
                      check_files, det, face_cross, components, rotation, transform)
from inspection import inputs, rfu, sequence, world_vertices, RADIUS, CENTER
from states import CHECK, WEIGHTS, command
from maps import PNG
from PIL import Image

PROXY = TASK.parent / "p06_exterior_lod_terrain_patch/fighter_proxy_lod0.glb"
LOCK = "f03e7d3598d9bc98ccdb2c85a874cf1c0a21a96e076457be6467cb5a358f8e3d"
DATUMS = ["PilotSocket_0", "DesignEye_0"] + [f"Station_{k}" for k in range(1,8)]
COPYRIGHT = ("Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors "
             "(https://github.com/max-shpungin/opencombatsim-assets). Licensed under Creative Commons "
             "Attribution-ShareAlike 4.0 International (CC BY-SA 4.0, "
             "https://creativecommons.org/licenses/by-sa/4.0/, provided AS-IS without warranties per Section 5).")


def tags(air):
    return {n: node["extras"]["ocs_part"] for n, node in air.nodes.items()
            if "ocs_part" in node.get("extras", {})}


def nodes(air):
    return [{k:v for k,v in n.items() if k != "mesh"} for n in air.doc["nodes"]]


@lru_cache(maxsize=2)
def base_map(name, sha):
    path = PNG / (name+".png")
    assert digest(path) == sha
    with Image.open(path) as im:
        im.load()
        return im.copy()


def colored(air, parts, inventory):
    # Follow the actual primitive's texture and sample centroids through its
    # exported UVs. Exclude the fairings, rivets and white lamp next to it.
    results = {}
    for n, f, left in [("Fittings",46,True), ("Fittings",47,False), ("VerticalFin",51,None),
                       ("Light_Wing_L",59,True), ("Light_Wing_R",60,False),
                       ("Light_Form_L",59,True), ("Light_Form_R",60,False)]:
        part = parts[n]
        sub = part.select(part.finish == f)
        assert len(sub) and len(np.unique(sub.mat)) == 1
        if left is not None:
            assert ((-1 if left else 1)*sub.xyz[:, :, 0] > 0).all()
        m = air.doc["materials"][sub.mat[0]]
        index = m["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        image = air.doc["images"][air.doc["textures"][index]["source"]]
        rec = inventory[image["uri"]]
        assert rec["sha256"] == digest(air.path.parent / image["uri"])
        im = base_map(image["name"], rec["png_sha256"])
        uv = (sub.tri[:, :, 6:8].mean(axis=1)*im.size).astype(int)
        colors = np.array([im.getpixel(tuple(v)) for v in uv])
        red, green, blue = colors[:, :3].T
        assert (red > np.maximum(green, blue)).all() if left is not False else (green > np.maximum(red,blue)).all()
        if f in (46,47):
            assert m["alphaMode"] == "BLEND" and (colors[:, 3] > 0).all()
        results[n+str(f)] = dict(faces=len(sub), material=m["name"], map=image["uri"],
                                 min=colors.min(0).tolist(), max=colors.max(0).tolist())
    return results


def transfers(part):
    assert (part.mat == 6).all()
    result = []
    for faces in components(part):
        t = part.tri[faces]
        is_port = t[:,:,0].mean() < 0.
        uv = t[:,:,6:8].reshape(-1,2)*2048
        assert ((uv[:,0] < 1024) == is_port).all()
        result.append([*uv.min(0).round(2).tolist(), *uv.max(0).round(2).tolist()])
    assert len(result) == 8
    return sorted(result, key=lambda box:(box[0] > 1024, box[1]))


def section(xyz, axis, coords):
    """Intersect a line parallel to a principal axis with stored faces."""
    a,b,c = np.delete(xyz,axis,axis=2).transpose(1,0,2)
    u,v,k = b-a,c-a,coords-a
    def cross(p,q):
        return p[:,0]*q[:,1]-p[:,1]*q[:,0]
    den = cross(u,v)
    keep = abs(den)>1.e-11
    s,t = (x/np.where(keep,den,1.) for x in (cross(k,v),cross(u,k)))
    x = xyz[:,:,axis]
    hit = (1-s-t)*x[:,0]+s*x[:,1]+t*x[:,2]
    return np.unique(hit[keep & (s>=-1.e-6) & (t>=-1.e-6) & (s+t<=1.+1.e-6)].round(6))


def rails(parts):
    """Require a positive fit between wing, tongue and rail on both sides."""
    result = {}
    for side, sign in (("L",-1.), ("R",1.)):
        wing = parts["WingBox_"+side]
        tip = parts["Station_Tip_"+side]
        rows = []
        for z in (2.36,2.4587,2.58):
            w = section(wing.xyz, 1, [sign*3.879,z])
            root = section(tip.xyz, 1, [sign*3.879,z])
            hits = np.sort(sign*section(tip.xyz, 0, [1.33,z]))
            assert len(w)>=2 and len(root)==2 and len(hits)>=4
            assert w.min()<root.min()<1.33<root.max()<w.max()
            tongue = round(float(np.max(sign*wing.xyz[:,:,0])-hits[0])*1000,3)
            seat = round(float(hits[2]-hits[1])*1000,3)
            assert 1.99 <= tongue <= 2.01 and 14.99 <= seat <= 15.01
            rows.append(dict(aft_m=z, wing_overlap_mm=tongue, rail_overlap_mm=seat,
                             thickness_mm=round(float(np.ptp(root))*1000,3)))
        result[side] = rows
    return result


def topology(air, parts, i):
    doc = air.doc
    prims = [p for m in doc["meshes"] for p in m["primitives"]]
    mats = sorted(set(int(p["material"]) for p in prims))
    joints = [air.names[j] for j in doc["skins"][0]["joints"]]
    assert len(joints) == len(set(joints))
    assert doc["asset"]["copyright"] == COPYRIGHT
    assert doc["asset"]["version"] == "2.0" and doc["asset"]["extras"]["lod"] == i
    assert len(doc["materials"]) <= 10 and len(doc["images"]) == len(doc["textures"]) == 20
    assert all(not m.get("doubleSided") for m in doc["materials"] if m.get("alphaMode") != "BLEND")
    assert air.path.stat().st_size <= 20971520
    assert not any(n.startswith("Gauge_") for n in air.nodes)
    assert len(parts) == 366 and all(len(p) for p in parts.values())
    xyz = np.concatenate([a.tri[:,:,:8] for a in parts.values()])
    assert len(xyz) <= (150000,45000,15000,4000)[i] and len(prims) <= (55,32,16,8)[i]
    assert np.isfinite(xyz).all() and np.max(abs(xyz[:,:,6:8]-.5)) <= .5
    assert abs(np.linalg.norm(xyz[:,:,3:6],axis=2)-1.).max() < .00001
    cross = np.linalg.norm(face_cross(xyz),axis=1)
    uv = abs(det(xyz))
    assert cross.min() > 0 and uv.min() > 0
    lo, hi = (f(xyz[:,:,:3],axis=(0,1)) for f in (np.min,np.max))
    assert abs(rfu((hi+lo)*.5)-CENTER).max() < .000001
    assert abs(np.linalg.norm(hi-lo)*.5-RADIUS) < .000001
    for p in prims:
        assert p.get("mode",4)==4
        at = p["attributes"]
        n = doc["accessors"][at["POSITION"]]["count"]
        assert all(doc["accessors"][a]["count"] == n for a in at.values())
        assert air.arr(p["indices"]).max() < n
        if "JOINTS_0" in at:
            assert air.arr(at["JOINTS_0"]).max() < len(joints)
    return dict(sha256=digest(air.path), file=air.path.name, bytes=air.path.stat().st_size, triangles=len(xyz),
                primitives=len(prims), materials_referenced=mats, part_count=len(parts), nodes=len(air.nodes),
                joints=len(joints), accessors=len(doc["accessors"]), min_area_m2=float(.5*cross.min()),
                min_uv_area=float(.5*uv.min()), extents_m=[lo.tolist(),hi.tolist()])


def articulation(air, laws, parts):
    # Test the actual outermost mesh vertex off each pivot line, using
    # local points reconstructed from the serialized inverse bind matrices.
    clip = sequence()
    joints = [air.names[j] for j in air.doc["skins"][0]["joints"]]
    parent = "TailplanePivot"
    assert (parent, "rotation") not in clip.clips[0] and "rotation" not in air.nodes[parent]
    results = {}
    for n in CHECK:
        part = parts[n]
        assert part.driver == n and (n in joints or "mesh" in air.nodes[n])
        law = laws[n]
        if n.startswith("Stabilator"):
            assert air.parent[n] == parent and law["travel"] == [-17,5]
        a, b = law["travel"]
        x = part.xyz.reshape(-1,3)
        rotations = [rotation(command(law, t)) for t in (a,b)]
        dist = np.linalg.norm(x @ (rotations[0]-rotations[1]).T,axis=1)
        k = int(dist.argmax())
        assert dist[k] > 1.e-5, n
        results[n] = dict(mode="joint" if n in joints else "rigid", stops=[a,b],
                          offset_mm=(x[k]*1000.).round(5).tolist(), travel_mm=round(1000.*dist[k],5))
    tires = {}
    for n in WEIGHTS:
        t = parts[n].tri
        assert t.shape[2] == 14 and parts[n].driver == n
        delta = np.linalg.norm(t[:,:,8:11],axis=2)
        assert delta.max() > .009 and np.linalg.norm(t[:,:,11:14],axis=2).max() > .01
        for w in [0.,.25,.5,.75,1.]:
            assert np.linalg.norm(face_cross(t[:,:,:3]+w*t[:,:,8:11]),axis=1).min() > 0.
        tires[n] = dict(max_displacement_mm=float(1000*delta.max()), faces=len(t))
    return results, tires


def run(installed=False):
    root = TASK if installed else STAGE
    approval, _ = verified_source()
    check_files(root, approval)
    ref = master()
    refs = ref.parts()
    assert digest(PROXY) == LOCK
    original = tags(File(PROXY))
    expected = dict(original, GunGasDeflector_L="GunGasDeflector_L", GunGasDeflector_R="GunGasDeflector_R")
    assert len(original) == 14 and len(expected) == 16
    inv = {"maps/"+r["name"]: r for r in json.loads((WORK/"maps.json").read_bytes())["products"]}
    assert len(inv) == 20 and all(approval[n] == r["sha256"] for n,r in inv.items())
    md = tomllib.loads((root/"asset_manifest.toml").read_text(encoding="utf8"))
    assert md["primary_file"] == ref.path.name
    assert [(k["level"],k["file"]) for k in md["lods"]] == [(i,product(i).name) for i in (1,2,3)]
    limits = md["lod_screen_sizes"]
    assert len(limits) == 4 and limits[-1] > 0 and max(np.diff(limits)) < 0
    assert limits[1:] == [k["screen_size"] for k in md["lods"]]
    results = []
    for i in range(4):
        path = product(i, root)
        air, laws, local = inputs(path)
        parts = air.parts()
        assert set(parts) == set(refs) and tags(air) == expected
        assert nodes(air) == nodes(ref)
        assert all(air.doc[k] == ref.doc[k] for k in ("scenes", "materials", "textures", "samplers", "images"))
        if i:
            assert air.doc["asset"]["extras"]["sourceLOD0"] == digest(ref.path)
        static = []
        for n, part in parts.items():
            if refs[n].driver != part.driver:
                assert n.startswith("Station_") and laws[n]["travel"] == [0,0] and part.driver == "F5E_1986"
                static.append(n)
        datums = {n:rfu(air.rest[n][:3,3]).tolist() for n in DATUMS}
        for n in DATUMS:
            assert np.array_equal(air.rest[n], ref.rest[n])
            if n.startswith("Station_"):
                assert air.nodes[n]["extras"]["attachment"] == air.parent[n]
        report = topology(air, parts, i)
        report["travel"], report["tires"] = articulation(air, laws, local)
        report["transfers_px"] = transfers(parts["Markings"])
        assert report["transfers_px"] == transfers(refs["Markings"])
        report["lamps"] = colored(air, parts, inv)
        report["rail_attachment"] = rails(parts)
        report.update(station_meshes_grouped=static, sockets_rfu_m=datums,
                      tagged_parts={n:report["travel"][n]["mode"] for n in expected})
        print(i, report["sha256"], report["triangles"], report["primitives"], len(report["travel"]),
              "signed controls", len(report["lamps"]), "map bindings", flush=True)
        results.append(report)
    assert max(np.diff([v["triangles"] for v in results])) < 0
    dump(WORK/("installed-validate.json" if installed else "validate.json"),
         dict(config_sha256=digest(root/"asset_manifest.toml"), proxy_sha256=LOCK,
              levels=results, tags=expected, limits=limits, center_rfu_m=CENTER, radius_m=RADIUS))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--installed", action="store_true")
    run(parser.parse_args().installed)
