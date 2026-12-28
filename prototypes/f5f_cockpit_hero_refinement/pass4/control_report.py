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
d=root/'evidence/p4controls'
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
b=read(d/'benchmark.json')
timing=b['summary']
idx=read(d/'change.json')
short=b['models']['B'][:12]
assert idx['candidate_sha256']==b['models']['B']
out=d/'F-5F-Pass-4-Control-Motion.pdf'
W,H=1200,800
c=Canvas(str(out),pagesize=(W,H),pageCompression=1,invariant=1)
c.setTitle('F-5F   /   Pass 4   /   Controls in both stations')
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
    txt(1164,776,f'{n:02d}   /   09',15,'B',grey,True)
    c.bookmarkPage(f'p{n}')
    c.addOutlineEntry(name,f'p{n}')
def end():c.showPage()
current=d/'ue'
prior=d.parent/'p4motion/ue'
shots={p:read(p/'freeze.json') for p in [current,prior]}
poses={p:read(p/'ctrl_run.json')['frames'] for p in [current,prior]}
assert shots[current]['candidate']==idx['candidate_sha256']
assert shots[prior]['candidate']==idx['input_sha256']
check=read(d/'parity.json')
assert not check['failed'] and check['packet']==read(d/'packet.json')['sha256']==read(d/'chrome.json')['packet']
def img(key,x,y,w,h,center=(720,540),fraction=1):
    src=prior if key.startswith('old_') else current
    k='ctrl_'+key.removeprefix('old_')
    p=src/(k+'.png')
    assert sha(p)==shots[src]['files'][p.name]
    if src==prior:assert poses[src][k]==poses[current][k]
    iw,ih=poses[src][k]['size']
    m=max(w/iw,h/ih)/fraction
    u=min(iw-w/m,max(0,center[0]-w/(2*m)))
    v=min(ih-h/m,max(0,center[1]-h/(2*m)))
    c.saveState()
    path=c.beginPath()
    path.rect(x,H-y-h,w,h)
    c.clipPath(path,stroke=0)
    c.drawImage(str(p),x-u*m,H-y-(ih-v)*m,iw*m,ih*m)
    c.restoreState()
def paired(keys,labels,note,center=(720,540),fraction=1):
    step=1140/len(keys)
    for j,(k,label) in enumerate(zip(keys,labels,strict=True)):
        x=36+step*j
        txt(x,177,label,16,'B',grey if j==0 else teal,end=x+step-12)
        for i in [0,1]:
            y=190+255*i
            img(k+str(i),x,y,step-12,243,center,fraction)
            rect(x+9,y+9,111 if i else 68,24,bg)
            txt(x+18,y+26,['PILOT','INSTRUCTOR'][i],13,'B',fg)
    txt(36,723,note,17,'R',grey)
    end()
title('The index knob turns on its shaft','Compare the lettering with the fixed dial rim. The knob stays seated as SET INDEX rotates.', '01     /     AIRSPEED')
paired(['home_index','first_index'],['AT REST','42% TRAVEL'],
       'In the HTML, search for airspeed_index_knob or rear_airspeed_index_knob. Both rotate about their local Z axis.')
title('The first pull is straight out','The handle extends 82.55 mm along the shaft. Its face keeps the same orientation.', '02     /     DRAG CHUTE')
paired(['home_chute','first_chute'],['STOWED','DEPLOYED'],
       'Use drag_chute_handle to deploy. The separate 90° cam turn unlocks the second pull for jettison.')
title('The vent housing stays closed','The outer sleeve had inward-facing triangles. These views show the same high tilt and 14% azimuth.', '03     /     VENT REPAIR')
paired(['old_third_vent','third_vent'],['PREVIOUS GLB     /     956f91f911da','REVISED GLB     /     '+short],
       'Only the winding and normals of the shared sleeve changed. The same repair reaches both stations.',(720,415),.88)
title('The outlet rotates within the mount','Tilt and shutter stay fixed. Follow the grille as the outlet rotates in its socket.', '04     /     CABIN AIR')
paired(['home_vent','first_vent','second_vent'],['50%     /     REST','75%     /     QUARTER TURN','14%     /     REPORTED SETTING'],
       'Use cabin_air_azimuth to rotate, cabin_air_tilt to aim the outlet and cabin_air_flow to operate the shutter.',(720,500),.97)
title('The pointer lands on four positions','The pilot’s stores selector uses the four panel marks. Follow the pointed tip of the knob.', '05     /     EXTERNAL STORES')
for i,(k,mark) in enumerate(zip(['home','first','second','third'],['RIPL','BOMB','SAFE','RKT/DISP'])):
    x=36+570*(i%2)
    y=173+272*(i//2)
    img(k+'_selector0',x,y,558,258,(720,590),1.0)
    rect(x+9,y+9,119,27,bg)
    txt(x+18,y+28,str(i+1)+'   /   '+mark,14,'B',teal)
txt(36,723,'Search for external_stores_knob. The instructor station carries a different panel at this location.',17,'R',grey)
end()
title('The cover and lever move separately','The cover lifts at its hinge first. The lever then pivots down while the cover stays raised.', '06     /     GUARDED SWITCH')
paired(['home_switch','first_switch','second_switch'],['COVER CLOSED','COVER LIFTED','LEVER DOWN'],
       'The left shutoff control is shown at each station. The switch and cover have separate control IDs.')
title('The pushbutton returns to its seat','The button travels 1.8 mm inward. Follow its face relative to the SET lettering on the panel.', '07     /     UHF PRESET')
paired(['first_press','second_press','third_press'],['RELEASED','PRESSED','RELEASED AGAIN'],
       'Hold uhf_preset_set_btn in the packet, then let go. The button moves inward along the panel normal.',(720,540),.95)
title('The radar controls turn in place','These overhead views show the MODE and RANGE knobs together at three marked positions.', '08     /     RADAR')
paired(['home_radioTop','second_radioTop','third_radioTop'],['OFF     /     5','OPER     /     20','TEST     /     40'],
       'The full sweep includes STBY and 10. These are mechanical checks with fixed instrument displays.')
title('Both seats stayed under the GPU target','The preserved 249,924-triangle model and the 399,977-triangle revision ran with the same editor settings.', '09     /     VALIDATION')
for i,station in enumerate(['pilot','instructor']):
    x=36+i*570
    txt(x,175,station.upper()+'     /     LIVE MIRRORS',16,'B',teal)
    img('survey_monitor'+str(i),x,190,558,250,(960,540))
    s=timing[station+'_live']
    a,z=[s['stats'][k]['GPUTime'] for k in ['A','B']]
    txt(x,483,f"+{s['median_delta']:.3f} ms",32,'B',teal)
    txt(x+558,483,'+0.500 ms target',17,'R',grey,True)
    rect(x,500,558,6,line)
    rect(x,500,s['median_delta']*1116,6,teal)
    for y,label,r in [(540,'Baseline',a),(569,'Revision',z)]:
        txt(x,y,label,17,'R',grey)
        txt(x+558,y,f"{r['median']:.3f} ms median    {r['p95']:.3f} p95",16,'M',fg,True)
txt(36,612,'Eight alternating launches at 1920 × 1080. Each live result uses 768 retained GPU frames per model and seat.',17)
txt(36,644,f"{check['bindings']} bindings     /     {check['samples']:,} commands     /     {check['measurements']:,} transform comparisons     /     0 outside tolerance",18,'B',teal)
txt(36,677,'The packet and scripted Unreal poses agree on position and orientation. The survey uses fixed daylight indications.',17)
txt(36,712,'No live simulator input, instrument response, packaged build or headset testing. The SDK warns of 23 spare triangles.',16,'R',grey)
end()
c.save()
reader=PdfReader(str(out))
assert len(reader.pages)==9 and all(len(p.extract_text())>180 for p in reader.pages)
print(out,out.stat().st_size,sha(out))
