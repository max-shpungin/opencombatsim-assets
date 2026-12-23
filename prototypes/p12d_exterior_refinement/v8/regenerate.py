# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Make both glTF clips from the versioned aircraft rebuild, then compare with the freeze."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import reader


if __name__=='__main__':
    original=reader.OUT
    reader.OUT=original/('aircraft-repeat' if '--repeat' in sys.argv else 'aircraft-source')
    source=reader.OUT/'F5E.glb'
    doc,_=reader.unpack(source)
    indexed={n['name']:n for n in doc['nodes']}
    assert not any(key.startswith('Gauge_') for key in indexed)
    for i in range(1,8):
        n=indexed['Station_'+str(i)]
        assert 'mesh' not in n and not n.get('children')
    import motion
    motion.build()
    import taxi
    taxi.build()
    expected_files={
        reader.PARK:'a7a8640f679edad334ecdc3b6c2bc0013a6afba0c364ddf7caad16856b32d844',
        reader.MOVE:'5aa577c3f37617a073a25cb752a6ec90ca8dccfcab07be1abfbdc69cc7f691b4',
        taxi.TURN:'016e1734de1da122f09d05321a636ae1b0fc7044cd672b1e7fd62c1035323f4d'}
    report={}
    for name,expected in expected_files.items():
        got=reader.digest(reader.OUT/name)
        if (original/name).exists():assert reader.digest(original/name)==expected
        print(name,got,expected,got==expected)
        report[name]=got
    assert report==expected_files,'Check the aircraft rebuild against the freeze'
