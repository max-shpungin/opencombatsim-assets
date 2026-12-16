"""Generate P-06 via the shared packet CLI, retaining its payload and WebGL2 renderer.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "_renders"
sys.dont_write_bytecode = True
sys.path.insert(0,str(ROOT/"tools/asset_review"))
from build_review_packet import encode_image_data_uri, MAX_HTML_BYTES


def replace_region(text, start, end, body):
    a = text.index(start)
    b = text.index(end,a)
    return text[:a]+body+text[b:]


def digest(src):
    return "'sha256-"+base64.b64encode(hashlib.sha256(src.encode()).digest()).decode()+"'"


def main():
    capture = "--capture" in sys.argv
    path = OUT/"capture.html" if capture else HERE/"review_packet.html"
    args = (["--glb",HERE/"fighter_proxy_lod0.glb","--lod",f"1:{OUT/'corridor.glb'}"] if capture else
            ["--manifest",HERE/"asset_manifest.toml","--browser-shot",OUT/"web_corridor.png",
             "--ue5-shot",OUT/"ue_corridor.png"])
    subprocess.run([sys.executable,ROOT/"tools/asset_review/build_review_packet.py",
                    *args,"--out",path],cwd=ROOT,check=True)
    text = path.read_text(encoding="utf8")
    views = json.loads((HERE/"views.json").read_text())
    if capture:
        css = "*{margin:0}canvas{display:block;width:100vw;height:100vh}"
        markup = '<canvas id="gl-canvas"></canvas><span id="hud-metrics"></span>'
        init = """
        const [air,patch] = state.scenes;
        for (const n of patch.nodes) air.nodes.push({...n,mesh:n.mesh+air.meshes.length});
        air.meshes.push(...patch.meshes);
        const cameras = """+json.dumps(views)+""";
        function updateHud(){}
        window.take = key => {
            const {eye,focus}=cameras[key];
            const [x,y,z]=eye.map((v,i)=>v-focus[i]);
            state.target=focus;
            state.orbitDist=Math.hypot(x,y,z);
            state.orbitPitch=Math.asin(y/state.orbitDist);
            state.orbitYaw=Math.atan2(x,z);
            drawFrame();
            if(gl.getError()) throw Error("WebGL error during capture");
            return canvas.toDataURL();
        };
        """
        text = text.replace("0.02, 200.0","state.orbitDist>100 ? 8 : .12, 9500")
        text = text.replace("gl.drawArrays(gl.LINES, 0, gridVerts.length / 3);","")
        text = text.replace("const im = new Image();","const im = new Image(); pending.push(im);")
        init = init.replace("const [air,patch]", "window.ready = Promise.all(pending.map(im=>im.decode())); const [air,patch]")
        text = text.replace("const state = {","const pending=[]; const state = {")
        boot = ""
    else:
        record = json.loads((OUT/"ue.json").read_text())
        patch = json.loads((OUT/"patch.json").read_text(encoding="utf8"))
        pairs = {k:[encode_image_data_uri(OUT/f"{app}_{k}.png") for app in ("web","ue")]
                 for k in views if k!="corridor"}
        css = (HERE/"review.css").read_text(encoding="utf8")
        markup = (HERE/"review_fragment.html").read_text(encoding="utf8")
        extra = {"pairs":pairs,"report":record,"credit":patch["attribution"],"buildings":len(patch["blocks"]),
                 "dem":[round(patch["grid"][i][120],2) for i in (80,120,160)]}
        text = text.replace('type="application/json">{','type="application/json">{"field":'+json.dumps(extra)+',',1)
        init = (HERE/"review.js").read_text(encoding="utf8")
        boot = "initialize();"
        text = replace_region(text,'const cid = nd.extras?.ocs_control_id;', 'local = mat4FromTRS',
                              """const axis = nd.extras.ocs_hinge;
          if(axis) {
            const angle=(state.controlValues[nd.name]||0)*Math.PI/360;
            q=quatMul(q,[...axis.map(c=>c*Math.sin(angle)),Math.cos(angle)]);
          }
          """)
        text = text.replace("const cid = nd.extras?.ocs_control_id;", "const cid = nd.name;")
        text = text.replace("gl.drawArrays(gl.LINES, 0, gridVerts.length / 3);",
                            "if (state.orbitPitch > .06) gl.drawArrays(gl.LINES, 0, gridVerts.length / 3);")
        text = text.replace("0.035, 0.055, 0.08, 1.0","0,0,0,0")
        text = text.replace("0.14, 0.22, 0.28, 0.65","0.136, 0.219, 0.248, 1.0")
    text = replace_region(text,"<style>","</style>","<style>"+css)
    text = replace_region(text,"<body>",'<script id="ocs-review-payload"','<body>'+markup+'\n')
    text = replace_region(text,"function applyCameraPreset","// ---------- Orbit / Pan",init+"\n")
    text = replace_region(text,"function updateHud() {","function drawFrame() {","")
    text = replace_region(text,'  applyCameraPreset("hero");',"  drawFrame();",boot+"\n")
    text = text.replace("pbr.baseColorFactor || [0.55, 0.58, 0.62, 1.0]","pbr.baseColorFactor || [1,1,1,1]")
    script = text.split("<script>")[1].split("</script>")[0]
    policy = (f"default-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'; "
              f"connect-src 'none'; script-src {digest(script)}; style-src {digest(css)}; img-src data:")
    text = text.replace("<head>",f'<head>\n<meta http-equiv="Content-Security-Policy" content="{policy}">')
    raw = text.encode()
    assert len(raw)<=MAX_HTML_BYTES and "<select" not in text.lower()
    path.write_bytes(raw)
    print("Final size",len(raw),"bytes")


if __name__ == "__main__":
    main()
