# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Build the fitted seated pilot and recompute the intermediate reduction."""
from parts import *
def fitted(target):
 f='pact86_lod1.glb'
 doc,blob,array=unpack(streams('pilot1'))
 original=json.loads((INPUTS/'pilot_ranges.json').read_bytes())
 p=array(0);indices=array(4).reshape(-1,3)
 # Open the simplified V where it meets the painted quick release.
 for side,b in [('L',-1),('R',1)]:
  lo,hi=original['1']['strap'+side]
  ids=np.unique(indices[lo:hi])
  end=ids[(p[ids,2]<-.20)&(p[ids,1]<.14)]
  p[end,0]+=b*.023
  p[end,2]+=.006
  assert len(end)>0
 # Reallocate concealed boot geometry to the helmet hardware.
 sources={0:unpack(streams('pilot0'))[2],1:array,2:unpack(streams('pilot2'))[2]}
 ranges={};vertices=[];index=[];offset=0;face=0
 for k in [*original['1'],'pivotL','pivotR']:
  source=0 if k not in original['1']else 2 if k.startswith('boot') else 1
  stream=sources[source]
  l,h=original[str(source)][k]
  t=stream(4).reshape(-1,3)[l:h]
  v,ix=np.unique(t.ravel(),return_inverse=True)
  vertices.append(np.column_stack([stream(i)[v] for i in range(4)]))
  index.extend((ix.reshape(-1,3)+offset).tolist());offset+=len(v)
  ranges[k]=[face,face+len(t)];face+=len(t)
 vertices=np.vstack(vertices)
 assert face<=1500
 buf=bytearray()
 for acc,view,field in zip(doc['accessors'],doc['bufferViews'],[vertices[:,:3],vertices[:,3:6],vertices[:,6:10],vertices[:,10:12],np.asarray(index,'<u2').ravel()]):
  view.update(byteOffset=len(buf),byteLength=field.nbytes)
  acc['count']=len(field)
  if 'min'in acc:acc.update(min=field.min(0).tolist(),max=field.max(0).tolist())
  buf.extend(field.tobytes())
 (target/'crew'/f).write_bytes(glb(doc,buf))
 (target/'crew/ranges1.json').write_text(json.dumps(ranges,indent=1),newline='\r\n')

if __name__=='__main__':
 (D/'crew').mkdir(exist_ok=True,parents=True)
 for level in (0,2,3):
  (D/'crew'/f'pact86_lod{level}.glb').write_bytes(streams(f'pilot{level}'))
 fitted(D)
