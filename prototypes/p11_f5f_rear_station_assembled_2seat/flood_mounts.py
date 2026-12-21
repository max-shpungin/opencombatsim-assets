"""Seat the fixed F-2 illumination on the actual final trim and coaming.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.

T.O. 1F-5E-1 Fig 1-65 gives the lamp count and broad locations. The
under-brow footprint, source setback and distributions are estimates.
The brow lights are apertures in the review material on the solid shell.
"""
import math
import numpy as np

from instrument_audit import islands


def mounts(model):
    def unit(v):
        return v/np.linalg.norm(v)

    def pose(position,axis,throw,inner,outer):
        return dict(foot=(position*.001).tolist(),axis=unit(axis).tolist(),
                    offset=.004,throw=throw,inner=inner,outer=outer)

    def part(node,material):
        p,=[p for p in model.parts if p.node==node and p.material==material]
        return p

    rows=[]
    utility=[]
    for seat,prefix in enumerate(('Front','Rear')):
        offset=np.array([0,130,1430])*seat
        # The fitted lamp bays have exactly four independent optical tiles
        # on each sidewall assembly. Their center is the plane of the glass.
        tub=part('CockpitTub_'+prefix,'F-2 hardware')
        x,y=tub.uv.T*2048.
        tile=(x>1136)&(x<1417)&(y<281)
        faces=tub.faces[tile[tub.faces].all(axis=1)]
        assert len(faces)==8
        sides=[]
        for ids in islands(faces):
            assert len(ids)==4
            points=tub.xyz[ids]
            center=points.mean(axis=0)
            plane=np.linalg.svd(points-center,full_matrices=False)[2][-1]
            if plane[1]>0.:
                plane=-plane
            assert plane[0]*center[0]<-230 and plane[1]<-.77 and abs(plane[2])<.001
            assert np.max(abs((points-center)@plane))<.0001
            sides.append(pose(center,plane,.021,30.,66.))
        sides.sort(key=lambda s:(round(s['foot'][0],3),s['foot'][2]))
        # Fit the two slots in the coaming in its *actual* lowest skin.
        # Require the entire ellipse and its gasket to remain seated. A
        # revised panel can move this shell without stale Y coordinates.
        panel=part(('Instructor' if seat else 'Pilot')+'_Panels',
                   'F5E | Gull gray - castings and trim')
        tri=panel.xyz[panel.faces]-offset
        overhead=[]
        for side in (-1,1):
            x,z=side*174.,-656.
            nearby=(abs(tri.mean(1)[:,1]+105)<70)&(tri[:,:,0].min(1)<x+16)&(tri[:,:,0].max(1)>x-16)
            planes=[]
            for t in tri[nearby]:
                p=t[:,[0,2]]
                edges=p[1:]-p[0]
                if abs(np.linalg.det(edges))<.0001:
                    continue
                planes.append((t,np.linalg.inv(edges)))
            def at(x,z):
                hits=[]
                for t,m in planes:
                    uv=(np.array([x,z])-t[0,[0,2]])@m
                    if uv.min()>=-1.e-6 and uv.sum()<=1.000001:
                        hits.append(t[0,1]+uv@(t[1:,1]-t[0,1]))
                assert hits,(prefix,side,x,z)
                return min(hits)
            h=at(x,z)
            for t in np.linspace(0.,math.tau,49):
                y=at(x+9.2*math.cos(t),z+4.7*math.sin(t))
                assert abs(y-h)<5.,(prefix,x,y,h)
            overhead.append(pose(offset+[x,h,z],[side*.06,-1.,-.44],.032,35.,69.))
        assert len(sides)==4
        rows.append(overhead+sides)
        # The utility head tilts and the cap rotates inside it. The beam
        # comes from six mm ahead of the cap pivot, clear of the raised rim.
        stand=model.transforms['UtilityLight_'+prefix]
        lens=model.transforms['UtilityLens_'+prefix]
        assert np.max(abs(stand[:3,:3]-np.eye(3)))<1.e-6
        assert np.max(abs(lens[:3,3]-stand[:3,3]-[0,0,-.030]))<1.e-6
        utility.append(stand[:3,3].tolist())
    return dict(fixed=rows,utility=utility)
