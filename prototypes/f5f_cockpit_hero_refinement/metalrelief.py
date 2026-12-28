# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors

"""Quantize pressed metal relief, protecting the engraving and its gutters."""
import numpy as np
from PIL import Image


def painted(a,sheet):
    for i in (0,1):
        q=np.array(sheet(a,i))
        p=q.astype(float)
        # Retain the original sampled breaker relief and its source normals.
        if i==0:
            slope=(p[:,:,:2]-128)/127.
            slope=np.rint(slope*12)/12
            z=np.sqrt(np.maximum(0,1-(slope*slope).sum(2)))
            p=np.rint(np.dstack((128+127*slope,128+127*z)))
        else:
            for j,pitch in enumerate([14,11,12]):
                p[:,:,j]=np.rint(p[:,:,j]/pitch)*pitch
        p=np.clip(p,0,255).astype('uint8')
        p[308:377,840:1345]=q[308:377,840:1345]
        p[1355:1480,0:1024]=q[1355:1480,0:1024]
        # Repeated flat regions use a raw row or a delta from the one above.
        pic=Image.fromarray(p)
        pic.info['rows']=True
        a.sheets[i]=pic


def simplify(a,sheet):
    # Collapse near-identical ORM palette entries. Preserve all engraved
    # lettering, IDs, colour, relief, and the printed temperature panel.
    for i in (4,7,13,16):
        pic=sheet(a,i)
        data=np.array(pic)
        pal=np.array(pic.getpalette()).reshape(-1,3).astype(float)
        cells=np.rint(pal/[9,7,7])
        _,ind=np.unique(cells,axis=0,return_inverse=True)
        ind=ind.ravel()
        count=np.bincount(data.ravel(),minlength=len(pal))
        remap=np.array([np.argmax((count+1)*(ind==v)) for v in ind],dtype='uint8')
        assert (abs(pal[remap]-pal)<=[9,7,7]).all()
        result=remap[data]
        if i==7:
            result[540:752,658:878]=data[540:752,658:878]
        if i==4:
            result[414:650,848:1280]=data[414:650,848:1280]
        pic.paste(Image.frombytes('P',pic.size,result.tobytes()))
