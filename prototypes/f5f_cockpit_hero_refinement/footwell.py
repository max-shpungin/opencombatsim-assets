# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Form the heel insert return and kick-strip joint on each side of both tubs."""
import numpy as np


def apply(a,sheet,repack):
    for station in ('Front','Rear'):
        key='CockpitTub_'+station,'E3_shell_Paint_PBR'
        v,n,t,f=a.unpack(key)
        verts,normals,coords,faces=[],[],[],[]
        def form(loop,profile,paint):
            # Loft the rolled edge continuously, tuck both sides under the
            # top. The land in the middle retains its uninterrupted wear UVs.
            x,z,dx,dz=loop
            for j,((r,h,theta),(rr,hh,tt)) in enumerate(zip(profile,profile[1:])):
                start=len(v)+len(verts)
                for i in range(len(x)+1):
                    u=i%len(x)
                    for radius,y,angle in ((r,h,theta),(rr,hh,tt)):
                        rad=np.radians(angle)
                        verts.append([x[u]+radius*dx[u],y,z[u]+radius*dz[u]])
                        normals.append([np.sin(rad)*dx[u],np.cos(rad),np.sin(rad)*dz[u]])
                    s=paint[j]*256+14+226*i/len(x)
                    coords.extend([[s,64],[s,105]])
                    if i:
                        b=start+2*i
                        faces.extend([[b-2,b,b-1],[b-1,b,b+1]])
        for side in (-1,1):
            corner=np.repeat(np.arange(4),5)
            angle=np.radians(corner*90+np.tile(np.linspace(0,90,5),4))
            dx,dz=np.cos(angle),np.sin(angle)
            x=side*176+np.where((corner==0)|(corner==3),44,-44)
            z=-556+np.where(corner<2,152,-152)
            # The overlap finishes just ahead of the pedal clearance pressing.
            form((x,z,dx,dz),[(14.1,-849.28,81),(13.65,-848.60,38),
                 (13.06,-848.46,0),(12.46,-848.68,-37),(12.17,-849.24,-79)],
                 [6,7,0,6])
            c=np.repeat(np.arange(4),3)
            angle=np.radians(c*90+np.tile([0,45,90],4))
            dx,dz=np.cos(angle),np.sin(angle)
            x=side*278.7+np.where((c==0)|(c==3),.9,-.9)
            z=np.where(c<2,193,-644)
            form((x,z,dx,dz),[(2.6,-839.35,85),(2.2,-838.04,42),
                 (1.54,-837.78,7),(1.14,-839.23,-72)],[6,7,1])
            # Captive flush screw heads use the shell's existing steel chart.
            for z0 in (-579,-353,-110,135):
                start=len(v)+len(verts)
                verts.append([278.7*side,-837.49,z0])
                normals.append([0,1,0])
                coords.append([1928,696])
                for j in range(10):
                    u,w=np.cos(j*np.pi/5),np.sin(j*np.pi/5)
                    verts.append([278.7*side+2.36*u,-839.15,z0+2.36*w])
                    normals.append([.21*u,np.sqrt(1-.21**2),.21*w])
                    coords.append([1928+106*u,696+106*w])
                    # Carry the screw face to the edge and drop the outside
                    # band beneath the kick strip even along its long axis.
                    verts.append([278.7*side+2.23*u,-837.68,z0+2.23*w])
                    normals.append([.28*u,.96,.28*w])
                    coords.append([1928+99*u,696+99*w])
                    m=start+1+2*j
                    nxt=start+1+2*((j+1)%10)
                    faces.extend([[start,nxt+1,m+1],[m,nxt,m+1],[nxt,nxt+1,m+1]])
        V,N=np.array(verts),np.array(normals)
        F=np.array(faces)
        tri=V[F-len(v)]
        flip=(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])*N[F[:,0]-len(v)]).sum(1)<0
        F[flip]=F[flip,::-1]
        source=a.parts[key]['extras']['source_runs'][0][0]
        repack(a,key,np.vstack([v,V]),np.vstack([n,N]),np.vstack([t,coords]),f,
               np.ones(len(f),bool),(source,F))
