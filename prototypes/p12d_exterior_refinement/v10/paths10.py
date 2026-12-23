# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Keep historical assets read-only. Work folders are named by iteration."""
import sys,os,json,hashlib
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
BASE=HERE.parent/'v8'
PUBLIC=HERE.parent/'v9/_renders/acceptance-e53d495c40/F5E-Director-v9'
OUT=HERE/'_renders'
def work(name):
    assert name and name.replace('_','').isalnum() and name!='F5E'
    return OUT/name
sys.path.insert(0,str(BASE))
from reader import digest,unpack,save
OLD=['F-5E-1986-'+name+'-v9.glb' for name in ('Whole-Aircraft','Exterior-Motion','Ground-Turn')]
NEW=[n.replace('v9','v10') for n in OLD]
EXPECTED=('e53d495c40bea667fa951b0b78508c7fd9a9ed89fb8da22f82ee13efb760b4f0', 'd9ee4cace5c015e6e425853a9439d05e291741cb8b32018045182e45647fe91e', '0b1a88092e32817384ac5b2124b857ed11f7dbab6f6771662009313578dcb793')
def load(f):return json.loads(f.read_bytes())
def dump(f,x):f.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n',encoding='utf8',newline='\n')
def preflight():
    for f,h in zip(OLD,EXPECTED):assert digest(PUBLIC/f)==h
    assert digest(PUBLIC/'manifest.json')=='160594b0a3b53e15a605c4e4da0b1724b07a3fca956187b4a42f0d579febbd56'
HISTORY=BASE/'_renders/acceptance-c96d1d1a2c-glazing/F5E-v8-verification'
sys.path.insert(0,str(HERE.parent/'v9'))
sys.path.insert(0,str(HERE))
