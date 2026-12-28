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
d=root/'evidence/p4fix'
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
b=read(d/'benchmark.json')
timing=b['summary']
idx=read(d/'staged_review.json')
short=b['models']['B'][:12]
assert idx['candidate_sha256']==b['models']['B']
out=d/'F-5F-Pass-4-Heel-Plates.pdf'
W,H=1200,800
c=Canvas(str(out),pagesize=(W,H),pageCompression=1,invariant=1)
c.setTitle('F-5F   /   Pass 4   /   Instructor heel plates and GPU comparison')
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
    txt(1164,776,f'{n:02d}   /   03',15,'B',grey,True)
    c.bookmarkPage(f'p{n}')
    c.addOutlineEntry(name,f'p{n}')
def end():c.showPage()
def img(k,x,y,w,h,crop=None):
    if k.startswith('old_'):
        p=root/'evidence/release/contact'/(k[4:]+'.png')
        assert sha(p)==read(p.parent/'index.json')['images'][k[4:]]
    elif k.startswith('edge_'):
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

title('Instructor heel plates', 'The narrow diagonal line crossed both inserts. The markers point to the same location in each Unreal capture.', '01     /     CORRECTION')
for col, (x,label,color,version) in enumerate([(36,'APPROVED',gold,'old_'),(612,'REVISED',teal,'')]):
    txt(x,180,label,17,'B',color)
    txt(x+552,180,('078ffdf0a2c5',short)[col],16,'M',grey,True)
    for row,(side,u,sign) in enumerate([('heel',824,-1),('foot',615,1)]):
        y=206+row*244
        img(version+'heeltest_bench_'+side+'1',x,y,552,176,(u-69,578,138,44))
        for edge,t in [(y-9,-1),(y+176,1)]:
            rect(x+276+sign*t*33,edge,3,9,color)
        txt(x,y+204,['LEFT INSERT','RIGHT INSERT'][row],15,'B',grey)
        txt(x+552,y+204,f'4x detail     /     x {u}, y 600',15,'M',grey,True)
txt(36,678,'Only the horizontal texture coordinates changed. Both plates now have room beside the panel-light graphics.',18)
txt(36,710,'Same camera and light. The two dark wear patterns and the rolled edges are intentional. Page 2 shows the full assembly.',17,'R',grey)
end()

title('Rim alignment and wear', 'Both footwells use the same camera offset. Follow the lower edge of each plate around the corners.', '02     /     FIT')
for i,seat in enumerate(['Pilot','Instructor']):
    x=36+i*576
    img('heeltest_bench_both'+str(i),x,162,552,414)
    txt(x,614,seat,22,'B')
    if i==0:
        txt(x,650,'All ten pilot footwell captures match the approved images.',17)
        txt(x,680,'The two wear tracks and the pedal hardware are unchanged.',17,'R',grey)
    else:
        txt(x,650,'The crescent and short scuff still differ from each other.',17)
        txt(x,680,'The rear rims stay continuous under three lighting setups.',17,'R',grey)
txt(36,723,'The 12 changed bytes affect the rear inserts only. Mesh positions, all 456 control bindings and all 31 image maps are unchanged.',16,'R',teal)
end()

title('GPU cost from each seat', 'Live mirrors, 1920 x 1080, design eye positions. Each seat has its own +0.50 ms target.', '03     /     PERFORMANCE')
for i,seat in enumerate(['pilot','instructor']):
    x=(36,612)[i]
    img('gpu/01B/dual_day_eye'+str(i)+'.png',x,154,552,310.5)
    q=timing[seat+'_live']
    a,z=[q['stats'][k]['GPUTime'] for k in 'AB']
    delta=z['median']-a['median']
    assert abs(q['median_delta']-delta)<.00001
    txt(x,505,seat.title(),25,'B')
    txt(x+552,505,f"{delta:+.3f} ms",26,'B',teal if delta<=.5 else gold,True)
    rect(x,528,552,8,line)
    rect(x,528,552*min(1,max(0,delta/.5)),8,teal)
    rect(x+550,523,2,18,gold)
    for y,label,r in [(575,'Baseline     249,924 triangles',a),(608,'Revised      399,977 triangles',z)]:
        txt(x,y,label,17,'R',grey if y==575 else fg)
        txt(x+552,y,f"{r['median']:.3f} ms median    {r['p95']:.3f} p95",16,'M',fg,True)
txt(36,661,'Eight editor launches in four pairs. Each median uses 768 retained GPU frames per seat and model with live mirrors.',17)
txt(36,692,'The 400,000-triangle ceiling leaves 23 triangles. The SDK flags the small margin. The 20 MiB model limit is unchanged.',17)
txt(36,722,'Editor measurements only. Packaged performance, headset fit and live control input remain untested.',16,'R',grey)
end()
c.save()
reader=PdfReader(str(out))
assert len(reader.pages)==3 and all(len(p.extract_text())>210 for p in reader.pages)
print(out,out.stat().st_size,sha(out))
