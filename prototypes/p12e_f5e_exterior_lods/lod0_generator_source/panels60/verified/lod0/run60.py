# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Offscreen OCSParity run. No reuse of capture directories."""
from data49 import *
import subprocess,uuid
sys.path.insert(0,str(root/'tools/proto'))
from ue5_env import resolve_ue5_root
if __name__=='__main__':
    case,*groups=sys.argv[1:]
    check()
    work=task/'_renders/l0r7/panels60'
    dest=work/('ue'+uuid.uuid4().hex[:10])/'detail'
    dest.mkdir(parents=True)
    print(dest,flush=True)
    assert groups and case.replace('_','').isalnum()
    cfg=dict(OCS_INSPECT=str(dest),F49_ROOT=str(root),F49_TAG=case,F5_GROUPS=','.join(groups),V10_TAG='fresh')
    env=dict(os.environ,**cfg)
    cmd=[resolve_ue5_root()['editor_cmd'],str(root/'prototypes/ue5_harness/OCSParity.uproject'),
         '-ExecutePythonScript='+str(here/'editor60.py'),'-RenderOffscreen',
         '-unattended','-nop4','-nosplash','-nosound','-NoLiveCoding','-NoCrashDialog',
         '-stdout','-FullStdOutLogOutput','-NoTextureStreaming','-NoAnalytics','-nowrite',
         '-ini:EditorPerProjectUserSettings:[/Script/UnrealEd.EditorLoadingSavingSettings]:AutoSaveTimeMinutes=120']
    dump(dest/'command.json',[cmd,cfg])
    with (dest/'editor.log').open('wb') as log:
        p=subprocess.run(cmd,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=10800,creationflags=subprocess.CREATE_NO_WINDOW)
    lines=(dest/'editor.log').read_bytes()
    if p.returncode or not (dest/'run.json').is_file():
        issue=lines.rfind(b'Traceback')
        print((lines[issue:issue+2400] if issue>=0 else lines[-1800:]).decode(errors='replace'))
        raise RuntimeError(p.returncode)
    assert b'Failed to compile Material' not in lines
    result=load(dest/'run.json')
    assert digest(Path(result['file']))==result['sha256']
    print(case,len(result['frames']),result['sha256'])
    dump(work/(case+'_'+'_'.join(groups)+'.json'),dict(dir=dest.relative_to(task).as_posix(),sha=result['sha256']))
