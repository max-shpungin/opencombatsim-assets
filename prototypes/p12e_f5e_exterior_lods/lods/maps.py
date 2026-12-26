# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""BC header, physical mip chain, atlas and decoded Interchange controls.

No production map is written here. Control images are decoded from the
approved KTX2 headers and blocks. Interchange generates its own editor mips.
"""
import argparse
import hashlib
import struct

import numpy as np
from PIL import Image

from geometry import File, L0, WORK, digest, dump, master, product, write_glb

PNG = WORK / "decoded"
CONTROL = WORK / "controls"


def read_ktx(path):
    b = path.read_bytes()
    fmt, unit, w, h, depth, layers, faces, levels, sc = struct.unpack_from("<9I", b, 12)
    role = path.stem.rsplit("_", 1)[-1]
    assert b[:12] == b"\xabKTX 20\xbb\r\n\x1a\n"
    assert (unit, depth, layers, faces, sc) == (1, 0, 0, 1, 0)
    assert fmt == {"Color": 146, "Normal": 141, "ORM": 145}[role]
    assert w == h and w & (w-1) == 0 and levels == w.bit_length() and w <= 4096
    entries = []
    end = len(b)
    for i in range(levels):
        offset, size, expanded = struct.unpack_from("<3Q", b, 80 + i*24)
        side = max(w >> i, 1)
        assert size == expanded == ((side+3)//4)**2 * 16
        assert offset >= 80 + levels*24 and offset % 16 == 0 and offset+size == end
        block = b[offset:offset+size]
        end = offset
        entries.append(dict(width=side, bytes=size, offset=offset,
                            sha256=hashlib.sha256(block).hexdigest()))
        if i:
            continue
        if fmt == 141:
            pixels = np.array(Image.frombytes("RGB", (w, w), block, "bcn", (5, "BC5")))
            for y in range(0, h, 256):
                stripe = pixels[y:y+256]
                xy = stripe[:, :, :2].astype("f")/127.5 - 1.
                stripe[:, :, 2] = np.rint(127.5*(1+np.sqrt(np.maximum(0., 1.-(xy*xy).sum(2)))))
            image = Image.fromarray(pixels)
        else:
            image = Image.frombytes("RGBA", (w, w), block, "bcn", (7, "BC7"))
            if path.stem not in ("F5E_Markings_Color", "F5E_Optics_Color"):
                # BC7 may round an opaque alpha down by one code. OPAQUE ignores it.
                assert image.getextrema()[3][0] >= 254
                image = image.convert("RGB")
    return image, dict(name=path.name, sha256=digest(path), vkFormat=fmt, side=w,
                       bytes=len(b), gpu_bytes=sum(row["bytes"] for row in entries),
                       mip_count=levels, mips=entries, decoded_sha256=hashlib.sha256(image.tobytes()).hexdigest())


def decode():
    air = master()
    PNG.mkdir(exist_ok=True)
    inventory = []
    for im in air.doc["images"]:
        image, row = read_ktx(L0.parent / im["uri"])
        target = PNG / (im["name"]+".png")
        image.save(target, compress_level=2)
        row.update(png_sha256=digest(target))
        inventory.append(row)
        print(row["name"], row["side"], row["mip_count"], flush=True)
    by_digest = {r["sha256"]: r for r in inventory}
    assert len(by_digest) == 20
    report = {k: sum(r[k] for r in by_digest.values()) for k in ("bytes", "gpu_bytes", "mip_count")}
    print(report)
    dump(WORK/"maps.json", dict(**report, products=inventory))
    return inventory


def embed(level, inventory):
    path = product(level)
    air = File(path)
    blob = bytearray(air.bin)
    for desc, row in zip(air.doc["images"], inventory, strict=True):
        file = path.parent/desc.pop("uri")
        assert row["sha256"] == digest(file)
        png = PNG / (desc["name"] + ".png")
        assert row["png_sha256"] == digest(png)
        blob += b"\0" * (-len(blob) % 4)
        desc.update(bufferView=len(air.doc["bufferViews"]), mimeType="image/png")
        air.doc["bufferViews"].append(dict(buffer=0, byteOffset=len(blob), byteLength=png.stat().st_size))
        blob.extend(png.read_bytes())
    CONTROL.mkdir(exist_ok=True)
    result = product(level, CONTROL)
    write_glb(result, air.doc, blob)
    check = File(result)
    assert check.bin[:len(air.bin)] == air.bin
    print(result.name, digest(result), flush=True)


if __name__ == "__main__":
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse", action="store_true")
    parser.add_argument("levels", nargs="*", type=int)
    args = parser.parse_args()
    inventory = (json.loads((WORK/"maps.json").read_bytes())["products"] if args.reuse else decode())
    for level in args.levels or range(4):
        embed(level, inventory)
