"""Launch the portable content-only Interchange proof.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
OUT = HERE/'_renders'
sys.dont_write_bytecode = True
sys.path.insert(0,str(HERE.parents[1]/'tools/proto'))
from ue5_env import resolve_ue5_root
from views import PAIRS, PANEL_DETAILS

engine = resolve_ue5_root()
start = time.time_ns()
with (OUT/'ue.log').open('wb') as log:
    subprocess.run([engine['editor_cmd'], HERE.parent/'ue5_harness/OCSParity.uproject',
                    f"-ExecutePythonScript={HERE/'import_scene.py'}", '-RenderOffscreen',
                    '-unattended','-nop4','-nosplash','-nosound','-NoLiveCoding','-NoCrashDialog',
                    '-stdout','-FullStdOutLogOutput','-NoTextureStreaming','-NoAnalytics'],
                   check=True,stdout=log,stderr=subprocess.STDOUT)
for file in ['editor.json',*(f'ue_{k}.png' for k in PAIRS+PANEL_DETAILS)]:
    assert (OUT/file).stat().st_mtime_ns>=start,file
