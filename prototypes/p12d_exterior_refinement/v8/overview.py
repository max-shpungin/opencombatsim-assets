# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Short route through the registered comparisons for the aircraft owner."""
from records import *
from owner_views import comparison
from plates import compare


ROWS=[
    ('ramp_eye_90_down','01    /    Glazing against the ramp'),
    ('e3_open','01A    /    Front compartment, hood raised'),
    ('rake_tarmac_5','02    /    Skin in grazing light'),
    ('keel_00','03A    /    Landing gear down, normal power'),
    ('lock_safe','03    /    Hook retention'),
    ('aerial_49','49    /    Ventral pair and nose door')
]


def main():
    audit=load(OUT/'audit.json')
    ledger=load(OWNER/'Matched-cameras.json')
    rows=[]
    for k,caption in ROWS:
        row=ledger['views'][k]
        a=Job(row['v7_job'],'previous',audit)
        b=Job(row['v8_job'],'v8',audit)
        for file,job in [('v7',a),('v8',b)]:
            assert digest(OWNER/row[file])==digest(job.png(k))
        rows.append(comparison(a,b,k,caption,'V7   /   Prior','V8   /   Candidate'))
    compare(OWNER/'Overview.png','Aircraft 49   /   Six comparisons',rows,'V7     /     V8',width=1016)


if __name__=='__main__':main()
