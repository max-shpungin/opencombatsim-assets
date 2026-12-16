"""Build the offline P-08 review from the repository template, optionally with --browser-shot.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""

import argparse
import base64
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILDER = HERE.parents[1] / 'tools' / 'asset_review' / 'build_review_packet.py'


def specialize(page):
    """The standalone front panel lacks the seat bounds assumed by the full cockpit viewer."""
    def replace(old, new):
        nonlocal page
        if old not in page:
            raise ValueError(f'Review template changed near {old!r}')
        page = page.replace(old, new)

    replace('data-cam="wso">WSO / Aft', 'data-cam="panel">Front Ortho')
    replace('applyCameraPreset("hero")', 'applyCameraPreset("panel")')
    seats = page.index('if (preset === "pilot" && sc.pilotSeatBounds) {')
    top = page.index('} else if (preset === "top") {', seats)
    replace(page[seats:top], """if (preset === "panel") {
      const aspect = canvas.clientWidth / Math.max(1, canvas.clientHeight);
      const halfWidth = Math.max(-sc.boundsMin[0], sc.boundsMax[0]);
      const halfHeight = (sc.boundsMax[1] - sc.boundsMin[1]) / 2;
      const distance = Math.max(halfHeight, halfWidth / aspect) * 2.65;
      const target = [0, sc.center[1], sc.center[2]];
      setEyeLook([0, target[1], target[2] + distance], target);
    } else if (preset === "pilot") {
      setEyeLook([0, 0, 0], [0, sc.center[1], sc.center[2]]);
    """)
    # In front elevation equal X coordinates must project to the same pixel at
    # every depth. Keep perspective on the pilot, detail and three-quarter views.
    perspective = 'mat4Perspective((fovDeg * Math.PI) / 180, w / h, 0.02, 200.0)'
    replace('const proj = ' + perspective + ';', """const scale = 1 / (state.orbitDist * Math.tan(fovDeg * Math.PI / 360));
    const proj = state.camPreset === "panel" ? new Float32Array([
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
    args = parser.parse_args()
    result = HERE / 'review_packet.html'
    cmd = [sys.executable, str(BUILDER), '--manifest', str(HERE / 'asset_manifest.toml'),
           '--out', str(result)]
    if args.browser_shot:
        cmd.extend(['--browser-shot', str(args.browser_shot)])
    subprocess.run(cmd, check=True)
    result.write_text(seal(specialize(result.read_text(encoding='utf-8'))), encoding='utf-8', newline='\n')
    print(f'Sealed P-08 packet in {result} ({result.stat().st_size} bytes)')
