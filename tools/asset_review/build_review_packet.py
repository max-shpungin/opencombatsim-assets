#!/usr/bin/env python3
"""Build a self-contained offline strict-CSP visual review packet (review_packet.html <= 20 MB).

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import datetime as dt
import html
import json
import mimetypes
import struct
import sys
import tomllib
from pathlib import Path

MAX_HTML_BYTES = 20 * 1024 * 1024
GATE_1D_TOKENS = (
    "Max Shpungin",
    "CC BY-NC 4.0",
    "https://creativecommons.org/licenses/by-nc/4.0/",
    "Section 5",
)


def inspect_glb_header(glb_bytes: bytes) -> dict:
    if len(glb_bytes) < 20:
        raise ValueError("GLB file truncated (< 20 bytes)")
    magic, version, _total_len, chunk_len, chunk_type = struct.unpack("<4sIIII", glb_bytes[:20])
    if magic != b"glTF" or version != 2 or chunk_type != 0x4E4F534A or 20 + chunk_len > len(glb_bytes):
        raise ValueError("Invalid glTF 2.0 binary container header")
    doc = json.loads(glb_bytes[20 : 20 + chunk_len].decode("utf-8"))
    copyright_str = (doc.get("asset") or {}).get("copyright", "") or ""
    copyright_ok = all(tok in copyright_str for tok in GATE_1D_TOKENS)

    controls = []
    displays = set()
    meshes = doc.get("meshes") or []
    materials = doc.get("materials") or []
    accessors = doc.get("accessors") or []
    total_tris = 0
    prim_count = 0

    for node in doc.get("nodes") or []:
        nname = node.get("name") or "unnamed"
        extras = node.get("extras") or {}
        if isinstance(extras, dict) and isinstance(extras.get("ocs_control_id"), str):
            controls.append({
                "node_name": nname,
                "control_id": extras["ocs_control_id"],
                "control_kind": str(extras.get("ocs_control_kind", "momentary")),
                "seat_id": int(extras.get("ocs_seat_id", 0)),
                "axis": extras.get("ocs_axis"),
                "range_deg": extras.get("ocs_range_deg"),
                "detents": extras.get("ocs_detents"),
            })
        midx = node.get("mesh")
        if isinstance(midx, int) and 0 <= midx < len(meshes):
            for prim in meshes[midx].get("primitives") or []:
                prim_count += 1
                mat_idx = prim.get("material")
                if isinstance(mat_idx, int) and 0 <= mat_idx < len(materials):
                    mname = materials[mat_idx].get("name") or ""
                    if (
                        mname in ("OCS_HUD", "OCS_RWR", "OCS_DED", "OCS_EICAS")
                        or mname.startswith("OCS_MFD_")
                    ):
                        displays.add(mname)
                mode = prim.get("mode", 4)
                acc_idx = prim.get("indices")
                if acc_idx is None:
                    acc_idx = (prim.get("attributes") or {}).get("POSITION")
                if isinstance(acc_idx, int) and 0 <= acc_idx < len(accessors):
                    cnt = int(accessors[acc_idx].get("count", 0))
                    if mode == 4:
                        total_tris += cnt // 3
                    elif mode in (5, 6):
                        total_tris += max(0, cnt - 2)

    return {
        "copyright": copyright_str,
        "copyright_ok": copyright_ok,
        "node_count": len(doc.get("nodes") or []),
        "primitive_count": prim_count,
        "triangle_count": total_tris,
        "texture_count": len(doc.get("images") or []),
        "displays": sorted(displays),
        "controls": sorted(controls, key=lambda c: (c["seat_id"], c["control_id"])),
    }


def encode_image_data_uri(img_path: Path) -> str:
    resolved = img_path.resolve()
    norm_parts = {p.lower() for p in resolved.parts}
    if "reference_docs" in norm_parts or "reference_repos" in norm_parts:
        raise ValueError(
            f"Clean-room firewall violation: refusing to embed reference_docs/ imagery `{img_path}` in review_packet.html"
        )
    raw = img_path.read_bytes()
    if b"OCS_REF_COMPARISON_SHEET" in raw:
        raise ValueError(
            f"Clean-room firewall violation: `{img_path}` is a side-by-side reference comparison sheet (`OCS_REF_COMPARISON_SHEET`); "
            "pass strictly clean-room WebGL2/UE5 captures to --browser-shot / --ue5-shot."
        )
    mime, _ = mimetypes.guess_type(img_path.name)
    if not mime or not mime.startswith("image/"):
        mime = "image/png"
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:{mime};base64,{b64}"


def load_wav_clip(wav_path: Path) -> dict:
    raw = wav_path.read_bytes()
    if len(raw) < 44 or raw[0:4] != b"RIFF" or raw[8:12] != b"WAVE":
        raise ValueError(f"Invalid WAV container header: {wav_path}")
    offset = 12
    audio_fmt = 0
    ch = 0
    sr = 0
    bits = 0
    data_len = 0
    saw_fmt = False
    saw_data = False
    while offset + 8 <= len(raw):
        cid = raw[offset : offset + 4]
        clen = struct.unpack("<I", raw[offset + 4 : offset + 8])[0]
        offset += 8
        if offset + clen > len(raw):
            break
        payload = raw[offset : offset + clen]
        if cid == b"fmt " and len(payload) >= 16:
            audio_fmt, ch, sr, _br, _ba, bits = struct.unpack("<HHIIHH", payload[:16])
            saw_fmt = True
        elif cid == b"data":
            data_len = clen
            saw_data = True
        offset += clen + (clen % 2)
    if not saw_fmt or not saw_data:
        raise ValueError(f"WAV missing fmt or data chunk: {wav_path}")
    if audio_fmt not in (1, 3):
        raise ValueError(f"Unsupported WAV format {audio_fmt} (expected PCM=1 or IEEE float=3): {wav_path}")
    bytes_per_frame = ch * max(1, bits // 8)
    dur = (data_len / float(bytes_per_frame)) / float(sr) if (sr > 0 and bytes_per_frame > 0) else 0.0
    return {
        "name": wav_path.name,
        "audio_format": audio_fmt,
        "sample_rate_hz": sr,
        "channels": ch,
        "bits_per_sample": bits,
        "duration_sec": round(dur, 4),
        "bytes": len(raw),
        "b64": base64.b64encode(raw).decode("ascii"),
    }


def build_html(payload: dict) -> str:
    title_esc = html.escape(payload["title"])
    payload_json = json.dumps(payload, separators=(",", ":")).replace("</", "<\\/")

    page = f"""<!--
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
-->
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta http-equiv="Content-Security-Policy" content="__CSP__" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{title_esc} — OpenCombatSim Visual Review Packet</title>
<style>
  :root {{
    --bg-0: #070b10;
    --bg-1: #0d141c;
    --bg-2: #141f2b;
    --bg-3: #1b2938;
    --border: #243547;
    --text-0: #e7f0f7;
    --text-1: #9bb0c4;
    --text-2: #6d8296;
    --emerald: #10b981;
    --emerald-bright: #34d399;
    --emerald-bg: rgba(16, 185, 129, 0.14);
    --amber: #f59e0b;
    --amber-bright: #fbbf24;
    --amber-bg: rgba(245, 158, 11, 0.15);
    --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
    --font-mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  }}
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0; padding: 0; height: 100%; background: var(--bg-0); color: var(--text-0);
    font-family: var(--font-sans); font-size: 13px; overflow: hidden;
  }}
  .app {{
    display: grid;
    grid-template-rows: 52px 1fr 30px;
    height: 100vh; width: 100vw;
  }}
  header {{
    display: flex; align-items: center; justify-content: space-between;
    padding: 0 16px; background: var(--bg-1); border-bottom: 1px solid var(--border);
    gap: 12px;
  }}
  .brand {{ display: flex; align-items: center; gap: 10px; min-width: 0; }}
  .brand-mark {{
    width: 10px; height: 10px; border-radius: 2px; background: var(--emerald);
    box-shadow: 0 0 10px rgba(16, 185, 129, 0.7); flex: 0 0 auto;
  }}
  .brand-title {{
    font-weight: 700; font-size: 14px; letter-spacing: 0.02em; white-space: nowrap;
    overflow: hidden; text-overflow: ellipsis;
  }}
  .badge {{
    display: inline-flex; align-items: center; gap: 5px;
    padding: 3px 8px; border-radius: 999px; font-family: var(--font-mono); font-size: 11px;
    border: 1px solid var(--border); background: var(--bg-2); color: var(--text-1);
    white-space: nowrap;
  }}
  .badge.ok {{
    border-color: rgba(16, 185, 129, 0.45); background: var(--emerald-bg); color: var(--emerald-bright);
  }}
  .badge.warn {{
    border-color: rgba(245, 158, 11, 0.5); background: var(--amber-bg); color: var(--amber-bright);
  }}
  .header-meta {{ display: flex; align-items: center; gap: 8px; flex-wrap: nowrap; }}
  .workspace {{
    display: grid; grid-template-columns: 1fr 360px; min-height: 0; overflow: hidden;
  }}
  .viewport-pane {{
    position: relative; display: flex; flex-direction: column; min-width: 0; min-height: 0;
    background: radial-gradient(circle at 50% 35%, #121c27 0%, #070b10 100%);
  }}
  .toolbar {{
    display: flex; flex-wrap: wrap; align-items: center; gap: 10px;
    padding: 8px 12px; background: rgba(13, 20, 28, 0.92);
    border-bottom: 1px solid var(--border); z-index: 2;
  }}
  .tool-group {{
    display: inline-flex; align-items: center; gap: 4px; padding-right: 10px;
    border-right: 1px solid var(--border);
  }}
  .tool-group:last-child {{ border-right: none; padding-right: 0; }}
  .tool-label {{
    font-size: 10px; text-transform: uppercase; letter-spacing: 0.08em;
    color: var(--text-2); margin-right: 4px; font-weight: 600;
  }}
  button.pill {{
    appearance: none; border: 1px solid var(--border); background: var(--bg-2);
    color: var(--text-1); padding: 4px 9px; border-radius: 5px; font-size: 11px;
    font-family: var(--font-mono); cursor: pointer; transition: all 120ms ease;
  }}
  button.pill:hover {{ border-color: var(--emerald); color: var(--text-0); }}
  button.pill.active {{
    background: var(--emerald-bg); border-color: var(--emerald); color: var(--emerald-bright);
    box-shadow: inset 0 0 0 1px rgba(16, 185, 129, 0.25);
  }}
  button.pill.amber.active, button.pill.amber:hover {{
    background: var(--amber-bg); border-color: var(--amber); color: var(--amber-bright);
  }}
  button.pill:disabled {{ opacity: 0.4; cursor: not-allowed; }}
  .canvas-wrap {{ position: relative; flex: 1 1 auto; min-height: 0; overflow: hidden; }}
  canvas#gl-canvas {{ display: block; width: 100%; height: 100%; cursor: grab; }}
  canvas#gl-canvas:active {{ cursor: grabbing; }}
  .viewport-hud {{
    position: absolute; left: 12px; bottom: 12px; pointer-events: none;
    display: flex; flex-direction: column; gap: 4px;
    background: rgba(7, 11, 16, 0.72); border: 1px solid var(--border);
    border-radius: 6px; padding: 7px 10px; font-family: var(--font-mono); font-size: 11px;
    color: var(--text-1);
  }}
  .viewport-hud strong {{ color: var(--emerald-bright); }}
  .viewport-help {{
    position: absolute; right: 12px; bottom: 12px; pointer-events: none;
    background: rgba(7, 11, 16, 0.72); border: 1px solid var(--border);
    border-radius: 6px; padding: 6px 9px; font-family: var(--font-mono); font-size: 10px;
    color: var(--text-2);
  }}
  aside.inspector {{
    display: flex; flex-direction: column; min-height: 0; background: var(--bg-1);
    border-left: 1px solid var(--border);
  }}
  .tab-bar {{
    display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px; padding: 8px;
    border-bottom: 1px solid var(--border); background: var(--bg-1);
  }}
  .tab-btn {{
    appearance: none; border: 1px solid var(--border); background: var(--bg-2);
    color: var(--text-1); padding: 6px 4px; border-radius: 5px; font-size: 11px;
    font-weight: 600; cursor: pointer;
  }}
  .tab-btn.active {{
    background: var(--emerald-bg); border-color: var(--emerald); color: var(--emerald-bright);
  }}
  .tab-body {{ flex: 1 1 auto; overflow-y: auto; padding: 12px; display: none; }}
  .tab-body.active {{ display: block; }}
  .section-title {{
    font-size: 11px; text-transform: uppercase; letter-spacing: 0.08em;
    color: var(--amber-bright); font-weight: 700; margin: 0 0 8px 0;
  }}
  .card {{
    background: var(--bg-2); border: 1px solid var(--border); border-radius: 7px;
    padding: 10px; margin-bottom: 10px;
  }}
  .ctrl-row {{
    border: 1px solid var(--border); background: var(--bg-1); border-radius: 6px;
    padding: 8px; margin-bottom: 8px;
  }}
  .ctrl-row.selected {{ border-color: var(--amber); }}
  .ctrl-head {{
    display: flex; justify-content: space-between; align-items: center; gap: 6px;
    margin-bottom: 6px;
  }}
  .ctrl-id {{ font-family: var(--font-mono); font-size: 11px; color: var(--text-0); font-weight: 600; }}
  .ctrl-meta {{ font-family: var(--font-mono); font-size: 10px; color: var(--text-2); }}
  .ctrl-slider {{
    width: 100%; accent-color: var(--emerald); cursor: pointer; margin: 4px 0;
  }}
  .ctrl-pills {{ display: flex; gap: 5px; flex-wrap: wrap; }}
  .ctrl-filter-bar {{
    display: flex; flex-direction: column; gap: 6px; margin-bottom: 8px;
    padding-bottom: 8px; border-bottom: 1px solid var(--border);
  }}
  .ctrl-search {{
    width: 100%; padding: 5px 8px; border-radius: 5px; border: 1px solid var(--border);
    background: var(--bg-0); color: var(--text-0); font-family: var(--font-mono); font-size: 11px;
  }}
  .ctrl-search:focus {{ outline: none; border-color: var(--emerald); }}
  .kv-grid {{
    display: grid; grid-template-columns: 118px 1fr; gap: 5px 8px; font-size: 11px;
  }}
  .kv-k {{ color: var(--text-2); font-family: var(--font-mono); }}
  .kv-v {{ color: var(--text-0); font-family: var(--font-mono); word-break: break-word; }}
  .compare-stage {{
    position: relative; width: 100%; aspect-ratio: 16 / 10; border-radius: 6px;
    overflow: hidden; border: 1px solid var(--border); background: var(--bg-0);
    margin-bottom: 8px;
  }}
  .compare-slot-grid {{
    display: grid; grid-template-columns: 1fr 1fr; gap: 6px; height: 100%; padding: 6px;
  }}
  .compare-box {{
    position: relative; border: 1px solid var(--border); border-radius: 5px;
    background: var(--bg-1); overflow: hidden; display: flex; flex-direction: column;
    align-items: center; justify-content: center; text-align: center; padding: 6px;
  }}
  .compare-box img {{
    width: 100%; height: 100%; object-fit: contain; display: block;
  }}
  .compare-tag {{
    position: absolute; top: 5px; left: 5px; padding: 2px 6px; border-radius: 4px;
    font-family: var(--font-mono); font-size: 10px; background: rgba(7, 11, 16, 0.85);
    border: 1px solid var(--border); color: var(--emerald-bright);
  }}
  .compare-tag.ue5 {{ color: var(--amber-bright); }}
  .wipe-wrap {{ position: relative; width: 100%; height: 100%; }}
  .wipe-wrap img.base {{ width: 100%; height: 100%; object-fit: contain; display: block; }}
  .wipe-overlay {{
    position: absolute; inset: 0; overflow: hidden; border-right: 2px solid var(--emerald);
  }}
  .wipe-overlay img {{ width: 100%; height: 100%; object-fit: contain; display: block; }}
  .audio-row {{
    border: 1px solid var(--border); border-radius: 6px; padding: 8px; margin-bottom: 8px;
    background: var(--bg-1);
  }}
  canvas.wave {{ width: 100%; height: 34px; display: block; margin: 6px 0; border-radius: 4px; background: var(--bg-0); }}
  footer {{
    display: flex; align-items: center; justify-content: space-between; padding: 0 14px;
    background: var(--bg-1); border-top: 1px solid var(--border);
    font-family: var(--font-mono); font-size: 11px; color: var(--text-2);
  }}
  footer span.accent {{ color: var(--emerald-bright); }}
  @media (max-width: 960px) {{
    .workspace {{ grid-template-columns: 1fr; grid-template-rows: 58% 42%; }}
    aside.inspector {{ border-left: none; border-top: 1px solid var(--border); }}
  }}

  [hidden] {{ display:none !important }}
  .ctrl-heading,.large-head,.large-actions {{ display:flex;align-items:center;gap:10px;flex-wrap:wrap }}
  .ctrl-heading {{ justify-content:space-between;margin-bottom:8px }}
  .ctrl-heading h3 {{ margin:0 }}
  .compare-stage img {{ cursor:zoom-in }}
  .compare-stage .compare-tag {{ pointer-events:none }}
  .right-tag {{ left:auto;right:5px }}
  .space {{ margin-bottom:8px }}
  #meta-copyright {{ line-height:1.45 }}
  .expand {{ width:100%;margin-bottom:10px }}
  button.pill.expand {{ padding:10px;border-color:var(--emerald);color:var(--emerald-bright) }}
  #large {{ width:94vw;height:90vh;max-width:none;max-height:none;padding:16px;background:var(--bg-1);
    color:var(--text-0);border:1px solid var(--border);border-radius:12px;box-shadow:0 25px 90px #0009 }}
  #large[open] {{ display:flex;flex-direction:column;gap:12px }}
  #large::backdrop {{ background:rgba(2,6,9,.84) }}
  #large .large-head {{ justify-content:space-between }}
  #pair {{ position:relative;flex:1;min-height:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px }}
  #pair figure {{ position:relative;margin:0;min-height:0;overflow:hidden;background:#0b1119;border:1px solid var(--border);border-radius:6px }}
  #pair img {{ position:absolute;inset:0;width:100%;height:100%;object-fit:contain }}
  #pair figcaption {{ position:absolute;top:14px;left:14px;padding:6px 10px;background:var(--bg-1);color:var(--emerald-bright);
    font:12px var(--font-mono);border-radius:5px }}
  #pair figure+figure figcaption {{ left:auto;right:14px;color:var(--amber-bright) }}
  #pair:not(.split) figure {{ position:absolute;inset:0 }}
  #pair.wipe {{ cursor:ew-resize;touch-action:none }}
  #pair.wipe figure+figure {{ clip-path:inset(0 0 0 var(--cut,50%)) }}
  #pair.wipe::after {{ content:'';position:absolute;inset:0 auto 0 var(--cut,50%);width:2px;background:var(--emerald-bright) }}
  #pair.blink-a figure+figure,#pair.blink-b figure:first-child {{ visibility:hidden }}
  #large-slider {{ width:100%;accent-color:var(--emerald) }}
  .wipe-overlay {{ clip-path:inset(0 var(--right,50%) 0 0);border:0 }}
  .flight-line {{ display:grid;grid-template-columns:104px 1fr 44px;align-items:center;gap:8px;margin:12px 0;font-size:12px }}
  .flight-line output {{ color:var(--emerald-bright);font:11px var(--font-mono);text-align:right }}
  .flight-cameras {{ margin:12px 0 16px; padding:10px 0; border-block:1px solid var(--border) }}
  .flight-cameras .ctrl-meta {{ width:100%;margin-bottom:4px }}
  .flight-line input {{ width:100%;min-width:0;accent-color:var(--emerald) }}
  .studio #gl-canvas {{ position:fixed;inset:0;z-index:10;width:100vw;height:100vh }}
</style>
</head>
<body>
<div class="app">
  <header>
    <div class="brand">
      <div class="brand-mark"></div>
      <div class="brand-title" id="hdr-title">{title_esc}</div>
      <span class="badge" id="hdr-class">CLASS</span>
      <span class="badge ok" id="hdr-copyright">CC BY-NC 4.0</span>
    </div>
    <div class="header-meta">
      <span class="badge" id="hdr-stats">0 tris</span>
      <span class="badge" id="hdr-controls">0 controls</span>
      <span class="badge" id="hdr-offline">OFFLINE STRICT-CSP</span>
    </div>
  </header>

  <main class="workspace">
    <section class="viewport-pane">
      <div class="toolbar">
        <div class="tool-group" id="grp-camera">
          <span class="tool-label">Cam</span>
          <button type="button" class="pill active" data-cam="hero">3/4 Hero</button>
          <button type="button" class="pill" data-cam="pilot">Pilot Eye</button>
          <button type="button" class="pill" data-cam="wso">WSO / Aft</button>
          <button type="button" class="pill" data-cam="top">Top</button>
          <button type="button" class="pill" data-cam="closeup">Close-Up</button>
        </div>
        <div class="tool-group" id="grp-light">
          <span class="tool-label">Light</span>
          <button type="button" class="pill active" data-light="noon">Noon</button>
          <button type="button" class="pill" data-light="overcast">Overcast</button>
          <button type="button" class="pill amber" data-light="glint">Glint</button>
        </div>
        <div class="tool-group" id="grp-shade">
          <span class="tool-label">View</span>
          <button type="button" class="pill active" data-shade="pbr">PBR</button>
          <button type="button" class="pill" data-shade="normal">Normal</button>
          <button type="button" class="pill" data-shade="wire">Wireframe</button>
        </div>
        <div class="tool-group" id="grp-lod">
          <span class="tool-label">LOD</span>
        </div>
        <div class="tool-group">
          <button type="button" class="pill amber" id="quick-compare" hidden>Compare Web/UE5</button>
          <button type="button" class="pill amber" id="btn-snap-slot-a">Snap -> Slot A</button>
          <button type="button" class="pill" id="btn-reset-cam">Reset View</button>
        </div>
      </div>

      <div class="canvas-wrap">
        <canvas id="gl-canvas"></canvas>
        <div class="viewport-hud" id="viewport-hud">
          <div><strong id="hud-mode">PBR · NOON · LOD0</strong></div>
          <div id="hud-metrics">Loading glTF 2.0 scene...</div>
          <div id="hud-active-ctrl">Control: none selected</div>
        </div>
        <div class="viewport-help">Left-Drag: Orbit · Right-Drag: Pan · Wheel: Zoom · WASD: Fly · Q/E: Turn · C/V: Look Up/Down · Z/X: Up/Down · Shift/Alt: Speed</div>
      </div>
    </section>

    <aside class="inspector">
      <div class="tab-bar" id="tab-bar">
        <button type="button" class="tab-btn active" data-tab="controls">Controls</button>
        <button type="button" class="tab-btn" data-tab="compare">Web vs UE5</button>
        <button type="button" class="tab-btn" data-tab="audio">Foley</button>
        <button type="button" class="tab-btn" data-tab="meta">Asset Info</button>
      </div>

      <div class="tab-body active" id="tab-controls">
        <div class="ctrl-heading">
          <h3 class="section-title">Interactive ocs_control_id</h3>
          <button type="button" class="pill" id="btn-reset-controls">Reset All</button>
        </div>
        <div id="controls-filter"></div>
        <div id="controls-list"></div>
      </div>

      <div class="tab-body" id="tab-compare">
        <h3 class="section-title">Browser WebGL2 vs UE5 Interchange</h3>
        <button class="pill expand" id="expand-large">Expand Large View</button>
        <div class="ctrl-pills space">
          <button type="button" class="pill active" data-cmp="split">Side-by-Side</button>
          <button type="button" class="pill" data-cmp="wipe">A/B Wipe</button>
          <button type="button" class="pill amber" id="btn-snap-slot-a-2">Capture Live -> Slot A</button>
        </div>
        <div class="compare-stage" id="compare-stage"></div>
        <button class="pill space" id="restore-pair">Restore studio pair</button>
        <div id="wipe-control" class="space">
          <label class="ctrl-meta" for="wipe-slider">Wipe Split: <span id="wipe-pct">50%</span></label>
          <input class="ctrl-slider" id="wipe-slider" type="range" min="5" max="95" value="50" />
        </div>
        <div class="card">
          <div class="kv-grid">
            <div class="kv-k">Slot A (Web)</div><div class="kv-v" id="cmp-slot-a-status">Live Capture Ready</div>
            <div class="kv-k">Slot B (UE5)</div><div class="kv-v" id="cmp-slot-b-status">Pending UE5 Capture</div>
            <div class="kv-k">Normal Check</div><div class="kv-v">OpenGL +Y -> UE5 Interchange Parity</div>
            <div class="kv-k">Scale Check</div><div class="kv-v">Blender 1 m = 100 UU</div>
          </div>
        </div>
      </div>

      <div class="tab-body" id="tab-audio">
        <h3 class="section-title">Dry Mechanical Foley Audition</h3>
        <div id="audio-list"></div>
        <div class="card">
          <div class="ctrl-meta">
            Foley clips are strictly short (&le; 4.0 s) dry 48 kHz mechanical one-shots (switches, latches, gear clunks). Dynamic RWR PRF tones, AIM-9 growls, Mach cones, and engine acoustics are synthesized in <code>ocs-audio</code>.
          </div>
        </div>
      </div>

      <div class="tab-body" id="tab-meta">
        <h3 class="section-title">Provenance &amp; Geometry Summary</h3>
        <div class="card">
          <div class="kv-grid" id="meta-kv"></div>
        </div>
        <h3 class="section-title">Declared Display Materials</h3>
        <div class="card" id="meta-displays"></div>
        <h3 class="section-title">glTF Copyright Metadata (Gate 1D)</h3>
        <div class="card">
          <div class="ctrl-meta" id="meta-copyright"></div>
        </div>
      </div>
    </aside>
  </main>

  <footer>
    <div>OpenCombatSim Visual Review Packet · <span class="accent" id="ftr-status">READY</span></div>
    <div id="ftr-build"></div>
  </footer>
</div>

<dialog id="large" aria-labelledby="compare-title">
  <div class="large-head">
    <strong id="compare-title">WebGL2 / UE5 Interchange</strong>
    <div class="large-actions">
      <button class="pill" data-large="split">Side-by-Side</button>
      <button class="pill" data-large="wipe">A/B Wipe</button>
      <button class="pill" data-large="blink">Blink / Flip</button>
      <button class="pill amber" id="flip" title="Flip with Space">A ↔ B</button>
    </div>
    <button class="pill" id="close-large">Close · Esc</button>
  </div>
  <div id="pair" class="split">
    <figure><img alt="Browser WebGL2 capture"><figcaption>A · Browser WebGL2</figcaption></figure>
    <figure><img alt="UE5 ImportScene capture"><figcaption>B · UE5 Interchange</figcaption></figure>
  </div>
  <input type="range" id="large-slider" aria-label="Comparison wipe position" min="0" max="100" value="50" hidden>
  <div class="ctrl-meta" id="compare-hint" aria-live="polite"></div>
</dialog>
<script id="ocs-review-payload" type="application/json">{payload_json}</script>
<script>
(() => {{
  "use strict";

  const PAYLOAD = JSON.parse(document.getElementById("ocs-review-payload").textContent);

  // ---------- Small Linear Algebra (Column-Major Float32Array) ----------
  function mat4Identity() {{
    return new Float32Array([1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1]);
  }}
  function mat4Mul(a, b) {{
    const out = new Float32Array(16);
    for (let c = 0; c < 4; c++) {{
      const b0 = b[c*4], b1 = b[c*4+1], b2 = b[c*4+2], b3 = b[c*4+3];
      out[c*4]   = a[0]*b0 + a[4]*b1 + a[8]*b2  + a[12]*b3;
      out[c*4+1] = a[1]*b0 + a[5]*b1 + a[9]*b2  + a[13]*b3;
      out[c*4+2] = a[2]*b0 + a[6]*b1 + a[10]*b2 + a[14]*b3;
      out[c*4+3] = a[3]*b0 + a[7]*b1 + a[11]*b2 + a[15]*b3;
    }}
    return out;
  }}
  function mat4FromTRS(t, q, s) {{
    const x = q[0], y = q[1], z = q[2], w = q[3];
    const x2 = x+x, y2 = y+y, z2 = z+z;
    const xx = x*x2, xy = x*y2, xz = x*z2;
    const yy = y*y2, yz = y*z2, zz = z*z2;
    const wx = w*x2, wy = w*y2, wz = w*z2;
    const sx = s[0], sy = s[1], sz = s[2];
    return new Float32Array([
      (1-(yy+zz))*sx, (xy+wz)*sx, (xz-wy)*sx, 0,
      (xy-wz)*sy, (1-(xx+zz))*sy, (yz+wx)*sy, 0,
      (xz+wy)*sz, (yz-wx)*sz, (1-(xx+yy))*sz, 0,
      t[0], t[1], t[2], 1,
    ]);
  }}
  function quatMul(a, b) {{
    return [
      a[3]*b[0] + a[0]*b[3] + a[1]*b[2] - a[2]*b[1],
      a[3]*b[1] - a[0]*b[2] + a[1]*b[3] + a[2]*b[0],
      a[3]*b[2] + a[0]*b[1] - a[1]*b[0] + a[2]*b[3],
      a[3]*b[3] - a[0]*b[0] - a[1]*b[1] - a[2]*b[2],
    ];
  }}
  function quatFromAxisAngle(axisName, rad) {{
    const h = rad * 0.5;
    const s = Math.sin(h), c = Math.cos(h);
    if (axisName === "y") return [0, s, 0, c];
    if (axisName === "z") return [0, 0, s, c];
    return [s, 0, 0, c];
  }}
  function mat4Perspective(fovYRad, aspect, near, far) {{
    const f = 1.0 / Math.tan(fovYRad * 0.5);
    const nf = 1.0 / (near - far);
    return new Float32Array([
      f/aspect, 0, 0, 0,
      0, f, 0, 0,
      0, 0, (far+near)*nf, -1,
      0, 0, 2*far*near*nf, 0,
    ]);
  }}
  function mat4LookAt(eye, target, up) {{
    let zx = eye[0]-target[0], zy = eye[1]-target[1], zz = eye[2]-target[2];
    let zl = Math.hypot(zx, zy, zz) || 1;
    zx /= zl; zy /= zl; zz /= zl;
    let xx = up[1]*zz - up[2]*zy;
    let xy = up[2]*zx - up[0]*zz;
    let xz = up[0]*zy - up[1]*zx;
    let xl = Math.hypot(xx, xy, xz) || 1;
    xx /= xl; xy /= xl; xz /= xl;
    const yx = zy*xz - zz*xy;
    const yy = zz*xx - zx*xz;
    const yz = zx*xy - zy*xx;
    return new Float32Array([
      xx, yx, zx, 0,
      xy, yy, zy, 0,
      xz, yz, zz, 0,
      -(xx*eye[0]+xy*eye[1]+xz*eye[2]),
      -(yx*eye[0]+yy*eye[1]+yz*eye[2]),
      -(zx*eye[0]+zy*eye[1]+zz*eye[2]),
      1,
    ]);
  }}
  function transformPoint(m, p) {{
    return [
      m[0]*p[0] + m[4]*p[1] + m[8]*p[2] + m[12],
      m[1]*p[0] + m[5]*p[1] + m[9]*p[2] + m[13],
      m[2]*p[0] + m[6]*p[1] + m[10]*p[2] + m[14],
    ];
  }}

  // ---------- Base64 & glTF 2.0 (.glb) Parser ----------
  function b64ToBytes(b64) {{
    const bin = atob(b64);
    const out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }}

  const COMP_SIZES = {{ 5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4 }};
  const TYPE_COUNTS = {{ SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 }};

  function readAccessor(gltf, bin, accIdx) {{
    const acc = gltf.accessors[accIdx];
    const bv = gltf.bufferViews[acc.bufferView];
    const compSize = COMP_SIZES[acc.componentType];
    const numComp = TYPE_COUNTS[acc.type];
    const stride = bv.byteStride || (compSize * numComp);
    const baseOff = (bv.byteOffset || 0) + (acc.byteOffset || 0);
    const count = acc.count;
    const dv = new DataView(bin.buffer, bin.byteOffset, bin.byteLength);

    if (acc.componentType === 5126) {{
      const out = new Float32Array(count * numComp);
      for (let i = 0; i < count; i++) {{
        const row = baseOff + i * stride;
        for (let k = 0; k < numComp; k++) out[i * numComp + k] = dv.getFloat32(row + k * 4, true);
      }}
      return out;
    }}
    const out = new Uint32Array(count * numComp);
    for (let i = 0; i < count; i++) {{
      const row = baseOff + i * stride;
      for (let k = 0; k < numComp; k++) {{
        if (acc.componentType === 5121) out[i * numComp + k] = dv.getUint8(row + k);
        else if (acc.componentType === 5123) out[i * numComp + k] = dv.getUint16(row + k * 2, true);
        else if (acc.componentType === 5125) out[i * numComp + k] = dv.getUint32(row + k * 4, true);
      }}
    }}
    return out;
  }}

  function computeSmoothNormals(pos, idx) {{
    const norms = new Float32Array(pos.length);
    const triCount = Math.floor(idx.length / 3);
    for (let t = 0; t < triCount; t++) {{
      const i0 = idx[t*3]*3, i1 = idx[t*3+1]*3, i2 = idx[t*3+2]*3;
      const ax = pos[i1]-pos[i0], ay = pos[i1+1]-pos[i0+1], az = pos[i1+2]-pos[i0+2];
      const bx = pos[i2]-pos[i0], by = pos[i2+1]-pos[i0+1], bz = pos[i2+2]-pos[i0+2];
      const nx = ay*bz - az*by, ny = az*bx - ax*bz, nz = ax*by - ay*bx;
      norms[i0]+=nx; norms[i0+1]+=ny; norms[i0+2]+=nz;
      norms[i1]+=nx; norms[i1+1]+=ny; norms[i1+2]+=nz;
      norms[i2]+=nx; norms[i2+1]+=ny; norms[i2+2]+=nz;
    }}
    for (let i = 0; i < norms.length; i += 3) {{
      const l = Math.hypot(norms[i], norms[i+1], norms[i+2]) || 1;
      norms[i] /= l; norms[i+1] /= l; norms[i+2] /= l;
    }}
    return norms;
  }}

  function buildWireIndices(idx) {{
    const out = new Uint32Array(idx.length * 2);
    let p = 0;
    for (let i = 0; i + 2 < idx.length; i += 3) {{
      const a = idx[i], b = idx[i+1], c = idx[i+2];
      out[p++] = a; out[p++] = b;
      out[p++] = b; out[p++] = c;
      out[p++] = c; out[p++] = a;
    }}
    return out;
  }}

  function parseGlbBinary(bytes) {{
    const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    const jsonLen = dv.getUint32(12, true);
    const jsonText = new TextDecoder("utf-8").decode(bytes.subarray(20, 20 + jsonLen));
    const doc = JSON.parse(jsonText);
    const binOff = 20 + jsonLen;
    let bin = new Uint8Array(0);
    if (binOff + 8 <= bytes.length) {{
      const binLen = dv.getUint32(binOff, true);
      bin = bytes.subarray(binOff + 8, binOff + 8 + binLen);
    }}
    return {{ doc, bin }};
  }}

  // ---------- Procedural Display Preview Textures (Visual Preview Only) ----------
  function makeDisplayTexture(gl, matName) {{
    const c = document.createElement("canvas");
    c.width = 256; c.height = 256;
    const ctx = c.getContext("2d");
    ctx.fillStyle = matName === "OCS_HUD" ? "rgba(6, 28, 16, 0.20)" : "#07120d";
    ctx.fillRect(0, 0, 256, 256);
    ctx.strokeStyle = "#34d399";
    ctx.fillStyle = "#34d399";
    ctx.lineWidth = 2;
    ctx.font = "bold 16px monospace";
    if (matName === "OCS_HUD") {{
      ctx.beginPath();
      ctx.moveTo(42, 128); ctx.lineTo(108, 128);
      ctx.moveTo(148, 128); ctx.lineTo(214, 128);
      ctx.arc(128, 128, 12, 0, Math.PI * 2);
      ctx.stroke();
      ctx.fillText("350", 20, 124);
      ctx.fillText("12.4", 196, 124);
      ctx.fillText("HUD", 112, 34);
    }} else if (matName === "OCS_RWR") {{
      ctx.beginPath();
      ctx.arc(128, 128, 102, 0, Math.PI * 2);
      ctx.arc(128, 128, 52, 0, Math.PI * 2);
      ctx.moveTo(128, 22); ctx.lineTo(128, 234);
      ctx.moveTo(22, 128); ctx.lineTo(234, 128);
      ctx.stroke();
      ctx.fillStyle = "#fbbf24";
      ctx.fillText("RWR", 110, 44);
    }} else {{
      ctx.strokeRect(10, 10, 236, 236);
      ctx.strokeStyle = "rgba(52, 211, 153, 0.35)";
      for (let g = 48; g < 220; g += 40) {{
        ctx.beginPath(); ctx.moveTo(16, g); ctx.lineTo(240, g); ctx.stroke();
      }}
      ctx.fillText(matName.replace("OCS_", ""), 22, 36);
      ctx.fillStyle = "#fbbf24";
      ctx.fillText("DISPLAY SLOT", 22, 226);
    }}
    const tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, c);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    return tex;
  }}

  function createSolidTexture(gl, rgba) {{
    const tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(rgba));
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    return tex;
  }}

  // ---------- WebGL2 Shaders ----------
  const SHADOW_SIZE = 2048;
  const DEPTH_VS = `#version 300 es
  layout(location = 0) in vec3 a_pos;
  uniform mat4 u_light_vp;
  uniform mat4 u_model;
  void main() {{
    gl_Position = u_light_vp * u_model * vec4(a_pos, 1.0);
  }}`;
  const DEPTH_FS = `#version 300 es
  precision highp float;
  void main() {{}}`;

  // Hardware comparison filters four depth tests per tap. Keep the kernel
  // in light texels so the penumbra is independent of camera zoom.
  const SHADOW_GLSL = `
  uniform highp sampler2DShadow u_shadow;
  uniform mat4 u_light_vp;
  uniform float u_world_texel;
  const float texel = 1.0 / ${{SHADOW_SIZE}}.0;
  vec3 shadowCoord(vec3 world) {{
    return (u_light_vp * vec4(world,1.0)).xyz * 0.5 + 0.5;
  }}
  float visibility(vec3 q, vec2 depthSlope) {{
    if (any(lessThan(q,vec3(0.0))) || any(greaterThan(q,vec3(1.0)))) return 1.0;
    float light = 0.0;
    for (int x = -1; x <= 1; ++x)
      for (int y = -1; y <= 1; ++y) {{
        vec2 offset = vec2(x,y)*texel;
        light += texture(u_shadow, vec3(q.xy+offset, q.z+dot(depthSlope,offset)));
      }}
    return light / 9.0;
  }}
  `;

  // Cast view rays onto the y=0 studio floor. The backdrop never writes
  // scene depth, so below-ground close-ups and the belly view stay clear.
  const STUDIO_VS = `#version 300 es
  out vec2 v_clip;
  void main() {{
    v_clip = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2) * 2.0 - 1.0;
    gl_Position = vec4(v_clip,0.0,1.0);
  }}`;
  const STUDIO_FS = `#version 300 es
  precision highp float;
  ${{SHADOW_GLSL}}
  in vec2 v_clip;
  uniform mat4 u_view;
  uniform mat4 u_proj;
  uniform vec3 u_cam_pos;
  uniform vec3 u_center_radius;
  uniform int u_light_mode;
  uniform bool u_floor;
  uniform vec3 u_contacts[3];
  out vec4 out_color;

  float groundShade(vec3 p) {{
    vec3 q = shadowCoord(p);
    float shade = 1.0 - visibility(q,vec2(0.0));
    // A broad second footprint softens the cast silhouette on the floor.
    // Keep a much tighter core where each tyre blocks ambient light.
    float soft = 0.0;
    vec2 offset = vec2(1.0,0.0);
    for (int i = 0; i < 16; ++i) {{
      offset = mat2(-0.73737,0.67549,-0.67549,-0.73737) * offset;
      vec2 delta = offset * sqrt(float(i)+0.5) * 2.6 * u_world_texel;
      vec3 tap = shadowCoord(p + vec3(delta.x,0.0,delta.y));
      if (all(lessThan(abs(tap-0.5),vec3(0.5)))) soft += 1.0 - texture(u_shadow,tap);
    }}
    float ink = mix(shade,soft/16.0,0.68);
    float r = length(p.xz-u_center_radius.xy) / u_center_radius.z;
    ink *= (u_light_mode == 1 ? 0.21 : 0.39) * (1.0-smoothstep(0.78,1.32,r));
    for (int i=0;i<3;i++) {{
      vec3 pad = u_contacts[i];
      if (pad.z > 0.0) {{
        vec2 d = (p.xz-pad.xy) / (pad.z * vec2(0.72,1.0));
        ink += 0.58 * exp(-dot(d,d)*1.8);
      }}
    }}
    return min(ink,0.84);
  }}

  void main() {{
    vec3 ray = normalize(transpose(mat3(u_view)) *
      vec3(v_clip.x/u_proj[0][0],v_clip.y/u_proj[1][1],-1.0));
    bool twilight = u_light_mode == 2;
    vec3 zenith = twilight ? vec3(0.025,0.049,0.096) :
                  u_light_mode == 1 ? vec3(0.64,0.72,0.80) : vec3(0.35,0.59,0.81);
    vec3 horizon = twilight ? vec3(0.26,0.30,0.38) : vec3(0.966,0.981,0.995);
    vec3 floorCol = twilight ? vec3(0.075,0.088,0.127) : vec3(0.60,0.675,0.75);
    // Keep the curved sweep in frame at narrow fields of view. Return
    // to the real pole colours for top and underside inspections.
    float sweep = 0.68*(1.0-smoothstep(0.42,0.95,abs(u_view[1][2])));
    float elevation = mix(ray.y,0.68*v_clip.y-0.10,sweep);
    float sky = smoothstep(0.0,0.62,elevation+0.06);
    float ground = smoothstep(0.0,0.70,-elevation+0.04);
    vec3 col = mix(mix(horizon,zenith,sky),floorCol,ground);
    col *= 1.0 - 0.055 * dot(v_clip,v_clip);
    if (u_floor && ray.y < -0.0001) {{
      vec3 p = u_cam_pos - ray * (u_cam_pos.y/ray.y);
      if (length(p.xz-u_center_radius.xy) < 1.32*u_center_radius.z)
        col *= 1.0 - groundShade(p);
    }}
    out_color = vec4(col,1.0);
  }}`;

  const PBR_VS = `#version 300 es
  precision highp float;
  layout(location = 0) in vec3 a_pos;
  layout(location = 1) in vec3 a_norm;
  layout(location = 2) in vec2 a_uv;
  layout(location = 3) in vec4 a_tangent;
  uniform mat4 u_model;
  uniform mat4 u_view;
  uniform mat4 u_proj;
  out vec3 v_world_pos;
  out vec3 v_world_norm;
  out vec4 v_world_tan;
  out vec2 v_uv;
  void main() {{
    vec4 wp = u_model * vec4(a_pos, 1.0);
    mat3 normalMat = transpose(inverse(mat3(u_model)));
    v_world_pos = wp.xyz;
    v_world_norm = normalize(normalMat * a_norm);
    v_world_tan = vec4(normalize(mat3(u_model) * a_tangent.xyz), a_tangent.w);
    v_uv = a_uv;
    gl_Position = u_proj * u_view * wp;
  }}`;

  const PBR_FS = `#version 300 es
  precision highp float;
  ${{SHADOW_GLSL}}
  in vec3 v_world_pos;
  in vec3 v_world_norm;
  in vec4 v_world_tan;
  in vec2 v_uv;
  uniform vec3 u_cam_pos;
  uniform vec3 u_sun_dir;
  uniform vec3 u_sun_col;
  uniform vec3 u_sky_col;
  uniform vec3 u_ground_col;
  uniform float u_glint_boost;
  uniform int u_shade_mode; // 0 = PBR, 1 = Normal, 2 = Wire Surface, 3 = Wire Lines
  uniform vec4 u_base_color;
  uniform float u_metallic;
  uniform float u_roughness;
  uniform vec3 u_emissive;
  uniform float u_highlight;
  uniform float u_has_tangent;
  uniform float u_has_base_tex;
  uniform float u_has_norm_tex;
  uniform float u_has_orm_tex;
  uniform float u_has_disp_tex;
  uniform sampler2D u_base_tex;
  uniform sampler2D u_norm_tex;
  uniform sampler2D u_orm_tex;
  uniform sampler2D u_disp_tex;
  out vec4 out_color;

  // Rectangular emitters on a tangent plane above the studio. As the
  // reflection cone widens, spread each emitter and conserve its energy.
  float softbox(vec2 p, vec2 extent, float blur) {{
    vec2 edge = abs(p)-extent;
    vec2 falloff = 1.0-smoothstep(vec2(-blur),vec2(blur),edge);
    return falloff.x*falloff.y * extent.y/(extent.y+blur);
  }}
  vec3 environment(vec3 R, vec3 L, float rough) {{
    float blur = rough*rough;
    float width = 0.065 + 0.58*blur;
    float horizon = exp(-abs(R.y)/width) * (0.065/width);
    vec3 dome = mix(u_ground_col*0.62, u_sky_col*1.45,
                    smoothstep(-0.12-blur,0.23+blur,R.y));
    dome += u_sky_col * (0.7*max(R.y,0.0)) + vec3(1.7,1.63,1.53)*horizon;
    vec2 p = R.xz / max(0.06,R.y);
    float spread = 0.022 + 1.95*blur;
    float boxes = softbox(p.yx-vec2(-0.12,-0.88),vec2(2.5,0.125),spread)
                + softbox(p.yx-vec2(0.22,0.67),vec2(2.1,0.095),spread);
    dome += vec3(5.8,6.05,6.3) * boxes * smoothstep(0.04,0.25,R.y);
    float cone = 0.00024 + 0.16*blur*blur;
    float sun = exp((min(dot(R,L),1.0)-1.0)/cone);
    return dome + u_sun_col * (0.009/cone)*sun;
  }}

  vec3 aces(vec3 x) {{
    return clamp((x*(2.51*x+0.03))/(x*(2.43*x+0.59)+0.14),0.0,1.0);
  }}

  vec3 perturbNormal(vec3 N, vec4 worldTan, vec3 pos, vec2 uv) {{
    if (u_has_norm_tex < 0.5) return normalize(N);
    vec3 mapN = texture(u_norm_tex, uv).xyz * 2.0 - 1.0;
    if (u_has_tangent > 0.5 && length(worldTan.xyz) > 1e-4) {{
      vec3 T = normalize(worldTan.xyz - dot(worldTan.xyz, N) * N);
      vec3 B = normalize(cross(N, T) * (worldTan.w >= 0.0 ? 1.0 : -1.0));
      return normalize(mat3(T, B, N) * mapN);
    }}
    vec3 dp1 = dFdx(pos);
    vec3 dp2 = dFdy(pos);
    vec2 duv1 = dFdx(uv);
    vec2 duv2 = dFdy(uv);
    float det = duv1.x * duv2.y - duv2.x * duv1.y;
    if (abs(det) < 1e-10) return normalize(N);
    float invDet = 1.0 / det;
    vec3 T = normalize((dp1 * duv2.y - dp2 * duv1.y) * invDet);
    T = normalize(T - dot(T, N) * N);
    // glTF OpenGL +Y normal map: +G points toward -V (texture top) matching MikkTSpace B = -dp/dv
    vec3 B = normalize((dp1 * duv2.x - dp2 * duv1.x) * invDet);
    B = normalize(B - dot(B, N) * N);
    return normalize(mat3(T, B, N) * mapN);
  }}

  void main() {{
    if (u_shade_mode == 3) {{
      vec3 wc = mix(vec3(0.08, 0.78, 0.54), vec3(0.98, 0.75, 0.15), u_highlight);
      out_color = vec4(wc, 0.95);
      return;
    }}
    vec3 N = perturbNormal(normalize(v_world_norm), v_world_tan, v_world_pos, v_uv);
    if (!gl_FrontFacing) N = -N;
    if (u_shade_mode == 1) {{
      out_color = vec4(N * 0.5 + 0.5, 1.0);
      return;
    }}
    if (u_shade_mode == 2) {{
      out_color = vec4(vec3(0.055, 0.08, 0.105), 1.0);
      return;
    }}

    vec4 baseSample = u_has_base_tex > 0.5 ? texture(u_base_tex, v_uv) : vec4(1.0);
    // glTF baseColorFactor is linear; decode sRGB on baseColorTexture samples only
    vec3 baseTexLin = u_has_base_tex > 0.5 ? pow(max(baseSample.rgb, vec3(0.0)), vec3(2.2)) : vec3(1.0);
    vec3 albedo = max(u_base_color.rgb, vec3(0.0)) * baseTexLin;
    float alpha = clamp(u_base_color.a * baseSample.a, 0.0, 1.0);
    float ao = 1.0;
    float rough = clamp(u_roughness, 0.045, 1.0);
    float metal = clamp(u_metallic, 0.0, 1.0);
    if (u_has_orm_tex > 0.5) {{
      vec3 orm = texture(u_orm_tex, v_uv).rgb;
      ao = orm.r;
      rough = clamp(rough * orm.g, 0.045, 1.0);
      metal = clamp(metal * orm.b, 0.0, 1.0);
    }}

    vec3 V = normalize(u_cam_pos - v_world_pos);
    vec3 L = normalize(u_sun_dir);
    vec3 H = normalize(V + L);
    float NdotL = max(dot(N, L), 0.0);
    float NdotV = clamp(dot(N, V), 0.001, 1.0);
    float NdotH = clamp(dot(N, H),0.0,1.0);
    float HdotV = clamp(dot(H, V), 0.0, 1.0);

    // Bias in world texels along the unperturbed normal. Bump mapping
    // affects the BRDF without moving the shadow lookup around a rivet.
    vec3 Ng = normalize(v_world_norm) * (gl_FrontFacing ? 1.0 : -1.0);
    float slope = 1.0 - abs(dot(Ng,L));
    vec3 receiver = v_world_pos + u_world_texel*(Ng*(0.18+0.72*slope) + 0.11*L);
    // Predict the receiver plane's depth separately at each PCF tap.
    // This avoids diagonal self-shadow bands across long, sloping skins.
    vec3 q = shadowCoord(v_world_pos);
    vec3 dx = dFdx(q), dy = dFdy(q);
    vec3 plane = cross(dx,dy);
    vec2 depthSlope = abs(plane.z) > 1e-12 ? clamp(-plane.xy/plane.z,-4.0,4.0) : vec2(0.0);
    float lit = visibility(shadowCoord(receiver),depthSlope);
    bool glass = alpha < 0.95 && rough < 0.25 && alpha > 0.001;
    vec3 F0 = glass ? vec3(0.04) : mix(vec3(0.04),albedo,metal);
    vec3 F = F0 + (1.0-F0)*pow(1.0-HdotV,5.0);
    float a = rough*rough;
    float a2 = a*a;
    float denom = NdotH*NdotH*(a2-1.0)+1.0;
    float D = a2 / max(3.14159265*denom*denom,1e-10);
    float k = (rough + 1.0) * (rough + 1.0) / 8.0;
    float G = (NdotV / (NdotV * (1.0 - k) + k)) * (NdotL / (NdotL * (1.0 - k) + k));
    vec3 spec = D*G*F / (4.0*NdotV*NdotL+1e-5);
    vec3 kD = (1.0-F)*(1.0-metal);
    vec3 direct = (kD*albedo/3.14159265 + spec*(1.0+u_glint_boost))*u_sun_col*NdotL*lit;

    vec3 irr = mix(u_ground_col,u_sky_col,N.y*0.5+0.5);
    vec3 amb = irr*albedo*ao*(1.0-metal*0.65)*mix(0.72,1.0,lit);
    vec3 R = reflect(-V,N);
    float grazing = pow(1.0-NdotV,5.0);
    vec3 reflectance = F0 + (max(vec3(1.0-rough),F0)-F0)*grazing;
    if (glass) {{
      float fresnel = 0.04 + 0.96*grazing;
      alpha = mix(alpha,0.88,fresnel);
      // Straight alpha blending attenuates the reflected radiance too.
      reflectance = vec3(fresnel / alpha);
    }}
    vec3 envSpec = environment(R,L,rough)*reflectance*(1.0-0.74*rough)
                 * ao*mix(0.32,1.0,lit);

    vec3 emis = u_emissive;
    if (u_has_disp_tex > 0.5) {{
      vec4 disp = texture(u_disp_tex, v_uv);
      emis += disp.rgb * 1.15;
    }}
    if (u_highlight > 0.01) {{
      emis += vec3(0.95, 0.65, 0.12) * 0.32 * u_highlight;
    }}
    vec3 col = aces(max(0.78*(direct + amb + envSpec) + emis,vec3(0.0)));
    col = pow(col,vec3(1.0/2.2));
    out_color = vec4(col, alpha);
  }}`;

  const GRID_VS = `#version 300 es
  precision highp float;
  layout(location = 0) in vec3 a_pos;
  uniform mat4 u_view;
  uniform mat4 u_proj;
  void main() {{ gl_Position = u_proj * u_view * vec4(a_pos, 1.0); }}`;
  const GRID_FS = `#version 300 es
  precision highp float;
  uniform vec4 u_col;
  out vec4 out_color;
  void main() {{ out_color = u_col; }}`;

  function compileProgram(gl, vsSrc, fsSrc) {{
    const mk = (type, src) => {{
      const sh = gl.createShader(type);
      gl.shaderSource(sh, src);
      gl.compileShader(sh);
      if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(sh));
      return sh;
    }};
    const p = gl.createProgram();
    gl.attachShader(p, mk(gl.VERTEX_SHADER, vsSrc));
    gl.attachShader(p, mk(gl.FRAGMENT_SHADER, fsSrc));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    return p;
  }}

  // ---------- Scene Loader & Viewer State ----------
  const canvas = document.getElementById("gl-canvas");
  const gl = canvas.getContext("webgl2", {{ antialias: true, preserveDrawingBuffer: true }});
  if (!gl) {{
    document.getElementById("hud-metrics").textContent = "WebGL2 unavailable in this browser context.";
    return;
  }}

  const pbrProg = compileProgram(gl, PBR_VS, PBR_FS);
  const depthProg = compileProgram(gl, DEPTH_VS, DEPTH_FS);
  const studioProg = compileProgram(gl, STUDIO_VS, STUDIO_FS);

  function createShadowMap() {{
    const texture = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, texture);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, SHADOW_SIZE, SHADOW_SIZE);
    for (const key of [gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER])
      gl.texParameteri(gl.TEXTURE_2D, key, gl.LINEAR);
    for (const key of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])
      gl.texParameteri(gl.TEXTURE_2D, key, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL);
    const fbo = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, texture, 0);
    gl.drawBuffers([gl.NONE]);
    gl.readBuffer(gl.NONE);
    if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE)
      throw Error("Incomplete studio depth framebuffer");
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.bindTexture(gl.TEXTURE_2D, null);
    return {{ fbo, texture }};
  }}

  const gridProg = compileProgram(gl, GRID_VS, GRID_FS);
  const WHITE_TEX = createSolidTexture(gl, [255, 255, 255, 255]);
  const FLAT_NORM_TEX = createSolidTexture(gl, [128, 128, 255, 255]);

  // Build subtle reference floor grid
  const gridVerts = [];
  for (let i = -8; i <= 8; i++) {{
    const p = i * 0.5;
    gridVerts.push(p, 0, -4, p, 0, 4, -4, 0, p, 4, 0, p);
  }}
  const gridVao = gl.createVertexArray();
  gl.bindVertexArray(gridVao);
  const gridVbo = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, gridVbo);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(gridVerts), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0);
  gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
  gl.bindVertexArray(null);

  const state = {{
    lodIndex: 0,
    lightMode: "noon",
    shadeMode: "pbr",
    camPreset: "hero",
    orbitYaw: 0.62,
    orbitPitch: 0.34,
    orbitDist: 2.8,
    target: [0, 0.55, 0],
    selectedControlId: null,
    controlValues: {{}},
    controlFilterKind: "all",
    controlSearch: "",
    compareMode: "split",
    slotAImg: PAYLOAD.browser_shot || null,
    slotBImg: PAYLOAD.ue5_shot || null,
    scenes: [],
    flight: {{}},
    dirty: true,
  }};

  function uploadImageTexture(imgInfo, doc, bin) {{
    const tex = createSolidTexture(gl, [255, 255, 255, 255]);
    let dataUri = null;
    if (typeof imgInfo.bufferView === "number") {{
      const bv = doc.bufferViews[imgInfo.bufferView];
      const slice = bin.subarray(bv.byteOffset || 0, (bv.byteOffset || 0) + bv.byteLength);
      const chunks = [];
      for (let i = 0; i < slice.length; i += 8192) {{
        chunks.push(String.fromCharCode.apply(null, slice.subarray(i, i + 8192)));
      }}
      const mime = imgInfo.mimeType || "image/png";
      dataUri = `data:${{mime}};base64,${{btoa(chunks.join(""))}}`;
    }} else if (typeof imgInfo.uri === "string" && imgInfo.uri.startsWith("data:")) {{
      dataUri = imgInfo.uri;
    }}
    if (dataUri) {{
      const im = new Image();
      im.onload = () => {{
        canvas.dataset.loaded = String(Number(canvas.dataset.loaded || 0)+1);
        gl.bindTexture(gl.TEXTURE_2D, tex);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, im);
        gl.generateMipmap(gl.TEXTURE_2D);
        const af = gl.getExtension("EXT_texture_filter_anisotropic");
        if (af) gl.texParameterf(gl.TEXTURE_2D, af.TEXTURE_MAX_ANISOTROPY_EXT, Math.min(8,gl.getParameter(af.MAX_TEXTURE_MAX_ANISOTROPY_EXT)));
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
        state.dirty = true;
      }};
      im.src = dataUri;
    }}
    return tex;
  }}

  function buildGlSceneFromLod(lodEntry) {{
    const bytes = b64ToBytes(lodEntry.b64);
    const {{ doc, bin }} = parseGlbBinary(bytes);
    const images = (doc.images || []).map((im) => uploadImageTexture(im, doc, bin));
    const textures = (doc.textures || []).map((t) => (typeof t.source === "number" ? images[t.source] : WHITE_TEX));
    const displayTexCache = new Map();

    const materials = (doc.materials || []).map((m) => {{
      const pbr = m.pbrMetallicRoughness || {{}};
      const name = m.name || "";
      const isDisp = name === "OCS_HUD" || name === "OCS_RWR" || name === "OCS_DED" || name === "OCS_EICAS" || name.startsWith("OCS_MFD_");
      let dispTex = null;
      if (isDisp) {{
        if (!displayTexCache.has(name)) displayTexCache.set(name, makeDisplayTexture(gl, name));
        dispTex = displayTexCache.get(name);
      }}
      const baseTexIdx = pbr.baseColorTexture?.index;
      const normTexIdx = m.normalTexture?.index;
      const ormTexIdx = pbr.metallicRoughnessTexture?.index;
      const hasOrmTex = typeof ormTexIdx === "number";
      return {{
        name,
        baseColor: pbr.baseColorFactor || [1, 1, 1, 1],
        metallic: typeof pbr.metallicFactor === "number" ? pbr.metallicFactor : (hasOrmTex ? 1.0 : 0.15),
        roughness: typeof pbr.roughnessFactor === "number" ? pbr.roughnessFactor : (hasOrmTex ? 1.0 : 0.55),
        emissive: m.emissiveFactor || [0, 0, 0],
        alphaBlend: m.alphaMode === "BLEND" || (pbr.baseColorFactor?.[3] ?? 1) < 0.99,
        cullBack: PAYLOAD.asset_class === "airframe" && m.alphaMode === "BLEND" && !m.doubleSided,
        baseTex: typeof baseTexIdx === "number" ? textures[baseTexIdx] : null,
        normTex: typeof normTexIdx === "number" ? textures[normTexIdx] : null,
        ormTex: typeof ormTexIdx === "number" ? textures[ormTexIdx] : null,
        dispTex,
      }};
    }});

    const gearMeshes = new Set((doc.nodes || []).filter(n => n.name?.startsWith("LandingGear_")).map(n => n.mesh));
    const meshes = (doc.meshes || []).map((mesh,meshIndex) => {{
      const prims = [];
      for (const pr of mesh.primitives || []) {{
        if (typeof pr.attributes?.POSITION !== "number") continue;
        const pos = readAccessor(doc, bin, pr.attributes.POSITION);
        const vertCount = Math.floor(pos.length / 3);
        let idx;
        if (typeof pr.indices === "number") {{
          idx = readAccessor(doc, bin, pr.indices);
        }} else {{
          idx = new Uint32Array(vertCount);
          for (let i = 0; i < vertCount; i++) idx[i] = i;
        }}
        const norm = typeof pr.attributes.NORMAL === "number"
          ? readAccessor(doc, bin, pr.attributes.NORMAL)
          : computeSmoothNormals(pos, idx);
        const uv = typeof pr.attributes.TEXCOORD_0 === "number"
          ? readAccessor(doc, bin, pr.attributes.TEXCOORD_0)
          : new Float32Array(vertCount * 2);
        const hasTangent = typeof pr.attributes.TANGENT === "number";
        let tangent;
        if (hasTangent) {{
          tangent = readAccessor(doc, bin, pr.attributes.TANGENT);
        }} else {{
          tangent = new Float32Array(vertCount * 4);
          for (let i = 0; i < vertCount; i++) {{
            tangent[i * 4] = 1;
            tangent[i * 4 + 3] = 1;
          }}
        }}
        const wireIdx = buildWireIndices(idx);

        const vao = gl.createVertexArray();
        gl.bindVertexArray(vao);
        const mkBuf = (loc, data, size) => {{
          const b = gl.createBuffer();
          gl.bindBuffer(gl.ARRAY_BUFFER, b);
          gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
          gl.enableVertexAttribArray(loc);
          gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 0, 0);
        }};
        mkBuf(0, pos, 3);
        mkBuf(1, norm, 3);
        mkBuf(2, uv, 2);
        mkBuf(3, tangent, 4);
        const ebo = gl.createBuffer();
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ebo);
        gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, idx, gl.STATIC_DRAW);
        gl.bindVertexArray(null);

        const wireEbo = gl.createBuffer();
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, wireEbo);
        gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, wireIdx, gl.STATIC_DRAW);

        let minP = [Infinity, Infinity, Infinity], maxP = [-Infinity, -Infinity, -Infinity];
        for (let i = 0; i < pos.length; i += 3) {{
          if (pos[i] < minP[0]) minP[0] = pos[i];
          if (pos[i+1] < minP[1]) minP[1] = pos[i+1];
          if (pos[i+2] < minP[2]) minP[2] = pos[i+2];
          if (pos[i] > maxP[0]) maxP[0] = pos[i];
          if (pos[i+1] > maxP[1]) maxP[1] = pos[i+1];
          if (pos[i+2] > maxP[2]) maxP[2] = pos[i+2];
        }}
        prims.push({{
          vao, ebo, wireEbo,
          tyrePoints: gearMeshes.has(meshIndex) ? pos : null,
          indexCount: idx.length,
          wireCount: wireIdx.length,
          triCount: Math.floor(idx.length / 3),
          hasTangent,
          material: typeof pr.material === "number" ? materials[pr.material] : {{
            name: "default", baseColor: [0.6, 0.62, 0.66, 1], metallic: 0.1, roughness: 0.6,
            emissive: [0,0,0], alphaBlend: false, baseTex: null, normTex: null, ormTex: null, dispTex: null
          }},
          minP, maxP,
        }});
      }}
      return prims;
    }});

    const nodes = (doc.nodes || []).map((n, idx) => ({{
      index: idx,
      name: n.name || `Node_${{idx}}`,
      mesh: typeof n.mesh === "number" ? n.mesh : -1,
      children: n.children || [],
      matrix: n.matrix ? new Float32Array(n.matrix) : null,
      translation: n.translation ? [...n.translation] : [0, 0, 0],
      rotation: n.rotation ? [...n.rotation] : [0, 0, 0, 1],
      scale: n.scale ? [...n.scale] : [1, 1, 1],
      extras: n.extras || {{}},
      motion: typeof n.extras?.ocs_motion === "string" && PAYLOAD.asset_class === "airframe" && n.extras.ocs_motion.includes('"group"') ? JSON.parse(n.extras.ocs_motion) : null,
      worldMat: mat4Identity(),
    }}));

    const roots = (doc.scenes && doc.scenes[doc.scene || 0]?.nodes) || nodes.map((_, i) => i);
    // A fit preview shares one buffer set between the installed and isolated views.
    const markModule = i => {{
      nodes[i].modulePart = true;
      nodes[i].children.forEach(markModule);
    }};
    nodes.filter(n => n.name === "WingsGearStores").forEach(n => markModule(n.index));
    const scene = {{
      level: lodEntry.level,
      label: lodEntry.label,
      nodes, roots, meshes, pose: 0, contacts: new Float32Array(9),
      boundsMin: [Infinity, Infinity, Infinity],
      boundsMax: [-Infinity, -Infinity, -Infinity],
      center: [0, 0.5, 0],
      radius: 1.5,
      pilotSeatBounds: null,
      wsoSeatBounds: null,
      hudPos: null,
      totalTris: 0,
      primCount: 0,
    }};

    updateSceneWorldMatrices(scene);
    // Derive ambient contact patches from the actual tread vertices.
    // Use the neutral pose even when a hash requests retracted gear.
    let contact = 0;
    for (const nd of scene.nodes) {{
      if (!gearMeshes.has(nd.mesh) || nd.mesh < 0 || contact >= 3) continue;
      let x0=Infinity, x1=-Infinity, z0=Infinity, z1=-Infinity;
      for (const pr of scene.meshes[nd.mesh]) {{
        const pos = pr.tyrePoints;
        for (let i=0;i<pos.length;i+=3) {{
          const [x,y,z] = transformPoint(nd.worldMat,pos.subarray(i,i+3));
          if (Math.abs(y) > 0.018) continue;
          x0=Math.min(x0,x); x1=Math.max(x1,x);
          z0=Math.min(z0,z); z1=Math.max(z1,z);
        }}
      }}
      if (x1>x0 && z1>z0)
        scene.contacts.set([(x0+x1)/2,(z0+z1)/2,Math.max(x1-x0,z1-z0)],3*contact++);
    }}
    for (const prims of meshes) for (const pr of prims) pr.tyrePoints = null;
    for (const nd of scene.nodes) {{
      if (nd.name.toLowerCase().includes("hud")) {{
        scene.hudPos = [nd.worldMat[12], nd.worldMat[13], nd.worldMat[14]];
      }}
      if (nd.mesh >= 0) {{
        let nMin = [Infinity, Infinity, Infinity], nMax = [-Infinity, -Infinity, -Infinity];
        for (const pr of scene.meshes[nd.mesh]) {{
          scene.totalTris += pr.triCount;
          scene.primCount += 1;
          const corners = [
            [pr.minP[0], pr.minP[1], pr.minP[2]], [pr.maxP[0], pr.minP[1], pr.minP[2]],
            [pr.minP[0], pr.maxP[1], pr.minP[2]], [pr.maxP[0], pr.maxP[1], pr.minP[2]],
            [pr.minP[0], pr.minP[1], pr.maxP[2]], [pr.maxP[0], pr.minP[1], pr.maxP[2]],
            [pr.minP[0], pr.maxP[1], pr.maxP[2]], [pr.maxP[0], pr.maxP[1], pr.maxP[2]],
          ];
          for (const c of corners) {{
            const wp = transformPoint(nd.worldMat, c);
            for (let k = 0; k < 3; k++) {{
              if (wp[k] < scene.boundsMin[k]) scene.boundsMin[k] = wp[k];
              if (wp[k] > scene.boundsMax[k]) scene.boundsMax[k] = wp[k];
              if (wp[k] < nMin[k]) nMin[k] = wp[k];
              if (wp[k] > nMax[k]) nMax[k] = wp[k];
            }}
          }}
        }}
        const lname = nd.name.toLowerCase();
        if (lname.includes("pilot") && lname.includes("seat") && Number.isFinite(nMin[0])) {{
          scene.pilotSeatBounds = {{ min: nMin, max: nMax }};
        }}
        if (lname.includes("wso") && lname.includes("seat") && Number.isFinite(nMin[0])) {{
          scene.wsoSeatBounds = {{ min: nMin, max: nMax }};
        }}
      }}
    }}
    if (Number.isFinite(scene.boundsMin[0])) {{
      scene.center = [
        0.5 * (scene.boundsMin[0] + scene.boundsMax[0]),
        0.5 * (scene.boundsMin[1] + scene.boundsMax[1]),
        0.5 * (scene.boundsMin[2] + scene.boundsMax[2]),
      ];
      scene.radius = Math.max(0.15, 0.5 * Math.hypot(
        scene.boundsMax[0] - scene.boundsMin[0],
        scene.boundsMax[1] - scene.boundsMin[1],
        scene.boundsMax[2] - scene.boundsMin[2]
      ));
    }}
    return scene;
  }}

  function updateSceneWorldMatrices(scene) {{
    if (!scene) return;
    scene.pose++;
    const visit = (idx, parentMat) => {{
      const nd = scene.nodes[idx];
      let local;
      if (nd.matrix) {{
        local = nd.matrix;
      }} else {{
        let t = [...nd.translation];
        let q = [...nd.rotation], scale = nd.scale;
        const cid = nd.extras?.ocs_control_id;
        if (cid && Object.prototype.hasOwnProperty.call(state.controlValues, cid)) {{
          const val = state.controlValues[cid];
          const kind = nd.extras.ocs_control_kind || "momentary";
          const axis = nd.extras.ocs_axis || "x";
          const rawRange = nd.extras.ocs_range_deg;
          const hasExplicitRange = rawRange !== undefined && rawRange !== null && rawRange !== "" && Number.isFinite(Number(rawRange));
          const defaultRange = kind === "momentary" ? 0 : kind === "guard" ? 105 : 35;
          const rangeDeg = hasExplicitRange ? Number(rawRange) : defaultRange;
          if (kind === "momentary") {{
            if (hasExplicitRange && rangeDeg !== 0) {{
              const dq = quatFromAxisAngle(axis, (val * rangeDeg * Math.PI) / 180);
              q = quatMul(q, dq);
            }} else {{
              t[2] += val > 0.5 ? 0.012 : 0.0;
            }}
          }} else if (kind === "guard" && rangeDeg !== 0) {{
            const dq = quatFromAxisAngle(axis, (val * rangeDeg * Math.PI) / 180);
            q = quatMul(q, dq);
          }} else if (kind !== "indicator_lamp" && rangeDeg !== 0) {{
            const norm = kind === "toggle_3pos" ? (val - 1.0) : (val - 0.5) * 2.0;
            const dq = quatFromAxisAngle(axis, (norm * rangeDeg * 0.5 * Math.PI) / 180);
            q = quatMul(q, dq);
          }}
        }}

        if (nd.motion && nd.motion.group !== "Stores") {{
          const {{group,axis,travel}} = nd.motion;
          const t = state.flight.Gear || 0;
          let value = state.flight[group] || 0;
          if (group === "Gear") value = Math.min(1,Math.max(0,(t-.15)/.70));
          if (group === "Doors") value = Math.min(1,t/.15,(1-t)/.15);
          if (group === "NoseDoors") value = Math.max(0,(t-.85)/.15);
          const a = Math.abs(value)*travel[value<0 ? 0 : 1]*Math.PI/360;
          if (nd.motion.jack) {{
            const {{origin:o,pin:p}} = nd.motion.jack;
            const y = o[1] + Math.cos(2*a)*p[1] - Math.sin(2*a)*p[2];
            const z = o[2] + Math.sin(2*a)*p[1] + Math.cos(2*a)*p[2];
            q = quatFromAxisAngle("x", -Math.atan2(y,z));
            if (nd.motion.extend) scale = [1,1,Math.hypot(y,z)/Math.hypot(o[1]+p[1],o[2]+p[2])];
          }} else {{
            q = quatMul(q, [...axis.map(c => c*Math.sin(a)/Math.hypot(...axis)),Math.cos(a)]);
          }}
        }}
        local = mat4FromTRS(t, q, scale);
      }}
      nd.worldMat = mat4Mul(parentMat, local);
      for (const ch of nd.children) visit(ch, nd.worldMat);
    }};
    const id = mat4Identity();
    for (const r of scene.roots) visit(r, id);
  }}

  // Load all embedded LODs
  for (const lod of PAYLOAD.lods) {{
    state.scenes.push(buildGlSceneFromLod(lod));
  }}

  function activeScene() {{
    return state.scenes[state.lodIndex] || state.scenes[0] || null;
  }}

  function applyCameraPreset(preset) {{
    const sc = activeScene();
    state.camPreset = preset;
    if (!sc) {{
      state.dirty = true;
      return;
    }}
    const setEyeLook = (eye, tgt) => {{
      const dx = eye[0] - tgt[0], dy = eye[1] - tgt[1], dz = eye[2] - tgt[2];
      const dist = Math.max(0.15, Math.hypot(dx, dy, dz));
      state.target = [...tgt];
      state.orbitDist = dist;
      state.orbitPitch = Math.asin(Math.max(-0.98, Math.min(0.98, dy / dist)));
      state.orbitYaw = Math.atan2(dx, dz);
    }};
    if (sc.nodes.some(n => n.motion)) {{
      const views = {{
        hero:[[-12.8,6.3,-10.3],[0,1.52,-.74]], pilot:[[-2.45,2.75,-3.33],[0,1.91,-1.85]],
        wso:[[-4.6,3.3,11.9],[0,2.1,5.52]], top:[[.01,31,1.9],[0,1.4,0]],
        closeup:[[-5.5,-2.1,-1.37],[0,1,1.1]]
      }};
      // Repeatable Free-Fly inspection from a local file. Six metres-based
      // glTF coordinates specify the eye and target on initial load.
      const shot = new URLSearchParams(location.hash.slice(1)).get("view");
      const coords = shot?.split(",").map(Number);
      if (preset === "hero" && coords?.length === 6 && coords.every(Number.isFinite)) {{
        setEyeLook(coords.slice(0,3), coords.slice(3));
        state.orbitPitch = Math.asin(Math.max(-.999999, Math.min(.999999,
          (coords[1]-coords[4])/state.orbitDist)));
      }} else {{
        setEyeLook(...(location.hash === "#seam" ? [[-2.35,1.75,1.066],[0,1.75,1.066]] : views[preset]));
      }}
    }} else if (preset === "pilot" && sc.pilotSeatBounds) {{
      const b = sc.pilotSeatBounds;
      const cx = 0.5 * (b.min[0] + b.max[0]);
      // Place eye strictly forward of the seat box at seated head height looking across HUD & MFDs
      const eye = [cx, b.max[1] - 0.08, b.min[2] - 0.02];
      const tgt = sc.hudPos
        ? [sc.hudPos[0], sc.hudPos[1] - 0.24, sc.hudPos[2] + 0.10]
        : [cx, b.max[1] - 0.24, b.min[2] - 0.50];
      setEyeLook(eye, tgt);
    }} else if (preset === "wso" && sc.wsoSeatBounds) {{
      const b = sc.wsoSeatBounds;
      const cx = 0.5 * (b.min[0] + b.max[0]);
      const eye = [cx, b.max[1] - 0.14, b.min[2] - 0.02];
      const tgt = [cx, b.max[1] - 0.34, b.min[2] - 0.42];
      setEyeLook(eye, tgt);
    }} else if (preset === "top") {{
      state.target = [...sc.center];
      state.orbitYaw = 0.0;
      state.orbitPitch = 1.48;
      state.orbitDist = sc.radius * 2.4;
    }} else if (preset === "closeup") {{
      state.target = sc.hudPos ? [...sc.hudPos] : [...sc.center];
      state.orbitYaw = 0.32;
      state.orbitPitch = 0.18;
      state.orbitDist = Math.max(0.35, sc.radius * 0.62);
    }} else {{
      state.target = [...sc.center];
      state.orbitYaw = 0.68;
      state.orbitPitch = 0.36;
      state.orbitDist = sc.radius * 2.15;
    }}
    document.querySelectorAll("#grp-camera button.pill").forEach((b) => {{
      b.classList.toggle("active", b.dataset.cam === preset);
    }});
    state.dirty = true;
  }}

  // ---------- UI Initialization ----------
  document.getElementById("hdr-class").textContent = String(PAYLOAD.asset_class || "cockpit").toUpperCase();
  const cpBadge = document.getElementById("hdr-copyright");
  cpBadge.textContent = PAYLOAD.copyright_ok ? "GATE 1D: CC BY-NC 4.0 OK" : "GATE 1D: MISSING";
  cpBadge.className = "badge " + (PAYLOAD.copyright_ok ? "ok" : "warn");
  document.getElementById("hdr-controls").textContent = `${{PAYLOAD.controls.length}} controls`;
  document.getElementById("ftr-build").textContent = `ID: ${{PAYLOAD.asset_id}} · Built ${{PAYLOAD.built_utc}}`;

  // LOD selector pills
  const lodGroup = document.getElementById("grp-lod");
  PAYLOAD.lods.forEach((lod, idx) => {{
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "pill" + (idx === 0 ? " active" : "");
    btn.textContent = lod.label;
    btn.addEventListener("click", () => {{
      state.lodIndex = idx;
      lodGroup.querySelectorAll("button.pill").forEach((b, j) => b.classList.toggle("active", j === idx));
      updateSceneWorldMatrices(activeScene());
      state.dirty = true;
      updateHud();
    }});
    lodGroup.appendChild(btn);
  }});

  const tiger = activeScene()?.nodes.some(n => n.motion);
  if (tiger) {{
    document.querySelector('[data-cam="pilot"]').textContent = "Canopy";
    document.querySelector('[data-cam="wso"]').textContent = "Tail";
    document.querySelector('[data-cam="closeup"]').textContent = "Belly";
    if (["#studio","#seam"].includes(location.hash) || location.hash.startsWith("#view=")) document.body.classList.add("studio");
    if (location.hash === "#seam") state.shadeMode = "normal";
  }}
  // Camera / Lighting / View buttons
  document.querySelectorAll("#grp-camera button.pill").forEach((b) => {{
    b.addEventListener("click", () => applyCameraPreset(b.dataset.cam));
  }});
  document.querySelectorAll("#grp-light button.pill").forEach((b) => {{
    b.addEventListener("click", () => {{
      state.lightMode = b.dataset.light;
      document.querySelectorAll("#grp-light button.pill").forEach((x) => x.classList.toggle("active", x === b));
      state.dirty = true;
      updateHud();
    }});
  }});
  document.querySelectorAll("#grp-shade button.pill").forEach((b) => {{
    b.addEventListener("click", () => {{
      state.shadeMode = b.dataset.shade;
      document.querySelectorAll("#grp-shade button.pill").forEach((x) => x.classList.toggle("active", x === b));
      state.dirty = true;
      updateHud();
    }});
  }});
  document.getElementById("btn-reset-cam").addEventListener("click", () => applyCameraPreset("hero"));

  // Inspector tabs
  document.querySelectorAll("#tab-bar .tab-btn").forEach((btn) => {{
    btn.addEventListener("click", () => {{
      const tab = btn.dataset.tab;
      document.querySelectorAll("#tab-bar .tab-btn").forEach((x) => x.classList.toggle("active", x === btn));
      document.querySelectorAll(".tab-body").forEach((p) => p.classList.toggle("active", p.id === `tab-${{tab}}`));
    }});
  }});

  // Interactive ocs_control_id panel
  function controlFilterMatches(ctrl) {{
    const fk = state.controlFilterKind;
    if (fk === "switches" && !["toggle_2pos", "toggle_3pos", "momentary"].includes(ctrl.control_kind)) return false;
    if (fk === "knobs" && ctrl.control_kind !== "rotary") return false;
    if (fk === "guards" && ctrl.control_kind !== "guard") return false;
    if (fk === "levers" && ctrl.control_kind !== "axis_lever") return false;
    if (fk === "lamps" && ctrl.control_kind !== "indicator_lamp") return false;
    const q = (state.controlSearch || "").trim().toLowerCase();
    if (q && !String(ctrl.control_id || "").toLowerCase().includes(q) && !String(ctrl.control_kind || "").toLowerCase().includes(q)) return false;
    return true;
  }}

  function renderControlsFilter() {{
    const fhost = document.getElementById("controls-filter");
    if (!fhost) return;
    if (PAYLOAD.controls.length <= 15 || tiger) {{
      fhost.innerHTML = "";
      return;
    }}
    fhost.innerHTML = "";
    const bar = document.createElement("div");
    bar.className = "ctrl-filter-bar";
    const search = document.createElement("input");
    search.type = "text";
    search.className = "ctrl-search";
    search.placeholder = `Filter ${{PAYLOAD.controls.length}} controls...`;
    search.value = state.controlSearch;
    search.addEventListener("input", () => {{
      state.controlSearch = search.value;
      renderControlsPanel();
    }});
    bar.appendChild(search);
    const pills = document.createElement("div");
    pills.className = "ctrl-pills";
    const cats = [
      ["all", "All"],
      ["switches", "Switches"],
      ["knobs", "Knobs"],
      ["guards", "Guards"],
      ["levers", "Levers"],
      ["lamps", "Lamps"],
    ];
    for (const [key, lbl] of cats) {{
      const b = document.createElement("button");
      b.type = "button";
      b.className = "pill" + (state.controlFilterKind === key ? " active" : "");
      b.textContent = lbl;
      b.addEventListener("click", () => {{
        state.controlFilterKind = key;
        pills.querySelectorAll("button").forEach((x) => x.classList.remove("active"));
        b.classList.add("active");
        renderControlsPanel();
      }});
      pills.appendChild(b);
    }}
    bar.appendChild(pills);
    fhost.appendChild(bar);
  }}


  function renderFlight(host) {{
    document.querySelector(".ctrl-heading h3").textContent = "Flight controls";
    const groups = new Set(activeScene().nodes.map(n => n.motion?.group));
    const loaded = groups.has("Stores");
    const mounts = groups.has("Stations");
    byId("hdr-controls").textContent = loaded || mounts ? "7 stations" : "Flight controls";
    byId("hud-active-ctrl").textContent = loaded ? "Gear down · Stores fitted" :
        mounts ? "Gear down · Empty stations" : "Neutral";
    if (groups.has("Nozzles") && groups.has("Pitch")) {{
      const bar = document.createElement("div");
      bar.className = "ctrl-pills";
      for (const [name,isolated] of [["P-12a + P-12b",false],["P-12b only",true]]) {{
        const b = document.createElement("button");
        b.className = "pill" + (Boolean(state.flight.isolate) === isolated ? " active" : "");
        b.textContent = name;
        b.onclick = () => {{
          state.flight.isolate = isolated;
          state.dirty = true;
          for (const item of bar.children) item.classList.toggle("active",item === b);
        }};
        bar.appendChild(b);
      }}
      host.appendChild(bar);
      const stations = document.createElement("div");
      stations.className = "ctrl-pills flight-cameras";
      stations.innerHTML = '<div class="ctrl-meta">Free-Fly ON · Inspect hardware</div>';
      for (const [title,eye,target] of [
        ["J85",[-.64,1.93,8.44],[0,1.66,7.1]],
        ["Flameholder",[.222,1.66,7.41],[.222,1.66,6.57]],
        ["LEX",[-2.44,2.52,-1.71],[-1,1.33,-.05]],
        ["Aux vent",[-1.88,1.695,3.34],[-.72,1.55,3.56]],
        ["Nose gear",[2.26,.26,-4.30],[0,.57,-3.48]],
        ["Main gear",[.37,.267,4],[1.83,.672,2.06]],
        ["Brakes",[.997,-.273,.1],[.451,.812,1.15]],
        ...(mounts ? [
          ["Rail",[4.502,1.565,2.28],[4.042,1.335,2.50]],
          ["Rack",[2.82,.50,1.91],[2.405,1.045,2.05]],
          ["Nose bay",[.025,.53,-3.75],[0,1.395,-3.58]],
          ["Main bay",[.79,.53,2.17],[.575,1.31,2.09]],
          ["Doors",[1.055,.513,2.23],[.31,.923,2.06]],
          ["Stations",[-5.72,-5.04,-5.66],[0,.89,1.19]]
        ] : [
        ["Rail",[6.31,2.58,.82],[4,1.33,2.15]],
        ["Seeker",[-4.525,1.61,.46],[-4,1.33,1.07]],
        ["Stores",[-5.72,-5.04,-5.66],[0,.89,1.19]]
        ])
      ]) {{
        const b = document.createElement("button");
        b.className = "pill";
        b.textContent = title;
        b.onclick = () => {{
          const [dx,dy,dz] = eye.map((v,i)=>v-target[i]);
          state.camPreset = title;
          document.querySelectorAll("#grp-camera button.pill").forEach(item=>item.classList.remove("active"));
          state.target = [...target];
          state.orbitDist = Math.hypot(dx,dy,dz);
          state.orbitPitch = Math.asin(dy/state.orbitDist);
          state.orbitYaw = Math.atan2(dx,dz);
          state.dirty = true;
        }};
        stations.appendChild(b);
      }}
      host.appendChild(stations);
    }}
    for (const [key,title,bipolar] of [["Slats","LE flaps"],["Flaps","TE flaps"],["Roll","Ailerons",1],["Pitch","Stabilators",1],["Yaw","Rudder",1],["Brakes","Speedbrakes"],["Gear","Gear retraction"],["Nozzles","J85 closure"]]) {{
      if (!groups.has(key)) continue;
      const line = document.createElement("label");
      line.className = "flight-line";
      line.innerHTML = title + '<input type="range" max="100"><output>0%</output>';
      const input = line.querySelector("input");
      input.min = bipolar ? -100 : 0;
      input.value = 100*(state.flight[key] || 0);
      line.lastChild.textContent = input.value + "%";
      input.dataset.flight = key;
      const update = () => {{
        state.flight[key] = Number(input.value)/100;
        line.lastChild.textContent = input.value + "%";
        const action = host.querySelector('[data-action="'+key+'"]');
        if (action) action.textContent = actions[key][Number(input.value !== "0")];
        updateSceneWorldMatrices(activeScene());
        byId("hud-active-ctrl").textContent = title + " · " + input.value + "%";
        state.dirty = true;
      }};
      input.oninput = update;
      host.appendChild(line);
    }}
    const loads = document.createElement("div");
    const actions = {{ Gear: ["Gear up","Gear down"], Brakes: ["Brakes out","Brakes in"] }};
    loads.className = "ctrl-pills";
    for (const [key,title] of [["Gear","Gear up"],["Brakes","Brakes out"],["Stores","Clean wing"]]) {{
      if (!groups.has(key)) continue;
      const btn = document.createElement("button");
      btn.className = "pill";
      btn.textContent = title;
      btn.dataset.action = key;
      btn.onclick = () => {{
        const val = state.flight[key] ? 0 : 1;
        if (key === "Stores") {{
          state.flight.Stores = val;
          btn.textContent = val ? "Fit stores" : "Clean wing";
          state.dirty = true;
          byId("hud-active-ctrl").textContent = val ? "Stores hidden" : "Stores fitted";
        }} else {{
          const input = host.querySelector('[data-flight="'+key+'"]');
          input.value = val*100;
          input.oninput();
          btn.textContent = actions[key][val];
        }}
      }};
      loads.appendChild(btn);
    }}
    host.appendChild(loads);
  }}

  function renderControlsPanel() {{
    const host = document.getElementById("controls-list");
    host.innerHTML = "";
    if (activeScene()?.nodes.some(n => n.motion)) return renderFlight(host);
    if (!PAYLOAD.controls.length) {{
      host.innerHTML = '<div class="card"><div class="ctrl-meta">Zero interactive <code>ocs_control_id</code> nodes declared on this asset class.</div></div>';
      return;
    }}
    const visibleControls = PAYLOAD.controls.filter(controlFilterMatches);
    if (!visibleControls.length) {{
      host.innerHTML = '<div class="card"><div class="ctrl-meta">No controls match the active filter.</div></div>';
      return;
    }}
    const seats = [...new Set(visibleControls.map((c) => c.seat_id))].sort((a, b) => a - b);
    for (const seat of seats) {{
      const sec = document.createElement("div");
      sec.className = "section-title";
      sec.style.marginTop = "8px";
      sec.textContent = seat === 0 ? "Seat 0 · Pilot" : seat === 1 ? "Seat 1 · WSO / RIO" : `Seat ${{seat}}`;
      host.appendChild(sec);
      for (const ctrl of visibleControls.filter((c) => c.seat_id === seat)) {{
        if (!Object.prototype.hasOwnProperty.call(state.controlValues, ctrl.control_id)) {{
          state.controlValues[ctrl.control_id] = defaultControlValue(ctrl);
        }}
        const row = document.createElement("div");
        row.className = "ctrl-row" + (state.selectedControlId === ctrl.control_id ? " selected" : "");
        row.dataset.cid = ctrl.control_id;

        const head = document.createElement("div");
        head.className = "ctrl-head";
        const axisTxt = ctrl.axis ? `${{ctrl.axis.toUpperCase()}} ${{ctrl.range_deg ?? ""}}°` : "discrete";
        head.innerHTML = `<span class="ctrl-id">${{ctrl.control_id}}</span><span class="ctrl-meta">${{ctrl.control_kind}} · ${{axisTxt}}</span>`;
        row.appendChild(head);

        const selectControl = (val) => {{
          state.selectedControlId = ctrl.control_id;
          state.controlValues[ctrl.control_id] = val;
          updateSceneWorldMatrices(activeScene());
          document.querySelectorAll(".ctrl-row").forEach((r) => r.classList.toggle("selected", r.dataset.cid === ctrl.control_id));
          document.getElementById("hud-active-ctrl").textContent =
            `Control: ${{ctrl.control_id}} = ${{typeof val === "number" ? val.toFixed(2) : val}}`;
          state.dirty = true;
        }};

        if (ctrl.control_kind === "axis_lever" || ctrl.control_kind === "rotary") {{
          const sl = document.createElement("input");
          sl.type = "range"; sl.min = "0"; sl.max = "100";
          sl.value = String(Math.round(state.controlValues[ctrl.control_id] * 100));
          sl.className = "ctrl-slider";
          const readout = document.createElement("div");
          readout.className = "ctrl-meta";
          const detentNote = ctrl.detents ? ` · detent @ ${{ctrl.detents}}` : "";
          readout.textContent = `Position: ${{sl.value}}%${{detentNote}}`;
          sl.addEventListener("input", () => {{
            const v = Number(sl.value) / 100;
            readout.textContent = `Position: ${{sl.value}}%${{detentNote}}`;
            selectControl(v);
          }});
          row.appendChild(sl);
          row.appendChild(readout);
        }} else if (ctrl.control_kind === "toggle_3pos") {{
          const pills = document.createElement("div");
          pills.className = "ctrl-pills";
          ["POS 0", "POS 1", "POS 2"].forEach((lbl, val) => {{
            const b = document.createElement("button");
            b.type = "button";
            b.className = "pill" + (state.controlValues[ctrl.control_id] === val ? " active" : "");
            b.textContent = lbl;
            b.addEventListener("click", () => {{
              pills.querySelectorAll("button").forEach((x, j) => x.classList.toggle("active", j === val));
              selectControl(val);
            }});
            pills.appendChild(b);
          }});
          row.appendChild(pills);
        }} else if (ctrl.control_kind === "momentary") {{
          const b = document.createElement("button");
          b.type = "button";
          b.className = "pill amber";
          b.textContent = "Pulse / Depress";
          b.addEventListener("click", () => {{
            selectControl(1);
            b.classList.add("active");
            setTimeout(() => {{ selectControl(0); b.classList.remove("active"); }}, 220);
          }});
          row.appendChild(b);
        }} else {{
          const pills = document.createElement("div");
          pills.className = "ctrl-pills";
          const labels = ctrl.control_kind === "indicator_lamp"
            ? ["OFF", "LIT"]
            : ctrl.control_kind === "guard"
              ? ["CLOSED", "OPEN"]
              : ["OFF / 0", "ON / 1"];
          labels.forEach((lbl, val) => {{
            const b = document.createElement("button");
            b.type = "button";
            b.className = "pill" + (state.controlValues[ctrl.control_id] === val ? " active" : "");
            b.textContent = lbl;
            b.addEventListener("click", () => {{
              pills.querySelectorAll("button").forEach((x, j) => x.classList.toggle("active", j === val));
              selectControl(val);
            }});
            pills.appendChild(b);
          }});
          row.appendChild(pills);
        }}
        host.appendChild(row);
      }}
    }}
  }}
  document.getElementById("btn-reset-controls").addEventListener("click", () => {{
    for (const c of PAYLOAD.controls) {{
      state.controlValues[c.control_id] = defaultControlValue(c);
    }}
    state.selectedControlId = null;
    state.flight = {{}};
    updateSceneWorldMatrices(activeScene());
    renderControlsPanel();
    document.getElementById("hud-active-ctrl").textContent = "Control: reset to defaults";
    state.dirty = true;
  }});

  // ---------- Browser vs UE5 Comparison Panel ----------

  const byId = id => document.getElementById(id);
  const dialog = byId("large"), pair = byId("pair"), slider = byId("large-slider");
  let second = false;
  function setMode(mode) {{
    pair.className = mode === "blink" ? (second ? "blink-b" : "blink-a") : mode;
    dialog.querySelectorAll("[data-large]").forEach(b => {{
      b.classList.toggle("active", b.dataset.large === mode);
      b.setAttribute("aria-pressed", b.dataset.large === mode);
    }});
    slider.hidden = mode !== "wipe";
    byId("compare-hint").textContent = mode === "blink"
      ? (second ? "B · UE5" : "A · Browser") + "  /  Space to flip"
      : mode === "wipe" ? "Drag across the image or use the slider. Space to flip." : "Space to flip between A and B";
  }}
  function expand() {{
    if (!state.slotAImg) captureSlotA();
    pair.querySelectorAll("img").forEach((img,i) => {{
      img.src = (i ? state.slotBImg : state.slotAImg) || state.slotAImg;
    }});
    pair.lastElementChild.hidden = !state.slotBImg;
    dialog.querySelector(".large-actions").hidden = !state.slotBImg;
    second = false;
    setMode(state.slotBImg ? state.compareMode : "blink");
    if (!state.slotBImg) byId("compare-hint").textContent = "UE5 capture pending";
    dialog.showModal();
  }}
  function flip() {{
    if (!state.slotBImg) return;
    second = !second;
    setMode("blink");
  }}
  function setCut(value) {{
    slider.value = value;
    pair.style.setProperty("--cut", slider.value + "%");
  }}
  function dragCut(e) {{
    if (!pair.classList.contains("wipe")) return;
    const rect = pair.getBoundingClientRect();
    setCut(100*(e.clientX-rect.left)/rect.width);
  }}
  pair.addEventListener("pointerdown", e => {{
    e.preventDefault();
    pair.setPointerCapture(e.pointerId);
    dragCut(e);
  }});
  pair.addEventListener("pointermove", e => {{ if (pair.hasPointerCapture(e.pointerId)) dragCut(e); }});
  slider.addEventListener("input", () => setCut(slider.value));
  dialog.querySelectorAll("[data-large]").forEach(b => b.onclick = () => setMode(b.dataset.large));
  byId("quick-compare").hidden = !state.slotBImg;
  byId("quick-compare").onclick = byId("expand-large").onclick = expand;
  byId("compare-stage").addEventListener("click", e => {{ if (e.target.closest("img,.compare-box,.wipe-wrap")) expand(); }});
  byId("flip").onclick = flip;
  byId("close-large").onclick = () => dialog.close();
  dialog.addEventListener("keydown", e => {{
    if (e.code === "Space" && !e.repeat) {{ e.preventDefault(); flip(); }}
  }});
  byId("restore-pair").hidden = !PAYLOAD.browser_shot;
  byId("restore-pair").onclick = () => {{ state.slotAImg = PAYLOAD.browser_shot; renderCompareStage(); }};

  function renderCompareStage() {{
    const stage = document.getElementById("compare-stage");
    const wipeCtrl = document.getElementById("wipe-control");
    document.getElementById("cmp-slot-a-status").textContent = state.slotAImg ? "Captured / Embedded" : "Live Capture Ready";
    document.getElementById("cmp-slot-b-status").textContent = state.slotBImg ? "UE5 Render Embedded" : "Pending UE5 Capture (P-03+)";

    if (state.compareMode === "wipe" && state.slotAImg && state.slotBImg) {{
      wipeCtrl.style.display = "block";
      const pct = Number(document.getElementById("wipe-slider").value || 50);
      stage.innerHTML = `
        <div class="wipe-wrap">
          <img class="base" src="${{state.slotBImg}}" alt="UE5 Interchange Render" />
          <div class="wipe-overlay" id="wipe-overlay">
            <img src="${{state.slotAImg}}" alt="Browser WebGL2 Render" />
          </div>
          <span class="compare-tag">Slot A · WebGL2</span>
          <span class="compare-tag ue5 right-tag">Slot B · UE5</span>
        </div>`;
      document.getElementById("wipe-overlay").style.setProperty("--right", (100-pct)+"%");
    }} else {{
      wipeCtrl.style.display = "none";
      const slotAHtml = state.slotAImg
        ? `<img src="${{state.slotAImg}}" alt="Browser WebGL2 Render" />`
        : `<div class="ctrl-meta">Click <strong>Snap -&gt; Slot A</strong> to capture current WebGL2 viewport</div>`;
      const slotBHtml = state.slotBImg
        ? `<img src="${{state.slotBImg}}" alt="UE5 Interchange Render" />`
        : `<div class="ctrl-meta">Pass <code>--ue5-shot &lt;png&gt;</code> during P-03+ to populate UE5 Interchange capture</div>`;
      stage.innerHTML = `
        <div class="compare-slot-grid">
          <div class="compare-box"><span class="compare-tag">Slot A · WebGL2</span>${{slotAHtml}}</div>
          <div class="compare-box"><span class="compare-tag ue5">Slot B · UE5</span>${{slotBHtml}}</div>
        </div>`;
    }}
  }}
  document.querySelectorAll("[data-cmp]").forEach((btn) => {{
    btn.addEventListener("click", () => {{
      state.compareMode = btn.dataset.cmp;
      document.querySelectorAll("[data-cmp]").forEach((x) => x.classList.toggle("active", x === btn));
      renderCompareStage();
    }});
  }});
  document.getElementById("wipe-slider").addEventListener("input", (e) => {{
    const pct = Number(e.target.value);
    document.getElementById("wipe-pct").textContent = `${{pct}}%`;
    const ov = document.getElementById("wipe-overlay");
    if (ov) ov.style.setProperty("--right", (100-pct)+"%");
  }});
  function captureSlotA() {{
    drawFrame();
    state.slotAImg = canvas.toDataURL("image/png");
    renderCompareStage();
    document.getElementById("ftr-status").textContent = "CAPTURED VIEWPORT -> SLOT A";
  }}
  document.getElementById("btn-snap-slot-a").addEventListener("click", captureSlotA);
  document.getElementById("btn-snap-slot-a-2").addEventListener("click", captureSlotA);

  // ---------- Foley Audio Audition Panel ----------
  let audioCtx = null;
  function renderAudioPanel() {{
    const host = document.getElementById("audio-list");
    host.innerHTML = "";
    if (!PAYLOAD.audio_clips.length) {{
      host.innerHTML = '<div class="card"><div class="ctrl-meta">No foley WAV clips attached to this visual packet. Pass <code>--audio clip.wav</code> to embed dry 48 kHz switch/latch/handle one-shots for audition.</div></div>';
      return;
    }}
    for (const clip of PAYLOAD.audio_clips) {{
      const row = document.createElement("div");
      row.className = "audio-row";
      row.innerHTML = `
        <div class="ctrl-head">
          <span class="ctrl-id">${{clip.name}}</span>
          <span class="ctrl-meta">${{clip.sample_rate_hz}} Hz · ${{clip.channels}}ch · ${{clip.duration_sec.toFixed(2)}}s</span>
        </div>`;
      const waveCanvas = document.createElement("canvas");
      waveCanvas.className = "wave";
      waveCanvas.width = 280; waveCanvas.height = 34;
      row.appendChild(waveCanvas);
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "pill";
      btn.textContent = "Play One-Shot";
      btn.addEventListener("click", async () => {{
        const Ctx = window.AudioContext || window.webkitAudioContext;
        if (!Ctx) return;
        if (!audioCtx) audioCtx = new Ctx();
        if (audioCtx.state === "suspended") await audioCtx.resume();
        const bytes = b64ToBytes(clip.b64);
        const buf = await audioCtx.decodeAudioData(bytes.buffer.slice(0));
        const src = audioCtx.createBufferSource();
        src.buffer = buf;
        src.connect(audioCtx.destination);
        src.start();
        const wctx = waveCanvas.getContext("2d");
        const ch0 = buf.getChannelData(0);
        wctx.fillStyle = "#070b10"; wctx.fillRect(0, 0, 280, 34);
        wctx.strokeStyle = "#34d399"; wctx.beginPath();
        const step = Math.max(1, Math.floor(ch0.length / 280));
        for (let x = 0; x < 280; x++) {{
          const v = ch0[Math.min(ch0.length - 1, x * step)] || 0;
          const y = 17 - v * 15;
          if (x === 0) wctx.moveTo(x, y); else wctx.lineTo(x, y);
        }}
        wctx.stroke();
      }});
      row.appendChild(btn);
      host.appendChild(row);
    }}
  }}

  // ---------- Asset Info Tab ----------
  function renderMetaTab() {{
    const sc = activeScene();
    const kv = document.getElementById("meta-kv");
    const rows = [
      ["Asset ID", PAYLOAD.asset_id],
      ["Asset Class", PAYLOAD.asset_class],
      ["Primary File", PAYLOAD.primary_file],
      ["LOD Count", String(PAYLOAD.lods.length)],
      ["Triangles", String(sc ? sc.totalTris : 0)],
      ["Primitives", String(sc ? sc.primCount : 0)],
      ["Nodes", String(sc ? sc.nodes.length : 0)],
      ["Controls", String(PAYLOAD.controls.length)],
      ["Foley Clips", String(PAYLOAD.audio_clips.length)],
    ];
    kv.innerHTML = rows.map(([k, v]) => `<div class="kv-k">${{k}}</div><div class="kv-v">${{v}}</div>`).join("");
    const dispEl = document.getElementById("meta-displays");
    dispEl.innerHTML = PAYLOAD.displays.length
      ? PAYLOAD.displays.map((d) => `<span class="badge ok">${{d}}</span>`).join("")
      : '<span class="ctrl-meta">0 display materials (valid for 0-MFD analog cockpits, sub-panels &amp; exterior assets)</span>';
    document.getElementById("meta-copyright").textContent = PAYLOAD.copyright || "(missing glTF asset.copyright)";
  }}

  // ---------- Orbit / Pan / Zoom Pointer Handling ----------
  let dragMode = null;
  let lastX = 0, lastY = 0;
  canvas.addEventListener("contextmenu", (e) => e.preventDefault());
  canvas.addEventListener("pointerdown", (e) => {{
    dragMode = (e.button === 2 || e.shiftKey) ? "pan" : "orbit";
    lastX = e.clientX; lastY = e.clientY;
    canvas.setPointerCapture(e.pointerId);
  }});
  canvas.addEventListener("pointermove", (e) => {{
    if (!dragMode) return;
    const dx = e.clientX - lastX, dy = e.clientY - lastY;
    lastX = e.clientX; lastY = e.clientY;
    if (dragMode === "orbit") {{
      state.orbitYaw -= dx * 0.008;
      state.orbitPitch = Math.max(-1.48, Math.min(1.48, state.orbitPitch + dy * 0.008));
    }} else {{
      const scale = state.orbitDist * 0.0018;
      const cy = Math.cos(state.orbitYaw), sy = Math.sin(state.orbitYaw);
      state.target[0] -= dx * scale * cy;
      state.target[2] += dx * scale * sy;
      state.target[1] += dy * scale;
    }}
    state.dirty = true;
  }});
  canvas.addEventListener("pointerup", () => {{ dragMode = null; }});
  canvas.addEventListener("wheel", (e) => {{
    e.preventDefault();
    const factor = e.deltaY > 0 ? 1.12 : 0.89;
    state.orbitDist = Math.max(0.04, Math.min(80.0, state.orbitDist * factor));
    state.dirty = true;
  }}, {{ passive: false }});

  // ---------- Free-Fly Keyboard Navigation (WASD / QE / CV / ZX) ----------
  const FLY_KEYS = new Set(["KeyW", "KeyS", "KeyA", "KeyD", "KeyQ", "KeyE", "KeyC", "KeyV", "KeyZ", "KeyX"]);
  const keysDown = new Set();
  let flyShift = false;
  let flyAlt = false;
  let lastLoopMs = performance.now();

  function isTypingTarget(el) {{
    if (!el) return false;
    if (el.isContentEditable) return true;
    if (el.tagName === "TEXTAREA" || el.tagName === "SELECT") return true;
    if (el.tagName === "INPUT") {{
      const t = (el.type || "text").toLowerCase();
      return !["range", "checkbox", "radio", "button", "submit", "reset"].includes(t);
    }}
    return false;
  }}

  window.addEventListener("keydown", (e) => {{
    flyShift = e.shiftKey;
    flyAlt = e.altKey;
    if (e.ctrlKey || e.metaKey) return;
    if (dialog && dialog.open) return;
    if (isTypingTarget(e.target)) return;
    if (FLY_KEYS.has(e.code)) {{
      e.preventDefault();
      keysDown.add(e.code);
    }}
  }});
  window.addEventListener("keyup", (e) => {{
    flyShift = e.shiftKey;
    flyAlt = e.altKey;
    keysDown.delete(e.code);
  }});
  window.addEventListener("blur", () => {{
    keysDown.clear();
    flyShift = false;
    flyAlt = false;
  }});
  document.addEventListener("visibilitychange", () => {{
    if (document.hidden) {{
      keysDown.clear();
      flyShift = false;
      flyAlt = false;
    }}
  }});

  function stepFreeFly(dt) {{
    if (!keysDown.size || !activeScene()) return;
    if (dialog && dialog.open) {{
      keysDown.clear();
      return;
    }}
    const sc = activeScene();
    const speedMult = flyShift ? 3.0 : (flyAlt ? 0.25 : 1.0);
    const turnMult = flyShift ? 1.8 : (flyAlt ? 0.35 : 1.0);
    const moveSpeed = Math.max(0.35, Math.min(8.0, (sc.radius || 2.0) * 0.65)) * speedMult;
    const turnSpeed = 1.35 * turnMult;

    const turnDir = (keysDown.has("KeyQ") ? 1 : 0) - (keysDown.has("KeyE") ? 1 : 0);
    const pitchDir = (keysDown.has("KeyV") ? 1 : 0) - (keysDown.has("KeyC") ? 1 : 0);
    if (turnDir !== 0 || pitchDir !== 0) {{
      const cp0 = Math.cos(state.orbitPitch), sp0 = Math.sin(state.orbitPitch);
      const cy0 = Math.cos(state.orbitYaw), sy0 = Math.sin(state.orbitYaw);
      const eyeX = state.target[0] + state.orbitDist * cp0 * sy0;
      const eyeY = state.target[1] + state.orbitDist * sp0;
      const eyeZ = state.target[2] + state.orbitDist * cp0 * cy0;
      state.orbitYaw += turnDir * turnSpeed * dt;
      state.orbitPitch = Math.max(-1.48, Math.min(1.48, state.orbitPitch + pitchDir * turnSpeed * dt));
      const cp1 = Math.cos(state.orbitPitch), sp1 = Math.sin(state.orbitPitch);
      const cy1 = Math.cos(state.orbitYaw), sy1 = Math.sin(state.orbitYaw);
      state.target[0] = eyeX - state.orbitDist * cp1 * sy1;
      state.target[1] = eyeY - state.orbitDist * sp1;
      state.target[2] = eyeZ - state.orbitDist * cp1 * cy1;
      state.dirty = true;
    }}
    const cp = Math.cos(state.orbitPitch), sp = Math.sin(state.orbitPitch);

    const fwdIn = (keysDown.has("KeyW") ? 1 : 0) - (keysDown.has("KeyS") ? 1 : 0);
    const strafeIn = (keysDown.has("KeyD") ? 1 : 0) - (keysDown.has("KeyA") ? 1 : 0);
    const vertIn = (keysDown.has("KeyZ") ? 1 : 0) - (keysDown.has("KeyX") ? 1 : 0);
    if (fwdIn !== 0 || strafeIn !== 0 || vertIn !== 0) {{
      const cy = Math.cos(state.orbitYaw), sy = Math.sin(state.orbitYaw);
      const mx = (-cp * sy) * fwdIn + cy * strafeIn;
      const my = (-sp) * fwdIn + vertIn;
      const mz = (-cp * cy) * fwdIn + (-sy) * strafeIn;
      const mlen = Math.hypot(mx, my, mz);
      if (mlen > 1e-6) {{
        const step = (moveSpeed * dt) / mlen;
        state.target[0] += mx * step;
        state.target[1] += my * step;
        state.target[2] += mz * step;
        state.dirty = true;
      }}
    }}
  }}

  // ---------- Render Loop ----------
  function visibleMesh(nd) {{
    return nd.mesh >= 0 && (!state.flight.isolate || nd.modulePart) &&
      !(state.flight.Stores && nd.motion?.group === "Stores");
  }}

  // A single light-space depth image is shared by every camera. A new
  // pose, LOD, light or isolation setting invalidates it, orbiting does not.
  let shadow;
  function updateShadows(sc, light) {{
    if (!shadow) shadow = createShadowMap();
    const key = [sc.level, sc.pose, state.lightMode, !!state.flight.isolate, !!state.flight.Stores].join("/");
    if (key === shadow.key && sc === shadow.scene) return;
    const r = sc.radius * 1.04;
    const len = Math.hypot(...light.sunDir);
    const eye = sc.center.map((v,i) => v + light.sunDir[i]*2*r/len);
    // Symmetric orthographic projection, near = r and far = 3r.
    const ortho = new Float32Array([
      1/r,0,0,0, 0,1/r,0,0, 0,0,-1/r,0, 0,0,-2,1
    ]);
    shadow.vp = mat4Mul(ortho,mat4LookAt(eye,sc.center,[0,1,0]));
    shadow.texel = 2*r/SHADOW_SIZE;
    gl.bindFramebuffer(gl.FRAMEBUFFER, shadow.fbo);
    gl.viewport(0,0,SHADOW_SIZE,SHADOW_SIZE);
    gl.disable(gl.BLEND);
    gl.disable(gl.CULL_FACE);
    gl.enable(gl.DEPTH_TEST);
    gl.depthMask(true);
    gl.depthFunc(gl.LESS);
    gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.POLYGON_OFFSET_FILL);
    gl.polygonOffset(1.32,2.0);
    gl.useProgram(depthProg);
    gl.uniformMatrix4fv(gl.getUniformLocation(depthProg,"u_light_vp"),false,shadow.vp);
    const model = gl.getUniformLocation(depthProg,"u_model");
    for (const nd of sc.nodes) {{
      if (!visibleMesh(nd)) continue;
      gl.uniformMatrix4fv(model,false,nd.worldMat);
      for (const pr of sc.meshes[nd.mesh]) {{
        if (pr.material.alphaBlend) continue;
        gl.bindVertexArray(pr.vao);
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,pr.ebo);
        gl.drawElements(gl.TRIANGLES,pr.indexCount,gl.UNSIGNED_INT,0);
      }}
    }}
    gl.disable(gl.POLYGON_OFFSET_FILL);
    gl.bindVertexArray(null);
    gl.bindFramebuffer(gl.FRAMEBUFFER,null);
    shadow.key = key;
    shadow.scene = sc;
  }}

  function bindCamera(program,view,proj,eye) {{
    gl.useProgram(program);
    const loc = name => gl.getUniformLocation(program,name);
    gl.uniformMatrix4fv(loc("u_view"),false,view);
    gl.uniformMatrix4fv(loc("u_proj"),false,proj);
    gl.uniform3fv(loc("u_cam_pos"),eye);
    gl.uniformMatrix4fv(loc("u_light_vp"),false,shadow.vp);
    gl.uniform1f(loc("u_world_texel"),shadow.texel);
    gl.activeTexture(gl.TEXTURE4);
    gl.bindTexture(gl.TEXTURE_2D,shadow.texture);
    gl.uniform1i(loc("u_shadow"),4);
    gl.activeTexture(gl.TEXTURE0);
  }}

  function drawStudio(sc,view,proj,eye) {{
    gl.disable(gl.DEPTH_TEST);
    gl.disable(gl.BLEND);
    gl.disable(gl.CULL_FACE);
    gl.bindVertexArray(null);
    bindCamera(studioProg,view,proj,eye);
    const loc = name => gl.getUniformLocation(studioProg,name);
    const floor = PAYLOAD.asset_class === "airframe" && eye[1] >= 0.02 &&
                  (state.flight.Gear || 0) <= 0.15 && state.shadeMode === "pbr";
    gl.uniform1i(loc("u_floor"),floor);
    gl.uniform3f(loc("u_center_radius"),sc.center[0],sc.center[2],sc.radius);
    gl.uniform3fv(loc("u_contacts[0]"),sc.contacts);
    gl.uniform1i(loc("u_light_mode"),state.lightMode === "noon" ? 0 : state.lightMode === "overcast" ? 1 : 2);
    gl.drawArrays(gl.TRIANGLES,0,3);
  }}

  function lightingParams() {{
    if (state.lightMode === "overcast") return {{
      sunDir: [-0.32,0.93,-0.17], sunCol: [0.72,0.77,0.85],
      skyCol: [0.60,0.68,0.78], gndCol: [0.29,0.31,0.34], glint: 0.0
    }};
    if (state.lightMode === "glint") return {{
      sunDir: [0.78,0.39,-0.48], sunCol: [3.8,2.83,1.92],
      skyCol: [0.21,0.29,0.44], gndCol: [0.087,0.099,0.135], glint: 0.8
    }};
    return {{
      sunDir: PAYLOAD.asset_class === "airframe" ? [-0.51,0.83,-0.37] : [0.46,0.84,0.32],
      sunCol: [2.57,2.48,2.34], skyCol: [0.33,0.43,0.565],
      gndCol: [0.27,0.272,0.29], glint: 0.08
    }};
  }}

  function updateHud() {{
    const sc = activeScene();
    if (!sc) {{
      document.getElementById("hdr-stats").textContent = `${{PAYLOAD.audio_clips.length}} foley clip(s)`;
      document.getElementById("hud-mode").textContent = "FOLEY AUDIO REVIEW · 0 3D MESHES";
      document.getElementById("hud-metrics").textContent = "Use the Foley tab on the right to audition embedded 48 kHz dry one-shots.";
      return;
    }}
    let tris = sc.totalTris, prims = sc.primCount;
    if (state.flight.isolate || state.flight.Stores) {{
      tris = prims = 0;
      for (const nd of sc.nodes) {{
        if (!visibleMesh(nd)) continue;
        for (const pr of sc.meshes[nd.mesh]) {{
          tris += pr.triCount;
          prims++;
        }}
      }}
    }}
    document.getElementById("hdr-stats").textContent = `${{tris}} tris · ${{prims}} prims`;
    document.getElementById("hud-mode").textContent =
      `${{state.shadeMode.toUpperCase()}} · ${{state.lightMode.toUpperCase()}} · ${{sc.label}}`;
    document.getElementById("hud-metrics").textContent =
      `Triangles: ${{tris}} | Primitives: ${{prims}} | Cam: ${{state.camPreset}} (${{state.orbitDist.toFixed(2)}} m)`;
  }}

  function drawFrame() {{
    const rect = canvas.getBoundingClientRect();
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = Math.max(320, Math.floor(rect.width * dpr));
    const h = Math.max(200, Math.floor(rect.height * dpr));
    if (canvas.width !== w || canvas.height !== h) {{
      canvas.width = w; canvas.height = h;
    }}
    const sc = activeScene();
    if (!sc) {{
      gl.viewport(0, 0, w, h);
      gl.clearColor(0.035, 0.055, 0.08, 1.0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      updateHud();
      return;
    }}
    const cp = Math.cos(state.orbitPitch), sp = Math.sin(state.orbitPitch);
    const cy = Math.cos(state.orbitYaw), sy = Math.sin(state.orbitYaw);
    const eye = [
      state.target[0] + state.orbitDist * cp * sy,
      state.target[1] + state.orbitDist * sp,
      state.target[2] + state.orbitDist * cp * cy,
    ];
    const view = mat4LookAt(eye, state.target, [0, 1, 0]);
    const fovDeg = tiger ? Math.max(30, 2 * Math.atan(.476 * h/w) * 180/Math.PI) : (state.camPreset === "pilot" || state.camPreset === "wso") ? 68 : 50;
    const zNear = (sc.radius && sc.radius < 2.5) ? 0.005 : 0.02;
    const proj = mat4Perspective((fovDeg * Math.PI) / 180, w / h, zNear, 200.0);

    const light = lightingParams();
    updateShadows(sc,light);
    gl.viewport(0,0,w,h);
    gl.clear(gl.DEPTH_BUFFER_BIT);
    drawStudio(sc,view,proj,eye);
    gl.enable(gl.DEPTH_TEST);
    gl.depthFunc(gl.LESS);

    if (PAYLOAD.asset_class !== "airframe") {{
      gl.useProgram(gridProg);
      gl.uniformMatrix4fv(gl.getUniformLocation(gridProg,"u_view"),false,view);
      gl.uniformMatrix4fv(gl.getUniformLocation(gridProg,"u_proj"),false,proj);
      gl.uniform4f(gl.getUniformLocation(gridProg,"u_col"),0.14,0.22,0.28,0.16);
      gl.enable(gl.BLEND);
      gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA,gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
      gl.bindVertexArray(gridVao);
      gl.drawArrays(gl.LINES,0,gridVerts.length/3);
    }}

    bindCamera(pbrProg,view,proj,eye);
    gl.uniform3fv(gl.getUniformLocation(pbrProg, "u_sun_dir"), light.sunDir);
    gl.uniform3fv(gl.getUniformLocation(pbrProg, "u_sun_col"), light.sunCol);
    gl.uniform3fv(gl.getUniformLocation(pbrProg, "u_sky_col"), light.skyCol);
    gl.uniform3fv(gl.getUniformLocation(pbrProg, "u_ground_col"), light.gndCol);
    gl.uniform1f(gl.getUniformLocation(pbrProg, "u_glint_boost"), light.glint);

    const locModel = gl.getUniformLocation(pbrProg, "u_model");
    const locMode = gl.getUniformLocation(pbrProg, "u_shade_mode");
    const locBase = gl.getUniformLocation(pbrProg, "u_base_color");
    const locMetal = gl.getUniformLocation(pbrProg, "u_metallic");
    const locRough = gl.getUniformLocation(pbrProg, "u_roughness");
    const locEmis = gl.getUniformLocation(pbrProg, "u_emissive");
    const locHi = gl.getUniformLocation(pbrProg, "u_highlight");
    const locHasTan = gl.getUniformLocation(pbrProg, "u_has_tangent");
    const locHasBase = gl.getUniformLocation(pbrProg, "u_has_base_tex");
    const locHasNorm = gl.getUniformLocation(pbrProg, "u_has_norm_tex");
    const locHasOrm = gl.getUniformLocation(pbrProg, "u_has_orm_tex");
    const locHasDisp = gl.getUniformLocation(pbrProg, "u_has_disp_tex");
    gl.uniform1i(gl.getUniformLocation(pbrProg, "u_base_tex"), 0);
    gl.uniform1i(gl.getUniformLocation(pbrProg, "u_norm_tex"), 1);
    gl.uniform1i(gl.getUniformLocation(pbrProg, "u_orm_tex"), 2);
    gl.uniform1i(gl.getUniformLocation(pbrProg, "u_disp_tex"), 3);

    const drawPass = (opaquePass) => {{
      if (opaquePass) {{
        gl.disable(gl.BLEND);
        gl.depthMask(true);
      }} else {{
        gl.enable(gl.BLEND);
        // Blend glazing over the scene while retaining the opaque canvas.
        gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
        gl.depthMask(false);
      }}
      for (const nd of sc.nodes) {{
        if (!visibleMesh(nd)) continue;
        const cid = nd.extras?.ocs_control_id;
        const isSel = cid && cid === state.selectedControlId ? 1.0 : 0.0;
        const isLamp = cid && nd.extras?.ocs_control_kind === "indicator_lamp";
        const isLampLit = isLamp && state.controlValues[cid] > 0.5;
        const prims = sc.meshes[nd.mesh];
        const hasEmissivePrim = isLamp && prims.some((p) => Math.max(p.material.emissive[0], p.material.emissive[1], p.material.emissive[2]) > 0.05);
        const hasBrightPrim = isLamp && !hasEmissivePrim && prims.some((p) => Math.max(p.material.baseColor[0], p.material.baseColor[1], p.material.baseColor[2]) > 0.12);
        gl.uniformMatrix4fv(locModel, false, nd.worldMat);
        for (const pr of prims) {{
          const m = pr.material;
          if (opaquePass === m.alphaBlend) continue;
          if (m.cullBack) gl.enable(gl.CULL_FACE);
          gl.uniform4fv(locBase, m.baseColor);
          gl.uniform1f(locMetal, m.metallic);
          gl.uniform1f(locRough, m.roughness);
          const eMax = Math.max(m.emissive[0], m.emissive[1], m.emissive[2]);
          const bMax = Math.max(m.baseColor[0], m.baseColor[1], m.baseColor[2]);
          const isLens = isLamp && (hasEmissivePrim ? eMax > 0.05 : hasBrightPrim ? bMax > 0.12 : prims.length === 1);
          let emis = isLens && !isLampLit ? [m.emissive[0] * 0.12, m.emissive[1] * 0.12, m.emissive[2] * 0.12] : m.emissive;
          if (isLens && isLampLit) {{
            if (eMax > 0.05) {{
              const gain = Math.max(1.0, 1.35 / eMax);
              emis = [Math.min(1.5, m.emissive[0] * gain), Math.min(1.5, m.emissive[1] * gain), Math.min(1.5, m.emissive[2] * gain)];
            }} else if (bMax > 0.12) {{
              emis = [m.baseColor[0] * 1.15, m.baseColor[1] * 1.15, m.baseColor[2] * 1.15];
            }} else {{
              emis = [0.95, 0.72, 0.18];
            }}
          }}
          gl.uniform3fv(locEmis, emis);
          gl.uniform1f(locHi, isSel);
          gl.uniform1f(locHasTan, pr.hasTangent ? 1.0 : 0.0);
          gl.uniform1f(locHasBase, m.baseTex ? 1.0 : 0.0);
          gl.uniform1f(locHasNorm, m.normTex ? 1.0 : 0.0);
          gl.uniform1f(locHasOrm, m.ormTex ? 1.0 : 0.0);
          gl.uniform1f(locHasDisp, m.dispTex ? 1.0 : 0.0);
          gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, m.baseTex || WHITE_TEX);
          gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, m.normTex || FLAT_NORM_TEX);
          gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, m.ormTex || WHITE_TEX);
          gl.activeTexture(gl.TEXTURE3); gl.bindTexture(gl.TEXTURE_2D, m.dispTex || WHITE_TEX);

          gl.bindVertexArray(pr.vao);
          if (state.shadeMode === "wire") {{
            gl.uniform1i(locMode, 2);
            gl.enable(gl.POLYGON_OFFSET_FILL);
            gl.polygonOffset(1.0, 1.0);
            gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, pr.ebo);
            gl.drawElements(gl.TRIANGLES, pr.indexCount, gl.UNSIGNED_INT, 0);
            gl.disable(gl.POLYGON_OFFSET_FILL);
            gl.uniform1i(locMode, 3);
            gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, pr.wireEbo);
            gl.drawElements(gl.LINES, pr.wireCount, gl.UNSIGNED_INT, 0);
          }} else {{
            gl.uniform1i(locMode, state.shadeMode === "normal" ? 1 : 0);
            gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, pr.ebo);
            gl.drawElements(gl.TRIANGLES, pr.indexCount, gl.UNSIGNED_INT, 0);
          }}
          if (m.cullBack) gl.disable(gl.CULL_FACE);
        }}
      }}
      gl.depthMask(true);
    }};

    drawPass(true);
    drawPass(false);
    gl.bindVertexArray(null);
    updateHud();
  }}

  function loop(now) {{
    const tNow = typeof now === "number" ? now : performance.now();
    const dt = Math.min(0.05, Math.max(0.0, (tNow - lastLoopMs) / 1000));
    lastLoopMs = tNow;
    stepFreeFly(dt);
    if (state.dirty) {{
      state.dirty = false;
      drawFrame();
    }}
    requestAnimationFrame(loop);
  }}

  function defaultControlValue(ctrl) {{
    if (ctrl.control_kind === "axis_lever" || ctrl.control_kind === "rotary") return 0.5;
    if (ctrl.control_kind === "toggle_3pos") return 1;
    return 0;
  }}
  for (const c of PAYLOAD.controls) {{
    state.controlValues[c.control_id] = defaultControlValue(c);
  }}
  if (tiger && location.hash.startsWith("#view=")) {{
    const params = new URLSearchParams(location.hash.slice(1));
    for (const key of ["Pitch","Yaw","Roll","Slats","Flaps","Brakes","Gear","Nozzles","Stores"]) {{
      const amount = Number(params.get(key));
      if (Number.isFinite(amount)) state.flight[key] = Math.max(-1,Math.min(1,amount));
    }}
  }}
  for (const sc of state.scenes) {{
    updateSceneWorldMatrices(sc);
  }}

  window.addEventListener("resize", () => {{ state.dirty = true; }});
  applyCameraPreset("hero");
  renderControlsFilter();
  renderControlsPanel();
  renderCompareStage();
  renderAudioPanel();
  renderMetaTab();
  if (!activeScene() && PAYLOAD.audio_clips.length > 0) {{
    document.querySelectorAll("#tab-bar .tab-btn").forEach((x) => x.classList.toggle("active", x.dataset.tab === "audio"));
    document.querySelectorAll(".tab-body").forEach((p) => p.classList.toggle("active", p.id === "tab-audio"));
  }}
  drawFrame();
  requestAnimationFrame(loop);
}})();
</script>
</body>
</html>
"""
    def digest(tag):
        source = page.split(f"<{tag}>", 1)[1].split(f"</{tag}>", 1)[0]
        return base64.b64encode(hashlib.sha256(source.encode()).digest()).decode()
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; img-src data:; media-src data:; "
              f"script-src 'sha256-{digest('script')}'; style-src 'sha256-{digest('style')}'")
    return page.replace("__CSP__", policy, 1)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate a self-contained offline strict-CSP visual review packet (review_packet.html <= 20 MB)."
    )
    parser.add_argument("--manifest", type=Path, default=None, help="Path to asset_manifest.toml")
    parser.add_argument("--glb", type=Path, default=None, help="Primary .glb path (optional if --manifest supplies it)")
    parser.add_argument("--lod", action="append", default=[], help="Additional LOD entry formatted as LEVEL:PATH")
    parser.add_argument("--audio", action="append", default=[], help="Dry foley .wav clip path (repeatable)")
    parser.add_argument("--browser-shot", type=Path, default=None, help="Optional Browser WebGL2 comparison PNG/JPG")
    parser.add_argument("--ue5-shot", type=Path, default=None, help="Optional UE5 Interchange comparison PNG/JPG")
    parser.add_argument("--title", default=None, help="Custom review packet title")
    parser.add_argument("--out", type=Path, required=True, help="Output self-contained .html path")
    args = parser.parse_args()

    asset_id = "ocs_asset_review"
    asset_class = "cockpit"
    display_name = None
    primary_glb: Path | None = args.glb
    lod_entries: list[tuple[int, Path]] = []
    audio_paths: list[Path] = [Path(p) for p in args.audio]

    manifest_license = ""
    if args.manifest is not None:
        raw_m = tomllib.loads(args.manifest.read_text(encoding="utf-8"))
        base_dir = args.manifest.parent
        asset_id = raw_m.get("asset_id", asset_id)
        asset_class = raw_m.get("asset_class", asset_class)
        display_name = raw_m.get("display_name")
        manifest_license = str(raw_m.get("license", ""))
        prim_rel = raw_m.get("primary_file")
        if asset_class == "foley_audio" and prim_rel:
            audio_paths.insert(0, base_dir / prim_rel)
        elif primary_glb is None and prim_rel:
            primary_glb = base_dir / prim_rel
        for lod in raw_m.get("lods") or []:
            lod_entries.append((int(lod["level"]), base_dir / lod["file"]))

    for spec in args.lod:
        if ":" not in spec:
            raise ValueError(f"--lod must be formatted LEVEL:PATH, got `{spec}`")
        lvl_s, path_s = spec.split(":", 1)
        lod_entries.append((int(lvl_s), Path(path_s)))

    audio_payload = [load_wav_clip(ap) for ap in audio_paths if ap.is_file()]

    lods_payload = []
    if primary_glb is None:
        if asset_class == "foley_audio" and audio_payload:
            primary_meta = {
                "copyright": manifest_license or "CC BY-NC 4.0",
                "copyright_ok": "CC BY-NC 4.0" in manifest_license,
                "displays": [],
                "controls": [],
            }
            primary_file_name = audio_payload[0]["name"]
            default_title = Path(primary_file_name).stem
        else:
            raise ValueError("Must provide --glb, a 3D --manifest, or a foley_audio --manifest with a valid WAV file")
    else:
        if not primary_glb.is_file():
            raise FileNotFoundError(f"Primary .glb not found: {primary_glb}")
        if not lod_entries:
            lod_entries.append((0, primary_glb))
        else:
            levels = {lvl for lvl, _ in lod_entries}
            if 0 not in levels:
                lod_entries.insert(0, (0, primary_glb))
            lod_entries.sort(key=lambda pair: pair[0])

        primary_bytes = primary_glb.read_bytes()
        primary_meta = inspect_glb_header(primary_bytes)
        primary_file_name = primary_glb.name
        default_title = primary_glb.stem

        for lvl, lpath in lod_entries:
            lbytes = lpath.read_bytes()
            lmeta = inspect_glb_header(lbytes)
            lods_payload.append({
                "level": lvl,
                "label": f"LOD{lvl}",
                "file": lpath.name,
                "triangles": lmeta["triangle_count"],
                "b64": base64.b64encode(lbytes).decode("ascii"),
            })

    payload = {
        "schema_version": 1,
        "asset_id": asset_id,
        "asset_class": asset_class,
        "title": args.title or display_name or default_title,
        "primary_file": primary_file_name,
        "built_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%MZ"),
        "copyright": primary_meta["copyright"],
        "copyright_ok": primary_meta["copyright_ok"],
        "displays": primary_meta["displays"],
        "controls": primary_meta["controls"],
        "lods": lods_payload,
        "audio_clips": audio_payload,
        "browser_shot": encode_image_data_uri(args.browser_shot) if args.browser_shot and args.browser_shot.is_file() else None,
        "ue5_shot": encode_image_data_uri(args.ue5_shot) if args.ue5_shot and args.ue5_shot.is_file() else None,
    }

    html_out = build_html(payload)
    out_bytes = html_out.encode("utf-8")
    if len(out_bytes) > MAX_HTML_BYTES:
        raise RuntimeError(
            f"Generated review packet exceeds 20 MB ceiling ({len(out_bytes) / (1024 * 1024):.2f} MB)"
        )
    if "<select" in html_out.lower():
        raise RuntimeError("Generated HTML must not contain native <select> elements")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(out_bytes)
    print(
        f"Wrote offline strict-CSP review packet: {args.out} "
        f"({len(out_bytes) / 1024:.1f} KB, {len(lods_payload)} LOD(s), "
        f"{len(primary_meta['controls'])} controls, Gate 1D OK={primary_meta['copyright_ok']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
