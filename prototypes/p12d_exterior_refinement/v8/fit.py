# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Inspect geometry from the exported Interchange input in Blender."""
from pathlib import Path
import json
import math
import sys
import bpy
from mathutils import Matrix,Vector,Quaternion
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from reader import OUT,digest
from hood_links import legs

class Assembly:
    def __init__(self,path=OUT/'F5E.glb'):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(path),merge_vertices=False)
        objs=bpy.context.scene.objects
        self.rest={o.name:o.matrix_local.copy() for o in objs}
        self.parent={o.name:o.parent.name if o.parent else None for o in objs}
        self.geom={o.name:([v.co.copy() for v in o.data.vertices],
                  [t.vertices[:] for t in o.data.loop_triangles]) for o in objs if o.type=='MESH'}
        self.laws={o.name:json.loads(o['ocs_motion']) for o in objs if 'ocs_motion' in o}
        self.morph={}
        for obj in objs:
            if obj.type=='MESH' and obj.data.shape_keys:
                keys=obj.data.shape_keys.key_blocks
                assert len(keys)==2
                self.morph[obj.name]=[v.co.copy() for v in keys[1].data]
        self.fixed={}
        self.sha=digest(path)

    def world(self,name,p):
        parent=self.parent[name]
        m=p.get(name,self.rest[name])
        return self.world(parent,p)@m if parent else m

    def tree(self,name,p=None):
        if not p and name in self.fixed:
            return self.fixed[name]
        m=self.world(name,p or {})
        pts,faces=self.geom[name]
        if name in self.morph and p:
            f=p.get('Weight_'+name,0.)
            if f:
                pts=self.morph[name] if f==1 else [u.lerp(v,f) for u,v in zip(pts,self.morph[name])]
        tree=BVHTree.FromPolygons([m@v for v in pts],faces,all_triangles=True)
        if not p:
            self.fixed[name]=tree
        return tree

    def rotate(self,n,deg):
        x,z,ny=self.laws[n]['axis']
        return self.rest[n]@Matrix.Rotation(math.radians(deg),4,(x,-ny,z))

    def canopy(self,t):
        x,z,ny=self.laws['Canopy']['virtual_center']
        pivot=Vector((x,-ny,z))
        delta=Matrix.Translation(pivot+Vector((0,0,.046*min(1,t*10))))@Matrix.Rotation(
            math.radians(38*t),4,'X')@Matrix.Translation(-pivot)
        p={'Canopy':delta@self.rest['Canopy']}
        length=0
        for sign,s in ((-1,'L'),(1,'R')):
            p['Deck_Link_'+s],p['Hood_Link_'+s]=legs(sign,delta)
            body,rod='Stay_'+s,'Piston_'+s
            a,b=[self.rest[n].translation for n in (body,rod)]
            rotation=(b-a).rotation_difference(delta@b-a).to_matrix().to_4x4()
            length=max(length,(delta@b-a).length)
            for n,u in ((body,a),(rod,delta@b)):
                p[n]=Matrix.Translation(u)@rotation@self.rest[n].to_3x3().to_4x4()
        return p,1.073-length


class Contacts:
    def __init__(self,asm):
        self.asm=asm
        self.hits={}
        self.count=0

    def pair(self,n,k,frame,p,trees):
        def tree(name):
            if name not in trees:
                trees[name]=self.asm.tree(name,p)
            return trees[name]
        hits=tree(n).overlap(tree(k))
        self.count+=1
        if hits:
            key=n+' / '+k
            r=self.hits.setdefault(key,dict(first=frame,samples=0,peak=0))
            r['samples']+=1
            r['last']=frame
            if r['peak']<len(hits):
                m=self.asm.world(n,p)
                vs,fs=self.asm.geom[n]
                pts=[m@vs[j] for i,_ in hits for j in fs[i]]
                r.update(peak=len(hits),at=frame,bounds_mm=[[round(fn(v)*1000,1)
                         for v in zip(*pts)] for fn in (min,max)])
        return len(hits)


def cabin(asm,quick=False):
    c=Contacts(asm)
    fixed=['Airframe','Fittings','PressureBay','Glazing','Glareshield_Front',
           'OpticalSight_CombinerGlass','EjectionSeat_Front','AftDeck']
    fronts=[n for n in asm.geom if n.startswith('StationView')]
    stable={n:asm.tree(n) for n in fixed+fronts+['NoseWell','SillSeal_L','SillSeal_R']}
    for n in ['PressureBay']+fronts+['AftDeck']:
        for k in ('NoseWell','EjectionSeat_Front','Glazing','OpticalSight_CombinerGlass'):
            c.pair(n,k,0,{},stable)
    eye=asm.world('DesignEye_0',{}).translation
    paths={}
    for x in (0,.032,-.032):
        origin=eye+Vector((x,0,0))
        hits={}
        for n in asm.geom:
            if n.startswith('Gauge_'): continue
            hit=asm.tree(n).ray_cast(origin,(0,1,0),1.65)
            if hit[0] is not None:
                hits[n]=round(hit[3],6)
        paths[str(x)]=hits
    print('RAYS',paths)
    min_stay=1.
    seals={s:[] for s in 'LR'}
    samples=[0,.05,.1,.15,.2,.3,.5,.75]+[k/4 for k in range(4,153,1 if not quick else 8)]
    if samples[-1]<38:samples.append(38.)
    for deg in samples:
        p,engage=asm.canopy(deg/38)
        min_stay=min(min_stay,engage)
        trees=dict(stable)
        for n in p:
            for k in fixed+fronts:
                c.pair(n,k,deg,p,trees)
            if n.startswith(('Stay_','Hood_Link','Deck_Link')):
                c.pair(n,'Canopy',deg,p,trees)
            if 'Link_' in n:
                for part in ('Stay_','Piston_'):
                    c.pair(n,part+n[-1],deg,p,trees)
        for s in 'LR':
            c.pair('Hood_Link_'+s,'Deck_Link_'+s,deg,p,trees)
            if trees['Canopy'].overlap(trees['SillSeal_'+s]):
                seals[s].append(deg)
    result=dict(sha256=asm.sha,samples=len(samples),checks=c.count,contacts=c.hits,
                rays=paths,min_stay_m=min_stay,seals=seals)
    print('CABIN',min_stay,seals)
    for k,v in c.hits.items(): print(k,v)
    (OUT/'fit.json').write_text(json.dumps(result,indent=2))
    return result

if __name__=='__main__':
    cabin(Assembly(),'--quick' in sys.argv)
