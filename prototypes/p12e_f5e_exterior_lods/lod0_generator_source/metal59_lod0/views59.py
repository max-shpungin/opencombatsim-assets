# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Inspection of the splitter, bleed slot, LEX root and both lower skins."""
import math
from angles10 import point
def select(group,views):
    frames={}
    def take(k,x,d,y,eye,w,sun,r=2.8,t=23.,power=3.36,large=False,roll=0):
        params=point((x,7.3405-d,y),eye,r,math.degrees(2.*math.atan(w/(2.*r))),t,'hangar',power,True)
        frames[k]=dict(params,direction=sun,apron=True,luma=.019,large=large)
        if roll:frames[k]['roll']=roll
    for side,j in [('R',1),('L',-1)]:
        def view(key,x,d,y,eye,w,sun=(410,729,-569),**kw):
            take(key+'_'+side,x*j,d,y,(eye[0]*j,*eye[1:]),w,(sun[0]*j,*sun[1:]),**kw)
        if group=='E59nose' or (side=='R' and group=='E59quick'):
            view('edge',.538,6.209,1.148,(-.115,.08,-1.),.542,r=2.)
            view('edge_in',.534,6.255,1.151,(.026,.159,-1.),.628,(-380,477,-729),r=3.2)
            view('corner',.545,6.208,1.137,(-.356,.58,-1.),.59,r=2.1)
            view('slot',.49,6.242,1.355,(.095,1.,-.039),.739,(265,877,310),r=1.85)
            view('slot_high',.48,6.242,1.417,(.054,1.,.333),.821,(242,751,542))
            view('slot_low',.483,6.318,1.335,(-.025,1.,-.274),.65,r=1.78)
            view('strut',.467,6.373,1.376,(.021,1.,-.103),.465,(341,886,275),r=2.25)
            view('top',.518,6.16,1.665,(-.034,.089,1.),.665,(248,597,754))
            view('face',.65,6.267,1.379,(.507,1.,.104),1.48,(507,816,214),r=2.5)
        if group=='E59details':
            view('toe',.531,6.162,1.151,(-.053,-.041,-1.),.451,r=1.5,roll=208.*j)
            view('lower2',.531,6.168,1.151,(-.053,-.041,-1.),.488,r=1.5,roll=184.*j)
            view('skim',.532,6.162,1.663,(-.04,.425,1.),.643,(215,469,706),r=1.5,roll=9.*j)
            view('upper',.533,6.145,1.670,(-.056,.07,1.),.437,(121,487,519),r=1.25,roll=142.*j)
            view('bridges',.478,6.351,1.382,(.061,1.,.015),.54,(460,836,185),r=1.835)
            view('line',1.118,7.458,1.213,(.044,.046,-1.),2.04,(245,672,-653),r=4.1,roll=-33.*j)
            view('centre',.318,6.735,1.124,(.038,.51,-1.),1.228,(380,676,-392),r=2.95,roll=9.*j)
            view('aft',.803,8.36,1.22,(.25,-.499,-1.),1.604,(-306,490,-786),r=3.0)
            view('under',.41,7.165,1.069,(.011,-.368,-1.),1.358,(446,657,-397),r=3.82)
        if group=='E59roots' or (side=='R' and group=='E59quick'):
            view('lex',1.024,7.348,1.125,(.003,-.001,-1.),2.027,(-295,445,-716),r=5.95)
            view('root',.972,7.062,1.182,(.49,.048,-1.),1.795,(470,-786,-371))
            view('angle',.936,7.111,1.117,(.955,.189,-1.),1.85,(721,537,-387))
            view('root_high',.988,7.487,1.209,(.752,.08,-.425),2.056,(749,-341,-371))
            view('joint',.372,6.764,1.12,(.193,.73,-1.),1.498,(750,411,-474),r=3.4)
            view('fold',.297,6.737,1.199,(-.15,.422,-1.),1.168,(-728,-352,-519))
            view('lip',.532,6.412,1.117,(.002,0.,-1.),1.35,(524,593,-575))
            view('land',.643,7.204,1.115,(.062,0.,-1.),1.52,(-718,445,-332))
        if group=='E59plain' and side=='R':
            allv=select('E59nose',views)|select('E59roots',views)|select('E59details',views)
            for k in 'toe upper edge slot strut lex angle fold joint aft'.split():
                name=k+'_R'
                frames[name]=allv[name]
    if group=='E59context':
        for src,labels in [('E58close','intake_panels under_nose bay_edge intake_rake return_fold'),
                         ('E58belly','general keel longitudinal throat_L throat_R'),
                         ('E58protection','whole body brow_L brow_R mouth_L mouth_R seam_L seam_R vents_closed_L vents_open_R')]:
            group_views=views(src)
            for k in labels.split():frames[k]=group_views[k]
    if not frames:raise KeyError(group)
    return frames
