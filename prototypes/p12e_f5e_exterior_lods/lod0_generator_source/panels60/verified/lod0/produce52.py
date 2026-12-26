# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""One LOD0 from the signed P-12d master, always into the ignored scratch tree.

Run this from ocs-assets with Python -B. No publication, receipt, review
overwrite or lower level is part of this command. See REPRODUCE.md.
"""
from data49 import *
import argparse,subprocess,shutil
def stage(name,*args,blender=False):
    script=(here/name).resolve()
    print('> '+script.name,*map(str,args),flush=True)
    prefix=['blender','-b','--factory-startup','--python-exit-code','1','-P',str(script),'--'] if blender else [sys.executable,'-B',str(script)]
    subprocess.run(prefix+list(map(str,args)),cwd=root,check=True)
def sdk(path):
    exe=root.parent/'ocs-local/target/release/ocs-runner.exe'
    r=subprocess.run([str(exe),'check-asset','--manifest',str(path),'--json'],cwd=root,stdout=subprocess.PIPE)
    obj=json.loads(r.stdout)
    dump(scratch/'sdk.json',obj)
    r.check_returncode()
    print('SDK status',r.returncode,flush=True)
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--check-only',action='store_true')
    parser.add_argument('--fits',action='store_true')
    args=parser.parse_args()
    check()
    assert sys.flags.optimize==0 and Path.cwd()==root
    stage('guard50.py','record')
    stage('sections50.py','before')
    if not args.check_only:
        stage(src/'base10.py',scratch/'blank')
        for name in ('mill49','shape49','coat49','transfer49','console49','hidden49','atlas49','build49'):
            stage(name+'.py',blender=name=='hidden49')
    stage('verify49.py')
    stage('fixture49.py')
    stage('metric49.py')
    stage('datums49.py')
    stage('installation49.py')
    manifest=task/'asset_manifest.toml' if here.parent==task else here/'asset_manifest.toml'
    staged=scratch/'runtime/asset_manifest.toml'
    shutil.copyfile(manifest,staged)
    sdk(staged)
    # The historical runner retains independent exit codes. Re-test the
    # current physical installation without changing historical equality.
    import historical52
    failures=historical52.collect()
    print('PREDECESSOR FAILURES (retained)',failures,flush=True)
    raw=load(scratch/'historical.json')['tests']
    expected={'guard50':'AssertionError: Stabilator_L','reviewwing50':'np.array_equal(p,p0)',
              'waist51':"old['anchors_mm']==new['anchors_mm']",
              'sight50':'assert len(p)==51','rear51':'assert len(p)==51',
              'lacquer51':'zero-size array'}
    assert set(failures)==set(expected),failures
    for k,match in expected.items():
        assert match in ' '.join(raw[k]['diagnostic']),raw[k]
    for name in ('hoodtest52','wingproof52','throat52','retain52'):
        stage(name+'.py')
    if args.fits:
        for name in ('import49','gauges49','support50','mount49','fit49','release52'):stage(name+'.py',blender=True)
        stage('travels50.py')
    stage('guard50.py','record')
    print(scratch)
    print(load(scratch/'identities.json'))
    print('P-12e E01-E05 review build only. Historical failures above remain recorded.')
if __name__=='__main__':main()
