# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Verify independent ground pose inputs on the empty aircraft. No load solver."""
import sys,json,math
from pathlib import Path
import numpy as np
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'underside')]
from fit import Assembly,Contacts
from events import Gear
from suspension import TAGS,CRUSH,gear_pose,flexline,scissors
from reader import PARK,OUT
from rolling import mesh_ids

# Ranges are small displacement probes relative to the nominal static
# load, not force-to-travel calibrations or predictions of real bank.
CASES=[
 ('left turn',12,(0,-.13,.60),(0,0,0)),
 ('right turn',-12,(0,.60,-.13),(0,0,0)),
 ('braking',0,(.65,-.12,-.12),(0,0,0)),
 ('starboard rise',0,(0,0,.52),(0,0,.040))]


def study(assembly):
    a=Assembly(assembly)
    assert not any(n.startswith(('Gauge_','GroundSafety_','ServiceGauge_')) for n in a.rest)
    assert len(a.rest)==379
    tyres={tag:np.array([tuple(v) for v in a.geom['Carcass_'+tag][0]]).T for tag in TAGS}
    c=Contacts(a)
    def length(k,u):
        chain=flexline(k,u)
        return sum((j-i).length for i,j in zip(chain,chain[1:]))
    nominal={tag:length(tag,0.) for tag in TAGS}
    samples={}
    peak=0.
    for title,steer,compression,height in CASES:
        measures=[]
        for j in range(49):
            scale=math.sin(math.pi*j/48)**2
            g=Gear()
            g.yaw=steer*scale
            g.compression={key:k*scale for key,k in zip(TAGS,compression)}
            g.approach={key:k*scale for key,k in zip(TAGS,height)}
            p=gear_pose(a,g)
            body=p['F5E_1986']
            forward_z=body[2][1]
            right_z=body[2][0]
            m=dict(scale=scale,steer_deg=g.yaw,pitch_nose_up_deg=math.degrees(math.asin(forward_z)),
                   roll_right_down_deg=math.degrees(math.asin(-right_z)),axial_compression_mm={},ground_height_mm={},
                   tread_error_mm={},hose_error_mm={},knee_error_mm={})
            trees={}
            for tag in TAGS:
                tyre='Carcass_'+tag
                tr=a.world(tyre,p)
                floor=(np.asarray(tr[2][:3])@tyres[tag]).min()+tr[2][3]
                m['ground_height_mm'][tag]=1000*g.approach[tag]
                delta=(float(floor)-g.approach[tag])*1000
                m['tread_error_mm'][tag]=delta
                peak=max(peak,abs(delta))
                value=CRUSH[tag]*g.compression[tag]
                m['axial_compression_mm'][tag]=1000*value
                m['hose_error_mm'][tag]=1000*abs(length(tag,-value)-nominal[tag])
                loc=scissors(tag,-value)
                m['knee_error_mm'][tag]=1000*max(abs((loc[k]-loc[2]).length-loc[3]) for k in (0,1))
                assert m['knee_error_mm'][tag]<.01 and m['hose_error_mm'][tag]<.01
                leaves=(['NoseDoor_Forward','NoseDoor_Aft'] if tag=='Nose' else [
                    s+tag[-1] for s in ['MainDoor_Inboard_','MainDoor_Strut_','TrunnionDoor_']])
                for member in mesh_ids(a,tag):
                    for fixed in leaves:c.pair(member,fixed,j,p,trees)
                    if not member.startswith(('Wheel_','Carcass_')):
                        c.pair(member,tyre,j,p,trees)
                c.pair('ScissorTop_'+tag,'ScissorFoot_'+tag,j,p,trees)
            measures.append(m)
        samples[title]=dict(peak=measures[24],poses=measures)
        print(title,'pitch',measures[24]['pitch_nose_up_deg'],'roll',measures[24]['roll_right_down_deg'])
    assert samples['left turn']['peak']['roll_right_down_deg']>.3
    assert samples['right turn']['peak']['roll_right_down_deg']<-.3
    assert samples['braking']['peak']['pitch_nose_up_deg']<-.25
    assert samples['starboard rise']['peak']['roll_right_down_deg']<0
    print(c.count,'pairs',len(c.hits),'contacts',peak,'mm max tread error',str(c.hits)[:230])
    assert peak<.01 and not c.hits
    (assembly.parent/'response.json').write_text(json.dumps(dict(aircraft=a.sha,source='Displacement tests only',
         cases=samples,samples=196,comparisons=c.count,contacts=c.hits,peak_tread_error_mm=peak),indent=2))


if __name__=='__main__':
    study((OUT/'formation' if '--stage' in sys.argv else OUT)/PARK)
