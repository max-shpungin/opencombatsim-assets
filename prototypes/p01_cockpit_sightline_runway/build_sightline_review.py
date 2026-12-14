"""Run the stock packet builder, then add the live P-01 view and CSP hashes.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""

import base64
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PACKET = HERE / "review_packet.html"
SHOT = HERE / "_renders" / "pilot.png"


def read(path):
    return path.read_text(encoding="utf-8")


def digest(text):
    value = hashlib.sha256(text.encode()).digest()
    return "'sha256-" + base64.b64encode(value).decode("ascii") + "'"


def secure(html):
    # The shared builder uses style attributes. Move them into the hashed sheet.
    rules = []

    def move_style(match):
        key = f"layout-{len(rules)}"
        rules.append(f'[{key}] {{ {match[1]} }}')
        return " " + key

    html = re.sub(r' style="([^"$]+)"', move_style, html)
    html = html.replace("</style>", "\n".join(rules) + "\n</style>", 1)
    scripts = re.findall(r'<script(?: type="module")?>(.*?)</script>', html, re.S)
    styles = re.findall(r'<style>(.*?)</style>', html, re.S)
    if len(scripts) != 2 or len(styles) != 2:
        raise ValueError("Unexpected review template, check CSP sources")
    policy = (
        "default-src 'none'; base-uri 'none'; form-action 'none'; "
        "connect-src 'none'; object-src 'none'; img-src data:; "
        "style-src " + " ".join(map(digest, styles)) + "; "
        "script-src " + " ".join(map(digest, scripts))
    )
    meta = f'<meta http-equiv="Content-Security-Policy" content="{policy}">'
    return html.replace("<head>", "<head>\n" + meta, 1)


def main():
    if not SHOT.is_file():
        raise FileNotFoundError("Capture the harness with verify_sightline.py --capture first")
    subprocess.run([
        sys.executable, "tools/asset_review/build_review_packet.py",
        "--manifest", str(HERE / "asset_manifest.toml"),
        "--browser-shot", str(SHOT), "--out", str(PACKET),
    ], cwd=ROOT, check=True)

    # Reuse the builder's GLB, WebGL2 capture and model inspector. Only the
    # harness's HTTP entry point changes for file:// use.
    html = read(PACKET)
    harness = read(HERE / "sightline_harness.html")
    style = harness[harness.index("<style>"):harness.index("</head>")]
    stage = harness[harness.index("<section"):harness.index('<script type="module">')]
    compositor = read(HERE.parent / "browser_harness" / "dual_frustum_cockpit_pass.js")
    scene = read(HERE / "sightline.js")
    scene = re.sub(r'^import .*dual_frustum_cockpit_pass\.js";$', "", scene, flags=re.M)
    boot = """
const payload = JSON.parse(document.querySelector("#ocs-review-payload").textContent);
const stage = document.querySelector("#sightline");
const inspect = document.querySelector("#inspect");
const app = document.querySelector(".app");
const pilot = document.querySelector('[data-cam="pilot"]');
const still = document.querySelector("#still08");
still.src = payload.browser_shot;
app.inert = true;
if (document.querySelector("#gl-canvas").getContext("webgl2")) {
  inspect.hidden = false;
  document.querySelector('[data-cam="wso"]').hidden = true;
  document.querySelector('[data-tab="meta"]').click();
  inspect.onclick = () => {
    stage.hidden = true;
    app.inert = false;
    pilot.focus();
  };
  pilot.addEventListener("click", event => {
    event.stopImmediatePropagation();
    app.inert = true;
    stage.hidden = false;
    document.querySelector("#reset08").click();
    inspect.focus();
  }, true);
}
start(Uint8Array.from(atob(payload.lods[0].b64), c => c.charCodeAt(0)).buffer);
"""
    module = '<script type="module">\n' + compositor + "\n" + scene + boot + "</script>"
    html = html.replace("</head>", style + "</head>", 1)
    html = html.replace("</body>", stage + module + "\n</body>", 1)
    result = secure(html).encode()
    if len(result) > 20_000_000 or b"<select" in result.lower():
        raise ValueError("P-01 packet failed size or UI checks")
    print("P-01 live packet", PACKET.write_bytes(result), "bytes")


if __name__ == "__main__":
    main()
