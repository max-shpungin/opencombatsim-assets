# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Work in installed millimetres. Material identifiers refer to the source before atlas packing."""
from data49 import *
from scipy.interpolate import CubicSpline,PchipInterpolator
from scan49 import pieces
base=np.array([0.,0.,7340.5])

def read(folder,name):
    a=np.load(folder/(name+'.npz'))
    t=a['r'].astype(float)
    t[:,:,:3]=t[:,:,:3]*1000+base
    return t,a['m']

def save(folder,name,t,m):
    t=t.copy()
    t[:,:,:3]=(t[:,:,:3]-base)*.001
    np.savez(folder/(name+'.npz'),r=t,m=m)

def join(t,m,*sets):
    return np.vstack([t,*[a for a,b in sets]]),np.concatenate([m,*[b for a,b in sets]]).astype('i')

def panel(x,y,d):
    return np.stack(np.broadcast_arrays(x,y,d),axis=-1)
def ease(t):
    t=np.clip(t,0.,1.)
    return t*t*(3.-2.*t)
def normals(p):return normalize(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))
def smooth(t):
    p=t[:,:,:3]
    _,ix=np.unique(p.reshape(-1,3).round(4),axis=0,return_inverse=True)
    ix=ix.reshape(-1,3)
    n=normals(p);v=np.zeros((ix.max()+1,3))
    u=normalize(np.roll(p,-1,axis=1)-p)
    w=np.arccos(np.clip((-np.roll(u,1,axis=1)*u).sum(2),-1,1))
    np.add.at(v,ix,w[:,:,None]*n[:,None])
    t[:,:,3:6]=normalize(v)[ix]
    return t

def quad(a,b,k,axis=None,reverse=False,uv=None,avg=True):
    # Matched curves in the same direction. Give the long lands smooth
    # normals while retaining the break against their edge rolls.
    def grid(a,b):
        return np.array([[a[:-1],b[:-1],b[1:]],[b[1:],a[1:],a[:-1]]]).transpose(2,0,1,3).reshape(-1,3,a.shape[-1])
    p=grid(a,b)
    t=np.zeros((len(p),3,12))
    t[:,:,:3]=p
    t[:,:,6:8]=grid(*uv)/4096 if uv is not None else [[.1,.1],[.9,.1],[.9,.9]]
    t[:,:,3:6]=normals(p)[:,None]
    if axis is not None:reverse=((t[:,0,3:6]*np.array(axis)).sum(1).mean()<0)
    if reverse:
        t=t[:,::-1].copy()
        t[:,:,3:6]*=-1
    if avg:smooth(t)
    return t,np.full(len(t),k,np.int32)

def fore(d):return 3742+(d-7200)*.56

def rebuild(folder):
    from screen50 import pane,deck
    pane(folder)
    t,m=read(folder,'Airframe')
    t,m=deck(t,m)
    from coaming50 import rebuild as rails
    t,m=rails(folder,t,m)
    save(folder,'Airframe',t,m)
    from mirror50 import fit
    fit(folder)
    from backing50 import fit as inner
    inner(folder)
