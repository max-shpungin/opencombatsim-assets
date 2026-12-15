"""Catmull-Clark quad control-cage subdivision, station-spline lofting, and monotonic LOD0..LOD3 decimation builders.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""

from __future__ import annotations

import math
import re
from typing import Sequence

_LOD_SUFFIX_RE = re.compile(r"_LOD\d+$")


def build_subd_control_cage(
    name: str,
    verts_m: Sequence[tuple[float, float, float]],
    faces: Sequence[Sequence[int]],
    edge_creases: Sequence[tuple[int, int, float]] = (),
    subd_levels: int = 2,
    material=None,
    location_m: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    apply_modifiers: bool = True,
    parent=None,
):
    """Build a compound-curved ergonomic mesh (HOTAS grip, seat shell, canopy bow) from a diffable quad control cage."""
    import bmesh
    import bpy

    mesh = bpy.data.meshes.new(f"{name}_CageMesh")
    bm = bmesh.new()
    bm_verts = [bm.verts.new(tuple(float(c) for c in v)) for v in verts_m]
    bm.verts.ensure_lookup_table()

    for f_idx in faces:
        f = bm.faces.new([bm_verts[i] for i in f_idx])
        f.smooth = True

    bm.edges.ensure_lookup_table()
    if edge_creases:
        crease_layer = bm.edges.layers.float.get("crease_edge") or bm.edges.layers.float.new("crease_edge")
        crease_map = {(min(a, b), max(a, b)): float(w) for a, b, w in edge_creases}
        for e in bm.edges:
            key = (min(e.verts[0].index, e.verts[1].index), max(e.verts[0].index, e.verts[1].index))
            if key in crease_map:
                e[crease_layer] = max(0.0, min(1.0, crease_map[key]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if material is not None:
        obj.data.materials.append(material)

    if subd_levels > 0:
        mod = obj.modifiers.new(name="OCS_CatmullClark", type="SUBSURF")
        mod.subdivision_type = "CATMULL_CLARK"
        mod.levels = int(subd_levels)
        mod.render_levels = int(subd_levels)
        if apply_modifiers:
            bpy.context.view_layer.objects.active = obj
            obj.select_set(True)
            bpy.ops.object.modifier_apply(modifier=mod.name)
            obj.select_set(False)

    obj.location = location_m
    obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    if parent is not None:
        obj.parent = parent
    return obj


def loft_station_profiles(
    name: str,
    station_rings_m: Sequence[Sequence[tuple[float, float, float]]],
    closed_ring: bool = True,
    cap_ends: bool = True,
    crease_ring_indices: Sequence[tuple[int, float]] = (),
    subd_levels: int = 1,
    material=None,
    location_m: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    parent=None,
):
    """Loft N equal-count cross-section station rings (Shark-Nose fuselage, blended chine, or contoured grip barrel)."""
    if len(station_rings_m) < 2:
        raise ValueError("loft_station_profiles requires at least 2 station rings.")
    n_pts = len(station_rings_m[0])
    if n_pts < 3 or any(len(r) != n_pts for r in station_rings_m):
        raise ValueError("All station rings in loft_station_profiles must share identical vertex count >= 3.")

    verts: list[tuple[float, float, float]] = []
    for ring in station_rings_m:
        verts.extend(ring)

    faces: list[list[int]] = []
    n_rings = len(station_rings_m)
    seg_limit = n_pts if closed_ring else (n_pts - 1)
    for ri in range(n_rings - 1):
        b0 = ri * n_pts
        b1 = (ri + 1) * n_pts
        for si in range(seg_limit):
            sn = (si + 1) % n_pts
            faces.append([b0 + si, b0 + sn, b1 + sn, b1 + si])

    if cap_ends and closed_ring:
        faces.append(list(reversed(range(0, n_pts))))
        last_base = (n_rings - 1) * n_pts
        faces.append(list(range(last_base, last_base + n_pts)))

    creases: list[tuple[int, int, float]] = []
    for ring_idx, weight in crease_ring_indices:
        if 0 <= ring_idx < n_rings:
            base = ring_idx * n_pts
            for si in range(seg_limit):
                sn = (si + 1) % n_pts
                creases.append((base + si, base + sn, weight))

    return build_subd_control_cage(
        name=name,
        verts_m=verts,
        faces=faces,
        edge_creases=creases,
        subd_levels=subd_levels,
        material=material,
        location_m=location_m,
        rot_deg=rot_deg,
        parent=parent,
    )


def _object_tri_count(obj) -> int:
    if obj.type != "MESH" or obj.data is None:
        return 0
    return sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)


def _apply_collapse_decimate(obj, ratio: float, mod_name: str) -> None:
    import bpy

    dec = obj.modifiers.new(name=mod_name, type="DECIMATE")
    dec.decimate_type = "COLLAPSE"
    dec.ratio = max(0.01, min(1.0, float(ratio)))
    dec.use_collapse_triangulate = True
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=dec.name)
    obj.select_set(False)


def generate_monotonic_lod_chain(
    source_objects: Sequence,
    ratios: Sequence[float] = (1.0, 0.45, 0.18, 0.06),
) -> list[list]:
    """Build LOD0..LODk object groups with remapped intra-tier hierarchy, canonical LOD0 names, and strictly decreasing triangle counts (`tris[k] < tris[k-1]`)."""
    import bpy

    tiers: list[list] = []
    prev_total_tris: int | None = None

    for level_idx, ratio in enumerate(ratios):
        if level_idx == 0 and float(ratio) >= 0.999:
            # Keep source_objects in place for LOD0 so canonical required_node_name(s) stay exact (zero `_LOD0` suffix).
            tier_objs = list(source_objects)
        else:
            tier_col_name = f"OCS_LOD{level_idx}"
            tier_col = bpy.data.collections.get(tier_col_name) or bpy.data.collections.new(tier_col_name)
            if tier_col.name not in bpy.context.scene.collection.children:
                bpy.context.scene.collection.children.link(tier_col)

            src_to_dup: dict = {}
            tier_objs = []
            for src in source_objects:
                dup = src.copy()
                if src.data is not None:
                    dup.data = src.data.copy()
                canonical = _LOD_SUFFIX_RE.sub("", src.name)
                dup.name = f"{canonical}_LOD{level_idx}"
                tier_col.objects.link(dup)
                src_to_dup[src] = dup
                tier_objs.append(dup)

            # Remap parent pointers strictly inside this LOD tier so articulated hierarchies stay self-contained.
            for src, dup in src_to_dup.items():
                if src.parent in src_to_dup:
                    dup.parent = src_to_dup[src.parent]
                    dup.matrix_parent_inverse = src.matrix_parent_inverse.copy()

            for dup in tier_objs:
                if dup.data is not None and dup.type == "MESH" and float(ratio) < 0.999:
                    _apply_collapse_decimate(dup, float(ratio), f"OCS_Decimate_LOD{level_idx}")

        curr_tris = sum(_object_tri_count(o) for o in tier_objs)
        if prev_total_tris is not None and curr_tris >= prev_total_tris:
            # Iteratively tighten decimation on the largest mesh(es) in this tier so aggregate tris strictly decrease.
            for attempt in range(4):
                mesh_objs = sorted([o for o in tier_objs if _object_tri_count(o) > 4], key=_object_tri_count, reverse=True)
                if not mesh_objs:
                    break
                target_factor = max(0.25, min(0.80, (prev_total_tris - 1) / float(max(1, curr_tris))))
                for candidate in mesh_objs[: max(1, len(mesh_objs) // 2)]:
                    _apply_collapse_decimate(candidate, target_factor, f"OCS_StrictMono_{level_idx}_{attempt}")
                curr_tris = sum(_object_tri_count(o) for o in tier_objs)
                if curr_tris < prev_total_tris:
                    break

        if curr_tris <= 0:
            raise RuntimeError(f"LOD{level_idx} collapsed to 0 triangles; increase base cage density or LOD ratio.")
        if prev_total_tris is not None and curr_tris >= prev_total_tris:
            raise RuntimeError(
                f"Non-monotonic LOD chain at LOD{level_idx}: {curr_tris} tris >= previous tier ({prev_total_tris} tris)."
            )
        prev_total_tris = curr_tris
        tiers.append(tier_objs)

    return tiers


def export_lod_tier_glb(tier_objects: Sequence, filepath, copyright_str: str) -> None:
    """Export a single LOD tier to `.glb` while temporarily restoring exact canonical node names (`ocs_canonical_name`)."""
    import bpy

    saved_this_tier: list[tuple[object, str]] = []
    parked_others: list[tuple[object, str]] = []
    tier_set = set(tier_objects)
    wanted_names = {_LOD_SUFFIX_RE.sub("", o.name) for o in tier_objects}

    try:
        for other in list(bpy.data.objects):
            if other not in tier_set and other.name in wanted_names:
                parked_others.append((other, other.name))
                other.name = f"__ocs_parked_{id(other)}_{other.name}"

        for obj in tier_objects:
            canon = _LOD_SUFFIX_RE.sub("", obj.name)
            if obj.name != canon:
                saved_this_tier.append((obj, obj.name))
                obj.name = canon

        bpy.ops.object.select_all(action="DESELECT")
        for obj in tier_objects:
            obj.select_set(True)
        if tier_objects:
            bpy.context.view_layer.objects.active = tier_objects[0]

        bpy.ops.export_scene.gltf(
            filepath=str(filepath),
            export_format="GLB",
            use_selection=True,
            export_yup=True,
            export_extras=True,
            export_copyright=copyright_str,
        )
    finally:
        for obj, old_name in reversed(saved_this_tier):
            obj.name = old_name
        for other, old_name in reversed(parked_others):
            other.name = old_name
        bpy.ops.object.select_all(action="DESELECT")
