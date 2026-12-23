# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Sample the existing loft and rolled tailpipe surround at one-third pitch."""
import bmesh
from mathutils import Vector
from mathutils.kdtree import KDTree
from f5e_exterior import F5E,NOZZLE_D,NOZZLE_X,NOZZLE_Z
from f5e_exterior.fuselage_empennage import LOW,aft_side,ease


def point(side,j,station,roll=0.,depth=0.):
    x,z=aft_side(station,j/LOW)
    if roll:
        # Same rolled socket as the underlying shroud, including the
        # changing depth where two cans meet at the centre seam.
        v=Vector((x-NOZZLE_X,z-NOZZLE_Z))
        xx,zz=v.lerp(v.normalized()*.2215,roll)
        x,z=NOZZLE_X+xx,NOZZLE_Z+zz
        station+=depth*(.39+.61*ease(.222,.274,v.length))
    return Vector(F5E.point(side*x,station,z))


def part(obj):
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    tree=KDTree(len(bm.verts))
    for u in bm.verts:
        tree.insert(u.co,u.index)
    tree.balance()
    original=list(bm.verts)
    lengths=[]
    def get(at):
        p,idx,dist=tree.find(at)
        assert dist<.000005,(at,p,dist)
        return original[idx]
    def divide(a,b):
        shared=set(a.link_faces)&set(b.link_faces)
        assert len(shared)==1
        bmesh.utils.face_split(shared.pop(),a,b)
    sections=[(d,) for d in (13.4,13.6,13.8,14.05,NOZZLE_D)]
    sections.extend((NOZZLE_D,t,h) for t,h in ((.095,.009),(.52,.026),(.80,.043),
                    (.94,.046),(1.,.041),(1.,-.018)))
    # Split in the existing developed sheet, interpolating both UV
    # islands at the seam. The landing edge blends back into the loft.
    for side in (-1,1):
        for j in range(20):
            prev=[get(point(side,j+k,13.4)) for k in (0,1)]
            for spec in sections[1:]:
                u,v=[get(point(side,j+k,*spec)) for k in (0,1)]
                e=bm.edges.get((u,v))
                assert e and len(e.link_faces) in (1,2),(side,j,spec)
                _,p=bmesh.utils.edge_split(e,u,1/3)
                _,q=bmesh.utils.edge_split(bm.edges.get((p,v)),p,.5)
                for w,f in ((p,1/3),(q,2/3)):
                    at=point(side,j+f,*spec)
                    lengths.append((at-w.co).length)
                    w.co=at
                divide(prev[0],p)
                divide(prev[1],q)
                prev=[p,q]
    # Fold the four short returns around each auxiliary inlet bank.
    # A single flat quad across 73 mm of depth and 24 mm of run can
    # span both the sill and a nearly perpendicular end wall.
    index=obj.data.materials.find('Graphite')
    jamb=[]
    for f in bm.faces:
        if f.material_index!=index or len(f.verts)!=4:continue
        x,y,z=f.calc_center_median()
        d=F5E.y(0)-y
        if abs(x)>.54 and (abs(d-10.702)<.003 or abs(d-11.088)<.003):
            jamb.append(f)
    assert len(jamb)==8,len(jamb)
    result=bmesh.ops.triangulate(bm,faces=jamb,quad_method='BEAUTY')
    for f in result['faces']:f.smooth=False
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    print('Tailpipe chord samples',len(lengths),'max chord height (m)',max(lengths))
