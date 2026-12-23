# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Owner's rear-bay reference studies of the same exterior-visible F-5E."""
import math
from pathlib import Path

EYE=(0.,1.6905,2.178)


def rear_views():
    out={}
    def view(name,eye,aim,angle,t,hide=False):
        x,y,z=[b-a for a,b in zip(eye,aim)]
        out[name]=dict(eye_rfu_mm=[v*1000 for v in eye],aim_rfu_m=aim,range_m=math.hypot(x,y,z),
               pitch=math.degrees(math.atan2(z,math.hypot(x,y))),yaw=math.degrees(math.atan2(x,y)),
               hfov=angle,t=t,rig='hangar',light=1.66,air=False,hide_seat=hide,aperture=0.,fill=0.)
    for lab,t in [('down',0.),('mid',1.2),('up',2.6)]:
        for sign,side in ((-1,'L'),(1,'R')):
            target=(.274*sign,1.113,2.124)
            view('eye_'+side+'_'+lab,EYE,target,84,t)
            view('lean_'+side+'_'+lab,(sign*.124,1.6905,2.24),target,77,t)
            view('tray_'+side+'_'+lab,(sign*.034,1.815,2.29),(.199*sign,1.126,2.153),48,t,True)
        view('rear_'+lab,(0.,1.905,2.198),(0.,1.144,2.131),67,t)
        view('reveal_'+lab,(0.,1.905,2.198),(0.,1.144,2.131),67,t,True)
        view('shelf_'+lab,(0.,2.015,2.385),(0.,1.208,2.025),64,t,True)
        view('reverse_'+lab,EYE,(0.,1.127,2.137),88,t,True)
    return out


def collect(job):
    from records import load,Job,OWNER,OUT,MATCH,matches,place,dump,digest,PARK,MOVE
    from reader import unpack
    from inventory import array
    from PIL import Image,ImageChops,ImageStat
    import json
    import numpy as np
    audit=load(OUT/'audit.json')
    run=Job(job,'v8',audit)
    assert run.data['aircraft_only'] and run.data['sha256']==audit['parked']
    assert run.data['motion']==audit['motion']
    path=OWNER/'Single-seat'
    cameras={}
    for k,view in rear_views().items():
        camera=run.frames[k]
        assert matches(dict(view,size=[1920,1080]),camera,MATCH+('t','hide_seat','aperture','fill'))
        src=run.png(k)
        place(src,path/(k+'.png'))
        cameras[k]=dict(camera=camera,sha256=digest(src))
    for state in ('down','mid','up'):
        a,b='rear_'+state,'reveal_'+state
        assert matches(run.frames[a],run.frames[b],MATCH+('t',))
        with Image.open(run.png(a)) as one,Image.open(run.png(b)) as two:
            diff=ImageChops.difference(one.convert('RGB'),two.convert('RGB'))
            assert max(ImageStat.Stat(diff).mean)>3.
    doc,bin=unpack(OUT/PARK)
    parent={j:p['name'] for p in doc['nodes'] for j in p.get('children',[])}
    from reader import Clip
    clip=Clip(OUT/MOVE)
    items={}
    for i,o in enumerate(doc['nodes']):
        name=o['name']
        if not name.startswith(('StationView_','AftDeck','Canopy','Glazing','SillSeal_','Stay_','Piston_',
                'Deck_Link_','Hood_Link_','PilotSocket_','DesignEye_','PressureBay','EjectionSeat_Front',
                'OpticalSight_','Glareshield_','Shell_Front')):continue
        x,z,ny=o.get('translation',(0.,0.,0.))
        row=dict(parent=parent[i],local_rfu_m=[x,-ny,z],
                channels=sorted(k for n,k in clip.channels if n==name))
        if 'mesh' in o:
            ps=doc['meshes'][o['mesh']]['primitives']
            row['triangles']=sum(doc['accessors'][p['indices']]['count']//3 for p in ps)
            if name=='AftDeck':
                xyz=np.vstack([array(doc,bin,p['attributes']['POSITION']) for p in ps])
                rfu=xyz[:,[0,2,1]]*[1.,-1.,1.]
                row['rfu_min_m']=rfu.min(0).tolist()
                row['rfu_max_m']=rfu.max(0).tolist()
        if name=='Canopy':row['ocs_motion_gltf']=json.loads(o['extras']['ocs_motion'])
        items[name]=row
    assert np.allclose(items['DesignEye_0']['local_rfu_m'],EYE,atol=1e-6)
    assert items['AftDeck']['parent']=='TigerII'
    assert items['AftDeck']['triangles']==14439
    record=dict(source=run.data['sha256'],motion=run.data['motion'],engine=run.data['engine'],
                job=job,units='Right, forward, up in metres unless specified. Local positions are relative to the named parent.',
                hidden_when_requested='EjectionSeat_Front and children, for rear structure visibility only',
                parts=items,views=cameras)
    dump(path/'study.json',record)
    print('SINGLE SEAT',len(items),'nodes,',len(cameras),'views')
    return path


def installed_modules(folder):
    """Read the five earlier exports at their own origins. No geometry import."""
    from records import digest,dump,load,OUT,MOVE
    from reader import unpack,Clip,HERE
    inputs={'P-08':'p08_f5e_front_main_panel_sight/f5e_front_main_panel.glb',
            'P-09':'p09_f5e_front_consoles_vertical_pedestal/f5e_front_consoles_pedestal.glb',
            'P-10a':'p10a_f5e_tub_canopy_pedals/f5e_tub_canopy_pedals.glb',
            'P-10b':'p10b_f5e_b8_flight_stick_boot/f5e_b8_stick.glb',
            'P-10c':'p10c_f5e_improved_ejection_seat/f5e_ejection_seat.glb'}
    files={}
    seen=set()
    for task,part in inputs.items():
        path=HERE.parents[1]/part
        doc,_=unpack(path)
        nodes=doc['nodes']
        ids=[n['extras']['ocs_control_id'] for n in nodes if 'ocs_control_id' in n.get('extras',{})]
        assert not set(ids)&seen and len(ids)==len(set(ids))
        seen.update(ids)
        files[task]=dict(source='prototypes/'+part,sha256=digest(path),nodes=len(nodes),controls=len(ids))
        if task=='P-10a':
            root,=[nodes[i] for i in doc['scenes'][doc['scene']]['nodes']]
            assert root['name']=='Shell_Front' and not set(root)&{'translation','rotation','matrix','scale'}
            lid,=[nodes[i] for i in root['children'] if nodes[i]['name']=='Clamshell_Front']
            control=lid['extras']
            assert control['ocs_control_id']=='front_canopy_clamshell' and control['ocs_range_deg']==38.
            x,z,ny=lid['translation']
            closed=[a+b for a,b in zip(EYE,[x,-ny,z])]
    assert len(seen)==208
    record=load(folder/'study.json')
    canopy=record['parts']['Canopy']
    assert math.dist(closed,canopy['local_rfu_m'])<.000001
    assert canopy['ocs_motion_gltf']['travel']==[0,38]
    clip=Clip(OUT/MOVE)
    poses={}
    for t in (0.,.3,.6,.9,1.2,1.5,1.8,2.1,2.6,3.15,3.6,4.2,4.92,5.):
        pose=clip.pose(t)
        x,z,ny=pose['Canopy','translation']
        q=pose['Canopy','rotation']
        assert abs(q[1])+abs(q[2])<1.e-5
        poses[str(t)]=dict(angle_deg=math.degrees(2*math.atan2(q[0],q[3])),rfu_m=[x,-ny,z],
                            displacement_mm=[round(1000*(a-b),4) for a,b in zip((x,-ny,z),closed)])
    assert math.isclose(poses['2.6']['angle_deg'],38.,abs_tol=.0001)
    assert poses['0.0']==poses['5.0']
    dump(folder/'modules.json',dict(modules=files,distinct_control_ids=len(seen),p10a_control=control,
         basis='metres, right forward up, P-10a origin placed at v8 design eye',
         p10a_installed_origin=closed,v8_clip=record['motion'],v8_poses_by_time_s=poses,
         scope='The clamshell control origin is compared here. Fit of the detailed cockpit has not been tested.'))
    print('Earlier modules',len(inputs),'distinct IDs',len(seen),'raised origin offset mm',poses['2.6']['displacement_mm'])


def study(code):
    from plates import board
    folder=collect(code)
    installed_modules(folder)
    def sheet(name,title,rows,cols=2):
        board(folder/(name+'.png'),title,'SINGLE-SEAT REFERENCE',
              [(folder/(key+'.png'),label,mark) for key,label,mark in rows],
              cols=cols,tag='EXTERIOR GEOMETRY     /     UE 5.9',width=899 if cols==2 else 764)
    sheet('Aft-bay','Shelf and rear pressure wall',[
        ('rear_up','Raised hood, seat in place','Installed'),
        ('reveal_up','Same angle, pressure wall and shelf','Seat hidden'),
        ('tray_L_up','Port connections and lower support','Seat hidden'),
        ('tray_R_up','Starboard connections and lower support','Seat hidden'),
        ('shelf_down','Looking down the shelf, hood seated','Seat hidden'),
        ('shelf_up','Looking down the shelf, hood raised','Seat hidden')])
    sheet('Shoulders','Rearward views with the seat installed',[
        ('eye_L_down','Port, hood seated','Design eye'),
        ('eye_R_down','Starboard, hood seated','Design eye'),
        ('lean_L_down','Port, 124 mm left and 62 mm up','Offset eye'),
        ('lean_R_down','Starboard, 124 mm right and 62 mm up','Offset eye'),
        ('lean_L_up','Port, hood raised','Offset eye'),
        ('lean_R_up','Starboard, hood raised','Offset eye')])
    rows=[]
    for prefix,label in [('reverse','Rear wall'),('tray_L','Port pivot'),('tray_R','Starboard pivot')]:
        for state,t in [('down','0.00'),('mid','1.20'),('up','2.60')]:
            rows.append((prefix+'_'+state,label+'   /   Seat hidden',t+' s'))
    sheet('Lift','Hood linkage through the lift',rows,3)


if __name__=='__main__':
    import sys
    study(sys.argv[1])
