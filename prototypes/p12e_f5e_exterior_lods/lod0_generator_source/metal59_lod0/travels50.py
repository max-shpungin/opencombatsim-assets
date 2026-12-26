# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Read the final unabridged sweep tables. Fail on omissions or contacts."""
from verify49 import *
def main():
    sha=digest(runtime)
    folder=scratch/'checks'/sha[:12]
    summary={'sha256':sha,'tests':{}}
    for n in 'aux controls cabin rotors exhaust chute brake gear taxi service mount'.split():
        q=load(folder/(n+'.json'))
        assert not q['quick'] and q['sha256']==sha and not q['contacts'],(n,q.get('contacts'))
        assert q['states']>100 and q['pairs']>=q['states']
        summary['tests'][n]={k:q[k]for k in ['pairs','states','contacts']}
    q=load(folder/'gauges.json')
    assert q['sha256']==sha and q['canopy']['strip_rays']==810 and not q['canopy']['unblocked'],q['canopy']['unblocked'][:10]
    summary.update(total_pairs=sum(q['pairs'] for q in summary['tests'].values()),
            group_states=sum(q['states'] for q in summary['tests'].values()),
            hood_strip_blocked=q['canopy']['strip_rays'],blender_mm=load(scratch/'blender.json')['max_error_mm'])
    print(summary)
    dump(scratch/'motion-check.json',summary)
if __name__=='__main__':main()
