# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Package frozen editor views, local GLB playback and the independent review brief."""
from pathlib import Path
import hashlib
import json
import re
import shutil
import subprocess
import sys
import zipfile

HERE = Path(__file__).resolve().parent
OUT = HERE.parent/"_renders"
PACK = OUT/"F5E-Director-v7"
DETAIL = ("gear","seal_left","liner","intake_axis","vanes","inlets","lands","cases",
          "cap","jaw","bay_aft","seal_right","cap_side","pipes_skin")
MOTION = ("open","starter","nose","swing","controls","brakes","hinge","hook")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def make(run):
    folder = OUT/run/"detail"
    source = read(HERE.parent/"review.json")
    editor = read(folder/"run.json")
    assert editor["sha256"]==source["inspection_source_sha256"]
    assert editor["poses"]==source["poses"] and editor["checks"]==source["checks"]
    assert len(editor["frames"])==27
    motion = read(OUT/"motion_review.json")
    assert motion["base"]==source["playback"]["sha256"]
    assert motion["sha256"]==sha(OUT/motion["file"])
    assert motion["base"]==sha(OUT/source["playback"]["file"])
    files = []

    def copy(p,group=""):
        dest = PACK/group/p.name
        dest.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(p,dest)
        assert sha(p)==sha(dest)
        files.append(dest)

    for f in ("START-HERE.md","SECOND-PASS.md","DECISION.md"):
        copy(HERE/f)
    for f in (source["playback"]["file"],motion["file"],"motion_review.json"):
        copy(OUT/f)
    for name in editor["frames"]:
        copy(folder/(name+".png"),"UE")
    for name in DETAIL:
        p = HERE.parent/"evidence"/(name+".png")
        assert source["sha256"]["evidence/"+p.name]==sha(p)
        copy(p,"UE")
    for name in MOTION:
        copy(OUT/"motion_stills"/(name+".png"),"Motion")
    subprocess.run(["pwsh","-NoProfile","-File",str(HERE/"boards.ps1"),"-folder",str(PACK)],check=True)
    files.extend(PACK/name for name in ("First-look.png","Detail.png","Motion.png"))
    names = {p.relative_to(PACK).as_posix():sha(p) for p in files}
    assert len(names)==len(files)
    for f in files:
        if f.suffix==".md":
            for link in re.findall(r"\]\(([^)]+)\)",f.read_text(encoding="utf8")):
                assert link in names,(f,link)
    manifest = PACK/"manifest.json"
    body = dict(source=editor["sha256"],engine=editor["engine"],motion=motion["sha256"],
                cameras=editor["frames"]|{n:source["cameras"][n] for n in DETAIL},sha256=names)
    manifest.write_text(json.dumps(body,indent=2)+"\n",encoding="utf8",newline="\n")
    archive = PACK.with_suffix(".zip")
    with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=2) as z:
        for p in [*files,manifest]:
            z.write(p,p.relative_to(PACK).as_posix())
    with zipfile.ZipFile(archive) as z:
        assert len(z.namelist())==len(names)+1 and z.testzip() is None
        assert all(hashlib.sha256(z.read(n)).hexdigest()==h for n,h in names.items())
    print(archive,archive.stat().st_size,sha(archive),len(names)+1)


if __name__=="__main__":
    make(sys.argv[1])
