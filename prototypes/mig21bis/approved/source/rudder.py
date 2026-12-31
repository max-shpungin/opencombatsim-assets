# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Reconstruct a tapered leading edge and three reduced hinge seats on the existing fin."""
from model import *
def anchor(z):
 return np.array([0.,11.43+1.02*(z-2.33),z])
def mount(z):
 # Triangular section, rear bearing parallel to the native pivot line.
 d=unit(H(0,1.02,1))
 c=anchor(z)
 v=V([c-H(.012,.053,0),c+H(.012,-.053,0),c+H(0,.004,0)])
 v0=v-d*.044;v1=v+d*.044
 coat=V([.385,.964])
 return combine([quad(v0,-d,coat),quad(v1,d,coat),quad([v0[0],v1[0],v1[2],v0[2]],-X,coat),quad([v0[1],v1[1],v1[2],v0[2]],X,coat)])
def fit(a,i):
 p,t,n,u=a['Rudder',0]
 f=a[F,0][0]
 def trace(p):return p[:,1]-11.43-1.02*(p[:,2]-2.33)
 if i==1:
  # Remove the kink at the last fin bay. The fin-side relief is inside
  # the rudder's neutral axis, matching the full-resolution seal.
  m=(abs(f[:,0])<.062)&(f[:,2]>2.41)&(f[:,2]<3.934)&(trace(f)>-.051)&(trace(f)<.042)
  f[m,1]+=-.017-trace(f)[m]
  m=(trace(p)<.1)&(p[:,2]>2.44)
  p[m,1]+=.010-trace(p)[m]
  p[m,0]=np.sign(p[m,0])*np.interp(p[m,2],[2.44,3.9],[.023,.014])
 elif i==2:
  m=(abs(f[:,0])<.062)&(f[:,2]>2.36)&(f[:,2]<4.02)&(trace(f)>-.032)&(trace(f)<.003)
  f[m,1]+=-.017-trace(f)[m]
  m=trace(p)<.111
  p[m,1]+=.010-trace(p)[m]
  p[m,0]=np.sign(p[m,0])*np.interp(p[m,2],[2.4,3.92],[.023,.014])
 else:return []
 return [mount(z)for z in (2.54,3.102,3.878)]
