"""Build a local viewer for archived matched captures. No study images enter it.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import base64
import gzip
import hashlib
import json
from pathlib import Path
import re

STORE = Path(__file__).resolve().parent / "_renders"
ARCHIVE = STORE / "archive"


def collect():
    rows = []
    for entry in sorted(ARCHIVE.glob("*/stage.json"), key=lambda f: json.loads(f.read_text())["pass"]):
        folder = entry.parent
        info = json.loads(entry.read_text())
        assert re.fullmatch(r"[0-9a-f]{7,40}", folder.name)
        report = json.loads((folder / "ue5_import_report.json").read_bytes())
        assert hashlib.sha256((folder / "f5f_2seat.glb").read_bytes()).hexdigest() == report["sha256"]
        page = (folder / "review_packet.html").read_text("utf-8")
        cameras = json.JSONDecoder().raw_decode(page.split("const views=", 1)[1].lstrip())[0]
        payload = json.loads(page.split('id="ocs-review-payload" type="application/json">', 1)[1].split("</script>", 1)[0])
        mesh = gzip.decompress(base64.b64decode(payload["lods"][0]["b64"], validate=True))
        assert hashlib.sha256(mesh).hexdigest() == report["sha256"]
        for key, pair in (report["captures"] | report["panel_details"]).items():
            for engine in ("ue", "web"):
                data = (folder / f"{engine}_{key}.png").read_bytes()
                assert hashlib.sha256(data).hexdigest() == pair[engine]["png_sha256"]
        paths = {"ue_" + key for key in report["captures"] | report["panel_details"]}
        for name, shot in report.get("hatch_study", {}).get("captures", {}).items():
            for engine in ("ue", "web"):
                stem = f"{engine}_{name}"
                data = (folder / f"{stem}.png").read_bytes()
                assert hashlib.sha256(data).hexdigest() == shot[engine + "_sha256"]
                paths.add(stem)
        # Historical seat-fitting experiments are not registered capture poses.
        paths.update(p.stem for p in folder.glob("web_*.png")
                     if not p.stem.startswith("web_seat8_"))
        # New inspection views are sometimes introduced during a pass.
        # Verify that a supplementary replay used the exact incoming GLB.
        extra = {}
        more = STORE / f"p{info['pass']+1}_previous"
        if (more / "review_packet.html").is_file():
            replay = (more / "review_packet.html").read_text("utf-8")
            data = json.loads(replay.split('id="ocs-review-payload" type="application/json">', 1)[1].split("</script>", 1)[0])
            assert hashlib.sha256(gzip.decompress(base64.b64decode(data["lods"][0]["b64"]))).hexdigest() == report["sha256"]
            new = json.JSONDecoder().raw_decode(replay.split("const views=", 1)[1].lstrip())[0]
            for image in more.glob("web_*.png"):
                key = image.stem[4:].removesuffix("_travel").removesuffix("_back")
                if key not in new or key in cameras or image.stem in paths:
                    continue
                paths.add(image.stem)
                extra[image.stem] = image.relative_to(STORE).as_posix()
            # New UE views come from a separate Interchange run on the archived
            # model. Check its original import, projection and PNG before use.
            if (more / "ue_replay.json").is_file():
                imported = json.loads((more / "editor.json").read_bytes())
                index = json.loads((more / "ue_replay.json").read_bytes())
                assert imported["sha256"] == index["sha256"] == report["sha256"]
                assert not imported["errors"] and imported["bindings"] == report["bindings"]
                for key, shot in index["captures"].items():
                    assert key in new and shot["view"][1:] == new[key][1:], key
                    image = more / f"ue_{key}.png"
                    assert image.stem not in paths
                    assert hashlib.sha256(image.read_bytes()).hexdigest() == shot["png_sha256"]
                    paths.add(image.stem)
                    extra[image.stem] = image.relative_to(STORE).as_posix()
            cameras = new | cameras
        rows.append(dict(rev=folder.name, stage=info["pass"], title=info["title"], extra=extra,
                         tris=payload["lods"][0]["triangles"], controls=len(payload["controls"]),
                         poses=report["clearance"]["total"], cameras=cameras, paths=sorted(paths)))
    assert len(rows) >= 2, "Archive two measurements before building a comparison."
    for row in rows:
        for k, v in row["cameras"].items():
            assert rows[-1]["cameras"][k][1:] == v[1:], (row["rev"], k)
    return rows


STYLE = """
:root{color-scheme:dark;--b:#101816;--line:#2b3b36;--ink:#eaf4ee;--muted:#a4b6b0;--green:#5ddca3;--gold:#ecbb69}
*{box-sizing:border-box}body{margin:0;font:14px/1.4 "Segoe UI",sans-serif;background:#0b100f;color:var(--ink)}
main{max-width:2520px;margin:0 auto;padding:24px 3%}h1,h2,p,figure{margin:0}h1{font-size:clamp(21px,2.2vw,32px);letter-spacing:-.03em;font-weight:550}h2{font-size:20px;font-weight:550}
.bar,.tools,.row,figcaption{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.bar,figcaption{justify-content:space-between}
.bar{padding-bottom:16px;border-bottom:1px solid var(--line)}.over{font:600 11px/1.6 Consolas,monospace;color:var(--green);letter-spacing:.13em}
small,p,output{color:var(--muted)}small,code,output{font-size:12px}small,code{font-family:Consolas,monospace}a{color:var(--green);text-underline-offset:4px}
button,input{font:inherit;color:inherit;background:#131e1b;border:1px solid var(--line);padding:7px 11px;border-radius:5px}
button{cursor:pointer}button:hover{background:#263e35}button[aria-pressed=true]{color:var(--green);border-color:#3a8666;background:#14372a}
button:disabled{color:#677872;cursor:default}button:focus-visible,a:focus-visible,input:focus-visible{outline:2px solid var(--gold);outline-offset:2px}
.tools{padding:14px 0}.tools .row{margin-left:auto}.tools button{min-width:36px}.name{min-width:200px;margin-right:20px}
#compare{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}figure{border:1px solid var(--line);overflow:hidden;background:var(--b);border-radius:7px}
figcaption{padding:10px 14px}figure:first-child .over{color:var(--gold)}figcaption strong{font-weight:550}.rev{padding:2px 9px;color:var(--muted);font:12px Consolas,monospace}
.frame{display:block;background:#0c1011}img{width:100%;height:auto;display:block}figure p{padding:10px 14px;border-top:1px solid var(--line);font-variant-numeric:tabular-nums}
nav{display:flex;gap:5px;flex-wrap:wrap;margin:8px 0}nav button{font-size:13px;padding:5px 10px}.stations{margin-top:20px;padding-top:18px;border-top:1px solid var(--line)}
input{width:min(245px,100%)}#compare[data-single="1"] figure:first-child,#compare[data-single="0"] figure:last-child{display:none}
#compare[data-single]{display:block;max-width:1202px;margin:auto}.hint{padding:10px 0}
@media(max-width:900px){#compare{grid-template-columns:1fr}.tools .row{margin-left:0}}
"""


SCRIPT = r"""
const rows=EVIDENCE, $=s=>document.querySelector(s);
const names={pilot:"Pilot design eye",wso:"Instructor design eye",hero:"Tandem cockpit",main:"Pilot instruments",aft_main:"Instructor instruments"};
let stages=[0,rows.length-1],renderer="web",key="pilot",single=-1,list=[];
function button(text,active,fn,cls="") {
  const b=document.createElement("button");
  b.textContent=text;b.className=cls;b.setAttribute("aria-pressed",String(active));b.onclick=fn;return b;
}
function label(k){
  return names[k] || rows.at(-1).cameras[k]?.[0]?.replace(/^\d\d  /,"") || k.replaceAll("_"," ");
}
function available(k){
  return stages.every(i=>rows[i].paths.includes(renderer+"_"+k));
}
function fill(){
  const filter=$("#filter").value.toLowerCase();
  const collect=rows.at(-1).paths.filter(n=>n.startsWith(renderer+"_")).map(n=>n.slice(renderer.length+1));
  const keys=[...new Set([...Object.keys(names),...Object.keys(rows.at(-1).cameras),...collect])];
  list=keys.filter(k=>available(k)&&(k+" "+label(k)).toLowerCase().includes(filter));
  $("#views").replaceChildren(...list.map(k=>button(label(k),key===k,()=>{key=k;refresh()})));
  $("#counter").textContent=list.length+" matched views";
}
function refresh(){
  if(!available(key))key="pilot";
  $("#name").textContent=label(key);
  $("#web").setAttribute("aria-pressed",String(renderer==="web"));
  $("#ue").setAttribute("aria-pressed",String(renderer==="ue"));
  const box=$("#compare");
  if(single<0)delete box.dataset.single;else box.dataset.single=String(single);
  $("#swap").textContent=single<0?"Show A at full size":single===0?"Switch to B":"Switch to A";
  $("#both").disabled=single<0;
  stages.forEach((idx,k)=>{
    const row=rows[idx],pane=box.children[k],f=pane.querySelector("figcaption");
    f.querySelector("strong").textContent=row.title;
    f.querySelector("code").textContent=row.rev;
    const nav=pane.querySelector(".row");
    nav.replaceChildren(...rows.map((item,i)=>button(i?"P"+item.stage:"Original",idx===i,()=>{stages[k]=i;refresh()},"rev")));
    const source=row.extra[renderer+"_"+key];
    const href=source||("archive/"+row.rev+"/"+renderer+"_"+key+".png");
    if(source)f.querySelector("strong").textContent+=" · added camera";
    pane.querySelector("a").href=href;
    const img=pane.querySelector("img");img.src=href;img.alt=row.title+" / "+label(key);
    pane.querySelector("p").textContent=row.tris.toLocaleString("en-US")+" triangles   ·   "+row.controls+" controls   ·   "+row.poses.toLocaleString("en-US")+" clearance poses";
  });
  fill();
}
function step(d){if(list.length){key=list[(list.indexOf(key)+d+list.length)%list.length];refresh()}}
$("#web").onclick=()=>{renderer="web";refresh()};$("#ue").onclick=()=>{renderer="ue";refresh()};
$("#prev").onclick=()=>step(-1);$("#next").onclick=()=>step(1);
$("#filter").oninput=fill;$("#swap").onclick=()=>{single=single===0?1:0;refresh()};
$("#both").onclick=()=>{single=-1;refresh()};
document.addEventListener("keydown",e=>{
  if(e.target.tagName==="INPUT"||e.ctrlKey||e.metaKey||e.altKey)return;
  if(e.key==="ArrowLeft"||e.key==="ArrowRight"){e.preventDefault();step(e.key==="ArrowRight"?1:-1)}
  if(e.key.toLowerCase()==="f")$("#swap").click();if(e.key==="Escape")$("#both").click();
});
refresh();
"""


def write():
    script = SCRIPT.replace("EVIDENCE", json.dumps(collect(), ensure_ascii=True).replace("<", r"\u003c"))

    def permission(tag, text):
        token = base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()
        return f"{tag}-src 'sha256-{token}'"

    panels = "".join(f"""<figure>
<figcaption><span class="over">{i}</span><strong></strong><code></code><div class="row"></div></figcaption>
<a class="frame" target="_blank" rel="noopener"><img width="1200" height="800" alt=""></a><p></p></figure>""" for i in "AB")
    html = f"""<!doctype html>
<!--
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
-->
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none'; img-src file:; {permission('style',STYLE)}; {permission('script',script)}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>F-5F | Matched captures</title><style>{STYLE}</style></head>
<body><main><header class="bar"><div><span class="over">OPENCOMBATSIM  /  P-11</span>
<h1>F-5F cockpit comparison</h1></div><p>Local archive · 1,200 × 800 original renders</p></header>
<div class="tools"><div class="name"><h2 id="name"></h2></div>
<button id="prev" aria-label="Previous camera">←</button><button id="next" aria-label="Next camera">→</button>
<button id="web">WebGL 2</button><button id="ue">UE 5.9</button>
<div class="row"><button id="swap"></button><button id="both">Side by side</button></div></div>
<section id="compare">{panels}</section>
<p class="hint">Choose a revision above each image. Click an image for the original PNG. Use ← → to change cameras, F to flip between revisions and Esc to see both.</p>
<div class="bar stations"><div class="row"><h2>Cameras</h2><output id="counter"></output></div><input type="search" id="filter" placeholder="Filter cameras" aria-label="Filter cameras"></div>
<nav id="views" aria-label="Comparison cameras"></nav></main>
<script>{script}</script></body></html>"""
    (STORE / "compare.html").write_bytes(html.encode("utf-8"))


if __name__ == "__main__":
    write()
