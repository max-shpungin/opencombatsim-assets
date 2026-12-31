# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
import numpy as np
def groups(a):
 p,t,n,u=a
 parent=np.arange(len(t))
 v={}
 def r(i):
  while parent[i]!=i:i=parent[i]
  return i
 for i,tri in enumerate(np.round(p[t],5)):
  for x in tri:
   k=tuple(x);parent[r(i)]=r(v.setdefault(k,i))
 from collections import defaultdict
 parts=defaultdict(list)
 for i in range(len(t)):parts[r(i)].append(i)
 return list(parts.values())
