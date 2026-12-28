# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Build and check the normal locked packet for the installed control audit."""
import json, hashlib, sys, subprocess
from pathlib import Path
from PIL import Image
root=Path(__file__).resolve().parents[1]
sys.dont_write_bytecode=True
sys.path.insert(0,str(root))
from handoff.packet import verify,sha
read=lambda f:json.loads(f.read_bytes())
d=root/'evidence/p4controls'
ue=d/'ue'
key=read(d/'change.json')['candidate_sha256']
assert key==sha(root/'f5f_2seat.glb')==read(ue/'freeze.json')['candidate']
glb=root/'f5f_2seat.glb'
packet=root/'review_packet.html'
shot=root/'evidence/ue5.png'
builder=root.parents[2]/'ocs-assets/tools/asset_review/build_review_packet.py'
def check():
    info=read(d/'packet.json')
    verify(dict(candidate_sha256=key,portable=info,frames={f.stem:sha(f) for f in ue.glob('*.png')},
                sdk=read(d/'installed.json')['gltf'],imports=dict(study=read(ue/'editor.json'))),glb,packet)
    assert read(d/'parity.json')['packet']==sha(packet)
    assert sha(shot)==info['parity_sha256'] and sha(builder)==info['builder']
    assert sha(builder.with_name('f2_controls.js'))==info['rig']
if __name__=='__main__':
    if '--build' in sys.argv:
        prior=d.parent/'p4satin'
        archive=prior/'parity.png'
        if not archive.exists():
            assert sha(shot)==read(prior/'packet.json')['parity_sha256']
            archive.write_bytes(shot.read_bytes())
        assert sha(archive)==read(prior/'packet.json')['parity_sha256']
        photo=ue/'ctrl_survey_monitor0.png'
        assert sha(photo)==read(ue/'freeze.json')['files'][photo.name]
        with Image.open(photo) as img:
            img.convert('RGB').resize((1152,648),Image.Resampling.LANCZOS).save(shot,optimize=True)
        subprocess.run([sys.executable,'-B',builder,'--manifest',root/'asset_manifest.toml','--require-ue5',
                        '--ue5-shot',shot,'--out',packet],check=True,cwd=root)
        info=dict(sha256=sha(packet),bytes=packet.stat().st_size,format='png',parity_frame=photo.stem,
            source_png_sha256=sha(photo),parity_sha256=sha(shot),builder=sha(builder),rig=sha(builder.with_name('f2_controls.js')))
        (d/'packet.json').write_bytes((json.dumps(info,indent=2)+'\n').encode())
        subprocess.run(['node',root/'pass4/installed_parity.mjs','../../review_packet.html'],check=True,cwd=root)
    check()
