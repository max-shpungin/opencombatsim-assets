# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Measure the actual shipped triangles through the legal joint and clip sweeps.

Inside Blender for its native BVH. Ranges only identify source parts. Skin
assignments, weights, vertices, bind matrices and hierarchy come from the glb.
All values right, up, aft in metres unless explicitly marked.
"""
import sys,math,bisect,itertools
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from data49 import *
from mathutils import Quaternion,Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(src.parent/'v8'))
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
def to_world(ob,pose={}):
    r={}
    def at(k):
        if k not in r:
            m=tr(ob.nodes[k],pose)
            r[k]=at(ob.parents[k])@m if k in ob.parents else m
        return r[k]
    for k in ob.nodes:at(k)
    return r
def extract(ob):
    g={}
    mats={}
    bones={}
    for name,m in ob.mesh.items():
        n=ob.nodes[name]
        if 'skin' in n:
            sk=ob.d['skins'][n['skin']]
            jj=[ob.d['nodes'][i]['name'] for i in sk['joints']]
            bind=ob.arr(sk['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1).astype('d')
        for p in m['primitives']:
            attr=p['attributes']
            fp=ob.arr(p['indices']).reshape(-1,3).astype(int)
            x=ob.arr(attr['POSITION']).astype('d')
            delta=ob.arr(p['targets'][0]['POSITION']).astype('d') if p.get('targets') else np.zeros_like(x)
            if 'skin' in n:
                joints=ob.arr(attr['JOINTS_0'])[:,0]
                w=ob.arr(attr['WEIGHTS_0'])
                assert (w[:,0]==255).all() and not w[:,1:].any() and not delta.any()
            ranges=p.get('extras',{}).get('rigidRanges')
            if not ranges:
                k=list(ob.nodes).index(name)
                ranges=[[k,p['material'],len(fp),k]]
            offset=0
            for i,mat,ntri,j in ranges:
                orig=ob.d['nodes'][i]['name'];node=ob.d['nodes'][j]['name']
                q=fp[offset:offset+ntri];offset+=ntri
                assert not orig in bones or bones[orig]==node
                bones[orig]=node
                if 'skin' in n:
                    which=int(joints[q[0,0]])
                    assert jj[which]==node and (joints[q]==which).all()
                    xyz=apply(x[q],bind[which])
                else:
                    assert node==name or name=='Shell_fixed'
                    xyz=x[q]
                g.setdefault(orig,[]).append(np.concatenate([xyz,delta[q]],axis=2))
                mats.setdefault(orig,[]).extend([mat]*len(q))
            assert offset==len(fp)
    return {n:np.vstack(p) for n,p in g.items()},{n:np.array(v) for n,v in mats.items()},bones
def tracks(reader,i=0):
    anim=reader.d['animations'][i];out={}
    for ch in anim['channels']:
        s=anim['samplers'][ch['sampler']]
        target=ch['target']
        key=(reader.d['nodes'][target['node']]['name'],target['path'])
        assert s.get('interpolation','LINEAR')=='LINEAR'
        out[key]=reader.arr(s['input']).ravel().tolist(),reader.arr(s['output']).tolist()
    return out
def tree(p,f):
    return BVHTree.FromPolygons(p.tolist(),f,all_triangles=True)
class Ship:
    def __init__(self,master=False):
        self.source=master
        self.file=files[0] if master else scratch/'runtime'/'f5e_exterior_lod0.glb'
        self.sha=digest(self.file);self.ob=Read(self.file)
        self.clips=[tracks(Read(k)) for k in files[1:]] if master else [tracks(Read(scratch/'F-5E-1986-IHQ-LOD0-Inspection.glb'),i) for i in (0,1)]
        self.rest=to_world(self.ob)
        if master=='local':
            self.sha='local'
            obj={};mats={};self.driver={}
            for f in (scratch/'formed').glob('*.npz'):
                g=np.load(f);n=f.stem
                r=g['r']
                if not len(r):continue
                obj[n]=np.concatenate([r[:,:,:3],r[:,:,12:15] if r.shape[-1]>12 else np.zeros_like(r[:,:,:3])],axis=2)
                mats[n]=g['m'];self.driver[n]=n
        else:
            obj,mats,self.driver=extract(self.ob)
        self.geo={};self.mat=mats;self.rows=obj;self.base={}
        for n,r in obj.items():
            a,f=uniquep(r)
            self.geo[n]=a[:,:3],a[:,3:6],f.tolist()
        self.law={n:json.loads(a['extras']['ocs_motion']) for n,a in self.ob.nodes.items() if 'ocs_motion' in a.get('extras',{})}
        self.logs={}
    def keyframe(self,t,index=0,select=None):
        pose={}
        for k,(tt,v) in self.clips[index].items():
            if select is None or k[0] in select:pose[k]=interpolate(tt,v,t,k[1]=='rotation')
        return pose
    def pose(self,t,select,index=0):
        parents={self.driver[k] for k in select}
        for k in list(parents):
            while k in self.ob.parents:
                k=self.ob.parents[k];parents.add(k)
        parents.discard('F5E_1986')
        pose=self.keyframe(t,index,parents)
        out={}
        def rec(k):
            if k not in parents:return self.rest[k]
            if k not in out:
                m=tr(self.ob.nodes[k],pose)
                out[k]=rec(self.ob.parents[k])@m if k in self.ob.parents else m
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
                    if self.sha=='local':
                        item['i']=sorted(set(ix.tolist()))[:60];item['j']=sorted(set(iy.tolist()))[:60]
                    item.update(peak=len(result),at=stamp,box_mm=(np.stack([pts.min(0),pts.max(0)])*1000).round(2).tolist(),
                                surfaces=[sorted(set(self.mat[n][ix].tolist())),sorted(set(self.mat[k][iy].tolist()))])
        self.logs[group]=dict(pairs=count,states=states,contacts=hits,tested=sorted(unique))
        print(group,count,'pairs',len(hits),'contact sets',[(k,v['samples'],v['peak']) for k,v in hits.items()][:20],flush=True)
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
        leg=[n for n in a.geo if n==g or a.ob.parents.get(n) in parents]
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
def main(args):
    quick='brief' in args;master='master' in args
    a=Ship('local' if 'local' in args else master)
    groups=[n for n in args if n not in ('brief','master','local')] or ['aux','controls','cabin','rotors','exhaust','chute','brake','gear','taxi','service']
    dest=scratch/'checks'/a.sha[:12];dest.mkdir(exist_ok=True,parents=True)
    for name in groups:
        a.compare(name,globals()[name](a,quick))
        dump(dest/(name+('_brief' if quick else '')+'.json'),dict(file=a.file.name,sha256=a.sha,quick=quick,**a.logs[name]))
if __name__=='__main__':main(sys.argv[sys.argv.index('--')+1:])
