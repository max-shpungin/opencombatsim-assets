# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Independent inspection commands in seconds. No flight or systems model."""
from dataclasses import dataclass,field,asdict
from math import sin,cos,pi,tau

FPS=60
DURATION=118
TAGS=('Nose','Main_L','Main_R')
ROLL=4.0
DOORS={
    'NoseDoor_Forward':(-101.5,True),
    'NoseDoor_Aft':(-106.,False),
    'MainDoor_Inboard_L':(-99.,True),
    'MainDoor_Inboard_R':(99.,True),
    'TrunnionDoor_L':(112.,False),
    'TrunnionDoor_R':(-112.,False)}


def ease(t,a,b):
    f=max(0.,min(1.,(t-a)/(b-a)))
    return f*f*(3-2*f)


def ramp(t,a,b):
    f=max(0.,min(1.,(t-a)/(b-a)))
    return f**3*(10+f*(6*f-15))


def pulse(t,a,b,c,d):
    return ramp(t,a,b)-ramp(t,c,d)


def bell(t,a,b,c):
    return ramp(t,a,b)-ramp(t,b,c)


@dataclass
class Gear:
    doors:dict=field(default_factory=lambda:{k:0. if controlled else 1. for k,(_,controlled) in DOORS.items()})
    folds:dict=field(default_factory=lambda:dict.fromkeys(TAGS,0.))
    compression:dict=field(default_factory=lambda:dict.fromkeys(TAGS,0.))
    unloaded:dict=field(default_factory=lambda:dict.fromkeys(TAGS,0.))
    approach:dict=field(default_factory=lambda:dict.fromkeys(TAGS,0.))
    hike:float=0.
    yaw:float=0.
    distance:float=0.
    steering:bool=True
    alternate:bool=False

    def values(self):
        return asdict(self)


@dataclass(frozen=True)
class HookCycle:
    press:float
    withdrawn:float
    drop:float
    reset:float
    seated:float
    engage:float
    locked:float

    def admitted(self,lever_down=None,safety_pin=False):
        # Read the selector at the command edge. A change after release
        # cannot pull the hook back up. Leg and door angles are separate.
        if lever_down is None:lever_down=selector_down(self.press)
        return lever_down and not safety_pin


def selector_down(t):
    # Inspection inputs only. Select UP before the dehike delay begins.
    return not (15.<=t<34. or 75.<=t<85.)


ARRIVAL=HookCycle(39.45,39.76,39.81,44.2,46.44,46.56,46.96)
HIKED=HookCycle(108.35,108.66,108.71,113.85,115.98,116.08,116.48)


# Each free leaf has an independent pickup and stop. Poses are given as
# fractions open, not time-reversed copies of a gear-up sweep.
def gear(t,*,lever_down=None,safety_pin=False):
    state=Gear()
    # The final hike returns on an admitted hook command. Overrides
    # isolate the hook circuit, leaving other gear commands unchanged.
    last=ramp(t,105.5,107.25)
    if HIKED.admitted(lever_down,safety_pin):last-=ramp(t,HIKED.press,110.45)
    state.hike=pulse(t,10.6,12.06,13.2,14.45)+pulse(t,68.4,70.4,75,78)+last
    state.distance=ROLL*pulse(t,41.38,46.3,50.25,56.35)
    state.alternate=85<=t<105
    service=pulse(t,61.1,62.6,65.63,67.4)
    for i,(key,(degrees,controlled)) in enumerate(DOORS.items()):
        begin=[0,0,.042,.105,0,0][i]
        end=[1.04,0,1.13,1.16,0,0][i]
        final=[5.98,5.92,6.,5.91,5.99,5.941][i]
        close=[4.95,4.93,4.88,4.91,4.97,4.91][i]
        if 15<=t<34 or 78<=t<85:
            u=t-(15 if t<34 else 78)
            state.doors[key]=(ramp(u,begin,end) if controlled else 1.)-ramp(u,close,final)
        elif 34<=t<40:
            u=t-34
            state.doors[key]=ramp(u,[.013,0,.075,.058,.012,.062][i],
                                 [1.075,1.009,1.16,1.097,1.07,1.104][i])
            if controlled:
                state.doors[key]-=ramp(u,[4.95,0,4.88,4.92,0,0][i],[6.,0,5.94,5.99,0,0][i])
        elif state.alternate:
            # Locks released. Downlock does not initiate powered reclosure.
            state.doors[key]=ramp(t,85+.09*i,87.03+.075*i)
            if controlled: state.doors[key]-=ramp(t,103.08+begin,104.84+begin)
        elif key.startswith('MainDoor_Inboard'):
            state.doors[key]+=service
    for i,key in enumerate(TAGS):
        b=(1.16,1.21,1.21)[i]
        e=(4.70,4.82,4.82)[i]
        state.folds[key]=(ramp(t,15+b,15+e)-ramp(t,34+b,34+e)
                       +ramp(t,78+b,78+e)-ramp(t,87.94+.25*i,98.36+.31*i))
        contact=[41.33,40.23,40.49][i]
        # The small final pitch/roll cue on the ground-test cradle brings
        # the port main onto the runway first. The earlier free-gear
        # sequence has an independent in-air datum and no runway.
        state.approach[key]=(.176,.043,.061)[i]*pulse(t,35.8,38.68,39.62,contact)
        state.approach[key]+=.075*pulse(t,94.82,98.56,98.99,99.54)
        state.unloaded[key]=pulse(t,14.52,15.,contact,contact+.20)+pulse(t,74.45,75.,99.54,99.97)
        def response(t0):
            return (bell(t,t0,t0+.36,t0+.82)-.24*bell(t,t0+.82,t0+1.12,t0+1.4)+
                       .088*bell(t,t0+1.4,t0+1.61,t0+2.00))
        state.compression[key]=response(contact)+.42*response(99.62)
    state.steering=not state.alternate and state.unloaded['Main_R']==0.
    if state.steering:
        state.yaw=(23*pulse(t,56.64,57.58,57.82,58.61)-18*pulse(t,58.61,59.29,59.58,60.45)
                  +14*pulse(t,70.54,71.6,71.91,72.79)-11.5*pulse(t,72.79,73.36,73.61,74.38))
    return state


LINE_TRAVEL=.880
LINE_RFU=(0.,-1.,0.)
LINE_STOWED=.027


def chute(t):
    # T-handle first catches the bridle. The other end of the interval
    # rewinds the inspection rig only. No airborne recovery is implied.
    return dict(catch=pulse(t,46.82,47.06,53.32,53.62),
                latch=pulse(t,47.11,47.36,52.98,53.28),
                lid=pulse(t,47.41,48.13,52.10,52.92),
                bundle=pulse(t,48.17,48.90,51.04,52.02))


def power(t):
    """Control examples only. 4.8 s requests lights without NAV. No motion."""
    nav=5.22<=t<63 or 68.2<=t<84.5
    # Fig 1-66. FLASH leaves the auxiliary and fuselage lamps steady.
    # One illustrative pulse per second. Soften the edges like a filament.
    flashing=8.7<=t<13.7
    phase=(t-8.7)%1.
    blink=1.-pulse(phase,.525,.570,.95,.997) if flashing else 1.
    request=(4.8<=t<15 or 34<=t<60.55 or 70<=t<75)
    down=max(gear(t).folds.values())<1.e-9
    enabled=nav and request and down
    # Legs arrive at 38.70 and 38.82 s. The lamp leaves the recess after
    # the last down stop. Inboard doors can finish seating independently.
    high=38.85<=t<40.49
    cycle=73*pulse(t,5.32,6.43,15.,16.09)+85*ramp(t,38.85,39.89)
    cycle-=12*ramp(t,40.49,41.15)+73*ramp(t,60.55,61.67)
    cycle+=73*pulse(t,70,71.08,75.,76.11)
    return dict(nav=nav,nav_mode='FLASH' if flashing else 'BRT' if nav else 'OFF',
                primary=blink*nav,tail=blink*nav,auxiliary=float(nav),fuselage=float(flashing),
                formation=8.35<=t<63,beacon=4.46<=t<64,request=request,legs_down=down,
                angle_deg=cycle,beam=('landing' if high else 'taxi') if enabled and cycle>12 else 'off',
                level=(9.5 if high else 1.42) if enabled and cycle>12 else 0.,
                sweep_rad=t*tau*.95)

