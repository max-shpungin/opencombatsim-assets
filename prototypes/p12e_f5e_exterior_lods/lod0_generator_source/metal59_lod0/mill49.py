# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""v10 cost plan in triangles per component. Local coordinate system throughout."""
from scan49 import *
from lathe49 import turn_part
import subprocess, ctypes as C, time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import math
# Each entry assigns the maximum triangles for each named assembly
# before pressings and fit corrections. Lower limits keep separate fasteners
# from using up the allowance of their carrier.
plan={
    'Airframe':14520,'Duct':2220,'Diverter':230,'Canopy':5850,'Glazing':1600,'Mirror':378,
    'OpticalSight_CombinerGlass':112,'SillSeal':136,'Glareshield_Front':620,
    'PressureBay':1440,'EjectionSeat_Front':2580,'AftDeck':1425,'StandbyCompass':470,
    'StationView_ConsolesInk':290,'StationView_ConsolesRelief':940,
    'StationView_E3Casting':692,'StationView_E3Ink':430,'StationView_E3Relief':800,
    'StationView_GripInk':402,'Deck_Link':118,'Hood_Link':160,'Piston':36,'Stay':90,
    'Chute_Anchor':48,'Chute_Bay':1215,'Chute_Lid':1250,'Chute_Latch':60,'Chute_Pilot':380,
    'Fittings':6770,'Fittings_Hook':830,'Fittings_StarterDoor':1230,'Starter_leaf':575,
    'Hook_arm':835,'Hook_latch':82,'Aux':158,'AuxBearing':230,'AoA_Port':186,'Blade_Aerial':258,
    'GunGasDeflector':900,'Purge_Exhaust':240,'Purge_Intake':240,'PurgeBox_Exhaust':241,'PurgeBox_Intake':241,
    'Compressor':972,'VerticalFin':1840,'Rudder':470,'Stabilator':532,'Bearings':400,
    'Light_Bay':940,'Light_Landing':1960,'Light_Form':400,'Light_White':280,'Light_Wing':540,
    'Markings':2029,'WingTransfers':288,'WingBox':1550,'LeadingEdgeFlap':720,'TrailingEdgeFlap':680,'Aileron':680,
    'BrakeBearing':150,'BrakeJack':147,'BrakeRod':115,'BrakeWell':290,'SpeedBrake':1200,
    'CuffBearing':270,'InboardBearing':270,'MainBearing':240,'WingBearing':190,'JackBearing':110,
    'J85':2940,'J85_Feather':72,'PetalJack':32,'PetalRod':32,
    'Station_CL':495,'Station_Inbd':495,'Station_Outbd':495,'Station_Tip':465,
    'LandingGear_Nose':420,'LandingGear_Main':860,'Carcass_Main':2000,'Carcass_Nose':1600,
    'NoseBearing':610,'NoseDoor_Forward':784,'NoseDoor_Aft':680,'NoseWell':635,'NoseSlider':342,
    'MainWell':1220,'MainDoor_Inboard':687,'MainDoor_Strut':585,'TrunnionDoor':370,
    'UpperSideBrace':167,'LowerSideBrace':227,'SideBraceMount':96,
    'Wheel_Main':1840,'Wheel_Nose':1510,'Stroke_Main':1080,'Stroke_Nose':620,'Flex_Main':31,'Flex_Nose':31,
    'ScissorFoot_Main':218,'ScissorFoot_Nose':175,'ScissorTop_Main':164,'ScissorTop_Nose':144,
}
def estimate(n,count):
    return min(count,plan.get(family(n),max(32,int(count*.21))))
@lru_cache(None)
def library():
    srcfile=here/'collapse49.cpp'
    dll=scratch/('collapse_'+digest(srcfile)[:10]+'.dll')
    if not dll.exists():
        subprocess.run(['clang++','-O3','-std=c++17','-shared',str(srcfile),'-o',str(dll)],check=True)
    fn=C.CDLL(str(dll)).reduce49
    fn.argtypes=[C.c_int]*3+[C.c_void_p]*5+[C.c_int,C.c_double,C.c_double,C.c_int,C.c_void_p]
    fn.restype=C.c_int
    return fn
def simplify(r,m,goal,locks=None,strict=0,seam=.00022,quality=.000006):
    if goal>=len(r):return r,m
    r=np.ascontiguousarray(r,np.float64);m=np.ascontiguousarray(m,np.int32)
    pos,idx=uniquep(r[:,:,:3]);idx=idx.astype(np.int32)
    locked=np.zeros(len(pos),'B') if locks is None else np.asarray(locks(pos),'B')
    res=np.empty((len(r),6),np.int32)
    cur=library()(len(pos),len(r),r.shape[2],*[a.ctypes.data for a in (pos,idx,r,m,locked)],goal,seam,quality,strict,res.ctypes.data)
    alive=res[:,0]>=0; live=res[alive]
    assert len(live)==cur
    dest=r.reshape(-1,r.shape[2])[live[:,3:]]
    dest[:,:,:3]=pos[live[:,:3]]
    # The equipment material includes 24 independent solid finishes.
    # A triangle retains its *own* paint patch through edge collapses.
    # Unrelated palette addresses on the same mesh must never be blended.
    if np.any(m==16):
        orig=r[alive]
        sel=(m[alive]==16)&((orig[:,:,7].min(1)>1801/2048)|(dest[:,:,7].max(1)>1801/2048))
        dest[sel,:,6:8]=orig[sel,:,6:8]
    return dest,m[alive]
def caps(key,t,m,rank):
    count=len(t)
    box=np.ptp(t[:,:,:3],axis=(0,1))
    size=box.max()*1.e3
    if key in ('Glazing','Diverter','Markings','WingTransfers','SillSeal','FixedCuff'):return count,count
    if key in ('Canopy','Glazing') and 21 in m:return count,count
    if key=='Airframe' or key=='Duct':return 0,count
    if key.startswith('Wheel_') and 72 in m:
        # The tiny raised rubber beads sit on the continuous sidewall. Recreate them in its tangent map.
        return 0,0
    if key=='NoseWell' and count==138:return count,count
    if key in ('MainWell','NoseWell') and count in (60,140):return 14,22
    if key=='MainWell' and count==2570:return 330,400
    if key=='Canopy' and count==1026:return 380,485
    if key=='Canopy' and count==624 and np.min(t[:,:,2])<-.6:return count,count
    if key=='Canopy' and count in (634,624):return 285,360
    if key in ('NoseWell','MainWell') and count<=110 and size>95:return 9,25
    if key.startswith('Station_') and count>=200:return (154,195) if size>300 else (28,38)
    if key.startswith('Station_') and count<70 and size<25:return 0,0
    if key in ('Aileron','TrailingEdgeFlap','LeadingEdgeFlap') and count==240:return 28,40
    if key=='J85' and count<180 and size<15:return 0,0
    if key=='Compressor':return (28,28) if count==76 else (188,188)
    if key=='Fittings':
        if 46 in m or 47 in m:return 312,360
        if 44 in m:return 672,760
        if 9 in m:return min(count,304),min(count,390)
        if 29 in m or 30 in m or 31 in m:
            if count==1088:return 550,550
            if count==718:return 315,315
            if count==8:return 8,8
            return 0,0
    if key=='Aux':return (count,count) if count>=60 and size>65 else (12,18)
    if key.startswith('Light_'):
        if key=='Light_Landing' and 55 in m:return 464,490
        if key=='Light_Landing' and count==1756:return 895,970
        if key=='Light_Bay' and count==2496:return 656,756
        if key!='Light_Landing' and size>20 and count>140:return 86,count
        if key=='Light_Landing' and count==592:return 110,160
    if key=='J85_Feather':
        if count>=76 and size>100:return (50,63) if count>80 else (42,50)
        if count==216:return 12,16
        if count==188:return 8,10
        return 0,0
    if key.startswith('Petal'):return min(count,14),min(count,28)
    if key=='J85' and count>300:return int(count*.41),int(count*.75)
    if key in ('Wheel_Main','Wheel_Nose') and count>1000:return int(count*.25),int(count*.4)
    if key=='Canopy' and size<11:return (3,9) if size>5.2 and count>=6 else (0,0)
    if key.startswith('StationView_'):
        threshold=26 if 'Relief' in key else 14
        if size<threshold and rank>1:return 0,0
        if key=='StationView_E3Relief' and 2 in m and size<78:return 0,0
        if count<=8:return count,count
        return min(count,5),count
    tiny=9.5
    if key in ('AftDeck','PressureBay','Fittings_StarterDoor','Fittings_Hook','EjectionSeat_Front','Chute_Bay'):tiny=14
    if key in ('Light_Bay','Light_Landing','Canopy','Fittings','VerticalFin'):tiny=5.3
    if key in ('PressureBay','EjectionSeat_Front','AftDeck') and size<23:return 0,0
    if size<tiny and rank and key!='GunGasDeflector':return 0,0
    if size<18 and rank and count>40:return 8,18
    if size<28 and rank and count>60:return 12,32
    if size<40 and rank and count>60:return 14,60
    if size>250 and rank==0 and count<500 and key not in ('Piston','Stay'):return min(count,92),count
    return min(8,count),count
def trim(key,t,m,goal,j):
    if key in ('AftDeck','Canopy'):
        import small49
        detail=small49.trim(key,t,m,simplify)
        if detail is not None:return detail
    if key=='Blade_Aerial' and len(t)==276:return simplify(t,m,124,seam=.001)
    if key=='EjectionSeat_Front' and t[:,:,1].max()>.651 and np.max(abs(t[:,:,0]))>.146:
        if len(t)==332:return simplify(t,m,92,lambda p:abs(p[:,2]-p[:,2].max())<.0001,1,.002)
        if len(t)==56:return simplify(t,m,30,seam=.001)
        if len(t)==14:return t,m
    if key in ('NoseWell','MainWell'):
        from well49 import fit
        detail=fit(t,m,simplify)
        if detail is not None:return detail
    if key.startswith('Light_') or key in ('Fittings','VerticalFin'):
        from optics49 import cut
        detail=cut(key,t,m,simplify)
        if detail is not None:return detail
    if key.startswith('StationView_'):
        from console49 import select
        detail=select(key,t,m,goal,j,simplify)
        if detail is not None:return detail
    if key.startswith(('Wheel_','Carcass_')):
        import rolling49 as wheels
        radius=.205 if key.endswith('Nose') else .29
        if len(t)==1728:return wheels.sidewall(t)
        if len(t) in (2560,2240):return wheels.web(t,m,radius,simplify)
        if len(t)==7488:return wheels.tread(t,m,radius)
        if len(t)==24:return simplify(t,m,14)
    if key in ('J85','J85_Feather','PetalRod','PetalJack'):
        from heat49 import cut
        return cut(key,t,m,simplify)
    part=turn_part(key,t,m,goal,j)
    if part is not None:return part
    if goal==0:return t[:0],m[:0]
    if goal>=len(t):return t,m
    locks=None
    strict=0;seam=.00027;quality=.000002
    if key in ('Airframe','Duct','WingBox','Aileron','LeadingEdgeFlap','TrailingEdgeFlap','Stabilator','VerticalFin','Rudder'):
        strict=2 if key in ('Airframe','Duct','WingBox') else 1
        seam=.00084;quality=.00000045
        def locks(p):
            a,z,d=p.T;d=d+7.3405
            keep=np.zeros(len(p),bool)
            if key=='Airframe':
                keep|=(d>10.684)&(d<11.104)&(abs(a)>.61)&(z<1.88)&(z>1.215)
                keep|=(d>14.298)&(abs(a)<.09)
                keep|=(d>6.60)&(d<6.946)&(z>2.408)&(abs(a)<.222)
                for sta in (14.300,14.309,14.326,14.341,14.343,14.346):
                    for hand in (-1,1):
                        ids=np.flatnonzero((abs(d-sta)<.00043)&(a*hand>.089))
                        phase=np.arctan2(z[ids]-1.66,hand*a[ids]-.222)
                        keep[ids[np.argsort(phase)[::2]]]=True
                keep|=(d<.62)|(abs(d-7.2)<.00001)|((d>2.246)&(d<2.498)&(abs(a)>.152)&(abs(a)<.327)&(z>1.39))|(abs(d-5.12)<.00003)|(abs(d-1.8)<.0001)
                # Plate and socket lips stay exact. The broad continuous
                # floor of each trough can safely shed longitudinal courses.
                trough=(abs(a)>.218)&(abs(a)<.306)&(z>1.49)&(d>2.494)&(d<2.882)
                keep|=trough&((abs(d-2.675)<.0001)|(d>2.84))
                for sta in (13.2,13.6,13.8,14.05):
                    for hand in (-1,1):
                        ids=np.flatnonzero((abs(d-sta)<.0002)&(a*hand>=0)&(z<2.2))
                        phase=np.arctan2(z[ids]-1.66,hand*a[ids]-.222)
                        keep[ids[np.argsort(phase)[::(3 if sta<13.5 else 4)]]]=True
                keep|=(d>6.04)&(d<7.2)&(abs(a)>.35)
                keep|=(d>5.059)&(d<5.121)&(z>1.938)
                keep|=(d>5.119)&(d<6.047)&(z>1.953)&(abs(a)>.432)
            if key=='Duct':keep|=(abs(d-7.2)<.00001)|(abs(d-7.16)<.00001)|((d<6.36)&(abs(a)>.53)&(abs(a)<.551))|((d<7.2)&(abs(a)<.526)&(z>1.645))
            if key=='WingBox':keep|=(abs(abs(a)-1.2)<1e-5)|(abs(abs(a)-3.88)<1.e-5)
            if key in ('Aileron','LeadingEdgeFlap','TrailingEdgeFlap') and len(t)>450:
                keep|=(a==a.min())|(a==a.max())
            return keep
    if key in ('Canopy','Glazing','GunGasDeflector','Light_Bay','Light_Landing','Fittings','Chute_Lid','Chute_Bay','Starter_leaf','Fittings_StarterDoor') and len(t)>400:
        strict=1;seam=.0017
    if key=='PressureBay' and len(t)==60:
        a,z,d=t[:,:,:3].mean((0,1))
        if abs(d+2.2045)<.005 and abs(z-1.715)<.01:return t,m
        if abs(d+2.2905)<.005 and abs(z-1.792)<.01:return simplify(t,m,22)
    if key=='PressureBay' and len(t)>1500:
        goal=824;strict=1;quality=.0004
        def locks(p):
            # The sill and three lower shell rings are far apart in
            # height. Keep the footwell hollow around the consoles.
            a,z,d=p.T
            k=((abs(a)>.406)&(z>1.938)&(z<2.07))|(z>2.36)
            # Back edge of the pressure shell is the exact lower arc of
            # the rear bulkhead. Keep the pair welded in the lower mesh.
            k|=(abs(z-2.035)<.00001)&(d+7.3405>6.)
            for h in (1.19,1.31,1.70,1.96):
                ix=np.flatnonzero(abs(z-h)<.00003)
                angle=np.arctan2(a[ix],d[ix]+1.90)
                k[ix[angle.argsort()[::5]]]=True
            return k
    if key=='EjectionSeat_Front' and t[:,:,1].max()>.76:
        if len(t)==816:goal=182
        if len(t)==436:goal=161
        if len(t)==324:goal=88
        if len(t)==116:goal=48
        if len(t)==44:goal=28
        if len(t)==80:goal=44
        strict=1;seam=.0014
    if key=='Light_Bay' and len(t)==2496:goal=656
    if key=='Canopy' and len(t)>1200:
        def locks(p):return (p[:,2]<-1.208)|(p[:,2]>.023)
    if key in ('Wheel_Main','Wheel_Nose') and len(t)>1200:strict=1
    if key=='MainWell' and len(t)==2570:strict=2
    if key in ('Airframe','Duct','WingBox','Light_Bay','MainWell','NoseWell','Canopy','Fittings','Glazing','GunGasDeflector','SpeedBrake','MainDoor_Inboard','NoseDoor_Aft','NoseDoor_Forward','Chute_Lid') and len(t)>250:
        pos,idx=uniquep(t[:,:,:3])
        e=np.sort(np.column_stack([idx.ravel(),idx[:,[1,2,0]].ravel()]),axis=1)
        borders,counts=np.unique(e,axis=0,return_counts=True)
        keep0=np.zeros(len(pos),bool)
        keep0[borders[counts!=2].ravel()]=True
        old=locks
        locks=lambda p: (old(p)|keep0 if old else keep0)
    if key=='Fittings' and len(t)==648:return t,m
    if key=='Canopy' and len(t)==634:
        locks=lambda p:(p[:,1]<.17)&(p[:,2]>.021)
    if key=='Canopy' and len(t)==600:
        locks=lambda p:(abs(p[:,2]+5.95-5.125)<.0001)
    if key=='Canopy' and len(t)==624:
        locks=lambda p: p[:,1]<.164
    if key=='Station_Tip' and len(t)==44:return t,m
    if key in ('Station_CL','Station_Inbd','Station_Outbd') and len(t)==64:
        # The test envelope's cross pin passes through this throat.
        # Preserve both edges and the inner toe on both cheeks.
        def locks(p):
            z=np.rint(p[:,1]*1000).astype(int)
            return np.isin(z,[43,-5,-21,-20,-13,-10,-2])
        goal=28;strict=1
    if key in ('Carcass_Main','Carcass_Nose'):
        strict=1
        def locks(p):return p[:,1]<=p[:,1].min()+1.e-5
    return simplify(t,m,goal,locks,strict,seam,quality)
def mill(name,r,m):
    key=family(name)
    if key=='Duct':
        # The return behind the 7.2 m joint lies under the fuselage.
        # Keep the whole throat, end stop and every exposed rolled edge.
        z=r[:,:,2]+7.3405
        keep=((m!=13)&~((m==11)&(z.max(1)>7.201)))|((m==13)&(abs(z-11.50).max(1)<1e-5))
        assert (keep&(m==13)).sum()==85
        r,m=r[keep],m[keep]
        from lip49 import sweep
        r=sweep(r)
    goal=estimate(name,len(r))
    if goal>=len(r):return r,m
    pcs=pieces(r)
    budget=np.array([caps(key,r[i],m[i],j) for j,i in enumerate(pcs)])
    lo,hi=budget.T
    size=np.array([np.linalg.norm(np.ptp(r[i,:,:3],axis=(0,1))) for i in pcs])
    weight=np.array([len(i)**.78 for i in pcs])*(np.minimum(1,size/.23)+.045)**.59
    a,b=0,1.e5
    for _ in range(40):
        mid=(a+b)/2
        counts=np.clip(np.rint(weight*mid),lo,hi).astype(int)
        if counts.sum()<=goal:a=mid
        else:b=mid
    if name.startswith('Compressor_'):
        return impeller(name,r,m,pcs)
    pair=[trim(key,r[i],m[i],int(counts[j]),j) for j,i in enumerate(pcs)]
    return np.vstack([p for p,k in pair]),np.hstack([k for p,k in pair])
def impeller(name,r,m,pcs):
    # Sample the actual v10 polar sections. Keep ends, camber and the forward glint.
    drum=simplify(r[pcs[0]],m[pcs[0]],188)
    triangles=[drum[0]];mats=[drum[1]]
    for i in pcs[1:]:
        a=r[i];x=a[:,:,:3].reshape(-1,3)
        radii=np.hypot(x[:,0],x[:,1])
        rows=[]
        for rad in (.053,.105,.146,.176):
            row=[]
            for depth in (.008,.037,.042,.041):
                hit=np.flatnonzero((abs(radii-rad)<1e-5)&(abs(x[:,2]+depth)<1e-5))
                assert len(hit)
                row.append(x[hit[0]])
            rows.append(row)
        faces=[];finish=[]
        for j in range(3):
            for k in range(4):
                l=(k+1)%4
                u,v,w,z=rows[j][k],rows[j][l],rows[j+1][l],rows[j+1][k]
                faces.extend([[u,v,w],[w,z,u]])
                finish.extend([[29,31,32 if 32 in m[i] else 33,30][k]]*2)
        for row in (rows[0][::-1],rows[-1]):
            faces.extend([[row[0],row[1],row[2]],[row[0],row[2],row[3]]]);finish.extend([29,29])
        f=np.array(faces)
        if (np.cross(f[:,0],f[:,1])*f[:,2]).sum()<0:f=f[:,::-1]
        out=np.zeros((len(f),3,12));out[:,:,:3]=f
        out[:,:,3:6]=normalize(np.cross(f[:,1]-f[:,0],f[:,2]-f[:,0]))[:,None]
        out[:,:,6:8]=[[0,0],[1,0],[1,1]]
        triangles.append(out);mats.append(finish)
    return np.vstack(triangles),np.hstack(mats).astype(np.int32)
def build():
    check();library()
    ob=Read()
    out=scratch/'milled';out.mkdir(exist_ok=True)
    def job(n):
        path=out/(n+'.npz')
        if sys.argv[1:] and family(n) not in sys.argv[1:] and path.exists():return
        r,m=get(ob,n);x,q=mill(n,r,m)
        assert len(x)>0,n
        np.savez(path,r=x,m=q)
    with ThreadPoolExecutor(max_workers=5) as pool:list(pool.map(job,ob.mesh))
    d={}
    for n in ob.mesh:
        count=sum(map(ob.count,ob.mesh[n]['primitives']))
        with np.load(out/(n+'.npz')) as a:data=a['r']
        d[n]=[count,estimate(n,count),len(data)]
    dump(scratch/'costs.json',d)
    print('original, proposal, measured', np.sum(list(d.values()),axis=0))
    totals=Counter()
    for n,(init,goal,actual) in d.items():totals[family(n)]+=actual-goal
    print(totals.most_common(30))
if __name__=='__main__':build()























