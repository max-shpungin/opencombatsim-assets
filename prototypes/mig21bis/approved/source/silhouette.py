# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
import math
import numpy as np
from native import unit
def project(p,j,angle):
 r=15.76/(2*math.tan(math.radians(21))*[.354,.125,.0375][j])
 c=np.array([-r*math.cos(angle),5.8-r*math.sin(angle),3.2])
 a=unit([0.,5.8,1.90]-c)
 right=unit(np.array([a[1],-a[0],0.]))
 down=np.cross(a,right)
 uv=(p-c)@np.array([right,down,a]).T
 uv=uv[:,:2]/uv[:,2:]*(800/math.tan(math.radians(21)))
 return np.round(uv*256)/256+[800,450]
