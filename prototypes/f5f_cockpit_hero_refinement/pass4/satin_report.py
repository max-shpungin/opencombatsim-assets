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
d=root/'evidence/p4satin'
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
b=read(d/'benchmark.json')
timing=b['summary']
idx=read(d/'staged_review.json')
short=b['models']['B'][:12]
assert idx['candidate_sha256']==b['models']['B']
out=d/'F-5F-Pass-4-Satin-Heel-Plates.pdf'
W,H=1200,800
c=Canvas(str(out),pagesize=(W,H),pageCompression=1,invariant=1)
c.setTitle('F-5F   /   Pass 4   /   Heel plates in both stations')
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
    txt(1164,776,f'{n:02d}   /   04',15,'B',grey,True)
    c.bookmarkPage(f'p{n}')
    c.addOutlineEntry(name,f'p{n}')
def end():c.showPage()
def img(k,x,y,w,h,crop=None):
    if k.startswith('old_'):
        p=root/'evidence/p4fix/contact'/(k[4:]+'.png')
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

previous=read(d.parent/'p4fix/contact/index.json')
current=read(d/'contact/index.json')
assert current['capture']['frames']==previous['capture']['frames']
assert current['model']==idx['candidate_sha256']
assert previous['model']==read(d/'change.json')['input_sha256']
for i,seat in enumerate(['Pilot','Instructor']):
    title(seat+' heel plates', 'Each pair shows the same area under the same light. Follow the rivets to compare the edges.', 'FOOTWELL     /     '+seat.upper())
    for side,u in enumerate([142,918]):
        x=36+576*side
        txt(x,185,['LEFT PLATE','RIGHT PLATE'][side],16,'B')
        rect(x,200,552,1,line)
        for j,(prefix,label,color) in enumerate([('old_','BEFORE',gold),('','SATIN ENAMEL',teal)]):
            a=x+282*j
            txt(a,231,label,14,'B',color)
            img(prefix+'heeltest_bench_both'+str(i),a,248,270,445,(u,330,380,626))
    txt(36,725,['The yellow streaks and dark flecks are gone. The rolled edges and fasteners keep their original shape.',
                'The crescent and diagonal mark are gone. The earlier seam correction remains in place on both inserts.'][i],17,'R',grey)
    end()

title('Finish under side lighting','The pilot’s left plate in a low, oblique view. A small change in sheen follows the direction of foot travel.', 'MATERIAL     /     DETAIL')
for j,(prefix,label,color) in enumerate([('old_','BEFORE',gold),('','SATIN ENAMEL',teal)]):
    x=36+j*576
    txt(x,180,label,16,'B',color)
    txt(x+552,180,[previous['model'][:12],short][j],15,'M',grey,True)
    img(prefix+'heeltest_sidelight_cross0',x,199,552,462,(265,284,925,774))
txt(36,698,'The four plates have clean paint with no simulated chips, dents or exposed primer.',18)
txt(36,725,'Only three texture maps changed. All geometry, UVs and control bindings match the previous seam correction.',17,'R',grey)
end()

title('GPU cost from each seat', 'Live mirrors, 1920 x 1080, design eye positions. Each seat has its own +0.50 ms target.', '04     /     PERFORMANCE')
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
assert len(reader.pages)==4 and all(len(p.extract_text())>210 for p in reader.pages)
print(out,out.stat().st_size,sha(out))
