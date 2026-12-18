"""Photograph the local WebGL2 fit review. Optional arguments select camera names.

Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import base64
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import sleep,monotonic
from PIL import Image, ImageDraw, ImageOps, PngImagePlugin

HERE = Path(__file__).resolve().parent
OUT = HERE/"_renders"
PACKET = HERE/"review_packet.html"
# Target as (X, station, Z), camera offset in Blender axes and flight inputs.
VIEWS = {
    "open_feathers": ((.222,14.52,1.66),(.441,-.755,.285),""),
    "closed_feathers": ((.222,14.52,1.66),(.441,-.755,.285),"&Nozzles=1"),
    "painted_tail": ((-.32,13.93,1.79),(-1.46,-1.07,.78),""),
    "nose_hub": ((.052,4.24,.246),(.73,.27,.035),""),
    "steering": ((0,4.244,.696),(.486,.633,-.173),""),
    "main_hub": ((1.965,9.4,.32),(.712,.283,-.455),""),
    "caliper": ((1.826,9.4,.332),(-.66,.265,.009),""),
    "main_bay": ((.84,9.405,1.275),(.28,.17,-1.45),""),
    "inner_door": ((.31,9.4,.923),(.745,-.173,-.41),""),
    "nose_door": ((-.134,3.57,.87),(1.326,.114,-.492),""),
    "splitter": ((-.523,6.264,1.485),(-.385,.715,.115),""),
    "compressor": ((.567,7.95,1.495),(.025,.625,.008),""),
    "canopy_step": ((-.342,5.094,2.206),(-.32,.19,.21),""),
    "canopy": ((-.24,5.43,2.14),(-1.345,.42,.343),""),
    "skin": ((-.449,3.796,1.397),(-.503,.018,.015),""),
    "wing_skin": ((-1.75,9.67,1.395),(-.19,.117,.574),""),
    "review": ((0,0,0),(0,0,0),""),
    "installed": ((0,7.1,1.51),(-13,10,7),""),
    "exhaust": ((0,14.45,1.68),(-.69,-1.14,.36),""),
    "flameholder": ((.222,13.90,1.66),(.018,-.845,.014),""),
    "liner": ((-.222,14.043,1.66),(.095,-.437,.026),"&Nozzles=.54"),
    "throat": ((.619,6.79,1.49),(.097,.947,.032),""),
    "lamp": ((0,4.2,.943),(.076,.425,-.276),""),
    "trunnion": ((.018,4.25,1.255),(.22,.383,-.645),""),
    "nose_well": ((0,3.62,1.29),(.16,.215,-1.55),""),
    "brake_jack": ((.418,8.46,.905),(.59,-.692,-.41),"&Brakes=1"),
    "lex": ((-.98,7.17,1.34),(-1.55,1.43,.85),""),
    "brake": ((.451,8.49,.812),(.546,1.05,-1.085),"&Brakes=1"),
    "nose": ((0,3.86,.57),(2.26,.818,-.31),""),
    "main": ((1.83,9.4,.672),(-1.327,-1.565,-.352),""),
    "doors": ((1.8,9.36,.712),(2.105,.828,-.127),""),
    "stowed": ((.45,9.02,1.14),(.77,-.04,-2.62),"&Gear=1"),
    "rail": ((4,9.55,1.33),(2.01,1.1,1.27),""),
    "rail_detail": ((4.042,9.84,1.335),(.46,.22,.23),""),
    "pylons": ((2.72,9.48,1.102),(1.38,.88,-.84),""),
    "rack": ((2.405,9.39,1.045),(.23,.14,-.65),""),
    "centerline": ((0,7.96,.933),(1.63,1.67,-1.48),""),
    "stations": ((0,8.53,.89),(-5.72,6.85,-5.927),"&Gear=1"),
    "strut_door": ((1.804,9.4,.76),(-1.03,.31,-.61),""),
    "main_detail": ((.573,9.43,1.31),(.215,-.083,-.782),""),
    "nose_detail": ((.01,3.78,1.397),(-.066,.137,-.784),""),
    "aux": ((-.72,10.904,1.51),(-1.39,.22,.159),""),
    "flaps": ((2.17,9.64,1.33),(1.18,-2.195,.98),"&Roll=1&Slats=1&Flaps=1"),
    "gear_cycle": ((.78,9.48,.84),(.525,-1.54,-1.23),"&Gear=.55"),
    "nose_closed": ((0,3.77,1),(.15,.67,-1.63),"&Gear=1"),
    "flightline": ((0,7.05,1.58),(-15.87,4.78,.4),"&Brakes=.8")
}


# One study view and three corresponding inspection frames per row.
HERO = [
    ("08_photo","flightline","painted_tail","open_feathers"),
    ("08_photo","aux","skin","wing_skin"),
    ("13_photo","splitter","throat","compressor"),
    ("07_photo","nose","nose_well","nose_detail"),
    ("owner_02","nose_door","inner_door","strut_door"),
    ("12_photo","main","main_bay","main_detail"),
    ("01_manual","rail","rail_detail","stations"),
    ("owner_01","pylons","rack","centerline"),
    ("12_photo","brake","gear_cycle","stowed"),
    ("07_photo","installed","canopy","closed_feathers"),
]


def comparison():
    # Comparison imagery lives only in the ignored inspection folder.
    pack = "f5e_f2_exterior_stores"
    refs = HERE.parents[1]/"reference_docs/visual_refs/packs"/pack/"views"
    base = OUT/"ref_vs_model_sheet.png"
    # Blender treats braces in a filename as render-time variables.
    env = dict(os.environ,TEMP=str(OUT),TMP=str(OUT),TMPDIR=str(OUT))
    subprocess.run([sys.executable,str(HERE.parents[1]/"tools/blender/render_ref_comparison.py"),
                    "--glb",str(OUT/"combined.glb"),"--pack",pack,"--out",str(base)],check=True,env=env)
    with Image.open(base) as overview:
        assert overview.info["OCS_REF_COMPARISON_SHEET"]=="1"
        sheet = Image.new("RGB",(2560,overview.height+440*len(HERO)),"#101b24")
        sheet.paste(overview)
        top = overview.height
    pen = ImageDraw.Draw(sheet)
    for i,row in enumerate(HERO):
        for j,key in enumerate(row):
            x,y = j*640+10,top+440*i+12
            path = OUT/("webgl_"+key+".png") if j else next(refs.glob(key+"*"))
            with Image.open(path) as shot:
                tile = ImageOps.contain(shot,(620,388),Image.Resampling.LANCZOS)
                sheet.paste(tile,(x+(620-tile.width)//2,y+(388-tile.height)//2))
            caption = key.replace("_"," ").title()
            pen.text((x,y+393),caption if j else "Reference   /   "+caption,
                     fill="#77e0bb" if j else "#e7c080",font_size=21)
    info = PngImagePlugin.PngInfo()
    info.add_text("OCS_REF_COMPARISON_SHEET","1")
    info.add_text("OCS_REF_PACK_ID",pack)
    sheet.save(base,pnginfo=info)


def capture(keys):
    data = PACKET.read_text(encoding="utf8")
    assert "<select" not in data.lower() and PACKET.stat().st_size<=20*1024**2
    for tag in ("script","style"):
        src = data.split("<"+tag+">",1)[1].split("</"+tag+">",1)[0]
        assert "sha256-"+base64.b64encode(sha256(src.encode()).digest()).decode() in data
    browser = next(path for k in ("ProgramFiles(x86)","ProgramFiles")
                   if (path:=Path(os.environ[k])/"Microsoft/Edge/Application/msedge.exe").exists())
    with TemporaryDirectory(dir=OUT,prefix="Edge-",ignore_cleanup_errors=True) as temp:
        for name in keys:
            (x,d,z),(dx,dy,dz),controls = VIEWS[name]
            view = (x+dx,z+dz,d-7.3405-dy,x,z,d-7.3405)
            url = PACKET.as_uri()+"#view="+",".join(map(str,view))+controls
            if name=="review":
                url = PACKET.as_uri()
            target = OUT/("webgl_"+name+".png")
            before = target.stat().st_mtime_ns if target.exists() else 0
            run = subprocess.run([str(browser),"--headless=new","--disable-background-networking",
                "--no-first-run","--no-default-browser-check","--user-data-dir="+temp,"--window-size=1440,900",
                "--virtual-time-budget=6500","--screenshot="+str(target),url],capture_output=True,timeout=90)
            deadline = monotonic()+30
            while monotonic()<deadline:
                if target.exists() and target.stat().st_mtime_ns>before:
                    sleep(.35)
                    if not (Path(temp)/"lockfile").exists():
                        break
                sleep(.15)
            else:
                raise RuntimeError(run.stderr.decode(errors="replace")[-1200:])
            with Image.open(target) as image:
                assert image.size==(1440,900) and target.stat().st_size>18000,name
                image.verify()
            print(name,target.stat().st_size,flush=True)


def sheet(keys):
    cols = 3
    result = Image.new("RGB",(cols*528,366*((len(keys)+cols-1)//cols)),"#13222d")
    draw = ImageDraw.Draw(result)
    for i,key in enumerate(keys):
        x,y = 8+528*(i%cols),7+366*(i//cols)
        with Image.open(OUT/("webgl_"+key+".png")) as shot:
            result.paste(shot.resize((512,320),Image.Resampling.LANCZOS),(x,y))
        draw.text((x,y+326),key.replace("_"," ").title(),fill="#77e0bb",font_size=20)
    result.save(OUT/("final_index.png" if "--hero" in sys.argv else "inspection_index.png"))


if __name__=="__main__":
    names = ([key for _,*shots in HERO for key in shots] if "--hero" in sys.argv else
             [s for s in sys.argv[1:] if s!="--sheet"] or list(VIEWS))
    if "--sheet" not in sys.argv:
        capture(names)
    sheet(names)
    if "--hero" in sys.argv:
        comparison()
