# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Rebuild from the versioned Blender sources and preserve the accepted tracks verbatim."""
import sys,shutil,subprocess
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths9 import *
preflight()
args=sys.argv[sys.argv.index('--')+1:]
tag,stage=args[:2]
assert stage in ('port','pair','patch','paint','complete')
dest=work(tag)
assert not (dest/'freeze.json').exists()
dest.mkdir(exist_ok=True,parents=True)
import build as upstream
import reader
upstream.OUT=dest
folder=dest/'aircraft-source'
maps=folder/'maps'
maps.mkdir(exist_ok=True,parents=True)
if 'fresh' in args:
    subprocess.run(['python','-B',str(BASE/'coatings.py'),str(maps)],check=True)
else:
    for p in (BASE/'_renders/aircraft-source/maps').iterdir():
        shutil.copy2(p,maps/p.name)
assert len([p for p in maps.glob('*') if not p.name.startswith('Cold_')])==11
if stage in ('patch','paint','complete'):
    subprocess.run(['python','-B',str(HERE/'lacquer.py'),str(maps),stage],check=True)
sys.argv.append('--reuse-maps')
import trunks
old=upstream.induction.inlet
upstream.induction.inlet=lambda model,side:(trunks.inlet if side<0 or stage!='port' else old)(model,side)
if stage=='complete':
    import fixed
    original=upstream.controls
    def finish(objs):
        original(objs)
        fixed.equipment(objs)
    upstream.controls=finish
upstream.build()
if stage=='complete':
    subprocess.run(['python','-B',str(HERE/'trim.py'),tag],check=True)
import motion
motion.OUT=dest
motion.PARK=NEW[0]
doc,data=motion.parked(folder/'F5E.glb')
idx={n['name']:i for i,n in enumerate(doc['nodes'])}
assert len(idx)==len(doc['nodes'])
assert not any(k.startswith(('Gauge_','GroundSafety_','ServiceGauge_')) for k in idx)
for i in range(1,8):assert not ('mesh' in doc['nodes'][idx['Station_'+str(i)]])
for j in (1,2):
    src,blob=unpack(PUBLIC/OLD[j])
    d,payload=unpack(dest/NEW[0])
    payload=bytearray(payload)
    anim,=src['animations']
    anim['name']=anim['name'].replace('v8','v9')
    remap={}
    for channel in anim['channels']:
        c=channel['target']
        c['node']=idx[src['nodes'][c['node']]['name']]
    for s in anim['samplers']:
        for k in ('input','output'):
            a=s[k]
            if a not in remap:
                acc=src['accessors'][a].copy()
                v=src['bufferViews'][acc['bufferView']].copy()
                off=v.get('byteOffset',0)
                v['byteOffset']=len(payload)
                payload.extend(blob[off:off+v['byteLength']])
                payload.extend(bytes(-len(payload)%4))
                acc['bufferView']=len(d['bufferViews'])
                d['bufferViews'].append(v)
                remap[a]=len(d['accessors'])
                d['accessors'].append(acc)
            s[k]=remap[a]
    d['animations']=[anim]
    save(d,payload,dest/NEW[j])
dump(dest/'build.json',dict(stage=stage,tag=tag,nodes=len(idx),files={f:digest(dest/f) for f in NEW}))
print('Aircraft',tag,stage,len(idx),digest(dest/NEW[0]))
