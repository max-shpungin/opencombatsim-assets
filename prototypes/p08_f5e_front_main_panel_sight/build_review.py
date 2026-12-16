"""Build the offline P-08 review from the repository template, optionally with --browser-shot.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""

import argparse
import base64
import hashlib
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILDER = HERE.parents[1] / 'tools' / 'asset_review' / 'build_review_packet.py'


def comparison():
    """Run the shared, marked reference sheet separately from the public review."""
    from unittest.mock import patch
    sys.path.insert(0, str(HERE.parents[1] / 'tools' / 'blender'))
    import render_ref_comparison as renderer

    def select_views(pack):
        refs, shots = [], []
        for prefix, preset in [('owner_01', 'front_ortho'), ('owner_02', 'pilot_eye'),
                               ('03_manual', 'three_quarter'), ('owner_09', 'side_profile')]:
            path, = (pack / 'views').glob(prefix + '_*')
            refs.append((path, 'REF  ' + path.name))
            shots.append(dict(slug=preset, camera_preset=preset))
        return refs, shots

    # The generic "ortho_front" helper uses perspective. Match the two
    # orthographic review views and use the design eye for the seated view.
    camera = """    cam_data.type = 'PERSP'
    cam_data.lens = 32
    if preset in ('front_ortho', 'side_profile'):
        cam_data.type = 'ORTHO'
        cam_data.ortho_scale = .82 if preset == 'front_ortho' else .68
        cam_obj.location = c + Vector((0, -1, 0) if preset == 'front_ortho' else (1, 0, 0))
    elif preset == 'pilot_eye':
        cam_obj.location = Vector((0, 0, 0))
        c.x = 0
    else:
        cam_obj.location = c + Vector((.51, -.74, .26))"""
    helper = renderer.BLENDER_HELPER_CODE.replace('    cam_obj.location = c + dir_v * s', camera)
    assert helper != renderer.BLENDER_HELPER_CODE
    renders = HERE / '_renders'
    renders.mkdir(exist_ok=True)
    argv = ['render_ref_comparison.py', '--glb', str(HERE / 'f5e_front_main_panel.glb'),
            '--pack', 'f5e_f2_full_cockpit_2seat', '--out', str(renders / 'ref_vs_model_sheet.png')]
    with (patch.object(sys, 'argv', argv), patch.object(tempfile, 'tempdir', str(renders)),
          patch.object(renderer, 'select_comparison_refs', select_views),
          patch.object(renderer, 'BLENDER_HELPER_CODE', helper)):
        return renderer.main()


def specialize(page):
    """The standalone front panel lacks the seat bounds assumed by the full cockpit viewer."""
    def replace(old, new):
        nonlocal page
        if old not in page:
            raise ValueError(f'Review template changed near {old!r}')
        page = page.replace(old, new)

    replace('data-cam="hero">3/4 Hero', 'data-cam="panel">Front Ortho')
    replace('data-cam="wso">WSO / Aft', 'data-cam="hero">3/4')
    replace('data-cam="top">Top', 'data-cam="side">Side')
    replace('applyCameraPreset("hero")', 'applyCameraPreset("panel")')
    seats = page.index('if (preset === "pilot" && sc.pilotSeatBounds) {')
    top = page.index('} else if (preset === "top") {', seats)
    replace(page[seats:top], """if (preset === "panel" || preset === "side") {
      const aspect = canvas.clientWidth / Math.max(1, canvas.clientHeight);
      const side = preset === "side";
      const halfWidth = side ? (sc.boundsMax[2] - sc.boundsMin[2]) / 2
                             : Math.max(-sc.boundsMin[0], sc.boundsMax[0]);
      const halfHeight = (sc.boundsMax[1] - sc.boundsMin[1]) / 2;
      const distance = Math.max(halfHeight, halfWidth / aspect) * 2.45;
      const target = [0, sc.center[1], sc.center[2]];
      setEyeLook(side ? [distance, target[1], target[2]]
                      : [0, target[1], target[2] + distance], target);
    } else if (preset === "pilot") {
      setEyeLook([0, 0, 0], [0, sc.center[1], sc.center[2]]);
    """)
    replace('? 68 : 50;', '? 49 : 50;')
    replace('state.orbitDist = sc.radius * 2.15;', 'state.orbitDist = sc.radius * 1.87;')
    # In front elevation equal X coordinates must project to the same pixel at
    # every depth. Keep perspective on the pilot, detail and three-quarter views.
    perspective = 'mat4Perspective((fovDeg * Math.PI) / 180, w / h, 0.02, 200.0)'
    replace('const proj = ' + perspective + ';', """const scale = 1 / (state.orbitDist * Math.tan(fovDeg * Math.PI / 360));
    const ortho = state.camPreset === "panel" || state.camPreset === "side";
    const proj = ortho ? new Float32Array([
      scale * h / w, 0, 0, 0,
      0, scale, 0, 0,
      0, 0, -1, 0,
      0, 0, -state.orbitDist, 1
    ]) : """ + perspective + ';')
    # The stock world grid is at eye height and cuts through the instrument faces.
    grid = page.index('    // Subtle reference floor grid')
    lighting = page.index('    const light = lightingParams();', grid)
    replace(page[grid:lighting], '')
    # The glTF default multiplier on a base-color texture is white.
    replace('pbr.baseColorFactor || [0.55, 0.58, 0.62, 1.0]', 'pbr.baseColorFactor || [1, 1, 1, 1]')
    # Expose the recessed printing for inspection. Leave the combiner clear
    # of the generic digital display sample while retaining its GLB binding.
    replace('col = col / (col + vec3(1.0));', 'col = col / (col + vec3(0.58));')
    replace('if (isDisp) {', 'if (isDisp && name !== "OCS_HUD") {')
    # Reveal the recessed dial printing beneath the glass in the normals pass.
    replace('if (opaquePass === m.alphaBlend) continue;', '''if (opaquePass === m.alphaBlend) continue;
          if (state.shadeMode === "normal" && m.name === "Domed instrument crystal") continue;''')
    # The mechanical axis property is in authoring space. Blender +Y becomes glTF -Z.
    replace('const axis = nd.extras.ocs_axis || "x";',
            'const axis = nd.extras.ocs_axis === "y" ? "z" : nd.extras.ocs_axis || "x";')
    replace('quatFromAxisAngle(axis, (norm * rangeDeg', 'quatFromAxisAngle(axis, (-norm * rangeDeg')
    replace('t[2] += val > 0.5 ? 0.012 : 0.0;',
            't[2] += val > 0.5 ? (cid === "arresting_hook_btn" ? -0.004 : 0.012) : 0.0;')
    replace('sl.min = "0"; sl.max = "100";', 'sl.min = "0"; sl.max = "100"; sl.step = "25";')
    return page


def seal(page):
    """Allow just the two embedded code blocks and local image data, without unsafe-inline."""
    rules = []

    def move_style(match):
        style = match.group(1)
        if '$' in style:
            # No second image or comparison wipe in P-08.
            return ''
        key = f'p08-{len(rules)}'
        rules.append('[data-layout="' + key + '"] {' + style + '}')
        return ' data-layout="' + key + '"'

    page = re.sub(r' style="([^"]*)"', move_style, page)
    page = page.replace('</style>', '\n'.join(rules) + '\n</style>')

    def digest(tag):
        (body,) = re.findall(f'<{tag}>(.*?)</{tag}>', page, flags=re.S)
        return "'sha256-" + base64.b64encode(hashlib.sha256(body.encode()).digest()).decode() + "'"

    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'; "
              f"script-src {digest('script')}; style-src {digest('style')}; img-src data:")
    meta = '<meta http-equiv="Content-Security-Policy" content="' + policy + '" />'
    page = page.replace('<head>', '<head>\n' + meta)
    assert meta in page and '<select' not in page.lower()
    assert len(page.encode()) <= 20_000_000
    return page


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--browser-shot', type=Path)
    parser.add_argument('--comparison', action='store_true', help='Render only the ignored study sheet')
    args = parser.parse_args()
    if args.comparison:
        raise SystemExit(comparison())
    result = HERE / 'review_packet.html'
    cmd = [sys.executable, str(BUILDER), '--manifest', str(HERE / 'asset_manifest.toml'),
           '--out', str(result)]
    if args.browser_shot:
        cmd.extend(['--browser-shot', str(args.browser_shot)])
    subprocess.run(cmd, check=True)
    result.write_text(seal(specialize(result.read_text(encoding='utf-8'))), encoding='utf-8', newline='\n')
    print(f'Sealed P-08 packet in {result} ({result.stat().st_size} bytes)')
