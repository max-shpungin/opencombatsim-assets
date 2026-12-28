# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Fixed heel guides, pedal bearing feet and lower cable seats in both tubs.
Dimensions in glTF local millimetres. The crank, eye, roller, tread and all
three fitted screw seats remain at their approved stations.
"""
import numpy as np


def apply(a,sheet,repack):
    for rear,station in enumerate(('Front','Rear')):
        panels='Instructor_Panels' if rear else 'Pilot_Panels'
        for kind,key in (
            ('guide',('CockpitTub_'+station,'E3_shell_Paint_PBR')),
            ('foot',(panels,'E3_shell_Paint_PBR')),
            ('stop',(panels,'F2_Finishes'))):
            v,n,t,f=a.unpack(key)
            x,y,z=v.T
            x=abs(x)
            def box(x0,x1,y0,y1,z0,z1):
                inside=((x>=x0-.001)&(x<=x1+.001)&(y>=y0-.001)&
                        (y<=y1+.001)&(z>=z0-.001)&(z<=z1+.001))
                return inside[f].all(1)

            if kind=='guide':
                old=box(268.5,278,-853,-831,-826,-806)
                for u in (90.5,261.5):
                    old|=box(u-2,u+2,-851,-839.5,-847,-169)
                assert old.sum()==170
            elif kind=='foot':
                old=box(70,86,-857.28,-851,-872,-808)|box(266,282,-857.28,-851,-872,-808)
                assert old.sum()==(69,66)[rear]
            else:
                old=box(69,83,-853,-844.5,-804.5,-600.5)
                assert old.sum()==(68,61)[rear]

            vertices=[]
            faces=[]
            def row(points,normals,uv):
                start=len(vertices)
                vertices.extend(np.column_stack([points,normals,uv]))
                return np.arange(start,len(vertices))

            def bridge(rows):
                for r,s in zip(rows,rows[1:]):
                    faces.extend(np.column_stack([r[:-1],r[1:],s[:-1]]))
                    faces.extend(np.column_stack([s[:-1],r[1:],s[1:]]))

            def rail(center):
                # Carry the crown all the way down each quarter-round end.
                # Tuck the web into the flange, clear of the heel insert.
                angle=np.radians([90,90,60,30,0,0,-30,-60,-90,-90])
                dy,dz=np.cos(angle),np.sin(angle)
                rows=[]
                for dx,drop,tilt in ((-2,1.8,-90),(-1.47,.48,-43),(0,0,0),
                                      (1.47,.48,43),(2,1.8,90)):
                    radius=9-drop
                    h=-848.5+radius*dy
                    h[[0,-1]]=-851.16
                    p=np.c_[np.full(10,center+dx),h,np.repeat([-178,-838],5)+radius*dz]
                    c=np.cos(np.radians(tilt))
                    normals=np.c_[np.full(10,np.sin(np.radians(tilt))),dy*c,dz*c]
                    # The shell's existing satin-alloy cell follows the roll.
                    uv=np.c_[np.array([20,26,35,44,53,201,210,219,228,234])+1024,
                             np.full(10,128+dx*44)]
                    rows.append(row(p,normals,uv))
                    if abs(dx)==2:
                        # Close both cheeks in the duller cast trim cell.
                        ids=row(p,normals,np.c_[np.array([15,19,31,43,55,201,213,225,237,241])+1792,
                                               20+(h+851.16)*20])
                        for patch in ((0,1,2,3,4),(0,4,5,9),(9,8,7,6,5)):
                            for j in range(1,len(patch)-1):
                                faces.append(ids[[patch[0],patch[j],patch[j+1]]])
                bridge(rows)

            def casting(cx,cz,half,length,r,profile,cap=True):
                # Twelve stations around the plan, with continuous corner
                # normals. Inset and normal elevation follow the rolled rim.
                corner=np.repeat(np.arange(4),3)
                angle=np.radians(90*corner+np.tile([0,45,90],4))
                dx,dz=np.cos(angle),np.sin(angle)
                ox=(half-r)*np.where((corner==0)|(corner==3),1,-1)
                oz=(length-r)*np.where(corner<2,1,-1)
                # Keep the end ferrules inside their original black oxide
                # swatch. The shoes and strut use the shell casting tile.
                origin,span=((1106,177),18) if kind=='stop' else ((1812,20),216)
                rows=[]
                for j,(height,inset,slope) in enumerate(profile):
                    p=np.c_[cx+ox+(r-inset)*dx,np.full(12,height),cz+oz+(r-inset)*dz]
                    c=np.cos(np.radians(slope))
                    normals=np.c_[c*dx,np.full(12,np.sin(np.radians(slope))),c*dz]
                    uv=np.array(origin)+span*np.c_[np.linspace(0,1,13),np.full(13,j/(len(profile)-1))]
                    rows.append(row(np.vstack([p,p[0]]),np.vstack([normals,normals[0]]),uv))
                bridge(rows)
                if cap:
                    # Map the two ends independently of the length of the
                    # run. Keep the curved end triangles distinct in FP16.
                    uv=np.array(origin)+span*np.c_[.5+.48*(dx+np.sign(ox))*.5,
                                                    .5+.32*np.sign(oz)+.16*dz]
                    ids=row(p,np.tile([0,1,0],(12,1)),uv)
                    for patch in ((0,1,2,3,4,5),(0,5,6,11),(6,7,8,9,10,11)):
                        for j in range(1,len(patch)-1):
                            faces.append(ids[[patch[0],patch[j],patch[j+1]]])

            for side in (-1,1):
                if kind=='guide':
                    for u in (90.5,261.5):
                        rail(side*u)
                    # The lower eye is centred at (273, -837, -816).
                    # Flare the web into the bearing foot and bury its
                    # narrow upper end in the cylindrical cable seat.
                    casting(side*273.6,-816,6.05,8.1,4.45,
                            [(-851.12,0,62),(-849.94,1.36,26),
                             (-844.4,2.06,0),(-837.12,1.46,-6)],False)
                elif kind=='foot':
                    # Keep the machined y=-851 land beneath both bearing
                    # cheeks. Extend the outboard pad under the cable boss.
                    profile=[(-857.28,0,0),(-852.37,0,10),(-851,1.23,77)]
                    casting(side*78,-840,8,32,4.8,profile)
                    casting(side*274,-838,8,34,4.8,profile)
                else:
                    casting(side*76,-702.5,7,102,5.75,
                            [(-853.12,0,0),(-845.94,0,12),(-844.5,1.38,78)])

            data=np.asarray(vertices)
            F=np.asarray(faces)
            tri=data[F,:3]
            cross=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
            dot=(cross[:,None,:]*data[F,3:6]).sum(2)
            assert ((dot.min(1)>0)|(dot.max(1)<0)).all()
            flip=dot[:,0]<0
            F[flip]=F[flip,::-1]
            source='Black oxide steel' if kind=='stop' else 'F5E | Gull gray - castings and trim'
            repack(a,key,np.vstack([v,data[:,:3]]),np.vstack([n,data[:,3:6]]),
                   np.vstack([t,data[:,6:]]),f,~old,(source,len(v)+F))
