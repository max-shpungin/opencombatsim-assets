# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Assemble silent review clips from unmodified UE frames using FFmpeg.

The left field of each transition is an exact 1:1 crop before H.264
compression. The right field repeats the center with pixel magnification.
No blends, temporal interpolation, color grading, or relighting.
"""
import argparse
import json
import subprocess
from pathlib import Path

from geometry import WORK, TASK, dump, digest
from inspection import read_run, RATE, FRAMES
from assess import RUNS
from inserts import TAKES

OUT = WORK / "review"
TMP = WORK / "video"
BG = "0x111C24"


def execute(cmd):
    import imageio_ffmpeg
    p = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error",
                        "-nostdin", "-y", *cmd], cwd=TMP, capture_output=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW",0))
    if p.returncode:
        print(p.stderr.decode(errors="replace")[-1600:])
        p.check_returncode()
    return p.stdout.decode()


def stamp(j):
    t = 100*j//RATE
    return f"{t//360000}:{t//6000%60:02}:{t//100%60:02}.{t%100:02}"


class Labels:
    def __init__(self, count):
        self.count = count
        self.text = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes
WrapStyle: 2
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
"""
        for style,font,px,color in [("Heading","Segoe UI Semibold",56,"F4F6F4"),
                                    ("Sub","Segoe UI Semibold",35,"F4F6F4"),
                                    ("Data","Consolas",27,"8DD4CF"),
                                    ("Note","Segoe UI",28,"B6C5CE"),
                                    ("Count","Consolas",27,"F4F6F4"),
                                    ("Amber","Consolas",27,"F0C084")]:
            bgr = color[4:]+color[2:4]+color[:2]
            self.text += (f"Style: {style},{font},{px},&H00{bgr},&H00FFFFFF,&H00000000,&H00000000,"
                          "0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1\n")
        self.text += "\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"

    def add(self, x, y, style, msg, *, frame=None, right=False):
        start,end = (0,self.count) if frame is None else (frame,frame+1)
        pos = r"{\an%d\pos(%s,%s)}" % (9 if right else 7,x,y)
        self.text += f"Dialogue: 0,{stamp(start)},{stamp(end)},{style},,0,0,0,,{pos}{msg}\n"

    def save(self,name):
        (TMP/(name+".ass")).write_text(self.text, encoding="utf8", newline="\n")


def encode(folder, pattern, key, count, graph, labels):
    labels.save(key)
    execute(["-framerate",str(RATE),"-start_number","0","-i",str(folder/pattern),
             "-frames:v",str(count),"-filter_complex",graph+f",ass={key}.ass,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
             "-an","-c:v","libx264","-threads","10","-preset","fast","-crf","11","-g",str(RATE),
             "-color_primaries","bt709","-color_trc","bt709","-colorspace","bt709",key+".mp4"])
    print(key,count,flush=True)
    return key


def join(parts, dest, count):
    playlist = TMP/(dest+".txt")
    playlist.write_text("".join("file '"+p+".mp4'\n" for p in parts),encoding="utf8")
    path = OUT/(dest+".mp4")
    execute(["-f","concat","-safe","1","-i",playlist.name,"-map","0:v","-c","copy",
             "-movflags","+faststart","-metadata","title=F-5E / "+dest,
             "-metadata","copyright=2026 Max Shpungin & OpenCombatSim Contributors / CC BY-SA 4.0",str(path)])
    # Decode the entire result to check continuity and final sample count.
    info = execute(["-xerror","-i",str(path),"-an","-progress","pipe:1","-f","null","-"])
    assert f"frame={count}\n" in info and "progress=end" in info, info[-320:]
    print(path,count,digest(path))


def switches():
    case = "decoded"
    folder, run = read_run(case,RUNS[case],True)
    levels = json.loads((WORK/"installed-validate.json").read_bytes())["levels"]
    parts = []
    for k in (1,2,3):
        sw,sh,mag = [(720,480,"1.25"),(300,200,"3"),(90,60,"10")][k-1]
        for sense in ("out","in"):
            key = f"gate{k}_{sense}"
            rows = [run["frames"][key+f"_{i:02}"] for i in range(FRAMES)]
            a,b = rows[0]["lod"],rows[-1]["lod"]
            out = sense=="out"
            name = "Retracting gear with seven gauges" if out else "Opposing stabilators and ailerons"
            txt = Labels(FRAMES)
            txt.add(48,32,"Data","OPENCOMBATSIM    /    P-12e      F-5E TIGER II     ·     1986 IHQ")
            txt.add(1872,32,"Note","UE 5.9 editor    /    Decoded maps    /    24 fps replay",right=True)
            txt.add(46,80,"Heading",name)
            txt.add(1872,100,"Sub",f"LOD{a}   →   LOD{b}      /      "+("Outbound" if out else "Inbound"),right=True)
            txt.add(48,185,"Count","01    /    1:1  CENTER CROP")
            txt.add(972,185,"Count",f"02    /    {mag}x  DETAIL  ·  SAME FRAME")
            txt.add(48,1007,"Note","Measured editor poses. Amber volumes are station clearance gauges." if out
                    else "Clean airframe. The parent pivot stays fixed while left and right commands vary.")
            txt.add(1872,1007,"Note","1920 × 1080 capture    /    60° horizontal",right=True)
            for i,v in enumerate(rows):
                lod = v["lod"]
                assert "force" not in v and lod==v["selector"]
                cost = levels[lod]
                txt.add(48,862,"Heading",f"LOD{lod}",frame=i)
                txt.add(232,883,"Count",f"{cost['triangles']:,} triangles   /   {cost['primitives']} sections",frame=i)
                txt.add(1872,882,"Data",f"{v['range_m']:.2f} m    /    screen {v['screen']:.4f}    /    switch {run['limits'][k]:.3f}",
                        frame=i,right=True)
            graph = (f"[0:v]format=rgb24,split=2[a][b];[a]crop=900:600:510:240,"
                     f"pad=1920:1080:48:230:{BG}[base];[b]crop={sw}:{sh},"
                     f"scale=900:600:flags=neighbor[detail];[base][detail]overlay=972:230:format=rgb,"
                     "drawbox=x=48:y=963:w=1824:h=3:color=0x35505C:t=fill,"
                     "drawbox=x=958:y=952:w=4:h=25:color=0xF0C084:t=fill,"
                     "drawbox=x=48:y=961:w=912:h=6:color=0x8DD4CF:t=fill:enable='lt(n,24)',"
                     "drawbox=x=960:y=961:w=912:h=6:color=0x8DD4CF:t=fill:enable='gte(n,24)'")
            parts.append(encode(folder,key+"_%02d.png",key,FRAMES,graph,txt))
    join(parts,"Transitions",6*FRAMES)


TITLES = {"hood":"Canopy travel", "aux":"Auxiliary inlet doors", "nozzles":"Independent J85 banks",
          "wheels":"Main gear retraction", "nose":"Nose gear extension", "roll":"Split controls",
          "limited":"Loaded brake stop", "full":"Clean brake stop", "extend":"Distant rig · forced close",
          "reset":"Parked reset"}


def signed(v):
    return f"{v if abs(v) >= .05 else 0.:+5.1f}°"


def reading(row):
    name = row["take"]
    data = row["degrees"]
    def pair(component,suffix=""):
        return "    ".join(s+" "+signed(data[component+"_"+s+suffix]) for s in "LR")
    if name=="hood":
        return "Canopy   "+signed(data["Canopy"])
    if name=="aux":
        return "8 doors per side     "+pair("Aux","_0")
    if name=="nozzles":
        return "32 leaves per bank     "+pair("J85_Feather","_00")
    if name in ("wheels","extend"):
        return "Main     "+pair("LandingGear_Main")+"     Nose "+signed(data["LandingGear_Nose"])
    if name=="nose":
        return "Nose "+signed(data["LandingGear_Nose"])+"    Forward door "+signed(data["NoseDoor_Forward"])
    if name=="roll":
        return "Stabilators  "+pair("Stabilator")+"     Ailerons  "+pair("Aileron")
    if name in ("limited","full"):
        return "Speedbrakes     "+pair("SpeedBrake")
    return "Gear down    /    Canopy shut    /    Gauges removed"


def mechanisms():
    folder,run = read_run("decoded","retest mechanical",True)
    parts = []
    for i,(name,level,count,*_) in enumerate(TAKES):
        key = "motion_"+name
        mounted = TAKES[i][-1]
        txt = Labels(count)
        txt.add(128,20,"Sub",f"{i+1:02}    /    "+TITLES[name])
        txt.add(1792,23,"Data",f"F-5E     /     LOD{level}     /     UE 5.9 EDITOR     /     DECODED MAPS",right=True)
        txt.add(128,1032,"Amber" if mounted else "Note",
                "Seven clearance gauges" if mounted else "Unloaded   ·   inspection speed")
        for j in range(count):
            v = run["frames"][f"{key}_{j:03}"]
            assert v["take"]==name and v["sample"]==j and v["force"]==level
            txt.add(1792,1032,"Count",reading(v),frame=j,right=True)
        graph = f"[0:v]format=rgb24,scale=1664:936:flags=lanczos,pad=1920:1080:128:72:{BG}"
        parts.append(encode(folder,key+"_%03d.png",key,count,graph,txt))
    join(parts,"Articulation",sum(t[2] for t in TAKES))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("all","transitions","mechanisms"), default="all", nargs="?")
    mode = p.parse_args().mode
    TMP.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    if mode in ("all","transitions"):
        switches()
    if mode in ("all","mechanisms"):
        mechanisms()
