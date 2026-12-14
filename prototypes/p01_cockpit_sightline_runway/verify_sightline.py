"""Capture the harness or test the offline P-01 packet in headless Edge with Playwright.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""

import argparse
import base64
import json
import math
import struct
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
RENDERS = HERE / "_renders"
GLB = HERE / "cockpit_sightline_blockout.glb"
SHOT = RENDERS / "pilot.png"
VIEWPORT = dict(width=1600, height=1016)


def check_planes():
    """Bound the forward projection over continuous yaw ±10°, pitch -12° to 4°."""
    data = GLB.read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20+size])
    ex, ey, ez = next(n["translation"] for n in doc["nodes"] if n["name"] == "PilotEye")
    low, high = math.inf, -math.inf
    yaw, pitch = map(math.radians, (10, 12))
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            acc = doc["accessors"][prim["attributes"]["POSITION"]]
            view = doc["bufferViews"][acc["bufferView"]]
            start = 28 + size + view["byteOffset"]
            for x, y, z in struct.iter_unpack("<3f", data[start:start+view["byteLength"]]):
                f = ez - z
                assert f > 0
                change = abs(x-ex)*math.sin(yaw) + abs(y-ey)*math.sin(pitch)
                low = min(low, f*math.cos(yaw)*math.cos(pitch)-change)
                high = max(high, f+change)
    assert .04 < low <= high < 8
    print(f"PASS cockpit depth bounds across head travel [{low:.4f}, {high:.4f}] m")


# Record only the live dual-frustum canvas. Selecting LEQUAL instead of LESS
# makes the last fragment win any depth ties instead of the first.
PROBE = """
window.clears = [];
window.lastWins = false;
const ctx = WebGL2RenderingContext.prototype;
const clear = ctx.clear, depthFunc = ctx.depthFunc;
ctx.clear = function(mask) {
  if (this.canvas.id === "scene08") clears.push(mask);
  clear.call(this,mask);
};
ctx.depthFunc = function(f) {
  if (this.canvas.id === "scene08" && lastWins && f === this.LESS) f=this.LEQUAL;
  depthFunc.call(this,f);
};
"""


def capture(page):
    # Serve only the four local inputs in memory at one origin.
    paths = {
        "/p01/sightline_harness.html": HERE / "sightline_harness.html",
        "/p01/sightline.js": HERE / "sightline.js",
        "/p01/" + GLB.name: GLB,
        "/browser_harness/dual_frustum_cockpit_pass.js":
            HERE.parent / "browser_harness" / "dual_frustum_cockpit_pass.js",
    }
    page.route("**/*", lambda r: r.fulfill(path=paths[r.request.url.removeprefix("http://localhost")]))
    page.goto("http://localhost/p01/sightline_harness.html")
    page.locator("#message").wait_for(state="hidden", timeout=8000)
    page.locator("#scene08").screenshot(path=SHOT)
    print("PASS captured WebGL2 pilot view", SHOT)


def verify(page):
    packet = HERE / "review_packet.html"
    assert packet.stat().st_size < 20_000_000
    page.context.set_offline(True)
    page.add_init_script(PROBE)
    requests = []
    page.on("request", lambda req: requests.append(req.url))
    page.goto(packet.as_uri())
    page.locator("#message").wait_for(state="hidden", timeout=8000)
    assert page.locator("select").count() == 0
    policy = page.locator('meta[http-equiv="Content-Security-Policy"]').get_attribute("content")
    assert "default-src 'none'" in policy and "unsafe-" not in policy
    payload = json.loads(page.locator("#ocs-review-payload").text_content())
    assert base64.b64decode(payload["lods"][0]["b64"]) == GLB.read_bytes()
    shot = base64.b64decode(payload["browser_shot"].split(",")[1])
    if SHOT.exists():
        assert SHOT.read_bytes() == shot
    assert shot.startswith(b"\x89PNG")
    print("PASS strict CSP, embedded GLB and browser capture")

    for distance, yaw, pitch in [(96, 0, -3), (72, -10, -12), (480, 10, 4)]:
        page.locator("#reset08").click()
        page.mouse.move(800, 500)
        page.mouse.down()
        page.mouse.move(800 + 14*yaw, 500 + 14*(-3-pitch))
        page.mouse.up()
        results = page.evaluate("""([distance,yaw,pitch])=>{
          const pick = layer=>document.querySelector('[data-layer="'+layer+'"]').click();
          const canvas = document.querySelector('#scene08');
          const gl = canvas.getContext('webgl2');
          const {width:w,height:h} = canvas;
          function pixels() {
            const data=new Uint8Array(w*h*4);
            gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,data);
            return new Uint32Array(data.buffer);
          }
          function diff(a,b) {
            let count=0;
            for(let i=0;i<a.length;i++) if (a[i]!==b[i]) count++;
            return count;
          }
          document.querySelector('#range08').value=distance;
          window.clears=[];
          pick("both");
          const masks=[...clears], pilot=pixels();
          window.lastWins=true;
          pick("both");
          const alternate=pixels(), tied=diff(pilot,alternate);
          // Intersections can share a quantized depth at one edge sample.
          // Flag even a pair of adjacent ties, or a single tie on the markings.
          let adjacent=0;
          for(let i=0;i<pilot.length;i++) {
            if (pilot[i]===alternate[i]) continue;
            for (const j of [i+1,i+w-1,i+w,i+w+1]) {
              if(pilot[j]!==alternate[j]) adjacent++;
            }
          }
          window.lastWins=false;
          pick("world");
          const world=pixels(), frame=diff(pilot,world);
          // Independently intersect pixel rays with the 45 m strip.
          // A rectangle around it would also include distant hangars.
          let changed=0, paintTies=0, bright=0;
          const f=h/(2*Math.tan(28.5*Math.PI/180));
          const a=pitch*Math.PI/180, b=yaw*Math.PI/180, altitude=10+.055*distance;
          for(let y=0;y<h;++y) {
            const t=(y+.5-h/2)/f;
            const scale=-altitude/(Math.sin(a)+t*Math.cos(a));
            if(scale<=0) continue;
            const forward=scale*(Math.cos(a)-t*Math.sin(a));
            for(let x=0;x<w;++x) {
              const right=(x+.5-w/2)*scale/f;
              const z=forward*Math.cos(b)-right*Math.sin(b)-distance;
              const lateral=forward*Math.sin(b)+right*Math.cos(b);
              if(z<0 || z>3015 || Math.abs(lateral)>22.5) continue;
              const k=y*w+x;
              if(pilot[k]!==world[k]) changed++;
              if(pilot[k]!==alternate[k]) paintTies++;
              if((world[k]&255)>205) bright++;
            }
          }
          pick("cockpit");
          const worldPixels=diff(pilot,pixels());
          pick("both");
          const repeat=diff(pilot,pixels());
          return {masks,frame,tied,adjacent,repeat,changed,paintTies,bright,worldPixels,
                  angles:document.querySelector('#angles').textContent,error:gl.getError()};
        }""", [distance, yaw, pitch])
        print(f"{distance} m", results)
        assert results["masks"] == [0x4100, 0x100] and results["error"] == 0
        assert results["angles"] == f"Yaw {yaw:.1f}°  ·  Pitch {pitch:.1f}°"
        assert results["frame"] > 50000 and results["worldPixels"] > 50000
        assert results["changed"] == results["paintTies"] == 0
        assert results["bright"] > 0
        assert results["adjacent"] == 0 and results["repeat"] == 0
    page.locator("#inspect").click()
    page.locator('[data-tab="compare"]').click()
    assert page.locator("#compare-stage img").evaluate("img=>img.naturalWidth") == VIEWPORT["width"]
    page.locator('[data-cam="pilot"]').click()
    assert page.locator("#sightline").is_visible()
    assert page.locator("#range08").input_value() == "96"
    assert requests == [packet.as_uri()], requests
    print("PASS depth clears, pilot sightline, three tie probes, model inspector and offline load")
    page.add_init_script("""
      const getContext = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function(type, options) {
        return type === "webgl2" ? null : getContext.call(this,type,options);
      };
    """)
    page.reload()
    assert page.locator("#still08").is_visible()
    assert page.locator("#still08").evaluate("img=>img.naturalWidth") == VIEWPORT["width"]
    assert page.locator("#inspect").is_hidden()
    print("PASS offline fallback with WebGL2 disabled")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", action="store_true", help="Capture the source harness before packing")
    args = parser.parse_args()
    check_planes()
    RENDERS.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        print("Edge", browser.version)
        page = browser.new_page(viewport=VIEWPORT)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.on("console", lambda m: errors.append(m.text[:400]) if m.type == "error" else None)
        if args.capture:
            capture(page)
        else:
            verify(page)
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    main()
