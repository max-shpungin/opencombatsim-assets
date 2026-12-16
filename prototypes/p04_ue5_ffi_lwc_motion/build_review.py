"""Add the measured UE traces to the stock GLB inspector, then hash all executable content.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

TASK = Path(__file__).resolve().parent
ROOT = TASK.parents[1]


def digest(content):
    return "'sha256-" + base64.b64encode(hashlib.sha256(content.encode()).digest()).decode() + "'"


def build(report, traces):
    base = TASK / "_renders/base.html"
    subprocess.run([sys.executable, ROOT / "tools/asset_review/build_review_packet.py",
                    "--glb", ROOT / "assets/cockpits/generic_2seat_blockout.glb",
                    "--title", "P-04 UE5 Recorded + Live ocs_ffi.dll 64-Bit LWC Motion Proof",
                    "--out", base], cwd=ROOT, check=True)
    html = base.read_text(encoding="utf-8")
    payload = json.loads(re.search(r'<script id="ocs-review-payload"[^>]*>(.*?)</script>', html, re.S)[1])
    if not payload["copyright_ok"] or report["status"] != "PASS":
        raise ValueError("Asset notice or motion check failed")
    # Lazy-load WebGL. Diagnostics remain available without a graphics context.
    html = html.replace('<div class="app">', '<div class="app" id="context" hidden>')
    html = html.replace("opaquePass === m.alphaBlend", "opaquePass === Boolean(m.alphaBlend)")
    html = html.replace("<script>\n", "<script>\nfunction openContext() {\n", 1)
    html = html.replace("\n</script>", "\n}\n</script>", 1)
    html = html.replace('<body>', '<body>\n' + (TASK / "panel.html").read_text(encoding="utf-8"))
    # Remove inline style attributes in the builder's static markup and JS templates.
    rules = []

    def as_rule(match):
        attr = f'data-p04="{len(rules)}"'
        rules.append(f'[{attr}] {{ {match[1]} }}')
        return attr

    html = html.replace('style="width:${pct}%;"', '')
    html = re.sub(r'style="([^"]*)"', as_rule, html)
    css = (TASK / "panel.css").read_text(encoding="utf-8")
    html = html.replace("</style>", "\n".join(rules) + "\n" + css + "\n</style>")
    data = json.dumps({"report": report, "traces": traces}, separators=(",", ":"), allow_nan=False)
    data = data.replace("<", "\\u003c")
    js = (TASK / "panel.js").read_text(encoding="utf-8")
    html = html.replace("</body>", f'<script type="application/json" id="motion-data">{data}</script>\n'
                                  f'<script>\n{js}\n</script>\n</body>')
    scripts = " ".join(map(digest, re.findall(r"<script>(.*?)</script>", html, re.S)))
    styles = " ".join(map(digest, re.findall(r"<style>(.*?)</style>", html, re.S)))
    policy = (f"default-src 'none'; script-src {scripts}; style-src {styles}; img-src data:; "
              "base-uri 'none'; form-action 'none'; object-src 'none'; connect-src 'none'")
    html = html.replace("<head>", f'<head>\n<meta http-equiv="Content-Security-Policy" content="{policy}">')
    if len(html.encode()) > 20_000_000 or re.search(r'<select\b|(?:src|href)="https?:| style="', html, re.I):
        raise ValueError("Packet size, UI or offline constraint failed")
    (TASK / "lwc_motion_verification.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n",
                                                       encoding="utf-8", newline="\n")
    (TASK / "review_packet.html").write_bytes(html.encode())
    print(f"Sealed P-04 review packet ({len(html.encode()):,} bytes)")
