# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Private P-12e LOD0 candidate. Keep all earlier result codes as recorded.
Run using Python -B in an empty reproduction directory, from the repo root.
"""
from produce52 import stage,sdk
from data49 import *
import argparse,shutil
import historical52

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--fits',action='store_true')
    parser.add_argument('--check-only',action='store_true')
    args=parser.parse_args()
    assert sys.flags.optimize==0 and Path.cwd()==root
    assert task/'_renders/l0r6d' in here.parents
    check()
    stage('guard50.py','record')
    stage('sections50.py','before')
    if not args.check_only:
        assert not (scratch/'identities.json').exists(),'Use an empty working copy for the next export'
        stage(src/'base10.py',scratch/'blank')
        for name in ('mill49','shape49','contour57','coat49','transfer49','console49','hidden49','atlas49','build49'):
            stage(name+'.py',blender=name=='hidden49')
    for name in ('proof57','retention57','fixture49','metric49','datums49','installation49'):
        stage(name+'.py')
    staged=scratch/'runtime/asset_manifest.toml'
    shutil.copyfile(here/'asset_manifest.toml',staged)
    sdk(staged)
    history={name:historical52.test(name)for name in ('verify49','retain52')}
    failures=historical52.collect()
    history.update(load(scratch/'historical.json')['tests'])
    errors=[name for name,run in history.items() if run['raw_result']]
    print('RAW HISTORICAL FAILURES',errors,flush=True)
    dump(scratch/'all-legacy57.json',dict(model=digest(scratch/'runtime/f5e_exterior_lod0.glb'),raw=history,failed=errors))
    for name in ('hoodtest52','wingproof52','throat52'):
        stage(name+'.py')
    if args.fits:
        for name in ('import49','gauges49','support50','mount49','fit49','release52'):
            stage(name+'.py',blender=True)
        stage('travels50.py')
    stage('guard50.py','record')
    print(scratch,load(scratch/'identities.json'),flush=True)
    print('Personal inspection only. Historical failures remain open. No release or sign-off.')
if __name__=='__main__':main()
