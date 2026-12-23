# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Assemble each finished inspection chapter directly from its UE frame sequence."""
from paths10 import *
import subprocess,time

def encode(job,group,rate):
    target=OUT/'films'/job/(group+'-'+rate)
    if target.with_suffix('.json').exists():
        assert load(target.with_suffix('.json'))['sha256']==digest(target.with_suffix('.mp4'))
        return
    print('Begin',job,group,rate,flush=True)
    with (OUT/f'{job}-{group}-{rate}.log').open('wb') as log:
        subprocess.run(['blender','-b','--factory-startup','--threads','6','--python-exit-code','1',
              '-P',str(HERE/'screen10.py'),'--',job,group,rate],check=True,stdout=log,stderr=log)
    print('Checked',job,group,rate,flush=True)

if __name__=='__main__':
    case=sys.argv[1]
    todo=set(sys.argv[2:])
    assert todo and todo.issubset({'flight','airframe','ground','surface9','travel9','systems','rotors'})
    limit=time.time()+5400
    while todo:
        assert time.time()<limit
        for p in OUT.glob('ue*/detail/command.json'):
            try:_,t,g=load(p)
            except ValueError:continue
            if case!=t:continue
            job=p.parent.parent.name[2:]
            for section in sorted(todo.intersection(g)):
                try:x=load(p.parent/section/'index.json')
                except (OSError,ValueError):continue
                if 'saved' not in x:continue
                assert x['source']==digest(work(case)/NEW[0])
                encode(job,section,'normal')
                if section!='surface9':encode(job,section,'quarter')
                todo.remove(section)
        if todo:time.sleep(4)
