# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""A complete out-and-back rig exercise. Throws from native metadata."""
import math,json
from pathlib import Path
D=Path(__file__).resolve().parent
clips={'gear_cycle':120,'control_surfaces':96,'canopy_open':72,'shock_cone':48,'speedbrakes':72}
def fraction(clip,i):
 t=i/clips[clip]
 return .5-.5*math.cos(math.tau*t)
def commands(clip,i):
 f=fraction(clip,i)
 out={}
 if clip=='gear_cycle':
  raise ValueError('Use the registered local gear schedule')
 elif clip=='control_surfaces':
  w=math.sin(math.tau*i/clips[clip])
  for s,g in [('L',1),('R',-1)]:
   out['Aileron_'+s]=w
   out['Flap_'+s]=-g*f
   out['Stabilator_'+s]=g*w
  out['Rudder']=w
 elif clip=='canopy_open':out['Canopy']=f
 elif clip=='shock_cone':out['ShockCone']=f
 elif clip=='speedbrakes':
  for s in ['L','R','Aft']:out['SpeedBrake_'+s]=f
 return out
