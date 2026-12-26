# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Additional seal vs hard-part check during the first and last fractions of travel.
Run in Blender. Test the final exported triangles and interpolated inspection pose.
"""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit49 import *
def main():
    a=Ship(False)
    assert a.sha==load(scratch/'identities.json')[a.file.name]
    # The rig uses an offset virtual pivot and a separate translation
    # track. Compare the virtual centre to the same pose of the parent.
    law=a.law['Canopy']
    base=a.rest['Canopy'][:3,3]
    pivot=np.array(law['virtual_center'])
    datum=pivot-base
    from data49 import control
    prior=Read(control/'F-5E-1986-IHQ-LOD0-Inspection.glb')
    reference=tracks(prior)
    assert prior.nodes['Canopy']==a.ob.nodes['Canopy']
    assert prior.parents['Canopy']==a.ob.parents['Canopy']
    seq=set(np.arange(0.,5.0001,.0125).round(6))
    for t in list(np.arange(0.,.40,.0025))+[.001,.003,.006,.008,.017,.022,.047,.07,.077]:
        seq.add(round(t,6));seq.add(round(5-t,6))
    for begin in [.345,4.85]:
        seq.update(round(t,6) for t in np.arange(begin,begin+.06,.00025))
    layers=['SillSeal_L','SillSeal_R']
    fixed=['Airframe','Fittings','PressureBay','EjectionSeat_Front','Glazing','AftDeck']
    trees={k:a.tree(k)[0] for k in fixed+layers}
    rows=[]; spots={k:[] for k in layers}
    for t in sorted(seq):
        pose=a.pose(float(t),['Canopy'])
        m=pose['Canopy']
        rot=m[:3,:3]@a.rest['Canopy'][:3,:3].T
        angle=math.degrees(math.acos(np.clip((np.trace(rot)-1.)*.5,-1.,1.)))
        centre=apply(datum,m)
        old_pose={k:interpolate(tt,v,t,k[1]=='rotation') for k,(tt,v) in reference.items() if k[0]=='Canopy'}
        old=tr(prior.nodes['Canopy'],old_pose)
        hinge=float(np.linalg.norm(apply(datum,old)-centre)*1.e3)
        lift=(centre[1]-pivot[1])*1.e3
        b=a.tree('Canopy',pose)[0]
        mm={}
        for k,v in trees.items():
            hits=b.overlap(v)
            mm[k]=len(hits)
            if k in spots and 0<len(hits)<=12:
                ids=np.unique([j for i,j in hits])
                p=a.tree(k)[1][np.array(a.geo[k][2])[ids]]*1000+[0,0,7340.5]
                spots[k].append([float(t),list(map(int,ids)),float(p[:,:,2].min()),float(p[:,:,2].max())])
        rows.append([float(t),angle,hinge,*mm.values(),lift])
    x=np.array(rows)
    assert not np.any(x[:,3:3+len(fixed)])
    print('pivot delta vs original, lift', x[:,2].max(), x[:,-1].min(), x[:,-1].max())
    assert x[:,2].max()<.01
    assert abs(x[:,-1].max()-law['lift_m']*1000)<.01
    data=dict(reference=digest(control/'F-5E-1986-IHQ-LOD0-Inspection.glb'),asset=a.sha,clip=digest(scratch/'F-5E-1986-IHQ-LOD0-Inspection.glb'),
              times=len(rows),hard_checks=int(len(seq)*len(fixed)),hard_hits=0,max_virtual_pivot_delta_from_frozen_mm=float(x[:,2].max()),
              maximum_lift_mm=float(x[:,-1].max()),peak_degrees=float(x[:,1].max()),seal={})
    for i,k in enumerate(layers):
        mask=x[:,3+len(fixed)+i]>0
        switches=np.where(mask[1:]!=mask[:-1])[0]
        print(k,'start/finish',x[[0,-1],3+len(fixed)+i], 'switches', x[switches,:2],flush=True)
        # Test the single-release hypothesis separately. The rigid-part
        # and contact limits remain independent of this soft lip observation.
        assert mask[0] and mask[-1] and not any(mask[x[:,1]>3.])
        assert not any(mask[x[:,1]>.25])
        data['seal'][k]=dict(single_release_and_reseat=bool(len(switches)==2),
                transitions=[dict(was_touching=bool(mask[j]),bracket_s=x[j:j+2,0].tolist(),
                    bracket_deg=x[j:j+2,1].tolist()) for j in switches],
                sparse_contacts_t_indices_start_end_mm=spots[k],
                last_compressed_angle_deg=float(x[mask,1].max()),touching=int(mask.sum()))
    print(data)
    data['columns']=['t_s','angle_deg','virtual_centre_difference_to_ed0a8a648e65_mm']+list(trees)+['lift_mm']
    data['samples']=x.round(7).tolist()
    dump(scratch/'seal-motion.json',data)
if __name__=='__main__':main()
