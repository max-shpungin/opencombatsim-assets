# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Create a first-look gallery and technical camera ledger for an unbriefed review."""
from records import *
from contact import FIRST,SETS
from plates import board
import sys


def make(job):
    for tag,title,slug,rows in FIRST:
        tiles=[(job.png(k),label,caption(job.frames[k])) for k,label in rows]
        board(PUBLIC/(tag+'.png'),title,slug,tiles)
    lines=['# F-5E 49 · Frame index','','[Start here](START-HERE.md) · [Motion](MOVEMENT.md) · [Camera records](cameras.json)',
           '','Each name opens an original 1920 × 1080 editor frame. Distance is from the lens to the camera target. Angles are horizontal fields of view. The time belongs to the primary GLB, including frames with a separate inspection fixture.','']
    lines.extend(f'- [{title}](#{title.lower().replace(" ","-")})' for title,_ in SETS)
    cameras={}
    for title,keys in SETS:
        lines+=['','## '+title,'','| Frame | Time | Distance | Field | Light |',
                '| --- | ---: | ---: | ---: | --- |']
        for k in keys.split():
            place(job.png(k),PUBLIC/'UE'/(k+'.png'))
            f=job.frames[k]
            cameras[k]=f
            label=k.replace('_',' ')
            lines.append(f"| [{label}](UE/{k}.png) | {time(f['t'])} | {f['range_m']:g} m | {f['hfov']:g}° | {f['rig']} |")
    assert {k for a,b,c,rows in FIRST for k,n in rows}<=set(cameras)
    assert not any(k.startswith(('detail_','pass_','panel_bow')) for k in cameras)
    write(PUBLIC/'INDEX.md','\n'.join(lines))
    dump(PUBLIC/'cameras.json',dict(engine=job.data['engine'],source=job.data['sha256'],motion=job.data['motion'],
        coordinate_order=['right','forward','up'],angles='degrees',time='seconds',frames=cameras))
    for key in (PARK,MOVE,TURN):
        place(OUT/key,PUBLIC/key)
    print('STILLS',len(cameras),'CONTACT SHEETS',len(FIRST))


if __name__=='__main__':
    make(Job(sys.argv[1],'v8',load(OUT/'audit.json')))
