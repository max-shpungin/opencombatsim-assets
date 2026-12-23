# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Equipment atlas positions in pixels. One flat pattern per kind of skin."""
LAYOUT={
  'MainDoor_Inboard':(689,1417,456,.304,.674),
  'MainDoor_Strut':(851,1417,456,1.012,.674),
  'TrunnionDoor':(1337,1417,456,.126,.33),
  'NoseDoor_Forward':(1421,1414,493,1.093,.30),
  'NoseDoor_Aft':(1421,1581,493,.394,.30)}
A,B=.574,.730
HALF=.075


def prepare(array,orm,norm):
    """Draw paint, fastener shade, die line and flush heads at true pitch."""
    import numpy as np
    from ocs_mil_std.pbr_bake import heightfield_to_opengl_normal_rgb8
    gen=np.random.default_rng(6849)
    for name,(i,j,d,w,h) in LAYOUT.items():
        width,height=round(w*d),round(h*d)
        ys,xs=np.mgrid[-8:height+9,-8:width+9]
        x=xs/d
        y=ys/d
        v=(np.minimum(.172,np.maximum(x-.351,0)*(.172/.19))
           if name=='MainDoor_Strut' else np.zeros_like(x))
        edge=np.minimum.reduce([x,w-x,y-v,h-y-v])
        fades=np.exp(-abs(edge)/.023)
        press=np.zeros_like(x)
        witness=np.zeros_like(x)
        wear=np.zeros_like(x)
        change=gen.normal(0.,.58,x.shape)
        grain=gen.normal(0.,.9,x.shape)
        def screw(a,b):
            x0,y0=round(a*d)+8,round(b*d)+8
            s=np.s_[y0-6:y0+7,x0-6:x0+7]
            r=d*np.hypot(x[s]-a,y[s]-b)
            moat=np.exp(-((r-1.37)/.47)**2)
            rim=np.exp(-((r-2.14)/.6)**2)
            witness[s]+=gen.uniform(.49,.95)*(moat*43+np.exp(-r*r/8)*13-rim*10)
            press[s]+=.42*rim-1.24*moat
            wear[s]+=np.exp(-r*r/14)*gen.uniform(.33,.98)
        def run(a,b,pitch=.063):
            count=max(1,round(np.hypot(*(np.subtract(b,a)))/pitch))
            for t in np.linspace(0.,1.,count+1):
                screw(*np.add(a,np.subtract(b,a)*t))
        for a in (0,h):
            sign=1 if a==0 else -1
            e=a+.013*sign
            if name=='MainDoor_Strut':
                run((.018,e),(.344,e))
                run((.39,e+.038*sign),(.49,e+.127*sign))
                run((.55,e+.172*sign),(w-.016,e+.172*sign),.074)
            elif name=='NoseDoor_Forward':
                run((.019,e),(.525,e),.073)
                run((.569,e),(w-.019,e),.063)
            else:
                run((.019,e),(w-.019,e),.072)
        for a in (.014,w-.014):
            b=.172 if a>w*.5 and name=='MainDoor_Strut' else 0.
            run((a,b+.054),(a,h-b-.054),.071)
        # Reinforcement rows follow the formed webs and the two pitch changes.
        if name=='MainDoor_Strut':
            for a,b in ((.351,.041),(.541,.204)):
                run((a,b),(a,h-b),.076)
            change+=np.where(x<.351,-1.9,np.where(x<.541,-.4,1.3))
            wear+=np.exp(-((y-.337)/.128)**2-((x-.69)/.191)**2)
        if name=='NoseDoor_Forward':
            for a in (A-.015,B+.015):
                run((a,.062),(a,.238),.06)
            center=np.maximum(abs(x-(A+B)/2)-(B-A)/2,abs(y-h*.5)-HALF)
            wear+=2.3*np.exp(-abs(center)/.013)
            witness+=31*np.exp(-(center/.0024)**2)
            change+=np.where(center<.0,-5,0)
            press-=.85*np.exp(-(center/.0021)**2)
            # Two rubber rubbing points and a hinge mark are geometry.
        if name=='TrunnionDoor':
            wear+=.76*np.exp(-abs(x-.094)/.026)
        p=np.s_[j-8:j+height+9,i-8:i+width+9,:]
        array[p]=np.array([173.,184.,192.])+(change+grain-fades*6.-witness-wear*6.4)[:,:,None]
        orm[p]=np.array([248.,128.,29.])+np.dstack([-4.3*wear,grain-9*wear+1.76*change,4.2*wear])
        norm[p]=heightfield_to_opengl_normal_rgb8(press+.005*grain,.80)
