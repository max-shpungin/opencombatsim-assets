"""Build the stock WebGL2 packet and replace its manual controls with measured replay.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import base64
import hashlib
import json
import re
import subprocess
import sys

from fixture import GLB, ROOT, SCRATCH, TASK


def digest(text):
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode()).digest()).decode() + "'"


def renderer(script):
    # Keep the builder's glTF decoder, scene graph, PBR shaders and drawing loop.
    # Exclude the free-form switch sliders so only the native trace can drive this panel.
    def part(start, stop):
        a = script.index(start)
        return script[a:script.index(stop, a)]

    core = (part("(() => {", "  function applyCameraPreset") +
            part("  function lightingParams", "  function updateHud") +
            part("  function drawFrame", '  applyCameraPreset("hero");'))
    core = core.replace("updateHud();", "").replace("opaquePass === m.alphaBlend",
                                                    "opaquePass === Boolean(m.alphaBlend)")
    core = core.replace(part("    // Subtle reference floor grid", "    const light = lightingParams();"), "")
    core = core.replace("gl.clearColor(0.035, 0.055, 0.08, 1.0)", "gl.clearColor(0, 0, 0, 0)")
    # Front fill keeps the plate legends legible in the isolated close-up.
    core = core.replace("sunDir: [0.46, 0.84, 0.32], sunCol: [1.35, 1.30, 1.20]",
                        "sunDir: [0.42, 0.65, 0.72], sunCol: [2.5, 2.35, 2.1]")
    core = core.replace("const emis = isLampLit ? [0.25, 0.95, 0.55] : m.emissive;",
                        """const emis = m.name.endsWith("_LensMat")
              ? (isLampLit ? [0.10, 3.4, 1.1] : [0, 0, 0]) : m.emissive;""")
    if "const emis = m.name.endsWith" not in core:
        raise ValueError("Builder lens shader hook changed")
    return core + (TASK / "viewer.js").read_text(encoding="utf-8") + "\n})();"


def publish(report):
    base = SCRATCH / "base.html"
    subprocess.run([sys.executable, ROOT / "tools/asset_review/build_review_packet.py",
                    "--glb", GLB, "--title", "P-05 · Gear handle round trip", "--out", base],
                   cwd=ROOT, check=True)
    source = base.read_text(encoding="utf-8")
    header = source[:source.index("<style>")]
    payload_block = source[source.index('<script id="ocs-review-payload"'):source.index("<script>\n")]
    payload = json.loads(payload_block.split(">", 1)[1].split("</script>")[0])
    asset = base64.b64decode(payload["lods"][0]["b64"])
    if (not payload["copyright_ok"] or hashlib.sha256(asset).hexdigest() != report["fixture"]["sha256"]
            or report["status"] != "PASS"):
        raise ValueError("Review does not match the validated model and trace")
    js = renderer(source.split("<script>\n", 1)[1].split("</script>")[0])
    controls = (TASK / "trace.js").read_text(encoding="utf-8")
    css = (TASK / "panel.css").read_text(encoding="utf-8")
    body = (TASK / "panel.html").read_text(encoding="utf-8")
    data = json.dumps(report, indent=2, allow_nan=False) + "\n"
    policy = (f"default-src 'none'; script-src {digest(controls)} {digest(js)}; style-src {digest(css)}; "
              "connect-src 'none'; img-src data:; base-uri 'none'; form-action 'none'; object-src 'none'")
    packet = (header + f'<meta http-equiv="Content-Security-Policy" content="{policy}">\n'
              f"<style>{css}</style>\n</head>\n<body>\n{body}\n" + payload_block +
              '<script type="application/json" id="trace">' + data.replace("<", "\\u003c") +
              f"</script>\n<script>{controls}</script>\n<script>{js}</script>\n</body></html>\n")
    if len(packet.encode()) > 20_000_000 or re.search(r'<select\b|(?:src|href)="https?:| style="', packet, re.I):
        raise ValueError("Offline packet constraint failed")
    (TASK / "switch_roundtrip_trace.json").write_bytes(data.encode())
    (TASK / "review_packet.html").write_bytes(packet.encode())
    print(f"Published {len(packet.encode()):,} bytes with a hash-only script and style policy")


if __name__ == "__main__":
    publish(json.loads((TASK / "switch_roundtrip_trace.json").read_text(encoding="utf-8")))
