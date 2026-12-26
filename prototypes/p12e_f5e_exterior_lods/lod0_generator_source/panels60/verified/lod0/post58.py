# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Install only the two replacement well skins on the already reduced aircraft."""
from seed58 import *
from apron58 import generate
def install():
    spec=require()
    stamp=scratch/'blind.json'
    measured=load(stamp)
    prior=load(archive/'results/blind.json')
    assert digest(archive/'results/blind.json')==assets['blind.json']
    assert measured['faces']==prior['faces'], 'Review the survivors on the modified fuselage'
    for n,h in measured['inputs'].items():
        assert digest(scratch/'formed'/(n+'.npz'))==h,n
    dump(scratch/'body-visibility.json',measured)
    before={}
    for hand in 'LR':
        n='MainWell_'+hand
        file=scratch/'formed'/(n+'.npz')
        assert digest(file)==spec['formed']['temp/formed/'+file.name]
        with np.load(file)as f:before[n]=(f['r'],f['m'])
    result=generate(baseline/'refined/lod0/temp/formed',scratch/'formed')
    for n,(r,m) in before.items():
        file=scratch/'formed'/(n+'.npz')
        with np.load(file)as f:s,b=f['r'],f['m']
        assert np.array_equal(np.where(m!=9)[0],np.where(b!=9)[0])
        assert np.array_equal(m[m!=9],b[b!=9]) and np.array_equal(r[m!=9],s[b!=9])
        measured['faces'][n]=[i for i in measured['faces'][n] if m[i]!=9]
        measured['inputs'][n]=digest(file)
        assert all(b[i]!=9 for i in measured['faces'][n])
    dump(stamp,measured)
    dump(scratch/'bay.json',result)
    print('New sheets fully retained. The cabin and all other survivors came from the reduced body.')
if __name__=='__main__':install()
