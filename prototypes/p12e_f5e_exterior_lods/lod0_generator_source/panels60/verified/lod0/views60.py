# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Matched ventral installation views. Positions in metres, station increasing aft."""
from angles10 import point
import math
def select(group,views):
    frames={}
    for hand,s in [('L',-1),('R',1)]:
        def look(key,x,z,y,a,b,w,r,light=(510,-451,-650),roll=0,power=3.36,large=False):
            args=point((x*s,7.3405-z,y),(a*s,b,-1.),r,math.degrees(2.*math.atan(w/(2.*r))),23.,'hangar',power,True)
            f=dict(args,direction=(s*light[0],*light[1:]),apron=True,luma=.019,large=large)
            if roll:f['roll']=roll*s
            frames[key+'_'+hand]=f
        if group in ('E60panel','E60fast'):
            look('cover',.497,6.732,1.112,.174,-.050,.98,2.95,(544,587,-486),roll=10.)
            look('corner',.433,6.635,1.106,.035,.521,1.067,3.55,(-248,630,-497),roll=6.)
            look('form',.504,6.932,1.115,.008,.0,1.996,7.5,(787,385,-550))
            look('frame',.482,7.095,1.089,.10,.682,1.128,4.56,(-537,-711,-389))
            look('bay',.541,7.586,1.092,.142,-.004,1.732,4.,(361,-515,-636))
        if group=='E60check':
            look('grazing',.495,6.883,1.103,.624,-.223,1.90,3.65,(664,-443,-281))
            look('inside',.443,6.985,1.109,-.32,.376,1.464,3.75,(-533,471,-460))
            look('contact',.807,7.185,1.153,.895,.132,.91,3.8,(533,550,-278))
            look('reach',.328,7.079,1.1,.056,.037,.793,2.8,(109,787,-421))
            look('lamp',.661,7.244,1.086,.275,-.04,.829,2.6,(-661,-523,-443))
            look('ahead',.57,6.678,1.12,.215,.799,2.22,3.35,(-405,707,-355))
            look('rake',.571,7.299,1.099,.28,-.758,2.564,4.14,(437,692,-387))
    if group in ('E60panel','E60fast'):
        for key,a,b,w,r,light,roll in [
            ('pair',.002,0.,4.021,14.,(415,-622,-464),0.),
            ('offaxis',.152,-.04,4.645,14.,(686,256,-529),-14.8)]:
            args=point((0.,7.3405-7.644,1.107),(a,b,-1.),r,math.degrees(2.*math.atan(w/(2.*r))),23.,'hangar',3.3,True)
            frames[key]=dict(args,direction=light,apron=True,luma=.019,large=group!='E60fast',roll=roll)
    if group=='E60context':
        for src,labels in [('E59context','whole general body bay_edge intake_panels longitudinal seam_L seam_R vents_closed_L vents_open_R mouth_L brow_R'),
                            ('E59details','toe_R upper_L bridges_L under_R line_L line_R centre_R'),
                            ('E59roots','joint_L joint_R fold_R lip_L land_R root_high_L')]:
            refs=views(src)
            for k in labels.split():frames[k]=refs[k]
    if group=='E60plain':
        for k,v in (select('E60panel',views)|select('E60check',views)).items():
            if k in ['cover_L','frame_R','inside_L','form_L','corner_R','contact_R','lamp_L','reach_R']:frames[k]=v
    if not frames:raise ValueError(group)
    return frames
