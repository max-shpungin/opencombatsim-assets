# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Fixed triples and focused auxiliary fits in UE 5.9, all in metres."""
from angles10 import point
import math

def select(group,views):
    scene={}
    def preset(name,keys):
        src=views(name)
        for key in keys.split():scene[key]=src[key]
    def look(key,x,d,z,axis,r,width,lamp,time=34.05,ev=1.75):
        scene[key]=dict(point((x*s,7.3405-d,z),(s*axis[0],*axis[1:]),r,
            math.degrees(2*math.atan(.5*width/r)),time,'hangar',ev,True),
            direction=(s*lamp[0],*lamp[1:]),apron=True,large=True,luma=.019)
    if group=='E57rake':
        for h,s in [('L',-1),('R',1)]:
            look('profile_'+h,.676,6.747,1.461,(1.,0.,-.006),9.74,2.193,(491,149,852),ev=2.07)
            look('line_'+h,.702,6.744,1.422,(1.,.365,-.087),5.82,2.225,(396,465,832),ev=2.02)
            look('low_'+h,.738,6.354,1.65,(1.,.182,-.108),3.96,1.255,(498,-271,822),ev=1.96)
            look('glint_'+h,.64,6.523,1.646,(1.,-.21,.136),3.57,1.552,(384,885,268),ev=1.96)
            look('split_'+h,.58,6.512,1.719,(.749,.953,.434),3.35,1.723,(455,-808,369),ev=2.07)
        return scene
    if group=='E57check':
        preset('E55airframe','photo body wing_skin_L shoulder_L valley_L')
    elif group=='E57plan':
        preset('E55airframe','whole photo body body_reverse reverse_key entry hood_plan rear_three tail_plan '
              'wing_skin_L wing_skin_R shoulder_L shoulder_R valley_L valley_R rail_plan_L rail_plan_R receiver_L receiver_R')
    elif group=='E57front':
        preset('E55intake','wide_join underplan mouth_L mouth_R brow_L brow_R plate_L plate_R along_L along_R '
              'sill_L sill_R flare_L flare_R low_turn_L low_turn_R high_break_L high_break_R')
    elif group!='E57joints':raise KeyError(group)
    if group in ('E57joints','E57check'):
        for h,s in [('L',-1),('R',1)]:
            if group=='E57check' and h=='R':continue
            for key,t in [('closed',34.05),('open',7.55)]:
                look('vents_'+key+'_'+h,.778,10.886,1.516,(1.,-.361,.128),2.48,1.57,(609,-711,462),t)
            look('crest_'+h,.93,6.912,1.51,(.928,.305,.249),2.66,1.53,(543,-327,738))
            look('sweep_'+h,.76,8.796,1.653,(.359,-.262,1.),6.98,5.832,(750,500,321))
            look('under_'+h,.82,8.55,1.24,(.761,.292,-.714),6.1,4.71,(749,418,-544))
            if group=='E57check':continue
            look('seam_'+h,.763,9.558,1.485,(.932,.216,.235),3.55,2.948,(498,759,443))
            look('lamp_'+h,.956,6.901,1.482,(.748,-.926,.042),1.76,.827,(671,713,308))
            look('wheel_'+h,.735,8.958,1.182,(.624,-.421,-.842),2.85,2.496,(616,-619,-511),23.)
            look('row_'+h,.79,10.967,1.544,(.717,-.667,.38),3.13,2.453,(655,653,410))
    return scene
