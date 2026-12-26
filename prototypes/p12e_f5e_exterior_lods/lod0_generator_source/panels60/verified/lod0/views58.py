# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Matched ventral inspection from the 72fbe1625439 review. Right / forward / up."""
import math
from angles10 import point
def select(group,views):
    shots={}
    def take(key,aim,eye,width,lamp,r=3.2,t=23.,large=False):
        x,d,h=aim
        shots[key]=dict(point((x,7.3405-d,h),eye,r,math.degrees(2.*math.atan(width/(2.*r))),t,
                              'hangar',2.03,True),direction=lamp,apron=True,large=large,luma=.019)
    if group in ('E58belly','E58sample','E58neutral'):
        take('convergence',(0.,6.88,1.08),(-.0005,0.,-1),3.95,(440,570,-670),9.)
        take('keel',(0.,6.89,1.06),(.02,-.132,-1.),2.25,(-325,805,-368),3.5)
        take('front_quarter',(-.28,6.86,1.14),(-.74,.813,-1.),2.11,(-200,-720,-417),2.68)
        if group=='E58belly':
            take('underside',(0.,8.1,1.14),(-.0001,.012,-1.),7.57,(-531,473,-673),20.,large=True)
            take('general',(0.,7.451,1.35),(-.000001,0.,-1),15.64,(361,629,-615),56.,large=True)
            take('user_angle',(0.,7.262,1.06),(-.032,-.11,-1),3.76,(-284,-512,-810),5.,t=0.)
            take('longitudinal',(0.,6.935,1.079),(.086,.792,-1.),2.46,(942,316,-287),4.)
            take('profile',(.39,6.755,1.086),(1.,-.178,-.166),2.11,(430,-852,-268),5.)
            for h,s in [('L',-1),('R',1)]:
                take('throat_'+h,(s*.399,6.654,1.112),(s*.27,.373,-.85),1.57,(s*765,453,-473),2.)
                take('roll_'+h,(s*.362,6.849,1.118),(-s*.192,-.23,-1),1.57,(-s*863,-366,-319),1.85)
    if group in ('E58bay','E58sample','E58neutral'):
        take('bay_plan',(-1.095,9.377,1.149),(-.0003,.0,-1),2.508,(-399,-541,-740),4.9,t=16.12)
        take('bay_sweep',(-1.12,9.417,1.138),(-.198,-1.,-.526),2.4,(-547,590,-492),3.2,t=16.12)
        take('bay_shut',(-1.041,9.378,1.156),(-.35,.619,-1),2.86,(-497,663,-466),4.2)
        if group=='E58bay':
            for h,s in [('L',-1),('R',1)]:
                take('well_open_'+h,(1.12*s,9.34,1.187),(.25*s,.364,-1.),2.73,(499*s,606,-729),3.45,t=16.12)
                take('rim_forward_'+h,(s*1.16,8.937,1.12),(-.063*s,-.336,-1.),2.16,(310*s,686,-276),3.3,t=0.)
                take('rim_aft_'+h,(s*1.16,9.817,1.137),(.063*s,.227,-1.),2.16,(-230*s,-824,-240),3.3,t=16.12)
                take('corner_'+h,(s*.852,8.963,1.124),(.501*s,.454,-.691),1.35,(-350*s,-689,-418),1.7,t=23.)
                take('back_'+h,(s*.858,9.817,1.118),(.145*s,-.603,-.708),1.44,(521*s,638,-484),1.76,t=23.)
                take('gear_'+h,(s*.907,9.37,1.143),(.352*s,.537,-1.),3.21,(521*s,638,-484),4.,t=18.7)
            take('deployed',(0.,8.1,1.154),(-.565,.515,-1),5.8,(-503,664,-370),5.,t=32.)
    if group=='E58close':
        # Near the two GLB inspection angles provided by Max, at higher
        # diffuse fill, plus a straight view matching the underside photos.
        take('intake_panels',(0.,6.73,1.131),(.0003,0.,-1),3.26,(-435,-760,-479),7.,large=True)
        take('under_nose',(0.,6.989,1.064),(.026,.09,-1.),3.86,(-708,371,-511),5.4,0.,True)
        take('bay_edge',(-1.096,9.342,1.122),(.042,.195,-1),2.37,(-372,688,-530),3.2,16.12,True)
        take('return_fold',(-1.024,9.222,1.125),(-.234,-.855,-.615),2.254,(421,760,-512),2.75,16.12,True)
        take('intake_rake',(.238,6.775,1.123),(.616,.266,-1.),2.565,(615,685,-403),3.82,23.,True)
        for v in shots.values():v.update(light=3.68)
    if group=='E58protection':
        for source,keys in [('E57plan','whole photo body'),('E57front','mouth_L mouth_R brow_L brow_R'),
                            ('E57joints','seam_L seam_R vents_closed_L vents_open_R')]:
            table=views(source)
            for key in keys.split():shots[key]=table[key]
    if not shots:raise KeyError(group)
    return shots
