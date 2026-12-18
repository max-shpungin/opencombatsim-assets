"""Add tick-linked Interchange views to the shared review builder's offline payload.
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
OUT = TASK / "_renders"
GLB = TASK.parent / "p02_f5e_gear_flap_panel/f5e_gear_flap_panel.glb"
REPORT = TASK / "interchange_pivot_click_trace.json"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools/asset_review"))
from build_review_packet import encode_image_data_uri
from verify import verify


def csp_hash(code):
    sha = hashlib.sha256(code.encode()).digest()
    return "'sha256-" + base64.b64encode(sha).decode() + "'"


def publish(data):
    verify(data, OUT)
    base = OUT / "base.html"
    first = "gear_handle_3"
    subprocess.run([sys.executable, "-B", ROOT / "tools/asset_review/build_review_packet.py",
                    "--glb", GLB, "--title", "P-07 · Interchange control test",
                    "--ue5-shot", OUT / data["frames"][first]["file"], "--out", base],
                   cwd=ROOT, check=True)
    source = base.read_text(encoding="utf-8")
    header = source[:source.index("<style>")]
    payload = json.loads(source.split('id="ocs-review-payload" type="application/json">')[1].split("</script>")[0])
    model = base64.b64decode(payload["lods"][0]["b64"])
    if not payload["copyright_ok"] or hashlib.sha256(model).hexdigest() != data["scene"]["sha256"]:
        raise ValueError("Wrong model in review packet")
    images = {key: payload["ue5_shot"] if key == first else encode_image_data_uri(OUT / row["file"])
              for key, row in data["frames"].items()}
    for key, image in images.items():
        if hashlib.sha256(base64.b64decode(image.split(",")[1])).hexdigest() != data["frames"][key]["sha256"]:
            raise ValueError(f"Capture mismatch {key}")
    payload["ue5_shot"] = images
    style, body, code = [(TASK / s).read_text(encoding="utf-8")
                         for s in ("review.css", "review.html", "review.js")]
    policy = (f"default-src 'none'; script-src {csp_hash(code)}; style-src {csp_hash(style)}; "
              "img-src data:; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'")

    def embed(name, obj):
        text = json.dumps(obj, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
        return f'<script type="application/json" id="{name}">{text}</script>\n'

    html = (header + f'<meta http-equiv="Content-Security-Policy" content="{policy}">\n'
            f"<style>{style}</style>\n</head>\n<body>\n{body}\n" +
            embed("trace", data) + embed("ocs-review-payload", payload) +
            f"<script>{code}</script>\n</body></html>\n")
    if len(html.encode()) > 20_000_000 or re.search(r'<select\b|(?:src|href)="https?:| style="', html, re.I):
        raise ValueError(f"Offline review constraints failed ({len(html.encode()):,} bytes)")
    REPORT.write_bytes((json.dumps(data, indent=2, allow_nan=False) + "\n").encode())
    (TASK / "review_packet.html").write_bytes(html.encode())
    print(f"Wrote {len(html.encode()):,} bytes with {len(images)} native frames")


if __name__ == "__main__":
    publish(json.loads((OUT / "verified_inputs.json").read_text(encoding="utf-8")))
