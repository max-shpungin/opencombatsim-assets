# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Paint for the re-formed surround and intake navigation fairings."""
from data49 import *
from PIL import Image

def arch(im,g,k):
    box=(141,2681,1224,2783)
    seed=1125+(1 if g=='Starboard' else 0)
    grain=np.random.default_rng(seed).normal(size=(box[3]-box[1],box[2]-box[0]))
    mean={'C':[156.,163.,170.],'M':[249.,133.,28.],'N':[128.,128.,255.]}[k]
    amp={'C':[.85,.85,.85],'M':[0.,1.25,0.],'N':[0.,0.,0.]}[k]
    patch=np.clip(np.rint(mean+grain[:,:,None]*amp),0,255).astype('B')
    im.paste(Image.fromarray(patch),box[:2])

