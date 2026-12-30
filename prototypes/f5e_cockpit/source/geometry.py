# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""F-5 mesh normals and local coordinate conversion."""
import numpy as np


def gltf(x):
    return x[..., [0,2,1]]*[1,1,-1]


def unit(x):
    return x/np.linalg.norm(x,axis=-1,keepdims=True)


def face(v):
    return unit(np.cross(v[:,1]-v[:,0], v[:,2]-v[:,0]))
