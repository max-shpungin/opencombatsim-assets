# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Isolation record, exact protected geometry, and binding parity."""
from sections50 import *
from collections import Counter
def register():
    # No dependency files, references, manifests or original products are edited.
    baseline=task/'_renders/l0r2/review-65940f9f5030-43f2772f36'
    paths=([task/'f5e_exterior_lod0.glb',task/'asset_manifest.toml',task/'production_review.json',*files]+
        list((task/'maps').glob('*.ktx2'))+list((task/'lod0').glob('*.*'))+
        [b/'F-5E-1986-IHQ-LOD0-Inspection.glb' for b in (baseline,prior)]+
        [f for f in src.glob('*.*') if f.is_file()]+
        [f for f in prior.rglob('*') if f.is_file()]+
        [f for f in report.rglob('*') if f.is_file()])
    paths.extend(f for d in (parent,notes) for f in d.rglob('*') if f.is_file())
    assert digest(parent/'runtime/f5e_exterior_lod0.glb')==load(notes/'index.json')['reviewed_glb_sha256']
    actual={str(f.relative_to(root).as_posix()):digest(f) for f in paths}
    path=work/'protected.json'
    if path.is_file():assert actual==load(path)
    else:dump(path,actual)
    check()
    assert digest(previous)==load(report/'index.json')['reviewed_glb_sha256']
    assert digest(task/'f5e_exterior_lod0.glb')=='65940f9f5030dfb1a8b8b3c326d4dbd4b39e007a787e2d6757722c8d6fc8b2d2'
    print(len(actual),'protected files including the parent and all inspection inputs')

def compare():
    from delta49 import moving,joins,seats,splitter,clearances,cuff,trace
    a,b=[Read(f) for f in (previous,runtime)]
    assert a.nodes==b.nodes and a.d['materials']==b.d['materials']
    assert a.d['asset']==b.d['asset']
    s0,s1=triangles(a),triangles(b)
    assert sorted(s0)==sorted(s1)
    def retain(s):
        tip=surface(s,'Fittings')[0]
        nose,uv=surface(s,'Airframe',[9,77])
        # The anti-glare deck joint changes near the windscreen, not the ramp.
        ids=nose[:,:,2].max(1)<=4.27
        fixed={'radome':surface(s,'Airframe',[14])[0],'pitot':tip[tip[:,:,2].max(1)<.5901],
               'forebody':nose[ids],'forebody_uv':uv[ids]}
        for n in s:
            if n.startswith(('GunGasDeflector','EjectionSeat_Front','LeadingEdgeFlap','TrailingEdgeFlap',
              'Stabilator','Rudder','LandingGear_','Aux_','Carcass_','MainDoor_','NoseDoor_',
              'Station_Tip','Station_Outbd','Station_Inbd','Chute_Lid','J85_','Compressor_','Aileron_')):
                fixed[n]=surface(s,n)[0]
        return fixed
    before,after=map(retain,[s0,s1])
    out=dict(parent=digest(previous),revised=digest(runtime),same_nodes=len(b.nodes),same_materials=len(b.d['materials']),
             interfaces=[n for n,x in b.nodes.items() if x.get('extras',{}).get('ocs_part')],protected={},
             changed_positions=[n for n in s0 if not np.array_equal(surface(s0,n)[0],surface(s1,n)[0])])
    assert len(out['interfaces'])==16
    for k,x in before.items():
        assert np.array_equal(x,after[k]),k
        out['protected'][k]=[len(x),hashlib.sha256(x.astype('<f8').tobytes()).hexdigest()]
    for side in 'LR':
        q='WingBox_'+side
        cmp={}
        for m,p,u in s0[q]:
            p1,uv1=surface(s1,q,[m])
            # Every original triangle, plus extra backing at the inboard edge only.
            assert np.array_equal(p,p1[:len(p)]) and np.array_equal(u,uv1[:len(p)]), (side,m)
            ext=p1[len(p):]
            if len(ext):assert np.abs(ext[:,:,0]).max()<.85
            cmp[m]=dict(held=len(p),extended=len(ext))
        out[side]=dict(wing=cmp,panel_metrics=trace(s1,side),inlet_seams=joins(s1,side),forebody=seats(s1,side),
            splitter_before=splitter(s0,side),splitter_after=splitter(s1,side),cuff=cuff(s1,side))
    out['islands']=clearances(b)
    out['frame']=moving(s1)
    dump(scratch/'protected-geometry.json',out)
    print(out['changed_positions'])
if __name__=='__main__':
    register()
    if 'record' not in sys.argv:compare()
