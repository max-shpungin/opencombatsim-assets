# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Run the UE inspection with editor skeletal updates and a process-local autosave interval."""
from pathlib import Path
import os
import subprocess
import sys
from uuid import uuid4
from editor import OUT,HERE,HARNESS
from ue5_env import resolve_ue5_root
from records import digest,load,dump


def timed(entry="editor.py"):
    assert entry in ('editor.py','glazing_study.py')
    case,*groups=sys.argv[1:]
    assert case in ('v8','stock','grid','reference','taxi','optics') and groups
    dest=OUT/('ue'+uuid4().hex[:9])/'detail'
    dest.mkdir(parents=True)
    print(dest,flush=True)
    env=dict(os.environ,OCS_INSPECT=str(dest),F5_CASE=case,F5_GROUPS=','.join(groups))
    # Avoid a content autosave in the middle of a real-time action.
    # -nowrite suppresses config writes for this process. The source
    # asset, time samples and frame-locked capture settings do not change.
    cmd=[resolve_ue5_root()['editor_cmd'],str(HARNESS/'OCSParity.uproject'),
         '-ExecutePythonScript='+str(HERE/entry),'-RenderOffscreen',
         '-unattended','-nop4','-nosplash','-nosound','-NoLiveCoding','-NoCrashDialog',
         '-stdout','-FullStdOutLogOutput','-NoTextureStreaming','-NoAnalytics','-nowrite',
         '-ini:EditorPerProjectUserSettings:[/Script/UnrealEd.EditorLoadingSavingSettings]:AutoSaveTimeMinutes=120']
    dump(dest/'command.json',[cmd,case,groups])
    with (dest/'editor.log').open('wb') as log:
        p=subprocess.run(cmd,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=7200)
    lines=(dest/'editor.log').read_bytes()
    if p.returncode or not (dest/'run.json').is_file():
        issue=lines.rfind(b'Traceback')
        print((lines[issue:issue+2400] if issue>=0 else lines[-1800:]).decode(errors='replace'))
        raise RuntimeError(p.returncode)
    assert b'Failed to compile Material' not in lines and b'Auto-saving content packages took' not in lines
    result=load(dest/'run.json')
    assert digest(Path(result['file']))==result['sha256']
    if result.get('aircraft_only'):
        assert result['sha256']==load(OUT/'audit.json')['parked']
    print(case,len(result['frames']),result['sha256'])


if __name__=='__main__':timed()
