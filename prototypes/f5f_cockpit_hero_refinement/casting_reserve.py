# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Choose shallow chords on unlettered mouldings before the backing tests.
Retain every opening and cut-out. The point removal test is local to one
incident fan. It never moves a remaining vertex or changes its paint chart.
"""
import numpy as np
from collections import defaultdict
import rebalance as rb
from layout import intercom

MOUNT='F2_Finishes'
SHELL='E3_shell_Paint_PBR'
SEAT='Northrop_Albedo_PBR'
# Allow for the two lighter turn profiles (280 triangles) and the
# revised cable lay (308) before selecting unrelated shallow chords.
TARGET=256412


def caps(a):
    # The button noses remain circular at the same radii as the original
    # turns. Retain at least sixteen regular samples through the rollover.
    from quadrants import Batch,spindle
    for name,rows,ends in (
      ('microphone_button',[(16,1.93,4,0,1230),(16,5.45,4,9,1247),
         (16,5.97,3.69,54,1256),(16,6.21,3.19,87,1263)],(-1,1)),
      ('radar_acq_btn',[(14,.62,3.92,0,1654),(16,4.01,3.92,8,1670),
         (16,4.53,3.59,53,1687),(16,4.84,2.33,88,1702)],(1,))):
        b=Batch(a,(name,'F2_Finishes'))
        b.replace(b.keep.copy(),spindle(rows,ends),0)
        b.end()


def release_bearings(a):
    # The sliding bore is in the instrument fitting, with an identically
    # centered hole in the static panel behind it. Keep both 36-station
    # running contours. Turn the external flange at a regular 15 degrees.
    from turning import solid,insert
    profile=[(9.27,5,1),(9.19,9.37,15),(8.76,10.15,57),(7.94,10.15,132),(7.94,5,180)]
    for who,center in (('Pilot',[-278,-285,-700]),('Instructor',[-244,-356,-700])):
        key=(who+'_Fittings',MOUNT)
        v,n,t,f=a.unpack(key)
        x,y,z=(v-center).T
        mask=((np.hypot(x,y)<10)&(z>4.99)&(z<10.16))[f].all(1)
        assert 150<=mask.sum()<=252
        piece=solid([24,24,24,36,36],profile,center,[1642,10])
        insert(a,key,[('Parkerized steel',mask,piece)])


def scope(k,m,v,t,f,run):
    x,y,z=v.T
    u,w=t.T
    pick=np.zeros(len(x),bool)
    marks=np.zeros(len(f),bool)
    if k.endswith('_Fittings') and m==MOUNT:
        # Retain the lettering, marked inserts and pressure ports.
        # Preserve the new attitude and engine bezel courses.
        marks=np.isin(run,['SATIN_BLACK_PHENOLIC','Parkerized steel','Blue black anodized edges','FS_37038_INSIGNIA_FLAT_BLACK'])
        pick=(w<615)&(z<-680.)
        # Limit phenolic cuts to two small unmarked sections.
        phenolic=np.zeros(len(x),bool)
        phenolic[f[run=='SATIN_BLACK_PHENOLIC']]=True
        pick&=(~phenolic)|(np.hypot(x+(104 if k.startswith('Instructor') else 163),y+216)<9)
        # Retain every adjuster ferrule and the full standby guide pin.
        rear=k.startswith('Instructor')
        dials=([(31.25,-228.25),(-17.25,-228.25),(-101.75,-387.25),
                (-37.9,-230.1),(-124.9,-230.1),(-210.1,-318.1),
                (-56.9,-318.1),(-123.1,-318.1)] if rear else
               [(174.25,-171.25),(125.75,-171.25),(-158.25,-387.25),
                (-96.9,-230.1),(-183.9,-230.1),(-250.1,-318.1),
                (-96.9,-318.1),(-163.1,-318.1)])
        bx,by=(-244,-356) if rear else (-278,-285)
        pick&=np.hypot(x-bx,y-by)>10
        for cx,cy in dials:
            pick&=np.hypot(x-cx,y-cy)>6.35
    if k.endswith('_Panels') and m==MOUNT:
        marks=np.isin(run,['Black oxide steel','Black rubber','SATIN_BLACK_PHENOLIC','FS_36231_DARK_GULL_GRAY','Palm casting enamel'])
        pick=(w<615)&(y>-795)&~intercom(v,m)
        pick&=np.linalg.norm(v-[-356.4,-479.4,-200.738],axis=1)>15.
        pick&=np.linalg.norm(v-[-404.5,-469.,-322.],axis=1)>15.
        pick&=(abs(x)>324.)|((z<-632.)&(y>-389.))
        # Palm shell, including the continuous coat. Protect the label
        # strip and the plunger seat, and retain the entire knurl.
        palm=(run=='Palm casting enamel')
        shell=(x<-356.)&(x>-400.)&(y>-506)&(y<-452)&(z>-238)&(z<-152)
        shell&=~((u>=189)&(u<=384)&(w>=609)&(w<=704))
        shell&=np.linalg.norm(v-[-356.4,-479.4,-200.738],axis=1)>15.
        shell[f[~palm]]=False
        pick|=shell
        # Registered aperture, journal and plunger sections. Protect the
        # entire outer seat, including the axial and radial probe locations.
        rear=k.startswith('Instructor')
        # The fixed IFF seats use the same angular stations as the
        # clear lenses. A shorter inner chord can cut into the glass
        # even though its point-to-plane displacement is small.
        if not rear:
            from iff_bank import CENTER,BASIS
            q=(v-CENTER)@BASIS.T
            disk=np.hypot(abs(q[:,0])-11.,q[:,1]-47.)
            pick&=~((disk<7.36)&(q[:,2]>-.03)&(q[:,2]<3.81))
        fixed=([(-244,-284,14),(-278,-356,8),(-331,-356,8),
                (-244,-356,11),(-264,-213,8),(321,-482.5,8)] if rear else
               [(-288,-166,14),(-319,-356,8),(-372,-356,8),(-415,-432,7),
                (-278,-285,11),(-302,-213,8),(319,-504,8)])
        for cx,cy,rad in fixed:
            pick&=np.hypot(x-cx,y-cy)>rad
        for cx,cy in ((-373,-286),(-345,-270),(-317,-286)):
            pick&=np.hypot(x-cx-(41 if rear else 0),y-cy)>10.5
    if k=='WindscreenBow_Front' and m==SHELL:
        pick=(w<250)&(np.hypot(x-124,y-65)<37)
        marks[:]=True
    if k.startswith('EjectionSeat_') and m==SEAT:
        pick[:]=True
        pick&=~(((t>=[1540.,1020.])&(t<[2040.,1540.])).all(1))
        pick&=(y>655.)&((y<870.)|((y<892.)&(abs(x)<58)&(z>160.)&(z<185.)))
        marks[:]=True
    if k.startswith('CockpitTub_') and m==SHELL:
        pick=(y>-827)&(z>-998.)
        pick&=(np.abs(x)<270.)|(np.abs(x)>289.)
        marks[:]=True
    if k.removeprefix('Rear_') in ('ThrottleLever_R','ThrottleLever_L') and m==MOUNT:
        pick=(y>50.)&(x<18.)&(x>-18.8)
        pick&=~((x>17.)&(np.hypot(y-72.,z+12.5)<7.5))
        marks=np.isin(run,['FS_36440_LIGHT_AIRCRAFT_GRAY_CAST_ALUMINUM','Black oxide steel','CADMIUM_CHROMATE_STEEL'])
    if k.removeprefix('Rear_') in ('flap_thumb_switch','DragChute_Release') and m==MOUNT:
        pick[:]=True
        marks[:]=True
    if k in ('TandemCanopy_Clamshell','InstructorCanopy_Frame','PilotCanopy_Frame') and m==SHELL:
        marks[:]=True
        pick=(w>250)|((y>325)&(z<-1240)&(abs(x)<67))|(k=='TandemCanopy_Clamshell')
    if k.endswith('_Panels') and m==SHELL:
        marks[:]=True
        pick=(y<-809)&(abs(x)<81)&(z<-824)&(z>-855)
    if k=='gear_handle' and m=='Amber acrylic':
        pick[:]=True
        marks[:]=True
    pick[f[~marks]]=False
    return pick


def restricted(a,sheet,repack,limit=.13,maxcos=.286,target=TARGET):
    streams=defaultdict(list)
    for k,pr in a.parts.items():
        if isinstance(k,tuple):
            for i in [pr['indices'],*pr['attributes'].values()]:
                streams[i].append(k)
    score={}
    needed=rb.count(a)-target
    for ix,group in streams.items():
        key=group[0]
        pr=a.parts[key]
        if pr['indices']!=ix or a.doc['accessors'][ix]['count']<90:
            continue
        if any(streams[x]!=group for x in pr['attributes'].values()):continue
        k,m=key
        if limit>.170 and k.removeprefix('Rear_') in ('flap_thumb_switch','DragChute_Release'):continue
        if m not in (MOUNT,SHELL,SEAT,'Amber acrylic'):continue
        v,n,t,f=a.unpack(key)
        runs=pr['extras']['source_runs']
        run=np.repeat([r for r,s in runs],[s for r,s in runs])
        pick=scope(k,m,v,t,f,run)
        if not pick.any():continue
        arc=(t[:,1]<202) if m==MOUNT else ((t[:,1]<250) if m==SHELL else np.zeros(len(v),bool))
        # Instructor palms use low rows on the same plate as
        # the neutral tints. Their developed UVs and side normals
        # must contract together as on the pilot's upper charts.
        if k.removeprefix('Rear_') in ('ThrottleLever_R','ThrottleLever_L'):
            arc[:]=False
        protected=~pick
        weld=np.unique(v,axis=0)
        keep=np.ones(len(f),bool)
        for loss,cut,old,new,dst in rb.budget(v,n,t,f,limit,arc,protected):
            if needed<=0:break
            if loss>limit or protected[new].any():continue
            if np.linalg.norm(n[new]-n[old],axis=1).max()>maxcos:continue
            if len(set(run[cut]))!=1:continue
            v[old]=weld[dst]
            n[old]=n[new]
            move=~arc[old]
            t[old[move]]=t[new[move]]
            keep[cut]=False
            needed-=len(group)*len(cut)
        if keep.all():continue
        repack(a,key,v,n,t,f,keep)
        for sibling in group[1:]:
            assert [k for k,s in runs]==[k for k,s in a.parts[sibling]['extras']['source_runs']]
            a.parts[sibling]['extras']['source_runs']=[x.copy() for x in runs]
        score[k]=score.get(k,0)+int((~keep).sum())*len(group)
    return score


def apply(a,sheet,repack):
    from finish import refresh
    caps(a)
    release_bearings(a)
    refresh(a)
    # Retain hard corners, support extrema, recesses and open boundaries.
    # The score bounds point-to-plane error in mm and penalizes changes
    # to local shading. Use successively wider limits for the last cuts.
    levels=((.052,.16),(.080,.225),(.110,.224),(.125,.26),(.145,.28),
            (.158,.29),(.170,.295),(.174,.305),(.181,.315),(.189,.325),
            (.197,.335),(.205,.345),(.215,.35),(.222,.355),(.235,.36),
            (.244,.375),(.259,.38),(.265,.392),(.276,.4))
    for limit,norm in levels:
        before=rb.count(a)
        if before<=TARGET:break
        released=restricted(a,sheet,repack,limit,norm)
        refresh(a)
        assert before-rb.count(a)==sum(released.values())
        print('Casting chord limit',limit,'recovered',sum(released.values()),released,flush=True)

    # Test the two fixed recesses before the slow occlusion sweep.
    from iff_bank import BASIS,CENTER
    v,_,_,f=a.unpack(('Pilot_Panels',MOUNT))
    q=(v-CENTER)@BASIS.T
    for x in (-11.,11.):
        r=np.hypot(q[:,0]-x,q[:,1]-47.)
        wall=(r<7.36)&(q[:,2]>-.03)&(q[:,2]<3.81)
        assert wall[f].all(1).sum()==132
        for z in (0.,3.8):
            bore=(abs(r-5.9)<.001)&(abs(q[:,2]-z)<.001)
            assert len(np.unique(v[bore],axis=0))==24
