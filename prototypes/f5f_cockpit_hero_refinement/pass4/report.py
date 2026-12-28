# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Pass 4 timing and inspection report. Clip verified Unreal captures in the PDF."""
from pathlib import Path
import json,hashlib,math
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from pypdf import PdfReader
from PIL import Image
root=Path(__file__).resolve().parents[1]
d=root/'evidence/p4'
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
b=read(d/'benchmark.json')
timing=b['summary']
idx=read(d/'staged_review.json')
short=b['models']['B'][:12]
assert idx['candidate_sha256']==b['models']['B']
out=d/'F-5F-Pass-4-Benchmark.pdf'
W,H=1200,800
c=Canvas(str(out),pagesize=(W,H),pageCompression=1,invariant=1)
c.setTitle('F-5F   /   Pass 4   /   GPU benchmark and seated views')
c.setAuthor('OpenCombatSim')
for name,file in [('R','segoeui'),('B','segoeuib'),('M','consola')]:
    fm.registerFont(TTFont(name,'C:/Windows/Fonts/'+file+'.ttf'))
bg='#101920'
fg='#F1F6F6'
teal='#81E6CB'
gold='#FFD091'
grey='#B1C5CE'
line='#354853'
n=0
def rect(x,y,w,h,color):
    c.setFillColor(HexColor(color))
    c.rect(x,H-y-h,w,h,stroke=0,fill=1)
def txt(x,y,s,size=18,font='R',color=fg,right=False,end=1164):
    a=fm.stringWidth(s,font,size)
    assert (x-a if right else x)>=28 and (x if right else x+a)<=end+1,(x,y,s,a)
    c.setFillColor(HexColor(color))
    c.setFont(font,size)
    (c.drawRightString if right else c.drawString)(x,H-y,s)
def title(name,deck,topic):
    global n
    n+=1
    rect(0,0,W,H,bg)
    rect(36,25,5,17,teal)
    txt(54,40,'OPENCOMBATSIM     /     F-5F     /     PASS 04',15,'B',teal)
    txt(1164,40,topic,15,'B',grey,True)
    txt(36,98,name,40,'B')
    txt(36,134,deck,20,'R',grey)
    rect(36,746,1128,1,line)
    txt(36,776,'UE 5.9     /     D3D12 SM5     /     RTX 5090     /     EDITOR',15,'B',grey)
    txt(600,776,'GLB   '+short,16,'M',teal)
    txt(1164,776,f'{n:02d}   /   08',15,'B',grey,True)
    c.bookmarkPage(f'p{n}')
    c.addOutlineEntry(name,f'p{n}')
def end():c.showPage()
def img(k,x,y,w,h,crop=None):
    if k.startswith('edge_'):
        p=d/'edge-inspection'/(k+'.png')
        assert sha(p)==read(p.parent/'index.json')['images'][k]
    elif k.startswith('gpu/'):
        p=d/k
        assert sha(p)==read(p.parent/'record.json')['hashes'][p.name]
    else:
        p=root/idx['native_paths'][k]
        assert sha(p)==idx['frames'][k]
    with Image.open(p) as f:iw,ih=f.size
    u,v,a,b=crop or (0,0,iw,ih)
    assert 0<=u and 0<=v and u+a<=iw and v+b<=ih
    m=min(w/a,h/b)
    c.saveState()
    path=c.beginPath()
    path.rect(x,H-y-h,w,h)
    c.clipPath(path,stroke=0)
    c.drawImage(str(p),x-u*m+(w-a*m)/2,H-y-h+(h-b*m)/2-(ih-v-b)*m,iw*m,ih*m)
    c.restoreState()
def block(x,y,heading,lines,color=teal):
    txt(x,y,heading,18,'B',color,end=x+552)
    for i,s in enumerate(lines):txt(x,y+30+25*i,s,17,'R',fg,end=x+552)
title('Both seats meet the GPU target','The approved cockpit adds less than 0.16 ms in every paired run with live mirrors.','01     PERFORMANCE')
for i,seat in enumerate(['pilot','instructor']):
    x=(36,612)[i]
    img('study_day_monitor'+str(i),x,166,552,310.5)
    q=timing[seat+'_live']
    a,z=[q['stats'][k]['GPUTime']['median'] for k in 'AB']
    txt(x,520,seat.title(),26,'B')
    txt(x+552,520,f"+{q['median_delta']:.3f} ms",29,'B',teal,True)
    rect(x,547,552,9,line)
    rect(x,547,552*q['median_delta']/.5,9,teal)
    rect(x+550,542,2,19,gold)
    txt(x,585,'0 ms',16,'M',grey)
    txt(x+552,585,'+0.500 ms target',16,'M',gold,True)
    txt(x,625,f'249,924 triangles     {a:.3f} ms',19,'R')
    txt(x,658,f'399,977 triangles     {z:.3f} ms',19,'B')
    txt(x,699,f"Margin to target     {q['margin']:.3f} ms",18,'R',teal)
txt(36,728,'Medians use the design eyes at 1920 × 1080. These preview frames use the monitor offsets. The next two pages show the timed views.',15,'R',grey)
end()
for i,seat in enumerate(['Pilot','Instructor']):
    q=timing[seat.lower()+'_live']
    title(seat+'   /   Matched benchmark view',
          ('The layered channels follow the outer bow above the mirror. The plate steps down into the side rail.' if i==0 else
           'The forward bow now has separate edges around the headrest. Follow the stepped plate into the right rail.'),'02     DESIGN EYES')
    for j,(key,arm,label) in enumerate([('00A','A','Baseline    /    249,924 triangles'),('01B','B','Approved geometry    /    399,977 triangles')]):
        x=(36,612)[j]
        file=f'gpu/{key}/dual_day_eye{i}.png'
        txt(x,180,label,19,'B',grey if j==0 else teal)
        img(file,x,194,552,310.5)
        crop=(0,0,460,166) if i==0 else (644,72,632,227)
        img(file,x,519,552,199,crop)
    txt(36,737,('Pilot left bow' if not i else 'Forward bow from the instructor seat')+'    /    Equal crops from the frames above',15,'R',grey)
    end()
title('Day and night from one seated view','The radar hood is off. The camera, field of view and panel geometry stay fixed as the lighting changes.','03     MONITOR SCAN')
for i,seat in enumerate(['Pilot','Instructor']):
    x=(36,612)[i]
    txt(x,178,seat+('    /    +18 mm' if not i else '    /    +50 mm'),20,'B',teal)
    img('study_night_monitor'+str(i),x,195,552,310.5)
    if not i:block(x,548,'Pilot sight and radar',[
        'The sight drum reads 000 by day and 025 at night.',
        'All 720 samples around the depressed ring clear at +18 mm.',
        'At the physical center eye, 547 of 720 samples clear.',
        'Fitting the rubber hood obscures the top radar marker.'])
    else:block(x,548,'Instructor warnings and outside view',[
        'MASTER CAUTION clears the coaming at +50 and +70 mm.',
        'The +85 mm trial clips MASTER and the helmet proxy.',
        'All 363 offset runway rays clear at +50 mm. On centerline,',
        '217 of 363 clear past the seat and canopy structure.'])
txt(36,709,'Both seats were checked at 1920 × 1080, 2560 × 1440 and 3440 × 1440. Fine Mach and engine markings are harder to read at 1080p.',17,'R',grey)
end()
title('Radar hood and instructor eye height','Matched Unreal crops show where a physical edge blocks the view. These tests leave the hardware untouched.','04     SIGHTLINES')
for j in (0,1):
    x=(36,612)[j]
    txt(x,176,'Pilot     /     +18 mm     /     Hood '+('on' if j else 'off'),18,'B',gold if j else teal)
    img('probe_day_'+('hood0' if j else 'monitor0'),x,188,552,241,(676,635,632,276))
    txt(x,477,'Instructor     /     '+('+85 mm' if j else '+50 mm'),18,'B',gold if j else teal)
    img('study_day_'+('high851' if j else 'monitor1'),x,489,552,190,(690,466,414,142))
txt(36,721,'Look at the twelve o’clock radar marker and the upper edge of MASTER. The same effects are visible under powered night lighting.',17,'R',grey)
end()
title('Rear panels and pilot trim','Both switch panels are installed behind the instructor. The pilot trim check below uses a separate diagnostic lighting state.','05     DETAIL CHECKS')
for j in (0,1):
    x=(36,612)[j]
    txt(x,177,['Instructor    /    Four toggles','Instructor    /    Breaker panel'][j],18,'B',teal)
    img(['edge_day_controls1','edge_day_buttons1'][j],x,189,552,260,(0,146,1440,678))
    txt(x,494,['Pilot    /    Daylight','Pilot    /    Main light shadows disabled'][j],18,'B',grey)
    img(['edge_day_monitor0','edge_shadowOff_monitor0'][j],x,507,552,177,(250,468,336,108))
txt(36,719,'The pattern to the left of FLAPS disappears with the main shadow disabled. Both captures use the same model, camera and materials.',17,'R',grey)
end()
title('Timing by mirror setting','Each cell uses 768 retained frames per model. The median increase is the difference of the unrounded medians.','06     METHODS')
for x,t in [(36,'Seat'),(210,'Mirrors'),(382,'Baseline'),(552,'Candidate'),(718,'Increase'),(880,'p95    A / B'),(1163,'Paired range')]:
    txt(x,198,t,17,'B',grey,x==1163)
rect(36,214,1128,1,line)
for j,key in enumerate(['pilot_live','instructor_live','pilot_fixed','instructor_fixed']):
    y=251+j*55
    q=timing[key]
    seat,mode=key.split('_')
    a,z=[q['stats'][k]['GPUTime'] for k in 'AB']
    pair=q['pairs']
    for x,t in [(36,seat.title()),(210,mode.title()),(382,f"{a['median']:.3f}"),(552,f"{z['median']:.3f}"),(718,f"+{q['median_delta']:.3f}"),(880,f"{a['p95']:.3f} / {z['p95']:.3f}"),(1163,f"{min(pair):.3f}–{max(pair):.3f}")]:
        txt(x,y,t,18 if x!=880 else 16,'M' if x>210 else 'R',teal if x==718 else fg,x==1163)
    rect(36,y+17,1128,1,line)
txt(36,468,'Times in milliseconds    /    A = 249,924 triangles    /    B = 399,977 triangles    /    4 fresh launches per model',17,'R',grey)
block(36,524,'What ran',[
    'Power on, daylight, design eyes and monitor hood off.',
    'The pilot updates two mirrors. The instructor updates four',
    'with a front-seat occupant proxy. Fixed mirrors reuse a view.',
    'Order A B B A B A A B. Seat order reverses between pairs.',
    'Each of 64 blocks keeps the middle 96 of 128 frames.',
    'UE 5.9.0 · build 61469031 · NVIDIA driver 616.92.'])
block(612,524,'How to read the timings',[
    'GPUTime covers the editor capture workload. Each raw',
    'sample and its inclusion flag are in gpu-frames.csv.',
    'The baseline had more long editor frames. Removing frames',
    'above 10 ms as a sensitivity check still leaves both seats',
    'within target. Four pairs cannot establish worst-case cost.',
    'Packaged play, live inputs and VR require separate tests.'])
end()
title('What remains open','The model remains at 399,977 triangles, with 23 available under the approved dual-seat ceiling.','07     VALIDATION')
block(36,192,'Export and motion',[
    '456 control IDs, 736 primitive uses, 64 static, 24 materials.',
    'All 110 lamp channels responded individually. All 30 travel',
    'checks cleared. No tested viewpoint lost a control ID across',
    '935,310 picking rays. The steering button still needs a lean.',
    'The day, night and mode samples use scripted editor inputs.'])
block(612,192,'Occupied fit',[
    '18 of 36 assumed thigh postures intersect the moving stick.',
    'The largest overlap is 26.29 mm. The centered stick clears',
    'by at least 17.57 mm. These are geometric proxies.',
    'Occupied fit, live picking and a centered approach need',
    'separate evaluation with the runtime camera.'],gold)
rect(36,380,1128,1,line)
block(36,427,'Technical release checks',[
    'The baseline passes the installed SDK. Its cockpit validator',
    'still caps the two-seat manifest at 250,000 triangles.',
    'The locked HTML builder rejects 26.93 MiB at a 20 MiB limit.',
    'The standalone GLB is 19.72 MiB. No geometry was removed',
    'to meet the timing target or either legacy limit.'],gold)
block(612,427,'Inspection limits',[
    'Both imports warn about near-zero tangents and binormals',
    'on Intercockpit_Bulkhead. The source mesh passes its normal',
    'and UV tests. The shadow pattern on page 6 and a subtle',
    'finish change on the left rail remain visible. Final checks',
    'and owner sign-off remain open.'],gold)
rect(36,620,1128,1,line)
for i,arm in enumerate('AB'):
    txt(36,657+i*34,('Baseline' if not i else 'Candidate')+' SHA-256',16,'B',grey)
    txt(239,657+i*34,b['models'][arm],16,'M')
end()
c.save()
r=PdfReader(out)
assert len(r.pages)==8 and all(len(page.extract_text())>105 for page in r.pages)
print(out,out.stat().st_size,sha(out))
