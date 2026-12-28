# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Verify the exact Pass 4 revision and any owner-side copies."""
from pathlib import Path
import hashlib,json,sys,subprocess,shutil,re

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
sys.dont_write_bytecode=True
from handoff.packet import verify,sha
read=lambda p:json.loads(p.read_bytes())
d=root/'evidence/p4fix'
prefix='F-5F-Pass-4-Heel-Plates'
key=read(d/'change.json')['candidate_sha256']
model=root/'f5f_2seat.glb'
packet=root/'review_packet.html'
pdf=d/(prefix+'.pdf')
shot=root/'evidence/ue5.png'
report=d/'packet.json'

def check(src,html,info):
    assert sha(src)==key
    index=read(root/'heelplates_review.json')
    ue=read(d/'views'/key[:12]/'import.json')
    assert ue['sha256']==key
    verify(dict(candidate_sha256=key,portable=info,frames=index['frames'],
                sdk=read(d/'installed.json')['gltf'],imports=dict(study=ue)),src,html)
    data=json.loads(html.read_bytes().split(b'id="ocs-review-payload" type="application/json">',1)[1].split(b'</script>',1)[0])
    b=data['budget_scorecard']
    assert data['seat_count']==2 and data['primary_file']==model.name
    assert b['tris_ok'] and b['prims_ok'] and b['mats_ok'] and b['headroom_warn']
    assert '(max 400000)' in b['lod_tris_summary'] and b['max_prims']==800
    assert b['ue5_parity_status']=='VERIFIED'
    print(html.name,html.stat().st_size,'bytes',sha(html))

def build():
    assert sha(model)==key
    assert read(d/'installed.json')['gltf']['total_triangles']==399977
    subprocess.run([sys.executable,'-B',root.parents[2]/'ocs-assets/tools/asset_review/build_review_packet.py',
                    '--manifest',root/'asset_manifest.toml','--require-ue5','--ue5-shot',shot,'--out',packet],check=True,cwd=root)
    info=dict(sha256=sha(packet),bytes=packet.stat().st_size,format='png',parity_frame='study_day_monitor0',
              source_png_sha256=sha(root/'evidence/heelplates/study_day_monitor0.png'),parity_sha256=sha(shot))
    check(model,packet,info)
    report.write_bytes((json.dumps(info,indent=2)+'\n').encode())

def deliver(folder):
    assert folder.is_dir()
    files={}
    info=read(report)
    check(model,packet,info)
    for f in (model,packet,pdf):
        target=folder/(prefix+f.suffix)
        if not target.exists():shutil.copyfile(f,target)
        assert sha(f)==sha(target),target
        files[target.name]=dict(sha256=sha(f),bytes=f.stat().st_size)
    check(folder/(prefix+'.glb'),folder/(prefix+'.html'),info)
    assert sha(folder/'F-5F-Pass-4-399977.glb')==read(d/'change.json')['source_sha256']
    (d/'delivery.json').write_bytes((json.dumps(files,indent=2)+'\n').encode())
    print(files)

if __name__=='__main__':
    if len(sys.argv)==1:build()
    else:deliver(Path(sys.argv[1]))
