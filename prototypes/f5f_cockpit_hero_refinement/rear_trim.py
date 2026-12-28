# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Owner-selected simplifications on the instructor's pressure face and rear pan."""
import numpy as np
from structure import SHELL
from sill_fit import bodies


def apply(a,sheet,repack):
    from finish import refresh
    for node in ('InstructorCanopy_Frame','Intercockpit_Bulkhead','EjectionSeat_Rear'):
        k=(node,'Northrop_Albedo_PBR' if node=='EjectionSeat_Rear' else SHELL)
        v,n,t,f=a.unpack(k)
        ids,count,lo,hi=bodies(v,f)
        if node=='InstructorCanopy_Frame':
            # Separate decorative built-up stays and wire on the back plate,
            # not the articulated pivot hardware. Keep the blind wells below.
            # Identify components by both extremal planes and triangle count.
            saved=np.zeros(len(count),bool)
            def piece(x0,x1,y0,y1,num):
                mask=(abs(lo[:,0]-x0)<.15)&(abs(hi[:,0]-x1)<.15)
                mask&=(abs(lo[:,1]-y0)<.15)&(abs(hi[:,1]-y1)<.15)
                mask&=(lo[:,2]>40)&(hi[:,2]<140)&(count==num)
                assert mask.sum()==1 and not (saved&mask).any(),(x0,num)
                saved[mask]=True
            for s in (-1,1):
                for x0,x1,y0,y1,c in [(207,267,115,224,43),(187,267,116,257,24),
                         (231,263,118,150,138),(238.6,255.4,126.7,141.3,28),
                         (222,253,149,208,25),(213.8,222.2,209,217,10),
                         (197.8,206.2,237,245,10)]:
                    piece(*sorted((x0*s,x1*s)),y0,y1,c)
            piece(-214,-192,20,42,54)
            piece(-207.6,-150.4,26.4,199.8,160)
            piece(-168,-146,184,206,54)
            piece(-161,-150,125,135,18)
        elif node=='EjectionSeat_Rear':
            # The seat structure, plate and rear face remain unbroken.
            # Remove both leads with their common strain relief and sockets.
            saved=(hi[:,2]>227)&(lo[:,1]>600)&(hi[:,1]<750)
            assert sorted(count[saved])==sorted([38,8,48,16,168,43,8,48,16,270,
                                                   48,20,16,98,140,8,8])
            # Remove upper black crosshead and its two studs as a set.
            top=(lo[:,1]>530)&(hi[:,1]<575)&(hi[:,2]>215)&(np.abs(lo[:,0])<67)
            assert sorted(count[top])==[8,8,22]
            saved|=top
        else:
            # Only the four long strips on the deck behind the rear seat.
            # Keep the inspection covers and all their fasteners.
            saved=(abs(lo[:,2]-1790)<.1)&(abs(hi[:,2]-2123)<.1)
            saved&=(abs(lo[:,1]+97.6)<.1)&(abs(hi[:,1]+83.8)<.1)
            assert sorted(count[saved])==[19,19,28,28]
        print(node,'rear-only trim',count[saved].sum(),flush=True)
        repack(a,k,v,n,t,f,~saved[ids])
        refresh(a)
