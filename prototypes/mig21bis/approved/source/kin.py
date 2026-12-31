# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
import numpy as np,math
X,Y,Z=np.eye(3)
V=np.array
def unit(v):return v/np.maximum(1e-12,np.linalg.norm(v,axis=-1,keepdims=True))
def R(axis,t):
 x,y,z=unit(axis);h=math.radians(t)
 a=V([[0,-z,y],[z,0,-x],[-y,x,0]])
 return np.eye(3)+a*math.sin(h)+a@a*(1-math.cos(h))
def swing(a,b):
 a=unit(a);b=unit(b)
 return R(np.cross(a,b),math.degrees(math.acos(np.clip(a@b,-1.,1.))))
def turn(c,r):return r,c-r@c
def mul(a,b):return a[0]@b[0],a[0]@b[1]+a[1]
def move(m,p):return p@m[0].T+m[1]
def H(x,y,z):return V([x,y,z])
top=H(1.545,7.109,1.48)
axle=H(1.345,7.26,.33)
spindle=axle+.167*X
yaw=unit(Y-.186*X)
throw=91.
carrier=H(1.515,7.245,.437)
hinge=H(.20863228743,6.57,.9907875013)
def gear(t):
 leg=turn(top,R(yaw,throw*t))
 arm=mul(leg,turn(carrier,R(yaw,-87*t)))
 return leg,arm
if __name__=='__main__':
 for t in np.arange(11)/10:
  l,m=gear(t)
  print(t,move(l,carrier).round(3),move(m,axle).round(3),move(m,axle-.33*Z).round(3))


shoe=H(1.677,7.226,.653)
anchor=H(.653,7.317,1.513)
lug=H(1.51,7.304,1.061)
jack=H(.263,6.611,1.632)
eye=H(.274,6.615,.779)
def ram(a,b,m):
 d=move(m,b)
 r=swing(b-a,d-a)
 return turn(a,r),(r,d-r@b)
tip=H(1.701,7.15,1.439)
def states(f,spin=0):
 t=min(1,f/.8); d=max(0,(f-.8)*5)
 leg,arm=gear(t);leaf=turn(hinge,R(Y,-118*d+3.0*math.sin(math.pi*min(1,max(0,(f-.52)/.35)))))
 wheel=mul(arm,turn(axle,R(X,360*spin)))
 barrel,rod=ram(anchor,lug,leg)
 lift,tongue=ram(jack,eye,leaf)
 slide=t
 r=R(Y,24*slide)
 boot=mul(leg,(r,shoe-r@shoe+.343*slide*Z))
 ram2=(barrel[0],barrel[1]+.5*(rod[1]-barrel[1]))
 return dict(TipDoor=turn(tip,R(Y,77*d)),Carriage=mul(leg,(np.eye(3),.343*t*Z)),Extension=ram2,Shoe=boot,LandingGear_Main=leg,Wheel=wheel,Kingpin=arm,MainDoor=leaf,DragBrace=rod,BraceBody=barrel,DoorJack=lift,JackRod=tongue)
