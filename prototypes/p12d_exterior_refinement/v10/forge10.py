# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Rebuild from the versioned Blender sources and preserve the accepted tracks verbatim."""
import sys,shutil,subprocess
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths10 import *
preflight()
args=sys.argv[sys.argv.index('--')+1:]
tag,stage=args[:2]
assert stage in ('port','pair','test','complete')
dest=work(tag)
assert not dest.exists(),dest
dest.mkdir(exist_ok=True,parents=True)
import build as upstream
import reader
upstream.OUT=dest
folder=dest/'aircraft-source'
maps=folder/'maps'
maps.mkdir(exist_ok=True,parents=True)
if 'localplates' in args:
    for f in (work('masterE')/'aircraft-source/maps').iterdir():
        if not f.name.startswith('Cold_'):shutil.copy2(f,maps/f.name)
elif 'fresh' in args:
    subprocess.run(['python','-B',str(HERE/'base10.py'),str(maps)],check=True)
else:
    for p in ((BASE/'_renders/aircraft-source/maps') if stage in ('pair','port') else OUT/'blank').iterdir():
        shutil.copy2(p,maps/p.name)
assert len([p for p in maps.glob('*') if not p.name.startswith('Cold_')])==(19 if 'localplates' in args else 11)
if stage in ('port','pair'):
    for f in (HERE.parent/'v9/_renders/v9A/aircraft-source/maps').glob('*'):
        if not f.name.startswith('Cold_'): shutil.copy2(f,maps/f.name)
elif 'localplates' not in args:
    subprocess.run(['python','-B',str(HERE/'skin10.py'),str(maps),stage],check=True)
sys.argv.append('--reuse-maps')
import trunks10 as trunks
import trunks as prior
old=prior.inlet

upstream.induction.inlet=lambda model,side:(trunks.inlet if side<0 or stage!='port' else old)(model,side)
def leading_return(wing,sign,label):
    # Thin the forward cuff to a knife edge against the receiver. Keep
    # the neutral rib and the fixed flap root out of this transition.
    old=upstream.wg.height
    ease=upstream.hull.ease
    if sign<0 or stage!='port':
        upstream.wg.height=lambda x,d:old(x,d)*(.22+.78*ease(6.41,7.43,d))
    source=wing.cowl[sign]
    class Seat:
        def ray_cast(self,origin,direction):
            p,*info=source.ray_cast(origin,direction)
            # Keep the concealed landing inside the contiguous .870 rib.
            # The lip now sweeps outboard of that rib at the forward return.
            if p is not None and abs(p.x)>.868:p.x=sign*.868
            return (p,*info)
    if sign<0 or stage!='port':wing.cowl[sign]=Seat()
    try:return make_wing(wing,sign,label)
    finally:upstream.wg.height=old;wing.cowl[sign]=source
make_wing=upstream.wg.wing
upstream.wg.wing=leading_return
if stage!='port':
    import brakes10,chute10,bank10
    upstream.hardware.brake=brakes10.brake
    upstream.decelerator.chute=chute10.chute
    upstream.auxiliary=bank10.auxiliary
if stage in ('port','pair','test','complete'):
    import fixed
    original=upstream.controls
    def finish(objs):
        original(objs)
        fixed.equipment(objs)
        if stage in ('test','complete'):
            from shop import kit,paint,pad,bolt,join,Vector
            paint('Sidewall paint',(.087,.105,.117),.47,.14)
            pan=kit('LinerLands')
            # A pair of removable liner sections on the 399 mm land,
            # below the existing clipped line. Leave consoles clear.
            for hand in (-1,1):
                def pt(x,y,z):return Vector((hand*x,y,z))
                for a,b in ((1.698,1.983),(1.988,2.205)):
                    mid=(a+b)/2
                    pad(pan,pt(.3983,mid,1.808),(.0022,b-a,.119),'Sidewall paint',.00045)
                    pad(pan,pt(.3967,mid,1.862),(.0015,b-a-.004,.0055),'Parkerizing',.00029)
                    for y in (a+.012,b-.012):
                        for z in (1.765,1.849):
                            bolt(pan,pt(.3972,y,z),pt(-1,0,0),.0039,'Parkerizing')
                    pad(pan,pt(.39665,a+.027,1.807),(.0018,.009,.100),'Tub',.00031)
                for y in (1.697,1.805,1.97,2.116,2.203):
                    bolt(pan,pt(.399,y,1.923),pt(-1,0,0),.0036,'Anodized')
                # A sleeved harness run leaves the left liner, with two
                # local saddles. Opposite liner carries one shorter scuff rail.
                from shop import cable
                if hand<0:
                    from shop import turn
                    turn(pan,pt(.3972,1.734,1.827),pt(-1,0,0),
                         [(-.0006,.013),(.0022,.013),(.0031,.011),(.0044,.0105),
                          (.0044,.0074),(.0053,.007)],20,
                         ['Parkerizing','Steel','Parkerizing','Seal','Anodized'],'Seal')
                    cable(pan,[pt(.394,1.733,1.827),pt(.386,1.746,1.827),
                            pt(.387,1.763,1.828),pt(.388,1.775,1.828),
                            pt(.389,1.973,1.828),pt(.39,2.102,1.815),pt(.396,2.116,1.761)],
                          .0047,'Loom',10,.021)
                    for y in (1.788,1.94):
                        pad(pan,pt(.39,y,1.828),(.014,.011,.016),'Parkerizing',.0016)
                        bolt(pan,pt(.383,y,1.828),pt(-1,0,0),.0035,'Steel')
                else:
                    pad(pan,pt(.395,1.860,1.776),(.0049,.17,.018),'Parkerizing',.00095)
                    for y in (1.785,1.934):
                        bolt(pan,pt(.3926,y,1.776),pt(-1,0,0),.0036,'Anodized')
            join(objs['PressureBay'],pan)
    upstream.controls=finish
if stage in ('test','complete'):
    # Use the original 1:1 wing plan on all faces. The unwalked
    # underside has its own layout, with no scaled shared copies.
    def finishes(objs):
        from shop import paint
        air=objs['Airframe'].data
        boot=air.materials.find('Boot')
        assert boot>=0
        air.materials.append(paint('Radome_Laminate',(.0114,.0127,.0161),.396,.021))
        for face in air.polygons:
            if face.material_index==boot and face.center.y>5.53:
                face.material_index=len(air.materials)-1
    upstream.identity.finishes=finishes
    # Preserve the printed artwork and its reading direction. The matched
    # spacing to the auxiliary bank leaves the adjacent service pair clear.
    project=upstream.identity.decal
    def register(m,hull,key,d,*args,**kwargs):
        if key in ('star','service'):d-=.286
        return project(m,hull,key,d,*args,**kwargs)
    upstream.identity.decal=register
    cast=upstream.lamps.tree
    def fixed_land(obj):
        data=cast(obj)
        if not obj.name.startswith('WingBox_'):return data
        class Tip:
            def ray_cast(self,origin,direction):
                assert abs(abs(origin.x)-3.723)<1.e-5
                return data.ray_cast(origin-upstream.lamps.Y*.076,direction)
        return Tip()
    upstream.lamps.tree=fixed_land
upstream.build()
if stage in ('port','pair','test','complete'):
    subprocess.run(['python','-B',str(HERE/'trim10.py'),tag,stage],check=True)
if stage in ('test','complete'):
    subprocess.run(['python','-B',str(HERE/'faces10.py'),tag],check=True)
import motion
motion.OUT=dest
motion.PARK=NEW[0]
doc,data=motion.parked(folder/'F5E.glb')
idx={n['name']:i for i,n in enumerate(doc['nodes'])}
assert len(idx)==len(doc['nodes'])
assert not any(k.startswith(('Gauge_','GroundSafety_','ServiceGauge_')) for k in idx)
for i in range(1,8):assert not ('mesh' in doc['nodes'][idx['Station_'+str(i)]])
for j in (1,2):
    src,blob=unpack(PUBLIC/OLD[j])
    d,payload=unpack(dest/NEW[0])
    payload=bytearray(payload)
    anim,=src['animations']
    anim['name']=anim['name'].replace('v9','v10')
    remap={}
    for channel in anim['channels']:
        c=channel['target']
        c['node']=idx[src['nodes'][c['node']]['name']]
    for s in anim['samplers']:
        for k in ('input','output'):
            a=s[k]
            if a not in remap:
                acc=src['accessors'][a].copy()
                v=src['bufferViews'][acc['bufferView']].copy()
                off=v.get('byteOffset',0)
                v['byteOffset']=len(payload)
                payload.extend(blob[off:off+v['byteLength']])
                payload.extend(bytes(-len(payload)%4))
                acc['bufferView']=len(d['bufferViews'])
                d['bufferViews'].append(v)
                remap[a]=len(d['accessors'])
                d['accessors'].append(acc)
            s[k]=remap[a]
    d['animations']=[anim]
    save(d,payload,dest/NEW[j])
dump(dest/'build.json',dict(stage=stage,tag=tag,nodes=len(idx),files={f:digest(dest/f) for f in NEW}))
print('Aircraft',tag,stage,len(idx),digest(dest/NEW[0]))
