"""Package the audited screenshots and stock blockout inspector for offline review.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

from PIL import Image, ImageStat

TASK = Path(__file__).resolve().parent
ROOT = TASK.parents[1]
SCRATCH = TASK / "_renders"
BUILDER = ROOT / "tools/asset_review/build_review_packet.py"
sys.dont_write_bytecode = True
sys.path.insert(0, str(BUILDER.parent))
from build_review_packet import encode_image_data_uri


def inspect():
    report = json.loads((SCRATCH / "editor.json").read_text(encoding="utf-8"))
    for item in report["assets"]:
        if item["sha256"] != hashlib.sha256((ROOT / item["file"]).read_bytes()).hexdigest():
            raise ValueError("Inputs have changed since the editor run")
    evidence = {}
    for name in ("web", "ue"):
        sample = {"sha256": {}}
        for view in ("gear", "groove", "hero"):
            path = SCRATCH / f"{name}_{view}.png"
            sample["sha256"][view] = hashlib.sha256(path.read_bytes()).hexdigest()
            with Image.open(path) as image:
                if image.size != (960, 800) or image.convert("L").getextrema()[1] < 115:
                    raise ValueError(f"Blank or incorrect capture {path.name}")
                if view == "gear":
                    # Reject first-frame captures with missing translucent geometry
                    # or fallback shading. These are checks on appearance, not BRDF fits.
                    cover = ImageStat.Stat(image.crop((454, 454, 463, 555))).mean
                    if not cover[0] > cover[1] > 65:
                        raise ValueError(f"Amber handle cover missing in {name}")
                    gray = image.convert("L")
                    for label, x, y in (("lens", 340, 209), ("paint", 327, 305)):
                        patch = gray.crop((x, y, x+47, y+43))
                        sample[label + "_stddev"] = round(ImageStat.Stat(patch).stddev[0], 2)
                    if sample["lens_stddev"] <= sample["paint_stddev"] + 5:
                        raise ValueError(f"Lens highlight indistinct in {name}")
                if view == "groove":
                    # Two equal strips across the same curved cut below LG UP.
                    gray = image.convert("L")
                    for label, y in (("upper", 418), ("lower", 433)):
                        strip = gray.crop((466, y, 494, y+6))
                        sample[label] = round(ImageStat.Stat(strip).mean[0], 2)
                    if sample["lower"] - sample["upper"] <= 10:
                        raise ValueError(f"No positive inner-edge contrast in {name}")
        evidence[name] = sample
    report["visual"] = {
        "capture": "960 x 800, vertical FOV 50 degrees, P-02 WebGL2 Noon and UE SceneCapture2D",
        "lighting": "Shared glTF key direction (0.46, 0.84, 0.32). UE uses two fill lights and its own tone curve.",
        "geometry": "Nanite disabled for the transient panel render after reimport verification to avoid the reduced SM5 fallback.",
        "test": "Mean 8-bit luma in 28 x 6 px strips starting at (466,418) and (466,433). Lower minus upper must exceed 10.",
        "roughness": "Lens and paint luma deviations in 47 x 43 px patches at (340,209) and (327,305). Lens must exceed paint by 5. This tests visible contrast, not numerical roughness.",
        "observations": "Both views retain glossy lenses and matte paint. UE shows stronger highlights and the amber cover appears more opaque.",
        "captures": evidence,
    }
    return report


def digest(text):
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode()).digest()).decode() + "'"


def seal(html):
    # Replace the builder's inline declarations with static rules before hashing.
    rules = []

    def hoist(match):
        key = f'pre{len(rules)}'
        rules.append(f'[data-rule="{key}"] {{{match[1]}}}')
        return f'data-rule="{key}"'

    html = html.replace('style="width:${pct}%;"', '')
    html = re.sub(r'style="([^"]+)"', hoist, html)
    style = (TASK / "review.css").read_text(encoding="utf-8")
    html = html.replace("</style>", style + "\n" + "\n".join(rules) + "\n</style>")
    scripts = " ".join(digest(s) for s in re.findall(r"<script>(.*?)</script>", html, re.S))
    css = digest(html.split("<style>")[1].split("</style>")[0])
    policy = (f"default-src 'none'; base-uri 'none'; form-action 'none'; script-src {scripts}; "
              f"style-src {css}; img-src data:; connect-src 'none'; object-src 'none'")
    html = html.replace("<head>", f'<head>\n<meta http-equiv="Content-Security-Policy" content="{policy}">')
    if "<select" in html.lower() or len(html.encode()) > 20_000_000:
        raise ValueError("Packet size or UI contract failed")
    return html


def main():
    report = inspect()
    template = SCRATCH / "base.html"
    subprocess.run([
        sys.executable, BUILDER, "--glb", ROOT / report["assets"][0]["file"],
        "--title", "Two-seat cockpit blockout", "--browser-shot", SCRATCH / "web_groove.png",
        "--ue5-shot", SCRATCH / "ue_groove.png", "--out", template,
    ], check=True)
    html = template.read_text(encoding="utf-8")
    # Keep the two-seat viewer available separately from the fixed, matched panel views.
    html = html.replace("<title>Two-seat cockpit blockout", "<title>P-03 · UE5 Interchange")
    html = html.replace("opaquePass === m.alphaBlend", "opaquePass === Boolean(m.alphaBlend)")
    html = html.replace('<div class="app">', '<div class="app" id="blockout" hidden>')
    shell = (TASK / "review_fragment.html").read_text(encoding="utf-8")
    extras = {key: [encode_image_data_uri(SCRATCH / f"{engine}_{key}.png") for engine in ("web", "ue")]
              for key in ("gear", "hero")}
    payload = json.dumps({"report": report, "pairs": extras}, separators=(",", ":")).replace("<", "\\u003c")
    script = (TASK / "review.js").read_text(encoding="utf-8")
    html = html.replace("<body>", "<body>\n" + shell)
    html = html.replace("</body>", f'<script type="application/json" id="results">{payload}</script>\n'
                        f'<script>\n{script}\n</script>\n</body>')
    packet = seal(html)
    (TASK / "interchange_import_report.json").write_text(json.dumps(report, indent=2) + "\n",
                                                         encoding="utf-8", newline="\n")
    (TASK / "review_packet.html").write_text(packet, encoding="utf-8", newline="\n")
    print(f"Sealed P-03 review packet ({len(packet.encode()):,} bytes)")


if __name__ == "__main__":
    main()
