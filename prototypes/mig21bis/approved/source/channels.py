# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Review-only local TRS action written to scratch. Retains native rigid joints."""
from parts import np,append
def add_gear(d,b,schedule,rename=lambda k:k):
 lookup={n['name']:i for i,n in enumerate(d['nodes'])}
 animation=dict(name='gear_cycle',channels=[],samplers=[])
 frames=schedule['frames'];fps=schedule['fps'];keys=frames[0]['local']
 clock=append(d,b,np.arange(len(frames),dtype='<f4')/fps)
 d['accessors'][clock].update(min=[0.],max=[(len(frames)-1)/fps])
 for key in keys:
  pose=np.asarray([f['local'][key] for f in frames],'<f4');q=pose[:,3:].copy()
  for i in range(1,len(q)):
   if np.dot(q[i],q[i-1])<0:q[i]*=-1
  for path,val in [('translation',pose[:,:3]),('rotation',q)]:
   animation['channels'].append(dict(target=dict(node=lookup[rename(key)],path=path),sampler=len(animation['samplers'])))
   animation['samplers'].append(dict(input=clock,output=append(d,b,val),interpolation='LINEAR'))
 d.setdefault('animations',[]).append(animation)
