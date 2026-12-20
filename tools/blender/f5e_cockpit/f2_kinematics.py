"""F-5F manual clamshell fit, in the pilot authoring frame (mm).
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

The two arcs approximate the visible raised and seated profiles. These
are kinematic fits, not aircraft rigging data, forces or opening times.
"""
from math import radians, degrees, sin, cos, atan2, hypot, sqrt

FORE = 'front_canopy_clamshell'
REAR = 'rear_canopy_clamshell'
BOTH = 'tandem_canopy'
ROCKER = 'TandemCanopy_Clamshell'
PILOT = 'PilotCanopy_Frame'
AFT = 'InstructorCanopy_Frame'
LINK = 'InstructorCanopy_Balance'
DRIVE = 'PilotCanopy_Balance'
STRUT = 'PilotCanopy_Stay'
LIMIT = 38

# Node name, real pin, local turn, external input. Origins are on the
# through shaft of each pair of bearings. Local X remains world X.
PIVOTS = {ROCKER:(0,-1833,-218), LINK:(0,-1742,25), AFT:(0,-2114,-76),
          DRIVE:(0,-497,33), PILOT:(0,-776,-36), STRUT:(0,-399,60)}
SECOND = (0,-712,-18)
CHAINS = ((STRUT,DRIVE,PILOT),(ROCKER,LINK,AFT))
PARENT = {PILOT:DRIVE, LINK:ROCKER, AFT:LINK}

# Each end of the forward pair of stays rides on a real pin. The short,
# wide lift arm is inboard. The shoulder and stay maintain constant lengths.
# For the rear rocker, with t the opening angle in radians, local joint
# angle = t*(a + (b + c*t + d*t*t)/(1 + e*t + f*t*t)).
FOUR = (*PIVOTS[PILOT][1:], *SECOND[1:], *PIVOTS[DRIVE][1:], *PIVOTS[STRUT][1:])
LAWS = {ROCKER:(1,0,0,0,0,0),
        LINK:(-1,-.55,-1,-.70,0,0), AFT:(1,.55,1,.70,0,0),
        DRIVE:('4bar',0,*FOUR), STRUT:('4bar',1,*FOUR), PILOT:('4bar',2,*FOUR)}


def arms(t):
    """Intersect the two bearing circles in the YZ plane.

    A,B are on the same hood. Move the centre of the second circle by
    -R(t) AB to solve for A. Keep the branch through the stowed pair.
    """
    ay,az,by,bz,cy,cz,dy,dz = FOUR
    y,z = by-ay,bz-az
    u,v = y*cos(t)-z*sin(t),y*sin(t)+z*cos(t)
    x,h = dy-cy-u,dz-cz-v
    d = hypot(x,h)
    r = (ay-cy)**2+(az-cz)**2
    s = (by-dy)**2+(bz-dz)**2
    a = (r-s+d*d)/(2*d)
    b = sqrt(r-a*a)
    m,n = (x*a-h*b)/d,(h*a+x*b)/d
    p,q = m+cy+u-dy,n+cz+v-dz
    # Stay on the same branch throughout. Even the stowed point must
    # maintain a finite off-axis distance from the line of centres.
    x0,h0 = dy-cy-y,dz-cz-z
    first = (x0*(az-cz)-h0*(ay-cy))/hypot(x0,h0)
    assert abs(p*p+q*q-s)<1.e-7 and b>=first-1.e-7 and first>0
    def delta(y,z,u,v):
        return atan2(y*v-z*u,y*u+z*v)
    drive = delta(ay-cy,az-cz,m,n)
    stay = delta(by-dy,bz-dz,p,q)
    return drive,stay,t-drive


def turn(name,angle):
    t = radians(angle)
    law = LAWS[name]
    if law[0]=='4bar':
        return arms(t)[law[1]] if t else 0.
    a,b,c,d,e,f = law
    return t*(a+(b+c*t+d*t*t)/(1+e*t+f*t*t))


def motion(when):
    """Rigid transforms (radians, forward and vertical offset in mm)."""
    result = {}
    for chain,angle in zip(CHAINS,when,strict=True):
        for name in chain:
            theta,y,z = result.get(PARENT.get(name),(0.,0.,0.))
            _,u,v = PIVOTS[name]
            y += u*cos(theta)-v*sin(theta)
            z += u*sin(theta)+v*cos(theta)
            theta += turn(name,angle)
            y -= u*cos(theta)-v*sin(theta)
            z -= u*sin(theta)+v*cos(theta)
            result[name] = theta,y,z
        assert abs(degrees(theta)-angle)<1.e-7
    # The free eye of the stay and the second upper pin must coincide.
    def second(name):
        a,y,z = result[name]
        u,v = SECOND[1:]
        return y+u*cos(a)-v*sin(a), z+u*sin(a)+v*cos(a)
    y,z = second(PILOT)
    u,v = second(STRUT)
    assert hypot(y-u,z-v)<1.e-7
    return result
