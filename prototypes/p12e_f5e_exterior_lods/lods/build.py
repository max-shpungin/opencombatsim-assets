# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Rebuild the three exterior reductions in a separate working directory.

blender -b --factory-startup --python-exit-code 1 -P <here>/build.py
Use -- --verify to replay in scratch and compare with the staged set, or
-- --installed to compare against the installed files. Never modify LOD0.
"""
import argparse
import shutil
import sys
from pathlib import Path
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np
from approved import STAGE, TASK, stage, verified_source, digest, check_files
from geometry import File, WORK, dump, master, product
from detail import reduce_part, shared
from export import export


def build(check=None):
    hashes, _ = verified_source()
    stage(hashes)
    air = master()
    parts = air.parts()
    assert len(parts) == 366 and sum(map(len, parts.values())) == 149982
    common = shared(parts)
    if check:
        check_files(check, hashes)
    dest = WORK / ("repeat" if check else "generation")
    dest.mkdir(exist_ok=True)
    manifest = "asset_manifest.toml"
    shutil.copyfile(HERE/"runtime.toml", dest/manifest)
    reports = []
    for level, cap, draws in [(1, 45000, 32), (2, 15000, 16), (3, 4000, 8)]:
        geometry = {n: reduce_part(q, air, level, common) for n, q in parts.items()}
        path = product(level, dest)
        stats = export(path, level, air, geometry)
        assert stats["triangles"] <= cap and stats["draws"] <= draws
        assert stats["bytes"] <= 20*1024**2
        result = File(path)
        assert result.names == air.names and result.parent == air.parent
        assert set(result.parts()) == set(parts)
        for k in ("textures", "materials", "images"):
            assert result.doc[k] == air.doc[k]
        reports.append(stats)
        print(path.name, stats["triangles"], stats["draws"], stats["bytes"], digest(path), flush=True)
    files = [product(i, dest) for i in [1, 2, 3]] + [dest/manifest]
    if check:
        for path in files:
            assert digest(path) == digest(check/path.name), path.name
        print("Byte-identical reproduction of", check)
    else:
        for path in files:
            shutil.copyfile(path, STAGE/path.name)
    check_files(check or STAGE, hashes)
    dump(WORK/("replay.json" if check else "build.json"),
         dict(python=sys.version, numpy=np.__version__, source=hashes, reductions=reports,
              manifest_sha256=digest(dest/manifest), script={f.name: digest(f) for f in sorted(HERE.iterdir())
                if f.suffix in (".py", ".toml")}))


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    group = args.add_mutually_exclusive_group()
    group.add_argument("--verify", action="store_true")
    group.add_argument("--installed", action="store_true")
    cli = args.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else
                          ([] if "bpy" in sys.modules else sys.argv[1:]))
    build(TASK if cli.installed else STAGE if cli.verify else None)
