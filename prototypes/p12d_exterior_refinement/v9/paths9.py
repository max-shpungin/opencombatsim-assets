# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Keep historical assets read-only. Work folders are named by iteration."""
import sys,os,json,hashlib
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
BASE=HERE.parent/'v8'
PUBLIC=BASE/'_renders/acceptance-c96d1d1a2c-glazing/F5E-Director-v8'
OUT=HERE/'_renders'
def work(name):
    assert name and name.replace('_','').isalnum() and name!='F5E'
    return OUT/name
sys.path.insert(0,str(BASE))
from reader import digest,unpack,save
OLD=['F-5E-1986-'+name+'-v8.glb' for name in ('Whole-Aircraft','Exterior-Motion','Ground-Turn')]
NEW=[n.replace('v8','v9') for n in OLD]
EXPECTED=('a7a8640f679edad334ecdc3b6c2bc0013a6afba0c364ddf7caad16856b32d844',
'5aa577c3f37617a073a25cb752a6ec90ca8dccfcab07be1abfbdc69cc7f691b4',
'016e1734de1da122f09d05321a636ae1b0fc7044cd672b1e7fd62c1035323f4d')
def load(f):return json.loads(f.read_bytes())
def dump(f,x):f.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n',encoding='utf8',newline='\n')
def preflight():
    for f,h in zip(OLD,EXPECTED):assert digest(PUBLIC/f)==h
    assert digest(PUBLIC/'manifest.json')=='d8495327817f221699d9bc37672350a734d10444eadb26db72757b1987e4faec'
    hashes=load(PUBLIC.parent/'VERIFICATION.json')['source_and_notes_sha256']
    for n,h in hashes.items():
        if n.endswith('.py'):assert digest(BASE/n)==h,n
