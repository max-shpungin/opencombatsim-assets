"""Create an isolated content-only project and run the P-06 Interchange pass.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
import json
from pathlib import Path
import subprocess
import sys
import time

here = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0,str(here.parents[1]/"tools/proto"))
from ue5_env import resolve_ue5_root

engine = resolve_ue5_root()
if not engine["found"]:
    raise SystemExit("Set UE5_ROOT to a local Unreal installation.")
out = here / "_renders"
project = out / "P06"
(project/"Content").mkdir(exist_ok=True,parents=True)
(project/"Config").mkdir(exist_ok=True)
config = project / "P06.uproject"
plugins = ["Interchange","InterchangeEditor","PythonScriptPlugin","EditorScriptingUtilities"]
config.write_text(json.dumps({"FileVersion":3,"Plugins":[{"Name":p,"Enabled":True} for p in plugins]
                              +[{"Name":"AndroidFileServer","Enabled":False}]}))
(project/"Config/DefaultEngine.ini").write_text("""[/Script/EngineSettings.GameMapsSettings]
EditorStartupMap=/Engine/Maps/Entry
GameDefaultMap=/Engine/Maps/Entry

[/Script/Engine.RendererSettings]
r.DefaultFeature.AutoExposure=False
r.DefaultFeature.MotionBlur=False
r.DefaultFeature.Bloom=False
r.AntiAliasingMethod=1
r.DynamicGlobalIlluminationMethod=0
r.ReflectionMethod=0
r.Shadow.Virtual.Enable=0
""")
args = [engine["editor_cmd"],config,f"-ExecutePythonScript={here/'interchange.py'}",
        "-RenderOffscreen","-unattended","-NoSound","-NoSplash","-NoLiveCoding",
        "-nop4","-NoAnalytics","-NoTextureStreaming","-NoCrashDialog","-stdout","-FullStdOutLogOutput"]
start = time.time_ns()
with (out/"ue.log").open("wb") as log:
    subprocess.run(args,stdout=log,stderr=subprocess.STDOUT,check=True)
report = out/"ue.json"
for file in [report,*(out/f"ue_{view}.png" for view in json.loads((here/"views.json").read_text()))]:
    if file.stat().st_mtime_ns < start:
        raise RuntimeError(f"Stale capture {file}")
print(report.read_text())
