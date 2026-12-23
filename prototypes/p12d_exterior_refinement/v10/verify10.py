# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Read-only packet verification. Use from this source directory."""
from paths10 import *
from PIL import Image
import re
ROOT=OUT/'review-00cfd15685'
PRIMARY=ROOT/'F5E-Director-v10'
SECOND=ROOT/'Verification'

def links():
    for guide in [PRIMARY/'START-HERE.md',PRIMARY/'TIME-INDEX.md',SECOND/'START-HERE.md',
                  HERE/'PANELS.md',HERE/'QA.md',HERE/'README.md',HERE/'CHECKPOINT.md',HERE/'SOURCES.md']:
        for path in re.findall(r'\]\(([^)]+)\)',guide.read_text(encoding='utf8')):
            if path.startswith(('https://','http://')):continue
            p=guide.parent/path.split('#')[0]
            assert p.exists(),(guide.name,p)
def verify():
    links()
    preflight()
    for root in (PRIMARY,SECOND,ROOT):
        rec=load(root/'manifest.json')['files']
        current={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and p!=root/'manifest.json'}
        assert set(rec)==current
        for k,v in rec.items():assert digest(root/k)==v,k
        print(root.name,len(rec),digest(root/'manifest.json'))
    review=load(HERE/'production_review.json')
    for k,v in review['sha256'].items():assert digest(HERE/k)==v,k
    for p in (PRIMARY/'UE').glob('*.png'):
        with Image.open(p) as im:
            assert im.size==(1920,1080)
            im.verify()
    assert len(list((PRIMARY/'UE').glob('*.png')))==587
    assert len(list((PRIMARY/'Films').glob('*.mp4')))==13
    for name,rec in load(SECOND/'Technical/identity.json')['files'].items():
        assert digest(PRIMARY/name)==rec['sha256']
    print('Packet content, links and source identities verified.')
if __name__=='__main__':verify()
