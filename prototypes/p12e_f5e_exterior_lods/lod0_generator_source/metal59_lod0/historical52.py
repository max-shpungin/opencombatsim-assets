# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Raw return codes for all predecessor regressions.
Run explicitly, return a failure if any legacy assertion fails.
The audit records the statements as well as the historical reference.
"""
from data49 import *
import subprocess
suite='guard50 sections50 checkhood50 sight50 register50 landings50 lipcheck50 reviewwing50 reviewlamp50 waist51 rear51 slotcheck51 lacquer51'.split()
def test(name):
    proc=subprocess.run([sys.executable,'-B',str(here/(name+'.py'))],cwd=root,
            stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    raw=proc.stdout.decode(errors='replace')
    target=scratch/'historical'
    target.mkdir(exist_ok=True)
    (target/(name+'.log')).write_bytes(proc.stdout)
    last=raw.splitlines()[-5:] if proc.returncode else []
    print(name,proc.returncode,' '.join(last)[-350:],flush=True)
    return dict(raw_result=proc.returncode,diagnostic=last)
def collect():
    record={name:test(name) for name in suite}
    err=[name for name,v in record.items() if v['raw_result']]
    dump(scratch/'historical.json',dict(sha=digest(scratch/'runtime/f5e_exterior_lod0.glb'),tests=record,failed=err))
    return err
if __name__=='__main__':
    sys.exit(1 if collect() else 0)
