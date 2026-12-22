# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Original 16 px channel probes. libktx (Blender 5.3) writes the container and ETC1S."""
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import struct

# Distinct channel values, non-neutral +Y. RGB in encoded space.
SAMPLES = {"Color": (213, 89, 43), "ORM": (39, 127, 221), "Normal": (97, 191, 234)}
NATIVE = {"Color": 146, "ORM": 145, "Normal": 141}  # Vulkan BC7 SRGB, UNORM, BC5 UNORM


def block(role):
    if role == "Normal":
        return b"".join(bytes([x, x]) + bytes(6) for x in SAMPLES[role][:2])
    # BC7 mode 6, identical endpoints, shared per-endpoint low bits of 1.
    value = 1 << 6
    for i, channel in enumerate((*SAMPLES[role], 255)):
        value |= ((channel >> 1) * 129) << (7 + i*14)
    return (value | (3 << 63)).to_bytes(16, "little")


def ktx(path, role, basis):
    directory = Path(os.environ.get("KTX_BIN", "C:/Program Files/Blender Foundation/Blender 5.3/blender.shared"))
    with os.add_dll_directory(str(directory)):
        lib = C.CDLL(str(directory / "ktx.dll"))
    lib.ktxTexture_GetData.restype = C.c_void_p
    lib.ktxTexture_GetDataSize.restype = C.c_size_t
    lib.ktxTexture2_NeedsTranscoding.restype = C.c_bool
    fmt = (43 if role == "Color" else 37) if basis else NATIVE[role]
    # ktxTextureCreateInfo on Win64. No custom DFD and no array.
    info = struct.pack("<IIQ7I2B6x", 0, fmt, 0, 16, 16, 1, 2, 5, 1, 1, 0, 0)
    tex = C.c_void_p()

    def check(code):
        if code:
            raise ValueError((path, code))

    check(lib.ktxTexture2_Create(info, 1, C.byref(tex)))
    try:
        size = lib.ktxTexture_GetDataSize(tex)
        unit = bytes((*SAMPLES[role], 255)) if basis else block(role)
        assert size == (1364 if basis else 368), size
        C.memmove(lib.ktxTexture_GetData(tex), unit * (size // len(unit)), size)
        if basis:
            check(lib.ktxTexture2_CompressBasis(tex, 200))
        check(lib.ktxTexture2_WriteToNamedFile(tex, str(path).encode()))
    finally:
        lib.ktxTexture2_Destroy(tex)
    check(lib.ktxTexture2_CreateFromNamedFile(str(path).encode(), 1, C.byref(tex)))
    try:
        assert bool(lib.ktxTexture2_NeedsTranscoding(tex)) == basis
        if basis:
            check(lib.ktxTexture2_TranscodeBasis(tex, 13, 0))  # RGBA32
            decoded = C.string_at(lib.ktxTexture_GetData(tex), 3)
            assert max(abs(x-y) for x, y in zip(decoded, SAMPLES[role])) < 20, decoded
        else:
            assert C.string_at(lib.ktxTexture_GetData(tex), size) == unit * (size // 16)
    finally:
        lib.ktxTexture2_Destroy(tex)


def generate(out):
    from PIL import Image
    from inspect_f5 import fixtures
    raw = fixtures()["p11"].read_bytes()
    notice = json.loads(raw[20:20+int.from_bytes(raw[12:16], "little")])["asset"]["copyright"]
    for kind in ("PNG", "Basis", "Native"):
        blob, views, images, textures = bytearray(), [], [], []

        def append(payload):
            i = len(views)
            views.append(dict(buffer=0, byteOffset=len(blob), byteLength=len(payload)))
            blob.extend(payload)
            blob.extend(bytes(-len(blob) % 4))
            return i

        append(struct.pack("<9f", 0, 0, 0, 1, 0, 0, 0, 1, 0))
        append(struct.pack("<6f", 0, 0, 1, 0, 0, 1))
        append(struct.pack("<3H", 0, 1, 2))
        for i, (role, rgb) in enumerate(SAMPLES.items()):
            stem = kind + role
            if kind == "PNG":
                path = out / (stem + ".png")
                Image.new("RGB", (16, 16), rgb).save(path)
                images.append(dict(bufferView=append(path.read_bytes()), mimeType="image/png", name=stem))
            else:
                path = out / (stem + ".ktx2")
                ktx(path, role, kind == "Basis")
                if kind == "Basis":
                    images.append(dict(bufferView=append(path.read_bytes()), mimeType="image/ktx2", name=stem))
                else:
                    images.append(dict(uri=path.name, name=stem))
            textures.append(dict(extensions={"KHR_texture_basisu": dict(source=i)}) if kind == "Basis" else dict(source=i))
        doc = dict(asset=dict(version="2.0", copyright=notice), scene=0, scenes=[dict(nodes=[0])],
                   nodes=[dict(name="Tile", mesh=0)], materials=[dict(name=kind + "Probe",
                   pbrMetallicRoughness=dict(baseColorTexture=dict(index=0), metallicRoughnessTexture=dict(index=1)),
                   occlusionTexture=dict(index=1), normalTexture=dict(index=2))],
                   meshes=[dict(name="Diagnostic", primitives=[dict(attributes=dict(POSITION=0, TEXCOORD_0=1),
                                                                   indices=2, material=0)])],
                   buffers=[dict(byteLength=len(blob))], bufferViews=views, images=images, textures=textures,
                   accessors=[dict(bufferView=0, componentType=5126, count=3, type="VEC3", min=[0]*3, max=[1,1,0]),
                              dict(bufferView=1, componentType=5126, count=3, type="VEC2"),
                              dict(bufferView=2, componentType=5123, count=3, type="SCALAR")])
        if kind == "Basis":
            doc["extensionsUsed"] = doc["extensionsRequired"] = ["KHR_texture_basisu"]
        header = json.dumps(doc).encode()
        header += b" " * (-len(header) % 4)
        (out / (kind + ".glb")).write_bytes(struct.pack("<4sIII4s", b"glTF", 2, len(header)+len(blob)+28,
                       len(header), b"JSON") + header + struct.pack("<I4s", len(blob), b"BIN\0") + blob)


def probe(out, token):
    import unreal as ue
    results = {}
    for name in ["PNG.glb", "Basis.glb", "Native.glb"] + [f"Native{k}.ktx2" for k in SAMPLES]:
        path = out / name
        task = ue.AssetImportTask()
        task.filename = str(path)
        task.destination_path = f"/Game/P11/{token}_{path.stem}"
        task.automated = True
        task.save = False
        ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        ue.AutomationLibrary.finish_loading_before_screenshot()
        row = results[name] = dict(bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                   assets=[], bindings={})
        for item in task.get_objects():
            row["assets"].append(item.get_name())
            if isinstance(item, ue.StaticMesh):
                for slot in item.get_editor_property("static_materials"):
                    material = slot.material_interface
                    if not isinstance(material, ue.MaterialInstanceConstant):
                        continue
                    for p in material.get_editor_property("texture_parameter_values"):
                        tex = p.parameter_value
                        if tex:
                            row["bindings"][str(p.parameter_info.name)] = dict(
                                name=tex.get_name(), srgb=tex.get_editor_property("srgb"),
                                flip_green=tex.get_editor_property("flip_green_channel"),
                                compression=str(tex.get_editor_property("compression_settings")))
        (out / "probe.json").write_text(json.dumps(results, indent=2))
    return results
