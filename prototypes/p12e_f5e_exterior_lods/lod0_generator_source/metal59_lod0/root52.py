# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""E02. Fit both LEX returns entirely between outer cowl and throat.
Millimetres. Preserve the outer corner, incidence and sweep of the exposed
edge. Recompute the development and normal on each affected wedge.
"""
from cabin50 import *
from hood52 import transfer
def cheek(x,y,d):
    # The two faces have different seating curves on the lower roll.
    a=abs(x)
    roof=np.clip((y-1252.)/13.+.5,0.,1.)
    steps=[6405.,6439.,6511.,6660.,6798.,6936.,7117.,7298.,7439.,7581.]
    low=np.interp(d,steps,[35.,37.,39.,43.,16.,0.,0.,0.,0.,0.])
    high=np.interp(d,steps,[35.,37.,41.,48.,47.,28.,17.,15.,10.,0.])
    # Keep the entire .905 mounting course. Nothing outside it moves.
    return np.sign(x)*(low+(high-low)*roof)*ease((904.-a)/38.)
def inside(x,y,d):
    # Keep the rolled leading land. Ease the inside of the cowl into
    # the original throat while the outer skin retains its full width.
    take=np.interp(d,[6341.,6365.,6395.,6660.,6740.,6920.,7300.,7570.],
                      [0.,8.,15.,26.,26.,23.,14.,0.])
    return -np.sign(x)*take*ease((abs(x)-690.)/159.)*ease((y-1110.)/120.)*ease((1650.-y)/240.)
def fair(t,m):
    p=t[:,:,:3]
    idx=(m==9)
    ends=np.unique(p[~idx].reshape(-1,3),axis=0)
    w=np.ascontiguousarray(ends).view('V24').ravel()
    free=~np.isin(np.ascontiguousarray(p).view('V24').reshape(-1,3),w)
    transfer(t,m,inside,base,idx[:,None]&free,axis=0)
def fit(t,m,o):
    p=t[:,:,:3]*1000.+o
    _,k,dx=transfer(t,m,cheek,o,axis=0)
    edges=k&np.isin(m,[22,78,79])[:,None]
    # The split at 905 mm keeps the complete visible upper run on
    # its original chart. Preserve the hidden course under the lap
    # rather than growing across the opposing tip in atlas space.
    edges&=(m[:,None]==78)
    t[edges,7]+=(np.sign(p[edges,0])*dx[edges])*1.23/4096.
    return t
