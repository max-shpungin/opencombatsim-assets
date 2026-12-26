# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""D01. Measure the changing section on the reduced export in the handoff convention."""
from register50 import *

def section(s,h,k,sign):
    lip=surface(s,'Duct_'+h,[42])[0][:,:,2].min()*1000.
    aux=surface(s,'AuxBearing_'+h)[0][:,:,2]*1000.
    centre=.5*(aux.min()+aux.max())
    d=lip+(np.arange(260.,421.)-245.)*(centre-lip)/195.
    skin=surface(s,'Airframe',[k])[0]*1000.
    whole=Stations(skin)
    shoulders=Stations(np.vstack([skin,surface(s,'Duct_'+h,[77])[0]*1000.]))
    def sample(t):
        y=whole(t)[:,:,1].max()
        h=max(at(shoulders(t),sign*583.))
        return [t,y,h,y-h]
    control=np.array([sample(u) for u in d])
    sweep=np.array([sample(u) for u in np.arange(6400.,11300.1,10)])
    slope=np.polyfit(d,control[:,1:],1)[0]*160.
    return dict(anchors_mm=[lip,centre],guide_scale_crown_drop_px=-slope[0],
         guide_scale_shoulder_rise_px=slope[1],stations_mm=sweep.round(5).tolist(),
         gap_increases=int((np.diff(sweep[:,3])>.0005).sum()),
         crown_upturns=int((np.diff(sweep[:,1])>.0005).sum()),
         stations_raised_mm=sweep[1:][np.diff(sweep[:,3])>.0005,0].tolist())

def main():
    original=parent/'runtime'/runtime.name
    a,b=[triangles(Read(x)) for x in (original,runtime)]
    rec=dict(original=digest(original),revision=digest(runtime),
       method='Section at 583 mm off centre on both sides, every 10 mm. Highest point of the painted body excludes the fin. Scale fitted to D01f only between the lip and auxiliary opening.')
    for h,k,sign in [('L',9,-1),('R',77,1)]:
        old=section(a,h,k,sign)
        new=section(b,h,k,sign)
        p,q=[np.array(x['stations_mm']) for x in (old,new)]
        print(h,'fitted drops',old['guide_scale_crown_drop_px'],new['guide_scale_crown_drop_px'],
            'increases',new['gap_increases'],new['crown_upturns'],new['stations_raised_mm'][:5])
        print('controls',q[[0,80,180,300,360,400,420,480]].round(2).tolist())
        print('max shoulder change',abs(p[:,2]-q[:,2]).max())
        assert old['anchors_mm']==new['anchors_mm']
        assert not new['gap_increases'] and not new['crown_upturns']
        assert np.array_equal(p[:,2],q[:,2])
        assert (p[400,3]-q[400,3])>50 and new['guide_scale_crown_drop_px']>old['guide_scale_crown_drop_px']
        rec[h]=dict(before=old,after=new)
    dump(scratch/'spine-section.json',rec)
if __name__=='__main__':main()
