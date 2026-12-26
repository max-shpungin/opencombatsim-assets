# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Create an independent review folder from the frozen 59 inputs and 60 sources."""
from pathlib import Path
import sys,hashlib,shutil,json,subprocess,uuid
here=Path(__file__).resolve().parent
study=here.parent
parent=study.parent/'metal59'
old=parent/'verified/lod0'
repo=next(q for q in study.parents if (q/'queue.toml').exists())
loads=lambda f: json.loads(f.read_bytes())
digest=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
def write(f,data):
    f.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n',encoding='utf8',newline='\n')
def seed(new,source):
    assert not sys.flags.optimize and not new.exists()
    snap=parent/'verified/snapshot.json'
    assert digest(snap)=='6668decdbe6e2e235859908f2731a06f96fdd2d6f6d5a6d2e4551f317cf061f4'
    spec=loads(snap)['files']
    def check(p):
        assert digest(parent/p)==spec[p],p
    check('evidence/repeat.json')
    report=loads(parent/'evidence/repeat.json')
    files={k:v for group in report.values() for k,v in group.items() if not k.endswith('.glb')}
    for n in ['blind.json','optical-space.npz','packed.json','pad-space57.npz','stamp57.npz','Gauges.glb','body-visibility.json',
              'stock/Left.json','stock/Right.json','stock/Lower.json','stock/Port.json','stock/Starboard.json']:
        files['temp/'+n]=spec['verified/lod0/temp/'+n]
    for name,sha in files.items():
        assert digest(old/name)==sha==spec['verified/lod0/'+name],name
        out=new/name
        out.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(old/name,out)
        assert digest(out)==sha
    for f in ('layout60.py','build60.py','editor60.py','views60.py','run60.py'):
        shutil.copyfile(source/f,new/f)
    return report
def run(new,script,options=(),blender=False):
    log=new/(script+'.log')
    assert not (new.parent/'snapshot.json').exists()
    if blender:cmd=['blender','-b','--factory-startup','--python-exit-code','1','-P',str(new/(script+'.py')),'--']
    else:cmd=[sys.executable,'-B','-u',str(new/(script+'.py'))]
    print(script,flush=True)
    with log.open('wb') as f:subprocess.run([*cmd,*options],cwd=repo,check=True,stdout=f,stderr=subprocess.STDOUT)
def verifytree(new,report):
    for g,items in report.items():
        for k,h in items.items():assert digest(new/k)==h,(g,k)
def record(new,base):
    report={g:{k:digest(new/k) for k in files} for g,files in base.items()}
    for f in new.glob('*60.py'):report['source'][f.name]=digest(f)
    assert list(map(len,report.values()))==[162,368,40,24]
    assert sorted(k for k,h in base['export'].items() if report['export'][k]!=h)==sorted(k for k in base['export'] if k.endswith('.glb'))
    assert report['decoded']==base['decoded'] and report['formed']==base['formed']
    return report
def pair(new,source):
    report=seed(new,source)
    run(new,'build59')
    verifytree(new,report)
    assert digest(new/'temp/identities.json')==digest(old/'temp/identities.json')
    print('Parent reproduced.',flush=True)
    run(new,'build60')
    return record(new,report)
if __name__=='__main__':
    assert not sys.argv[1:]
    new=study/('replay-'+uuid.uuid4().hex[:10])/'lod0'
    print('Independent build',new,flush=True)
    data=pair(new,study/'verified/lod0')
    assert data==loads(study/'evidence/repeat.json')
    print('All hashes match.',{k:len(v)for k,v in data.items()})
