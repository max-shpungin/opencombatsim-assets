# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Archive channel numbers and test volumes, without any aircraft mesh or image.

Extraction needs the reviewed inspection file plus the separate P-12c
clearance gauges. Playback of the compact data is pure Python, including
inside the editor. Each shared curve is written once as numeric JSON.
"""
import gzip
import hashlib
import json
from pathlib import Path

DATA = Path(__file__).with_name("inspection.json.gz")
DATA_SHA256 = "1cb20fe984668be493d44907aa1e967e36a1df70217962d560260a78c49ddc88"


def load():
    raw = DATA.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == DATA_SHA256
    return json.loads(gzip.decompress(raw))


def clips():
    d = load()
    values = d["values"]
    return [{(n,k):([x[0] for x in values[t]], tuple(map(tuple,values[v]))) for n,k,t,v in row["tracks"]}
            for row in d["sequences"]]


def extract():
    from geometry import TASK, GAUGES, File, REVIEW, digest
    from gauges import LOCK
    original = TASK / REVIEW["task_relative_path"]
    assert digest(original) == REVIEW["sha256"] and digest(GAUGES) == LOCK
    pose = File(original)
    volumes = File(GAUGES)
    data = dict(copyright=volumes.doc["asset"]["copyright"], usage="OCS P-12e pose and fit tests only",
                inspection_sha256=digest(original), volume_sha256=LOCK, values=[], sequences=[], gauges={})
    ids = {}
    def index(i):
        if i not in ids:
            ids[i] = len(data["values"])
            data["values"].append(pose.arr(i).tolist())
        return ids[i]
    for a in pose.doc["animations"]:
        row = dict(name=a["name"], tracks=[])
        for c in a["channels"]:
            s = a["samplers"][c["sampler"]]
            assert s.get("interpolation", "LINEAR") == "LINEAR"
            target = c["target"]
            row["tracks"].append([pose.names[target["node"]],target["path"],index(s["input"]),index(s["output"])])
        data["sequences"].append(row)
    for m in volumes.doc["meshes"]:
        p, = m["primitives"]
        assert m["name"].startswith("Gauge_")
        data["gauges"][m["name"]] = {k:volumes.arr(i).tolist() for k,i in
                                      dict(p["attributes"],indices=p["indices"]).items()}
    numeric = json.dumps(data,allow_nan=False,separators=(",",":")).encode()
    raw = gzip.compress(numeric,mtime=0)
    result = hashlib.sha256(raw).hexdigest()
    print(len(raw),result)
    if DATA.exists():
        assert gzip.decompress(DATA.read_bytes()) == numeric
    else:
        with DATA.open("xb") as f:
            f.write(raw)


if __name__ == "__main__":
    extract()
