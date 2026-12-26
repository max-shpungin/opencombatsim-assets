# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Preserve the P-12e inspection cameras on both subjects, including lamp vectors."""
from angles10 import point
import math

def profileD01(group):
    assert group=='profileD01'
    shots={}
    for hand,j in [('L',-1),('R',1)]:
        for label,station,height,field,ray in [
             ('profile',7.34,2.46,14.985,(j*513,761,324)),
             ('curves',8.53,1.91,6.08,(j*501,805,238)),
             ('reverse',8.53,1.91,6.08,(j*455,-829,128)),
             ('rear',11.93,1.71,5.79,(j*290,611,549))]:
            r=74.
            shots[label+'_'+hand]=dict(point((0.,7.3405-station,height),(j,0.,0.),r,
                math.degrees(2.*math.atan(.5*field/r)),21.5,'hangar',1.75,True),direction=ray,apron=True)
    return shots

def rowD01(group):
    assert group=='rowD01'
    shots={}
    for side,j in [('L',-1),('R',1)]:
        for label,d,z,x,width,r,fore,up,key in [
            ('lamp',7.694,1.725,.779,3.26,5.00,-.095,.075,(j*370,-835,260)),
            ('rows',9.244,1.745,.773,2.52,4.45,.197,.047,(j*355,871,219)),
            ('service',10.39,1.655,.758,1.61,3.30,.036,.087,(j*553,742,246)),
            ('across',9.339,1.734,.750,4.71,6.8,.22,.045,(j*259,-902,187))]:
            shots[label+'_'+side]=dict(point((j*x,7.3405-d,z),(j,fore,up),r,
                math.degrees(2.*math.atan(.5*width/r)),21.5,'hangar',1.75,True),direction=key,apron=True)
    return shots

def endsD01(group):
    assert group=='endsD01'
    shots={}
    def add(label,x,d,z,width,r,ray,key):
        shots[label]=dict(point((x,7.3405-d,z),ray,r,math.degrees(2.*math.atan(.5*width/r)),
                    0.,'hangar',1.75,True),direction=key,apron=True)
    add('trough_R',.314,2.821,1.392,1.447,1.87,(.607,.787,.108),(504,-727,329))
    add('cheek_R',.318,2.321,1.314,2.018,3.721,(.969,.248,.075),(453,675,356))
    add('fin_L',-.032,12.584,3.054,3.885,6.08,(-.964,-.186,-.279),(-396,826,289))
    add('windscreen_R',.337,4.488,1.909,1.24,2.4,(.952,.277,.15),(286,-835,419))
    add('underfin_L',-.74,11.477,1.603,2.597,3.05,(-.601,-.808,.115),(-413,802,350))
    add('latches_R',.381,2.904,1.363,2.069,4.16,(1.,-.08,.109),(346,-841,252))
    add('deflector_L',-.249,2.464,1.525,.875,1.69,(-.304,.919,.317),(-697,227,477))
    add('engine_L',-.698,11.902,1.593,3.165,5.99,(-1.,-.113,.096),(-346,-841,252))
    return shots

def hoodD03(group):
    assert group=='hoodD03'
    shots={}
    def setview(name,x,z,d,ray,r,w,lamp,at=0.):
        shots[name]=dict(point((x,7.3405-d,z),ray,r,math.degrees(2.*math.atan(.5*w/r)),
                         at,'hangar',1.75,True),direction=lamp,apron=True)
    setview('plan',0,2.358,5.877,(0.,.00001,1.),22.,1.27,(328,768,525))
    setview('head',0,2.255,5.86,(0.,1.,.427),5.,1.307,(-617,547,530))
    for h,j in [('L',-1),('R',1)]:
        def view(name,x,z,d,b,v,r,w,key,at=0.):
            setview(name+'_'+h,x*j,z,d,(j,b,v),r,w,(key[0]*j,key[1],key[2]),at)
        view('profile',.31,2.24,5.945,0,0,24,1.279,(592,742,388))
        view('joint',.442,2.102,6.021,0,0,7.4,.476,(734,-597,421))
        view('rake',.439,2.116,6.015,-.94,.085,2.8,.67,(251,908,217))
        for name,at in [('shut',0.),('lift',1.2),('open',2.6)]:
            view(name,.40,2.213,6.052,.104,.114,3.8,1.198,(652,535,485),at)
    return shots

def supportsD02(group):
    assert group=='supportsD02'
    frames={}
    def shot(name,x,z,d,ray,r,w,key,at=0.,rig='hangar'):
        frames[name]=dict(point((x,7.3405-d,z),ray,r,math.degrees(2.*math.atan(.5*w/r)),
                              at,rig,1.75,True),direction=key,apron=True)
    for h,j in [('L',-1),('R',1)]:
        def frame(k,x,z,d,u,b,v,r,w,key,at=0.,rig='hangar'):
            shot(k+'_'+h,x*j,z,d,(j*u,b,v),r,w,(key[0]*j,key[1],key[2]),at,rig)
        frame('face',.533,1.377,6.16,.012,1.,.047,2.22,1.092,(230,875,385))
        frame('slot',.487,1.405,6.171,.024,1.,.073,1.8,.583,(346,850,455))
        frame('low',.483,1.409,6.17,.048,1.,-.235,1.63,.674,(199,895,-343))
        frame('high',.498,1.459,6.157,.038,.86,.344,1.75,.844,(-255,728,588))
        frame('installed',.688,1.477,6.194,.28,1.,-.175,5.,2.98,(587,512,625),7.5,'sky')
        frame('quarter',.635,1.471,6.174,.196,1.,.117,3.22,1.977,(-340,800,497))
        frame('backlit',.536,1.397,6.15,-.005,1.,-.051,2.27,1.192,(-480,-540,833),21.5)
    shot('both',0,1.243,6.095,(.017,.751,-.586),4.35,1.643,(-366,806,-425),21.5)
    shot('over',0,1.478,6.143,(0,.809,.55),17.48,1.653,(226,560,798),21.5)
    shot('below',0,1.26,6.12,(0,.833,-.559),17.48,1.503,(-269,728,-629),21.5)
    shot('front',0,1.45,6.12,(0,1,.086),17.48,2.117,(-121,920,272),21.5)
    shot('threequarter',-.507,1.405,6.145,(-.035,1.,.139),3.6,1.364,(-362,897,286))
    shot('tarmac',0,1.44,6.085,(0,1.,-.079),8.1,3.50,(-531,617,570),0.,'sky')
    return frames

def ventralD02(group):
    assert group=='ventralD02'
    out={}
    def shot(key,x,d,y,look,r,w,lamp):
        out[key]=dict(point((x,7.3405-d,y),look,r,math.degrees(2*math.atan(w/(2*r))),
                     21.5,'hangar',1.75,True),direction=lamp,apron=True)
    # A tiny horizontal component fixes the yaw of the nadir view.
    shot('belly',0,6.296,1.11,(-.000001,0.,-1.),27.,5.97,(-297,661,-602))
    shot('both_lips',0,6.381,1.139,(-.000001,0.,-1.),16.,2.704,(448,548,-742))
    for side,j in [('L',-1),('R',1)]:
        shot('return_'+side,j*.428,6.452,1.172,(j*.00001,0,-1.),7.25,1.465,(j*512,566,-646))
        shot('oblique_'+side,j*.55,6.664,1.144,(j*.656,.37,-1.),12.,4.187,(j*270,497,-685))
        shot('low_joint_'+side,j*.45,7.105,1.22,(j*.973,.16,-.97),15.,5.034,(j*417,-668,-378))
    return out

def skinD01(group):
    assert group=='skinD01'
    result={}
    def shot(key,x,d,z,ray,r,f,direction):
        result[key]=dict(point((x,7.3405-d,z),ray,r,f,25.,'hangar',1.75,True),direction=direction)
    for hand,j in [('L',-1),('R',1)]:
        shot('quarter_'+hand,j*.355,9.845,1.546,(j*.785,.652,.545),18.42,25.75,(j*519,732,493))
        shot('side_'+hand,j*.473,9.88,1.597,(j,.013,.135),19.56,27.49,(j*190,-703,457))
        shot('fairing_'+hand,j*.496,8.762,1.695,(j*.862,.421,.482),10.21,35.15,(j*285,774,261))
        shot('aft_'+hand,j*.55,11.965,1.647,(j,.32,.396),9.96,32.,(j*419,-632,386))
    return result

def installedD(group):
    # Context, opposing sun, and a second set of grazing heel views.
    shots={}
    for h,s in [('L',-1),('R',1)]:
        def place(name,x,d,z,axis,r,w,key,pose=0.):
            ray=(axis[0]*s,axis[1],axis[2])
            shots[name+'_'+h]=dict(point((x*s,7.3405-d,z),ray,r,
                math.degrees(2.*math.atan(.5*w/r)),pose,'hangar',1.75,True),
                direction=(key[0]*s,key[1],key[2]),apron=True)
        place('wrap',.74,9.282,1.708,(1.,.041,.118),5.,4.66,(268,-732,284))
        place('panels',.74,11.387,1.67,(1.,-.201,.119),5.,4.48,(412,-737,327))
        place('covers',.716,11.856,1.606,(1.,-.23,.246),2.35,2.38,(302,804,278))
        place('bank',.73,10.489,1.615,(1.,-.249,.198),2.12,1.537,(258,-779,413))
        place('shoulder',.655,8.814,1.757,(.528,-.781,.165),4.3,3.9,(293,-730,366))
        place('spine',.35,9.444,1.952,(.62,.55,.829),6.55,5.78,(206,-862,169))
        place('ribs',.039,12.338,3.039,(1.,.048,.013),4.11,3.792,(324,-846,296))
        place('root',.038,12.13,2.297,(.69,-.77,.134),3.74,2.881,(257,716,355))
        place('sill',.417,5.883,2.172,(1.,.065,.184),5.,2.67,(249,-874,369))
        for tag,t in [('closed',0.),('part',1.2),('raised',2.6)]:
            place('cut_'+tag,.422,6.044,2.165,(.64,-.815,.148),2.43,.954,(407,-729,372),t)
    return shots

def motionD(group):
    # Native 24 fps UE frames. No image interpolation or geometry swap.
    frames={}
    def shot(ch,x,d,y,view,r,w,key,t=0.):
        name='take%d_%04d'%(ch,len(frames))
        frames[name]=dict(point((x,7.3405-d,y),view,r,math.degrees(2*math.atan(.5*w/r)),
                           t,'hangar',1.75,True),direction=key,apron=True)
    def ramp(count):
        return (.5-.5*math.cos(math.pi*i/(count-1)) for i in range(count))
    # Cross the port shoulder in light from the nose.
    for f in ramp(72):
        shot(1,-.44,8.48+.79*f,1.813,(-1.,.28-.46*f,.026+.129*f),
             6.6,6.85-.62*f,(-394,807,273),21.5)
    # A slow travelling close view of the fasteners, port and covers.
    for f in ramp(132):
        shot(2,-.726,8.525+3.271*f,1.668,(-1.,.182-.407*f,.124),
             3.75,2.86,(-302,761,303),21.5)
    # Closed glass-facing edge. Keep a stable yaw as the lens rises.
    for f in ramp(72):
        shot(3,.315*(1-f),5.935,2.294+.061*f,(1.00001-f,.019*(1.00001-f),.043+1.19*f),
             5.1,1.34,(354,619,438))
    # Actual 0 through 5 s inspection track. Keep the viewpoint locked.
    for i in range(121):
        shot(4,.413,6.042,2.199,(1.,.083,.091),3.85,1.226,(547,-601,417),i/24.)
    for f in ramp(84):
        shot(5,-.519,6.203,1.413,(-.037,1.,.191-.657*f),
             2.13,1.08-.21*f,(-309,826,312))
    for f in ramp(72):
        shot(6,-.444,6.421,1.182,(-.033*(.537-.534*f),.537-.534*f,-1.),
             5.19,1.667,(-512,566,-646),21.5)
    return frames

def select(group):
    if group=='shapeD':
        plates={}
        for shot,keys in ((profileD01,'curves_L reverse_R rear_R'),(hoodD03,'plan joint_R open_R lift_L profile_L rake_R'),(endsD01,'underfin_L')):
            batch=shot(shot.__name__)
            plates.update({name:batch[name] for name in keys.split()})
        return plates
    return globals()[group](group)
