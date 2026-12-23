# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Render raw GLB poses on both elapsed and frame clocks. RFU cameras in angles."""
from angles10 import *
from time import perf_counter
from cinema import RATE,SIZE
from functools import lru_cache
cached=lru_cache(None)(views)
def orbit(name,u):
    v=camera_path(name,u)
    if name in ('arc_open','arc_closed'):v.update(ramp_fill=.148)
    return v

def move(k,u,t):
    if k.startswith('rotor_'):return dict(cached('close')[k],t=t)
    if k.startswith('drive_'):
        from turn_editor import aim
        return aim(k[6:],t)
    for group in ('details','regression','build'):
        if k in cached(group):return dict(cached(group)[k],t=t)
    if k.startswith('ax_'):
        _,h,r,rig=k.split('_')
        eye=intake(h,float(r),rig,29*(.85*u+.075*(1.-math.cos(math.pi*u))),t)
        if rig=='sky':eye.update(ramp_fill=.148)
        return eye
    if k in SURFACE or k.startswith('arc_') or k=='establish':return orbit(k,u)
    if k=='reflection':return highlight('rake_tarmac_5',u)
    if k=='vane':return vane(t)
    if k.startswith('beam_'):
        _,side,mode=k.split('_')
        return dict(cached('lamp9')['beam_'+side+'_00_'+mode],t=t)
    if k.startswith('lift_'):return point((.14,1.98,2.504),(-1,-.49,.051),2.45,57,t,'hangar',1.72)
    if k.startswith('lens_'):
        h=k[-1]
        s=-1 if h=='L' else 1
        ang=math.radians(25+62*u)
        return point((s*.83,.796,1.5),(s*math.sin(ang),math.cos(ang),-.133),1.5,25,t,'day',.175)
    if k=='sill':
        v=dict(cached('arch9')['front_pad_L'])
        v['eye_rfu_mm']=v['eye_rfu_mm'].copy()
        v['eye_rfu_mm'][1]+=160*(u-.5)
        return v
    if k=='outside':return dict(cached('regression')['at_clean'],t=t)
    return dict(cached('arch9')[k],t=t)

def route(group):
    if group in ('rotors','powerreview'):
        return [(4.9,12.98,'rotor_'+h,'Compressor '+h,rate)
                for rate in ((1.,) if group=='rotors' else (1.,.25)) for h in 'LR']
    if group in ('airframe','flight'):
        return route('actions')[:7] if group=='airframe' else route('actions')[7:]
    if group in ('review','turnreview','frontreview','aftreview'):
        series=route('ground') if group=='turnreview' else route('systems')+route('actions')
        if group=='frontreview':series=route('systems')+route('airframe')
        if group=='aftreview':series=route('flight')
        return [(*item[:-1],rate) for rate in (1.,.25) for item in series]

    def s(name):
        row=SURFACE[name]
        return row[7],row[7]+row[-2],name,row[-1]
    body=[(0.,4.,'establish','On the apron'),(0.,6.,'arc_closed','Closed  /  5 m'),
        (0.,5.,'arc_open','Raised  /  5 m'),s('port'),(0.,3.,'sill','Sill  /  1.5 m'),
        s('wing'),s('flaps'),s('trunk'),s('empennage'),(0.,5.,'reflection','Raking light  /  5 m'),s('bells')]
    air=[(7.25,9.75,f'ax_{h}_{r}_{rig}',f'Inlet  /  {side}  /  {r} m  /  '+('fill' if rig=='hangar' else 'sky + apron'))
         for r in (1.5,3,5) for rig in ('sky','hangar') for h,side in [('L','port'),('R','starboard')]]
    cabin=[(0.,5.,'lift_R','Right bow  /  2.45 m'),(0.,5.,'inside_R_0','Fixed frame  /  internal'),
           (0.,5.,'inside_L_0','Left bow  /  internal')]
    power=[(21.70,26.25,'vane','Incidence  /  1.5 m'),(8.55,11.55,'lens_L','Position  /  port'),
           (8.55,11.55,'lens_R','Position  /  starboard'),(6.45,10.45,'arc_dusk','Dusk  /  17.5 m')]
    lamps=[(38.26,41.56,'beam_L_on','Landing to taxi  /  port')]+[
            (40.35,41.25,'beam_'+h+'_'+m,angle+'  /  projection '+m)
            for h,angle in [('L','Port'),('R','Starboard'),('floor','Pavement')] for m in ('on','off')]
    regression=[(15.5,20.,'outside','Gear  /  port front'),(34.8,39.4,'outside','Approach  /  port front')]
    if group=='ground':
        return [(0.,16.,'drive_'+k,title,1.) for k,title in
                  [('dolly','Ground roll'),('tyre','Steering'),('mains','Main wheels')]]
    if group=='actions':
        return [(a,b,k,label,1.) for a,b,k,label in [
          (29.5,34.6,'at_brakes','Brakes'),
          (29.5,34.6,'back_R2','Inboard webs and rod'),
          (4.95,10.95,'aux_L2','Auxiliary intake'),
          (4.85,12.55,'ax_R_3_hangar','Right intake'),
          (46.63,53.94,'case_2','Chute'),
          (4.51,7.88,'starter_2','Starter'),
          (19.65,22.61,'gun_L','Gas deflectors'),
          (14.8,21.2,'mainrun','Main gear up'),
          (33.76,40.2,'mainrun','Main gear down'),
          (14.8,21.2,'nosegear','Nose gear up'),
          (33.76,40.2,'nosegear','Nose gear down'),
          (21.5,27.5,'rearcontrols','Tail'),
          (23.2,32.62,'knees','Flaps and ailerons'),
          (39.18,47.12,'hooktravel','Hook')]]
    if group=='systems':return [(*x,1.) for x in cabin+power+lamps[:1]]
    if group=='surface9':return [(*x,1.) for x in body]
    if group=='travel9':return [(*x,1.) for x in air]
    if group=='film9':return [(*x,1.) for x in cabin+power+lamps[:1]]+[
            (*x,.25) for x in lamps[1:]]+[(*x,1.) for x in regression]
    if group=='ground9':return []
    assert group in ('clock9','slow9')
    return [(*x,1. if group=='clock9' else .25) for x in cabin+air+power+lamps+body[1:-1]]

def play(rig,group,parts,clip,set_camera,apply,illumination):
    ue=rig.ue
    directory=rig.out/group
    directory.mkdir(exist_ok=False)
    fixed=group not in ('powerreview','slow9','clock9','review','frontreview','aftreview','turnreview')
    size=(1280,720) if fixed else (960,540)
    history=dict(mode='fixed' if fixed else 'elapsed',source=rig.data['sha256'],
          motion=rig.data['motion'],size=size,rate=RATE if fixed else None,cuts=[])
    previous={}
    def pose(t):
        now=clip.pose(t)
        apply(ue,parts,{k:v for k,v in now.items() if v!=previous.get(k)})
        previous.update(now)
    def render():
        rig.lens.capture_scene()
        ue.RenderingLibrary.read_render_target_pixel(rig.world,rig.target,0,0)
    def export(i):rig.scene.export_png(rig.world,rig.target,directory/(f'f{i:05d}.png'))
    total=0
    begin=perf_counter()
    for shot,(a,b,camera,title,speed) in enumerate(route(group)):
        key=f'{group}_{shot:02d}'
        view=move(camera,0.,a)
        pose(view['t'])
        set_camera(key,view,size)
        item=dict(start=a,end=b,speed=speed,view=camera,label=title,key=key,offset=total)
        history['cuts'].append(item)
        ue.log(f'V10 motion {group} {camera} {a} to {b} at {speed}')
        for _ in range(4):
            render()
            yield
        log=[]
        path=[]
        samples=[]
        length=math.ceil((b-a)*RATE/speed-1.e-6)
        i=0
        t0=perf_counter()
        while True:
            elapsed=perf_counter()-t0
            u=i/(length-1) if fixed else min(1.,elapsed*speed/(b-a))
            t=min(b,a+(i/RATE if fixed else elapsed)*speed)
            v=move(camera,u,t)
            pose(v['t'])
            if camera=='reflection':set_camera(key,v,size)
            else:
                rig.camera.set_actor_location_and_rotation(rig.scene.cm(v['eye_rfu_mm']),
                          ue.Rotator(pitch=v['pitch'],yaw=v['yaw']),False,True)
                illumination(v['t'])
            if fixed:yield
            render()
            if fixed or t==b:
                path.append([v['eye_rfu_mm'],v['pitch'],v['yaw'],v['t'],v.get('direction')])
                samples.append([total,t])
                export(total)
                total+=1
            i+=1
            if fixed:
                if total%150==0:ue.log(f'V10 frame {group} {total}')
                if i==length:break
            else:
                log.append(t)
                yield
                if t>=b:break
        item.update(count=total-item['offset'],samples=samples,projection=path,elapsed_s=perf_counter()-t0)
        if camera in SURFACE or camera.startswith(('arc_','ax_')) or camera in ('establish','reflection','sill'):
            item['path']=[x[:3] for x in path]
        if not fixed:item.update(clock=log,until_out_s=elapsed)
        dump(directory/'index.json',history)
    assert len(list(directory.glob('f*.png')))==total
    history.update(elapsed_s=perf_counter()-begin,saved=total)
    dump(directory/'index.json',history)
    rig.data.setdefault('movies',{})[group]=dict(cuts=len(history['cuts']),saved=total,elapsed=history['elapsed_s'])
