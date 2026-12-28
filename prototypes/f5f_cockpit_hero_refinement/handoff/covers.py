# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors


"""Close inspection of the twelve lower console access doors, fixed hardware and code bank.

The aft two doors per side sit within 36 mm of the seat side members.
Take direct maintenance views with the local seat hidden from the lens.
Include an installed view from the footwell. No geometry is changed.
Keep these diagnostics separate from the complete installation index.
"""
from pathlib import Path
import hashlib,json,sys,math
P=Path(__file__).resolve().parent.parent
S=P/'_renders/pass2'
A=P/'evidence/fitting/hatches6'
sys.dont_write_bytecode=True
sys.path.insert(0,str(P))


from handoff import operating

KEYS=(
    'pressACQInstalled pressRockerInstalled otherGripInstalled stickKeyInstalled '
    'stickSideInstalled lowerLeverInstalled forwardGripInstalled antiGInstalled '
    'radioKeyInstalled selectInstalled gunsInstalled cabinInstalled '
    'handInstalled toggleInstalled')
RAKE='clasp panLine contact pan lumbar shellTop exit seatRail manifold hoses sleeve wire gasBlock paddles thrust ridge outerFoot cable'.split()
AGAIN=['tabsInstalled','lowerStudsInstalled','breakerFootInstalled','servicePortInstalled']
SIDE=(.42,.82,.39)


def aim(ue,rig,state,tag):
    # The conventional grazing key looks towards the rear of the cushion.
    # Use an opposing key to see the front seam and both sides of the belt.
    if tag in operating.STATES:
        key=rig.lights[2][0]
        state['fill']=(.74,-.42,.56)
        key.get_owner().set_actor_rotation(ue.MathLibrary.find_look_at_rotation(
            ue.Vector(*state['fill']),ue.Vector()),False)
        key.set_light_color(ue.LinearColor(1.,.986,.95,1.))
        key.set_specular_scale(1.)
        key.set_intensity(4.15)
        rig.lights[1][0].set_intensity(2.65)
    if tag!='sideFill':
        return
    key=rig.lights[2][0]
    key.get_owner().set_actor_rotation(ue.MathLibrary.find_look_at_rotation(
        ue.Vector(*SIDE),ue.Vector()),False)
    key.set_light_color(ue.LinearColor(1.,.986,.95,1.))
    key.set_specular_scale(1.)
    key.set_intensity(3.2)
    rig.lights[1][0].set_intensity(1.95)
    state['inspection_fill']={'source':SIDE,'intensity':3.2,'specular_scale':1.,
                              'direction':'Forward, right, up','casts_shadows':False}


def poses(seat=0):
    views={}
    for name,sign in (('port',-1),('starboard',1)):
        for part,y,z in [('Aft',-78,-714),('Middle',155,-724),('Forward',392,-748)]:
            # FOV is through the standard 16 by 9 render gate. The
            # 4 by 3 still uses its central portion at the same scale.
            views[name+part]=((sign*75,y,z),(sign*286,y,z),82)
        views[name+'Installed']=((sign*128,500,-592),(sign*286,358,-767),77)
    views.update(
        lowerStudsInstalled=((0,405,-648),(0,610,-697),57),
        foldedLInstalled=((-185,465,-656),(-71,607,-700),48),
        foldedRInstalled=((185,465,-656),(71,607,-700),48),
        forwardCrownInstalled=((126,418,-39),(183,566,124),47),
        aftFlangeInstalled=(((142,-543,-5),(295,-795,9),52) if seat else
                           ((142,-309,63),(331,-592,-30),55)),
        foldInstalled=(((228,-551,-107),(327,-778,-51),44) if seat else
                       ((202,-205,39),(331,-586,-85),43)),
        plateEndsInstalled=((0,435,-472),(0,658,-522),76),
        plateLInstalled=((-133,430,-590),(-95,658,-522),34),
        plateRInstalled=((133,430,-590),(95,658,-522),34),
        # Look aft from the standard left lean towards the inboard
        # side of the hose. The two high braces need a line of sight
        # outside the top of the instructor's low junction box.
        servicePortInstalled=((-95,102,-45),(-215,-155,-324),41),
        braceLeftInstalled=(((-220,893,-209),(-280,1009,-253),55) if seat else
                            ((-306,911,-340),(-211,1058,-264),68)),
        braceRightInstalled=(((220,893,-209),(280,1009,-253),55) if seat else
                             ((306,911,-340),(211,1058,-264),68)),
        breakerFootInstalled=((334,-238,-326),(423,-305,-465),42),
        tabsInstalled=((-154,172,-428),(-289,155,-510),40),
        testInstalled=((239,391,-380),(407,360,-486),38),
        sideBoxInstalled=((-235,220,-316),(-421,330,-450),44),
        lugInstalled=((-425,411,-263),(-430,318,-451),24) if not seat else
                       ((-399,434,-265),(-402,318,-457),31),
        slotEndInstalled=((-398,373,-262),(-424,319,-452),38) if not seat else
                           ((-409,246,-264),(-404,315,-448),35),
        boxBoltInstalled=(((-379,310,-223),(-432,428,-449),51) if seat else
                          ((-389,310,-210),(-431,396,-454),75)),
        gearInstalled=(((-252,482,-361),(-244,690,-360),38) if seat else
                       ((-286,482,-290),(-278,692,-289),38)),
        faceInstalled=((355,401,-416),(355,448,-578),81),
        outboardInstalled=((201,349,-220),(355,450,-570),39))
    import witness
    same=witness.poses(seat,False,'bench')
    views.update({k+'Installed':same[k] for k in RAKE})
    views.update(
        portLoopInstalled=((-2,139,-62),(-193,-100,-184),44),
        piercerInstalled=((242,-250,147),(50,-217,111),38),
        portWarningInstalled=((-339,-215,-113),(-156,-212,-106),64),
        gasReturnInstalled=((-270,-322,-342),(-202,-222,-268),65),
        panReturnInstalled=((256,228,-519),(144,142,-630),75),
        seatSwitchInstalled=((104,355,-540),(224,269,-635),48),
        lowerStarInstalled=((118,538,-822),(125,162,-775),68),
        lowerPortInstalled=((-158,468,-798),(-160,-5,-775),73),
        lapPortInstalled=((-156,196,-679),(-31,99,-730),41),
        lapStarInstalled=((156,166,-698),(31,94,-728),42),
        shoeInstalled=((88,460,-647),(237,365,-722),57),
        shoeLeftInstalled=((-88,460,-647),(-237,365,-722),57),
        lineEndInstalled=((-17,118,-559),(144,153,-625),45),
        starGripInstalled=((116,352,-368),(220,168,-656),46),
        chuteInstalled=((-168,306,-163),(-263 if seat else -301,663,-214),35),
        radarInstalled=((-55,269,-249),(111,660,-301) if seat else (16,634,-320),43))
    views['hoodOnInstalled']=views['radarInstalled']
    views.update(
        pressACQInstalled=same['acq'],
        pressRockerInstalled=same['rockers'],
        otherGripInstalled=((-426,317,-283),(-381,387,-385),40),
        stickKeyInstalled=((-157,107,-411),(0,284,-517),55),
        stickSideInstalled=((-146,386,-498),(-2,286,-542),68),
        lowerLeverInstalled=((-204,370,-690),(0,296,-614),40),
        forwardGripInstalled=((-212,235,-381),(-320,360,-389),35),
        antiGInstalled=((-198,56,-365),(-355,-16 if seat else -83,-508),45),
        radioKeyInstalled=((-166,461,-526),(-20,651,-531),43),
        selectInstalled=(((-230,415,-266),(-127,679,-430),39) if seat else
                         ((-219,487,-417),(-106,674,-456),40)),
        gunsInstalled=((-145,490,-306),(-248 if seat else -259,678,-414),46),
        cabinInstalled=(((2,478,-292),(-194,678,-419),40) if seat else
                        ((20,478,-292),(118,678,-422),43)),
        handInstalled=((116,194,-690),(0,111,-723),46),
        toggleInstalled=(((-166,461,-526),(-20,658,-490),45) if seat else
                         ((252,408,80),(169,545,74),29)))
    return views


def plan():
    # Opaque contact coverage for the new pedestal and rail hardware.
    # Keep all counter, switch, and lamp checks in their installed views.
    side=[k+'Installed' for k in RAKE]
    return dict(bench=' '.join(k for k in poses() if k not in side and k not in KEYS.split()),
                firstStop='faceInstalled outboardInstalled gearInstalled lugInstalled slotEndInstalled',
                centerStroke='faceInstalled outboardInstalled',
                lastStop='faceInstalled outboardInstalled gearInstalled lugInstalled slotEndInstalled',
                sideFill=' '.join(side+AGAIN),released=KEYS,pushed=KEYS)


def test_iff(state,tag):
    # Exercise three bench registrations through the existing control
    # binder and instrument curves. Only the pilot carries the code bank.
    if tag in operating.STATES:
        state['controls']['compass_light_sw']=operating.STATES[tag]
        return
    if tag in ('bench','sideFill'):
        return
    setting,code={'firstStop':(0.,'123000'),'centerStroke':(.5,'444444'),
                  'lastStop':(1.,'076541')}[tag]
    for key in ('flap_lever','rear_flap_lever'):
        state['controls'][key]=setting
    for k in ('c','ident','m1','m2','m3','mode_4','mon','test'):
        state['controls']['iff_'+k+'_sw']=setting
    for i,x in enumerate(code,1):
        state['controls']['iff_digit_wheel_'+str(i)]=round(int(x)/7,3)
        state['values']['iff_digit_'+str(i)]=int(x)
    if tag=='lastStop':
        state['lamps']=sorted(set(state['lamps'])|{'iff_test_lamp','iff_reply_lamp'})
    state['test_reg']=code


def omit(seat,pose):
    if pose.endswith('Installed'):
        return []
    return [x+('Rear' if seat else 'Front')
            for x in ('EjectionSeat_','EjectionSeat_braces_','seat_adjust_')]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def fasteners(model):
    import numpy as np
    from rail_support import COVERS,DRIVE
    stats={}
    for name in ('Front','Rear'):
        v,n,t,f=model.unpack(('CockpitTub_'+name,'E3_shell_Paint_PBR'))
        poles=np.where((abs(abs(v[:,0])-285.655)<.001)&(np.linalg.norm(t-DRIVE,axis=1)<.001))[0]
        assert len(poles)==24
        for side in (-1,1):
            for y,z,h in COVERS:
                for up in (-1,1):
                    for fore in (-1,1):
                        centre=np.r_[side*285.655,y+up*(h*.5-17.5),z+fore*70.]
                        i,=poles[np.linalg.norm(v[poles]-centre,axis=1)<.001]
                        assert n[i,0]*side<-.99
                        fan=f[(f==i).any(1)]
                        assert len(fan)==8
                        face=v[fan]
                        normals=np.cross(face[:,1]-face[:,0],face[:,2]-face[:,0])
                        assert np.all(normals[:,0]*side<0)
                        ring=np.unique(fan)
                        ring=ring[ring!=i]
                        assert len(ring)==8 and np.max(abs(v[ring,0]*side-285.875))<.001
                        assert np.max(abs(np.linalg.norm(v[ring,1:]-v[i,1:],axis=1)-3.6))<.001
        stats[name]=dict(heads=len(poles),rim_vertices=8,inset_mm=17.5)
    return stats


def concealed(model,frames):
    # Keep this independent of the cut selector. Reuse the reference
    # triangle handles and depth tester, with the *recorded* camera poses.
    import visibility as vis, numpy as np
    report,source=vis.source()
    jobs=[]
    for group,part in zip(vis.backs.GROUPS,report['groups'],strict=True):
        final=vis.backs.shell(model,group)
        keys=[]
        cells=[]
        for k,pairs in part['accepted'].items():
            before=source[k][0]
            after=final[k][0]
            eligible={i for i,_ in pairs}
            j=0
            for i,tri in enumerate(before):
                if j<len(after) and np.max(np.abs(tri-after[j]))<=.00015:
                    j+=1
                else:
                    assert i in eligible
                    keys.append((k,i))
                    cells.append(tri)
            assert len(after)==j
        views=[]
        names=[]
        for key,p in frames.items():
            if any(x in group for x in p['service_hidden']):
                continue
            eye=np.asarray(p['eye_rfu_mm'])[[0,2,1]]*[1,1,-1]
            yaw,pitch,fov=np.deg2rad([p['yaw'],p['pitch'],p['hfov']])
            w,h=p['size']
            right=np.r_[np.cos(yaw),0,np.sin(yaw)]
            look=np.r_[np.sin(yaw)*np.cos(pitch),np.sin(pitch),-np.cos(yaw)*np.cos(pitch)]
            views.append(np.r_[eye,right,np.cross(look,right),look,.5*w/np.tan(.5*fov),w,h])
            names.append(key)
        retained=np.vstack([block[0] for block in final.values()])
        seen=vis.sweep(np.asarray(views),retained,np.asarray(cells))
        jobs.append(dict(body=group[0],views=len(views),tested=len(keys),
                         exposed=[[keys[i],names[j]] for i,j in seen]))
    print(jobs)
    return dict(source=report['digest'],jobs=jobs)


def image_path(directory,file):
    return (A if file.startswith('covers4_') else directory)/(file+'.png')


def verify(data,idx,directory):
    from check_pass3 import Export
    active=S/'study.glb' if directory==S else P/'f5f_2seat.glb'
    assert sha(active)==idx['candidate_sha256']
    new=Export(active.read_bytes(),read_art=False)
    datum=read(A/'datum.json')
    original=data['covers4']
    assert datum['model']==original['model']==idx['comparison_source_sha256']
    assert datum['images']==original['images']
    assert datum['editor']==original['import_sha256']
    recorded=json.dumps(original['capture'],indent=2)
    assert datum['capture'] in {hashlib.sha256(recorded.replace('\n',nl).encode()).hexdigest()
                                for nl in ('\r\n','\n')}
    assert data['concealed']['source']==idx['supports']['contact_source']
    assert sum(job['tested'] for job in data['concealed']['jobs'])==sum(idx['supports']['parts'].values())
    assert not any(job['exposed'] for job in data['concealed']['jobs'])
    assert sum(s['heads'] for s in data['screws'].values())==48
    for name,model in [('covers',idx['candidate_sha256']),('covers4',idx['comparison_source_sha256'])]:
        run=data[name]
        assert run['model']==model and run['source_sha256']==sha(Path(__file__))
        assert run['runner_sha256']==sha(P/'pass3.py')
        assert run['operating_sha256']==sha(Path(operating.__file__))
        operating.check_frames(new,run['capture']['states'])
        assert len(run['images'])==sum(2*len(q.split()) for q in plan().values())
        for tag,keys in plan().items():
            state=run['capture']['states'][tag]
            if tag=='sideFill':
                assert tuple(state['inspection_fill']['source'])==SIDE
                assert state['inspection_fill']['intensity']==3.2
            elif tag in operating.STATES:
                assert tuple(state['fill'])==(.74,-.42,.56)
                assert state['light_intensities']==run['capture']['states']['bench']['light_intensities']
            elif tag!='bench':
                code=state['test_reg']
                assert ''.join(str(state['values']['iff_digit_'+str(i)]) for i in range(1,7))==code
                assert ('iff_test_lamp' in state['lamps'])==(tag=='lastStop')
                assert ('iff_reply_lamp' in state['lamps'])==(tag=='lastStop')
            for seat in (0,1):
                for key in keys.split():
                    origin,aim,fov=poses(seat)[key]
                    file=name+'_'+tag+'_'+key+str(seat)
                    frame=run['capture']['frames'][file]
                    assert frame['seat']==seat and tuple(frame['offset_rfu_mm'])==origin
                    assert frame['service_hidden']==omit(seat,key)
                    assert frame['size']==[1440,1080] and frame['state']==tag
                    assert sha(image_path(directory,file))==run['images'][file]
                    assert frame['hood']==(key=='hoodOnInstalled') and frame['occupied']==bool(seat)
                    r,f,u=[a-b for a,b in zip(aim,origin)]
                    assert abs(frame['yaw']-math.degrees(math.atan2(r,f)))<.0001
                    assert abs(frame['pitch']-math.degrees(math.atan2(u,math.hypot(r,f))))<.0001
                    assert abs(frame['hfov']-math.degrees(2*math.atan(.75*math.tan(math.radians(fov/2)))))<.00001
                    if tag=='pushed':
                        paired=run['capture']['frames'][name+'_released_'+key+str(seat)]
                        assert frame==dict(paired,state='pushed')
                    if tag=='sideFill':
                        if key in AGAIN:
                            original=run['capture']['frames'][name+'_bench_'+key+str(seat)]
                        else:
                            original=idx['run']['frames']['seams_bench_'+key.removesuffix('Installed')+str(seat)]
                        for attr in ('eye_rfu_mm','offset_rfu_mm','yaw','pitch','hfov','size','seat','occupied'):
                            assert original[attr]==frame[attr]
                    if name=='covers':
                        assert frame==data['covers4']['capture']['frames']['covers4'+file[6:]]
    for field in ('states','engine','sun','index_lights','materials','exposure'):
        assert data['covers']['capture'][field]==data['covers4']['capture'][field],field
    print('Verified',len(data['covers']['images']),'matched pairs, including complete plate and wheel tests')


def stage():
    from freeze_installation import check_import
    idx=read(S/'fidelity_review.json')
    data={}
    for name,model in [('covers',idx['candidate_sha256']),('covers4',idx['comparison_source_sha256'])]:
        ref=check_import(name,model,read(S/'return_import.json'))
        assert ref==read(S/('study_import.json' if name=='covers' else 'return_import.json'))
        capture=read(S/(name+'_run.json'))
        data[name]=dict(model=model,source_sha256=sha(Path(__file__)),
                        runner_sha256=sha(P/'pass3.py'),capture=capture,
                        operating_sha256=sha(Path(operating.__file__)),
                        import_sha256=sha(S/(name+'_import.json')),
                        images={k:sha(image_path(S,k)) for k in capture['frames']})
    import layout
    assert sha(S/'study.glb')==idx['candidate_sha256']
    model=layout.decode((S/'study.glb').read_bytes())
    data['screws']=fasteners(model)
    data['concealed']=concealed(model,data['covers']['capture']['frames'])
    verify(data,idx,S)
    (S/'hatches6.json').write_bytes((json.dumps(data,indent=2)+'\n').encode())


def archive():
    idx=read(P/'fidelity_review.json')
    data=read(S/'hatches6.json')
    verify(data,idx,S)
    A.mkdir(exist_ok=True)
    for key in ['hatches6.json']+[k+'.png' for d in data.values() if 'images' in d for k in d['images']]:
        if key.startswith('covers4_'):
            assert sha(A/key)==data['covers4']['images'][key[:-4]]
            continue
        if not (A/key).exists():
            (A/key).write_bytes((S/key).read_bytes())
        assert sha(A/key)==sha(S/key)
    verify(read(A/'hatches6.json'),idx,A)


if __name__=='__main__':
    {'stage':stage,'archive':archive,
     'verify':lambda:verify(read(A/'hatches6.json'),read(P/'fidelity_review.json'),A)}[sys.argv[1]]()
