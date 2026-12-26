# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Blender BVH sweeps adapted from the signed LOD0 fit49 and mount49 tests.

The production GLB supplies every face, joint, driver and bind matrix. The
review file supplies only pose channels, and the P-12c fixtures are separate.
"""
import itertools
import json
import math
import sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
from geometry import (File, CLIP, REVIEW, STAGE, TASK, WORK, GAUGES, digest, dump,
                      product, unique)
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0, str(TASK.parent / "p12d_exterior_refinement/v8"))
from reader import interpolate


def rotation(q):
    x,y,z,w=q
    return np.array(Quaternion((w,x,y,z)).normalized().to_matrix(),dtype='d')
def tr(a,pose={}):
    k=a['name']
    p=lambda f,v:pose.get((k,f),a.get(f,v))
    t=np.eye(4)
    t[:3,3]=p('translation',[0.,0.,0.])
    t[:3,:3]=rotation(p('rotation',[0.,0.,0.,1.]))*np.array(p('scale',[1.,1.,1.]))
    return t
def apply(p,m):
    return p@m[:3,:3].T+m[:3,3]
def tracks(reader,i=0):
    anim=reader.doc['animations'][i];out={}
    for ch in anim['channels']:
        s=anim['samplers'][ch['sampler']]
        target=ch['target']
        key=(reader.doc['nodes'][target['node']]['name'],target['path'])
        assert s.get('interpolation','LINEAR')=='LINEAR'
        out[key]=reader.arr(s['input']).ravel().tolist(),reader.arr(s['output']).tolist()
    return out
def tree(p,f):
    return BVHTree.FromPolygons(p.tolist(),f,all_triangles=True)
class Ship:
    def __init__(self, level, clips, directory):
        self.file = product(level, directory)
        self.sha = digest(self.file)
        self.ob = File(self.file)
        self.rest = self.ob.rest
        self.clips = clips
        self.geo, self.mat, self.driver, self.base = {}, {}, {}, {}
        for n, pc in self.ob.parts(local=True).items():
            self.driver[n] = pc.driver
            xyz = pc.xyz
            delta = pc.tri[:, :, 8:11] if pc.tri.shape[-1] > 8 else np.zeros_like(xyz)
            points, faces = unique(np.dstack([xyz, delta]))
            self.geo[n] = points[:, :3], points[:, 3:], faces.tolist()
            self.mat[n] = pc.finish
        self.law = {n:json.loads(v["extras"]["ocs_motion"]) for n,v in self.ob.nodes.items()
                    if "ocs_motion" in v.get("extras", {})}
        self.logs = {}

    def keyframe(self,t,index=0,select=None):
        pose={}
        for k,(tt,v) in self.clips[index].items():
            if select is None or k[0] in select:pose[k]=interpolate(tt,v,t,k[1]=='rotation')
        return pose
    def pose(self,t,select,index=0):
        parents={self.driver[k] for k in select}
        for k in list(parents):
            while k in self.ob.parent:
                k=self.ob.parent[k];parents.add(k)
        parents.discard('F5E_1986')
        pose=self.keyframe(t,index,parents)
        out={}
        def rec(k):
            if k not in parents:return self.rest[k]
            if k not in out:
                m=tr(self.ob.nodes[k],pose)
                out[k]=rec(self.ob.parent[k])@m if k in self.ob.parent else m
            return out[k]
        for k in parents:rec(k)
        for k,v in pose.items():
            if k[1]=='weights':out[k]=v[0]
        return out
    def turn(self,n,deg):
        q=Quaternion(Vector(self.law[n]['axis']),math.radians(deg))
        a=self.rest[n].copy()
        a[:3,:3]=np.array(q.to_matrix())@a[:3,:3]
        return a
    def tree(self,n,moves={}):
        bone=self.driver[n]
        if bone not in moves and (n,'weights') not in moves and n in self.base:return self.base[n]
        p,d,f=self.geo[n]
        local=p+d*moves[n,'weights'] if (n,'weights') in moves else p
        world=apply(local,moves.get(bone,self.rest[bone]))
        out=tree(world,f),world
        if bone not in moves and (n,'weights') not in moves:self.base[n]=out
        return out
    def compare(self,group,sweeps):
        hits={};count=0
        unique=set();states=0
        for stamp,moves,pairs in sweeps:
            states+=1;trees={}
            for n,k in pairs:
                if k.startswith('WingTransfers_') and k not in self.geo:continue
                if n not in trees:trees[n]=self.tree(n,moves)
                if k not in trees:trees[k]=self.tree(k,moves)
                result=trees[n][0].overlap(trees[k][0])
                count+=1
                key=n+' / '+k
                unique.add(key)
                if not result:continue
                item=hits.setdefault(key,dict(first=stamp,samples=0,peak=0))
                item['samples']+=1;item['last']=stamp
                if len(result)>item['peak']:
                    ix,iy=np.array(result).T
                    pts=trees[n][1][np.array(self.geo[n][2])[ix]].reshape(-1,3)
                    item['i']=sorted(set(ix.tolist()))[:60];item['j']=sorted(set(iy.tolist()))[:60]
                    item.update(peak=len(result),at=stamp,box_mm=(np.stack([pts.min(0),pts.max(0)])*1000).round(2).tolist(),
                                surfaces=[sorted(set(self.mat[n][ix].tolist())),sorted(set(self.mat[k][iy].tolist()))])
        self.logs[group]=dict(pairs=count,states=states,contacts=hits,tested=sorted(unique))
        print(group,count,'pairs',len(hits),'contact sets',flush=True)
def grid(lo,hi,step):
    return list(np.linspace(lo,hi,math.ceil(abs(hi-lo)/step)+1).tolist())
def join(a,b):return list(itertools.product(a,b))
def among(a):return list(itertools.combinations(a,2))
def aux(a,quick):
    for s in 'LR':
        bank=[f'Aux_{s}_{j}' for j in range(8)]
        fixed=['Airframe','Duct_'+s,'Diverter_'+s,'Fittings','AuxBearing_'+s,'WingBox_'+s,'MainWell_'+s]
        pairs=join(bank,fixed)+among(bank)
        for deg in grid(0,32,2 if quick else .125):
            yield deg,{k:a.turn(k,deg) for k in bank},pairs
def controls(a,quick):
    both={'Rudder':['Bearings','VerticalFin','Fittings','Airframe','Chute_Bay','Chute_Lid'],
          'Starter_leaf':['Airframe','Fittings_StarterDoor','Fittings','Fittings_Hook','Hook_arm','Hook_latch']}
    for s in 'LR':
        both.update({'Stabilator_'+s:['Airframe','Bearings','Fittings','J85_'+s,'Aux_'+s+'_6'],
            'LeadingEdgeFlap_'+s:['WingBox_'+s,'WingBearing_'+s,'Fittings','WingTransfers_'+s,'Station_Tip_'+s,'Light_Wing_'+s],
            'TrailingEdgeFlap_'+s:['WingBox_'+s,'WingBearing_'+s,'Aileron_'+s,'Airframe','WingTransfers_'+s],
            'Aileron_'+s:['WingBox_'+s,'WingBearing_'+s,'WingTransfers_'+s,'Station_Tip_'+s,'Light_Wing_'+s],
            'SpeedBrake_'+s:['Airframe','BrakeWell_'+s,'BrakeBearing_'+s,'MainWell_'+s,'Duct_'+s],
            'Light_Landing_'+s:['Light_Bay_'+s,'Light_White_'+s,'Airframe','Duct_'+s,'Diverter_'+s,
                               'WingBox_'+s,'Fittings','BrakeWell_'+s,'Station_Inbd_'+s],
            'GunGasDeflector_'+s:['Airframe','Fittings','Glazing','PressureBay','NoseWell']})
    for n,parts in both.items():
        lo,hi=a.law[n]['travel']
        for deg in grid(lo,hi,3 if quick else .25):
            yield deg,{n:a.turn(n,deg)},join([n],parts)
def rotors(a,quick):
    for s,offset in zip('LR',[4.95,5.50]):
        n='Compressor_'+s
        fixed=['Fittings','Airframe','Duct_'+s,'Diverter_'+s,'WingBox_'+s,'Light_Bay_'+s,
                'Light_Landing_'+s,'MainWell_'+s,*[f'Aux_{s}_{j}' for j in range(8)]]
        for t in grid(offset,offset+7.40,.23 if quick else .02056):
            yield t,a.pose(t,[n]),join([n],fixed)
def cabin(a,quick):
    fixed=['Airframe','Fittings','PressureBay','Glazing','Glareshield_Front','OpticalSight_CombinerGlass',
           'EjectionSeat_Front','AftDeck','StandbyCompass','Light_Form_L','Light_Form_R',*[n for n in a.geo if n.startswith('StationView')]]
    mobiles=['Canopy','Mirror_L','Mirror_R',*[n for n in a.geo if n.startswith(('Stay_','Piston_','Deck_Link_','Hood_Link_'))]]
    pairs=join(mobiles,fixed)+join([n for n in mobiles if n.startswith(('Stay_','Hood_Link_','Deck_Link_'))],['Canopy'])
    for s in 'LR':
        pairs+=[('Hood_Link_'+s,'Deck_Link_'+s)]
        pairs+=join(['Deck_Link_'+s,'Hood_Link_'+s],['Stay_'+s,'Piston_'+s])
    for t in sorted(set(grid(0,5,.16 if quick else .0125)+[0,.01,.02,.03,.05,.075,.1,2.6,118])):
        yield t,a.pose(t,mobiles),pairs
def exhaust(a,quick):
    fixed=['Airframe','J85_L','J85_R','Fittings','Chute_Bay']
    def parts(s,i):
        return [f'J85_Feather_{s}_{i:02}']+([] if i%2 else [f'PetalJack_{s}_{i:02}',f'PetalRod_{s}_{i:02}'])
    mobiles=[];pairs=[]
    for s in 'LR':
        for i in range(32):
            own=parts(s,i);mobiles+=own
            pairs+=among(own)+join(own,fixed)
            for j in ((i+1)%32,(i+2)%32):pairs+=join(own,parts(s,j))
            if s=='L' and i in (30,31,0,1,2):
                for j in range(14,19):pairs+=join(own,parts('R',j))
    for t in grid(5.9,11.9,.43 if quick else .025):
        yield t,a.pose(t,mobiles),pairs
def brake(a,quick):
    movers=[];pairs=[]
    for s in 'LR':
        moving=[k+s for k in ['SpeedBrake_','BrakeJack_','BrakeRod_']]
        pairs+=among(moving)+join(moving,['BrakeWell_'+s,'BrakeBearing_'+s,'Airframe','JackBearing_'+s])
        movers+=moving
    for t in grid(21.5,35,.25 if quick else .025):
        yield t,a.pose(t,movers),pairs
def chute(a,quick):
    moving=[n for n in a.geo if n.startswith('Chute_') and n!='Chute_Bay']
    fixed=['Airframe','Fittings','Bearings','VerticalFin','Rudder','J85_L','J85_R','Chute_Bay']
    pairs=join(moving,fixed)+[(n,k) for n,k in among(moving) if {n,k}!={'Chute_Pilot','Chute_Link'}]
    for t in grid(46.7,53.7,.175 if quick else .0125):
        yield t,a.pose(t,moving),pairs
    for deg in grid(-30,30,4 if quick else .5):
        p=a.pose(48.8,moving);p['Rudder']=a.turn('Rudder',deg)
        yield deg,p,join(['Rudder'],moving+['Chute_Bay'])
def service(a,quick):
    hook=['Hook_arm','Hook_latch']
    moving=[n for n in a.geo if n.startswith(('Purge_','GunGasDeflector'))]
    nose=['NoseDoor_Aft','NoseDoor_Forward','LandingGear_Nose','NoseSlider','Stroke_Nose','Wheel_Nose','Carcass_Nose']
    fixed=[n for n in a.geo if n.startswith(('Airframe','Fittings','NoseWell','NoseBearing','Blade_Aerial','PurgeBox','StationView','PressureBay'))]
    for t in grid(19.83,21,.06 if quick else .005):
        yield t,a.pose(t,moving+nose),join(moving,fixed+nose)+among(moving)
    for t in grid(39.4,47,.2 if quick else 1/120)+grid(108.3,116.5,.2 if quick else 1/120):
        yield t,a.pose(t,hook),join(hook,['Airframe','Fittings','Fittings_Hook','Fittings_StarterDoor','Starter_leaf'])+among(hook)
def gear(a,quick):
    return carriage(a,quick,0)
def taxi(a,quick):
    return carriage(a,quick,1)
def carriage(a,quick,index):
    # Keep the geometry comparison in aircraft space. Reject only pairs
    # with separated swept transforms of the full local bounds.
    fixed=[n for n in a.geo if n.startswith(('WingBox','Duct_','NoseWell','Fittings','MainWell','FixedCuff','TrunnionCuff',
        'Airframe','Blade_Aerial','PressureBay','SideBraceMount','WingBearing','Purge','Light_',
        'MainBearing','NoseBearing','InboardBearing','CuffBearing','SpeedBrake','BrakeWell','BrakeRod_',
        'BrakeBearing','BrakeJack','Station_','Diverter','Hook_','GunGas','JackBearing'))]
    dynamic=[n for n in fixed if n.startswith(('SpeedBrake','BrakeRod_','BrakeJack','Light_Landing','Purge_','Hook_','GunGas'))]
    pairs=set();moving=[]
    for tag in ('Main_L','Main_R','Nose'):
        suffix=tag[-1]
        g='LandingGear_'+tag;st='Stroke_'+tag
        parents=[g,st]+(['NoseSlider'] if tag=='Nose' else [])
        leg=[n for n in a.geo if n==g or a.ob.parent.get(n) in parents]
        leaves=['NoseDoor_Forward','NoseDoor_Aft'] if tag=='Nose' else [k+suffix for k in
                ('MainDoor_Inboard_','MainDoor_Strut_','TrunnionDoor_','UpperSideBrace_','LowerSideBrace_')]
        moving+=leg+leaves
        pairs.update(among(leaves)+join(leg,leaves))
        for n in leg:
            if not n.startswith(('Wheel_','Carcass_')):pairs.add((n,'Carcass_'+tag))
            if tag=='Nose' and n.startswith(('Flex_','Scissor','Wheel_','Stroke_')):
                pairs.update(join([n],[g,'NoseSlider']))
            if n.startswith('Flex_'):
                for k in leg:
                    if k.startswith(('Scissor','Stroke_','LandingGear_')) or k.startswith('Flex_') and int(k[-2:])>int(n[-2:])+1:pairs.add((n,k))
        top='ScissorTop_'+tag;foot='ScissorFoot_'+tag
        pairs.update(among([top,foot,st])+join([top,foot,st],['NoseRam','NoseStage'] if tag=='Nose' else [g]))
    pairs.update(join(moving,fixed))
    pairs=sorted(pairs)
    names=sorted(set(moving+fixed))
    assert len(names)==len(moving+fixed)
    ids={n:i for i,n in enumerate(names)}
    pi,pj=np.array([(ids[n],ids[k]) for n,k in pairs]).T
    def box(n):
        p,d,_=a.geo[n]
        v=np.concatenate([p,p+d])
        lo,hi=v.min(0),v.max(0)
        return (.5*(hi+lo),.5*(hi-lo))
    middle,extent=np.array([box(n) for n in names]).transpose(1,0,2)
    rest=[a.rest[a.driver[k]] for k in names]
    step=.25 if quick else 1/60
    if index:frames=grid(0,16,.2 if quick else 1/120)
    else:
        frames=[0,11.5,12.5,14.9,15,15.38,15.67,16.06,16.48,16.88,17.,17.5,18.,18.5,18.6,18.75,18.8,18.85,18.97,19.01,19.34,19.8,20.17,20.59,21.,40.3,40.59,40.84,41.69,57.67,59.4,71.7,73.56,64.,75.,118.]
        if not quick:frames+=grid(0,118,step)
        for t,u in [(18.5,19.2),(35.8,36.5),(81.5,82.2),(90.85,92.24)]:frames+=grid(t,u,.08 if quick else .005)
    last=None
    for t in sorted(set(frames)):
        mat=a.pose(t,moving+dynamic,index)
        m=np.array([mat.get(a.driver[k],r) for k,r in zip(names,rest)])
        key=(m.tobytes(),*(mat.get((n,'weights'),0.) for n in ('Carcass_Nose','Carcass_Main_L','Carcass_Main_R')))
        if key==last:continue
        last=key
        center=np.einsum('ijk,ik->ij',m[:,:3,:3],middle)+m[:,:3,3]
        radius=np.einsum('ijk,ik->ij',abs(m[:,:3,:3]),extent)
        mask=(np.abs(center[pi]-center[pj])<=(radius[pi]+radius[pj])+1e-6).all(1)
        yield t,mat,[pairs[i] for i in np.flatnonzero(mask)]

def equipment(a):
    g = File(GAUGES)
    for i in range(1, 8):
        name = "Gauge_" + str(i)
        station = "Station_" + str(i)
        assert name not in a.ob.nodes
        src = g.doc["meshes"][g.nodes[name]["mesh"]]
        faces = np.concatenate([g.arr(p["attributes"]["POSITION"])[g.arr(p["indices"]).reshape(-1,3)]
                                for p in src["primitives"]]).astype(float)
        v, f = unique(faces)
        a.geo[name] = (v, np.zeros_like(v), f.tolist())
        a.driver[name] = station
        a.mat[name] = np.zeros(len(f), np.int32)
        assert apply(v, a.rest[station])[:, 1].min() > 0


def poses(a,quick):
    gauges=['Gauge_'+str(i) for i in range(1,8)]
    equipment(a)
    body=[k for k in a.geo if k not in gauges]
    yield 'installed',{},join(gauges,body)+among(gauges)
    dims={}
    for k in a.geo:
        p,d,f=a.geo[k]
        allv=np.vstack([p,p+d])
        dims[k]=((allv.max(0)+allv.min(0))*.5,np.ptp(allv,axis=0)*.5)
    def box(n,moves):
        t=moves.get(a.driver[n],a.rest[a.driver[n]])
        return apply(dims[n][0],t),abs(t[:3,:3])@dims[n][1]
    fg={k:box(k,{}) for k in gauges}
    def near(moves,names):
        result=[]
        for n in names:
            c,r=box(n,moves)
            for g,(p,b) in fg.items():
                if np.all(abs(c-p)<r+b+1.e-6):result.append((g,n))
        return result
    for n in body:
        if not n.startswith(('Aileron_','TrailingEdgeFlap_','LeadingEdgeFlap_','SpeedBrake_','Light_Landing_')):continue
        low,high=a.law[n]['travel']
        for angle in grid(low,high,4. if quick else .25):
            change={n:a.turn(n,angle)}
            yield [n,angle],change,near(change,[n])
    mov=[n for n in body if n.startswith(('Carcass_','Wheel_','Stroke_','Scissor','Flex_','LandingGear_','MainDoor_',
        'NoseDoor_','NoseRam','NoseStage','TrunnionDoor_','NoseSlider','SideBrace','LowerSide','UpperSide',
        'Fittings_Hook','Hook_','Starter_leaf','BrakeJack','BrakeRod','Purge_','J85_Feather_','PetalJack_','PetalRod_'))]
    for i in (0,1):
        for t in (grid(15,22,.25 if quick else 1/60)+grid(41,46,.25 if quick else .025)+
                  grid(88,97,.25 if quick else 1/60) if i==0 else grid(0,16,.33 if quick else 1/60)):
            changes=a.pose(t,mov,i)
            yield [i,t],changes,near(changes,mov)

def main(args):
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--quick", action="store_true")
    p.add_argument("--installed", action="store_true")
    p.add_argument("--levels", default="0123")
    p.add_argument("--groups", default="aux controls cabin rotors exhaust chute brake gear taxi service mount")
    args = p.parse_args(args)
    from gauges import check_inputs
    check_inputs()
    if CLIP.suffix == ".gz":
        import testdata
        clips = testdata.clips()[:2]
    else:
        clip = File(CLIP)
        clips = [tracks(clip, i) for i in (0, 1)]
        del clip
    for level in args.levels:
        a = Ship(int(level), clips, TASK if args.installed else STAGE)
        out = WORK / "checks" / a.sha[:12]
        out.mkdir(parents=True, exist_ok=True)
        print(a.file.name, a.sha, flush=True)
        for group in args.groups.split():
            gen = poses if group == "mount" else globals()[group]
            a.compare(group, gen(a, args.quick))
            dump(out/(group+("_quick" if args.quick else "")+".json"),
                 dict(sha256=a.sha, file=a.file.name, quick=args.quick, **a.logs[group]))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--")+1:])
