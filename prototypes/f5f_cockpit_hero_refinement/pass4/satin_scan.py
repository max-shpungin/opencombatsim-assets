# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Diagnostic for the heel review files only. The mandatory full production scan remains separate."""
from pathlib import Path
import hashlib,json,sys,tomllib
root=Path(__file__).resolve().parents[1]
repo=root.parents[1]
sys.path.insert(0,str(repo.parent/'ocs-assets/tools/proto'))
import finish_task as ft
d=root/'evidence/p4satin'
task=next(row for row in tomllib.loads((repo/'queue.toml').read_text())['tasks'] if row['id']=='f5f-cockpit-hero-refinement')
paths=[root/'f5f_2seat.glb',root/'review_packet.html',root/'evidence/ue5.png']
rel=[p.relative_to(repo).as_posix() for p in paths]
assert len(ft._extract_glb_embedded_images(paths[0]))==31
findings=ft.audit_zero_reference_photo_leak(repo,d/'contact',task=task,touched_rel_paths=rel)
result=dict(scope='Model, locked HTML, UE parity image and 20 heel comparisons only. Does not resolve historical flags or replace a full production scan.',
            hashes={p.relative_to(repo).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in paths+sorted((d/'contact').glob('*.png'))},
            findings=findings)
(d/'review_assets_scan.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())
print(len(result['hashes']),'files in focused scan',findings)
