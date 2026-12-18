"""P-03 editor entry point. Run via run.py and UnrealEditor-Cmd -ExecutePythonScript.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from collections import Counter
import json
from pathlib import Path
import sys
import uuid

import unreal as ue

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from source_contract import require, read_source
from capture import render, VIEWS

ROOT = HERE.parents[1]
OUT = HERE.parent / "p03_ue5_interchange_parity" / "_renders"
MANAGER = ue.InterchangeManager.get_interchange_manager_scripted()
ASSETS = ue.get_editor_subsystem(ue.EditorAssetSubsystem)
DISPLAY = {"OCS_HUD", "OCS_MFD_LEFT", "OCS_MFD_RIGHT", "OCS_MFD_CENTER", "OCS_RWR", "OCS_DED", "OCS_EICAS"}
TOLERANCE = .001  # UU


def measure(mesh, expected, source):
    name = mesh.get_name()
    data = mesh.get_editor_property("asset_import_data")
    require(isinstance(data, ue.InterchangeAssetImportData), f"{name}: non-Interchange asset")
    require(Path(data.get_first_filename()).resolve() == source, f"{name}: different source")
    # Compare signed world bounds after the same +90 degree yaw as the scene.
    box = mesh.get_bounding_box()
    bounds = [-box.max.y, box.min.x, box.min.z, -box.min.y, box.max.x, box.max.z]
    error = max(abs(a-b) for a, b in zip(bounds, expected["bounds"]))
    require(error <= TOLERANCE, f"{name}: bounds drift {error} UU")
    bindings = []
    for i, slot in enumerate(mesh.static_materials):
        key = str(slot.material_slot_name)
        material = mesh.get_material(i)
        require(material and material.get_name() == key and mesh.get_material_index(key) == i,
                f"{name}: unbound slot {key}")
        bindings.append(key)
    require(bindings == expected["slots"], f"{name}: material mismatch {bindings}")
    tags = {}
    prefix = f"INTERCHANGE.{name}."
    for key, value in ASSETS.get_metadata_tag_values(mesh).items():
        if ".ocs_" in str(key):
            require(str(key).startswith(prefix), f"{name}: unexpected tag {key}")
            tags[str(key)[len(prefix):]] = str(value)
    extras = expected["extras"]
    require(tags.keys() == extras.keys(), f"{name}: property set changed {tags} vs {extras}")
    for key, value in extras.items():
        actual = tags[key] if isinstance(value, str) else float(tags[key])
        require(actual == value, f"{name}: {key} changed from {value} to {actual}")
    return {"bounds_uu": [round(v, 6) for v in bounds], "error_uu": round(error, 8),
            "slots": bindings, "native_tags": tags}


def check_maps(objects, images, bindings):
    textures = {o.get_name(): o for o in objects if isinstance(o, ue.Texture2D)}
    require(set(textures) == set(images), "Missing or unexpected textures")
    results = {}
    for name, tex in sorted(textures.items()):
        srgb = tex.get_editor_property("srgb")
        flip = tex.get_editor_property("flip_green_channel")
        compression = tex.get_editor_property("compression_settings")
        normal = name.endswith("_Normal")
        require(srgb == name.endswith("_Color") and flip == normal, f"{name}: color space/green")
        require(normal == (compression == ue.TextureCompressionSettings.TC_NORMALMAP),
                f"{name}: normal compression")
        results[name] = {"sRGB": srgb, "flip_green_channel": flip, "normal_map": normal}
    materials = {o.get_name(): o for o in objects if isinstance(o, ue.MaterialInstanceConstant)}
    for name, expected in bindings.items():
        params = materials[name].get_editor_property("texture_parameter_values")
        actual = {str(p.parameter_info.name): p.parameter_value.get_name() for p in params}
        require(actual == expected, f"{name}: texture wiring changed {actual}")
    return results


def exercise(path, destination):
    records, images, bindings, digest = read_source(path)
    params = ue.ImportAssetParameters()
    params.is_automated = True
    source = MANAGER.create_source_data(str(path))
    translator = MANAGER.get_translator_for_source_data(source).get_class().get_name()
    objects = MANAGER.import_asset(destination, source, params)
    require(objects, f"{path.name}: import failed")
    require(ASSETS.save_loaded_assets(objects, False), "Unable to save initial packages")
    meshes = {o.get_name(): o for o in objects if isinstance(o, ue.StaticMesh)}
    require(meshes.keys() == records.keys(), f"Node mismatch {meshes.keys() ^ records.keys()}")
    initial = {n: measure(meshes[n], row, path) for n, row in records.items()}
    maps = check_maps(objects, images, bindings)
    # Use the saved source and pipeline for each package. Never inject source extras.
    for name, mesh in meshes.items():
        package = mesh.get_path_name()
        result = MANAGER.reimport_asset(mesh, params)
        require(result and package in [o.get_path_name() for o in result],
                f"{name}: reimport did not return the requested package")
        meshes[name] = ASSETS.load_asset(package)
    require(ASSETS.save_loaded_assets(list(meshes.values()), False), "Unable to save reimports")
    final = {n: measure(meshes[n], row, path) for n, row in records.items()}
    require(initial == final, f"{path.name}: reimport changed the observed state")
    require(check_maps(objects, images, bindings) == maps, "Reimport changed texture settings")
    display = {n: s for n, item in final.items() for s in item["slots"] if s in DISPLAY}
    counts = Counter(k for item in final.values() for k in item["native_tags"])
    result = {
        "file": path.relative_to(ROOT).as_posix(), "sha256": digest, "translator": translator,
        "mesh_imports": len(initial), "mesh_reimports": len(final), "unchanged": initial == final,
        "max_bounds_error_uu": max(r["error_uu"] for r in final.values()),
        "material_slots": sum(len(r["slots"]) for r in final.values()),
        "display_bindings": display, "fields": dict(counts), "native_field_count": counts.total(),
        "textures": maps, "texture_parameters": bindings, "nodes": final,
    }
    ue.log(f"P-03 verified {len(meshes)} meshes and {counts.total()} fields in {path.name}")
    return result, meshes, {name: row["root"] for name, row in records.items()}


def main():
    OUT.mkdir(exist_ok=True)
    # Keep independent runs separate, with no deletion of existing editor packages.
    dest = "/Game/P03/Run_" + uuid.uuid4().hex[:10]
    cockpit, _, _ = exercise(ROOT / "assets/cockpits/generic_2seat_blockout.glb", dest)
    panel, meshes, groups = exercise(HERE.parent / "p02_f5e_gear_flap_panel/f5e_gear_flap_panel.glb", dest)
    require(len(cockpit["display_bindings"]) == 6 and not panel["display_bindings"], "Display count")
    require([r["fields"]["ocs_control_id"] for r in (cockpit, panel)] == [10, 12], "Control count")
    render(meshes, groups, OUT)
    report = {
        "task": "P-03", "engine": ue.SystemLibrary.get_engine_version(),
        "import": "InterchangeManager.import_asset then reimport_asset for every static mesh",
        "mapping": "glTF (x,y,z) m -> baked (x,z,y) * 100 UU -> actor yaw +90 -> (-z,x,y) * 100 UU",
        "bounds_tolerance_uu": TOLERANCE,
        "metadata": "Native INTERCHANGE.<mesh>.ocs_* strings. Numeric source values compared numerically.",
        "assets": [cockpit, panel],
        "views": VIEWS,
    }
    (OUT / "editor.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
