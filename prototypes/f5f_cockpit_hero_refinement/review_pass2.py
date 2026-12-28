# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Generate Max's visual comparison directly from the frozen UE PNGs.

Python with Pillow, ReportLab and pypdf. The page layout uses PDF clipping.
No retouching, exposure changes, new renders or changes to the signed inputs.
"""
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from math import ceil, floor, isclose

from PIL import Image
from pypdf import PdfReader
from reportlab import rl_config
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics as fonts
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

HERE = Path(__file__).resolve().parent
DEST = Path('G:/My Drive/Game Stuff/OCS/F-5F Cockpit/F-5F-Pass-2.pdf')
INDEX = HERE / 'pass2.json'
FROZEN = '529d9af810592e087a8e44be809267196ebd2b9c46b70f5c5e8183edddeef2b3'
W, H = 1200, 810
M, GAP = 36, 20
COL = (W-2*M-GAP)/2
RIGHT = M+COL+GAP
BASE, INK, TEXT = '#10171C', '#F1F5F6', '#C3CDD0'
LINE, LABEL, MINT, WARM = '#34464D', '#A5B7BE', '#74DEC7', '#F3BB79'
TITLES = [
    'Pilot sight ring at night', 'Instructor warning panel', 'Pilot view', 'Instructor view',
    'Sight camera', 'Altimeter', 'Standby attitude indicator', 'Engine instruments',
    'Instructor instruments', 'Auxiliary intake doors',
]
SECTIONS = [(1,'Sightlines'),(5,'Hardware'),(10,'Open item')]


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


class Review:
    def __init__(self,output=DEST):
        assert digest(INDEX)==FROZEN
        self.record=json.loads(INDEX.read_bytes())
        assert len(self.record['ue_captures'])==60
        for source,value in self.record['ue_captures'].items():
            assert digest(HERE/source)==value,source
        for tag,face in [('body','segoeui'),('bold','seguisb'),('mono','consolab')]:
            fonts.registerFont(TTFont(tag,str(Path('C:/Windows/Fonts')/(face+'.ttf'))))
        # Let the PDF use binary JPEG streams without ASCII85 overhead.
        rl_config.useA85=0
        self.output=output
        if not output.is_absolute() or not output.parent.is_dir():
            raise FileNotFoundError(f'Choose an existing review folder with --output. Requested {output}')
        self.buffer=BytesIO()
        self.c=Canvas(self.buffer,pagesize=(W,H),pageCompression=1,pdfVersion=(1,5))
        self.c.setTitle('F-5F cockpit  |  Pass 2 visual review')
        self.c.setCreator('OpenCombatSim cockpit review')
        self.c.setAuthor('OpenCombatSim')
        self.c.setSubject('UE 5.9 editor comparisons of the F-2 tandem cockpit')
        self.images={}
        self.links=[]
        self.page=0

    def text(self,x,y,value,size=17,font='body',color=INK,align='left',limit=None):
        width=fonts.stringWidth(value,font,size)
        if limit:
            assert width<=limit,(value,width,limit)
        start=x-{'left':0,'right':width,'center':width/2}[align]
        assert start>=0 and start+width<=W,(value,start,width)
        self.c.setFillColor(HexColor(color))
        self.c.setFont(font,size)
        self.c.drawString(start,H-y,value)

    def box(self,x,y,w,h,color):
        self.c.setFillColor(HexColor(color))
        self.c.rect(x,H-y-h,w,h,stroke=0,fill=1)

    def jump(self,page,x,top,w,h):
        self.c.linkRect(TITLES[page-1],f'p{page}',(x,H-top-h,x+w,H-top),thickness=0)

    def open(self,sub):
        self.page+=1
        i=self.page
        if i>1:
            self.c.showPage()
        self.c.bookmarkPage(f'p{i}',fit='Fit')
        self.c.addOutlineEntry(f'{i:02}   {TITLES[i-1]}',f'p{i}')
        self.box(0,0,W,H,BASE)
        self.box(M,49,W-2*M,1,LINE)
        self.box(M,19,4,16,MINT)
        self.text(M+14,32,'F-5F   /   COCKPIT REVIEW',15,'mono')
        self.text(M+247,32,'PASS 02',15,'mono',MINT)
        for j,(page,name) in enumerate(SECTIONS):
            chosen=page<=i and (j==2 or i<SECTIONS[j+1][0])
            x=W-M-272+112*j
            self.text(x,32,name,15,'bold',MINT if chosen else LABEL,'center')
            if chosen:
                self.box(x-44,48,88,2,MINT)
            self.jump(page,x-54,5,108,42)
        self.text(M,94,TITLES[i-1],34,'bold')
        self.text(W-M,92,sub,16,'body',TEXT,'right',555)
        self.box(M,756,W-2*M,1,LINE)
        self.text(M,789,'UE 5.9   /   EDITOR',13,'mono',LABEL)
        self.text(M+172,789,'Images link to the original PNGs in the local project.',14,'body',LABEL)
        if i>1:
            self.text(921,789,'Previous',15,'bold',TEXT,'right')
            self.jump(i-1,827,762,106,43)
        self.text(1017,789,f'{i:02}  /  {len(TITLES):02}',16,'mono',INK,'center')
        if i<len(TITLES):
            self.text(W-M,789,'Next  >',15,'bold',MINT,'right')
            self.jump(i+1,1090,762,80,43)
        else:
            self.text(W-M,789,'Start  >',15,'bold',MINT,'right')
            self.jump(1,1090,762,80,43)

    def photo(self,name,x,y,w,h,focus=None):
        # Keep the original UE perspective. A focus is a native-pixel center
        # and width. The PDF clips the same window on both sides of a pair.
        rel=f'evidence/p2/{name}.png'
        assert rel in self.record['ue_captures']
        src=HERE/rel
        iw,ih=self.record['frames'][name]['size']
        cx,cy,span=focus or (iw/2,ih/2,iw)
        if focus is None:
            assert isclose(iw/ih,w/h)
        zoom=w/span
        left=cx-span/2
        top=cy-h/(2*zoom)
        assert left>=-.001 and top>=-.001 and left+span<=iw+.001 and top+h/zoom<=ih+.001,(name,left,top)
        # Limit the embedded PDF stream to the visible viewport plus one
        # pixel for rounding. Full-panel previews use a 2x raster budget.
        # Nothing is written back to the PNGs. The links retain full detail.
        x0,y0=max(0,floor(left)-1),max(0,floor(top)-1)
        x1,y1=min(iw,ceil(left+span)+1),min(ih,ceil(top+h/zoom)+1)
        key=(name,x0,y0,x1,y1)
        if key not in self.images:
            buf=BytesIO()
            with Image.open(src) as im:
                assert im.size==(iw,ih)
                region=im.crop((x0,y0,x1,y1)).convert('RGB')
                if focus is None:
                    region.thumbnail((round(2.25*w),round(2.25*h)),Image.Resampling.LANCZOS)
                region.save(buf,'JPEG',quality=88 if focus else 82,subsampling=0,optimize=True)
            buf.seek(0)
            self.images[key]=ImageReader(buf)
        c=self.c
        c.saveState()
        region=c.beginPath()
        region.rect(x,H-y-h,w,h)
        c.clipPath(region,stroke=0,fill=0)
        c.drawImage(self.images[key],x+(x0-left)*zoom,H-y-(y1-top)*zoom,(x1-x0)*zoom,(y1-y0)*zoom)
        c.restoreState()
        target=src.as_uri()
        c.linkURL(target,(x,H-y-h,x+w,H-y),thickness=0)
        self.links.append(target)

    def columns(self,top,left,right,description=None,x=M,w=COL):
        for n,txt in enumerate((left,right)):
            pos=x+n*(w+GAP)
            self.text(pos,top,txt,15,'mono',MINT if n else LABEL)
            if description:
                self.text(pos+w,top,description,15,'body',TEXT,'right')

    def caption(self,x,y,value,size=17,limit=COL):
        self.text(x,y,value,size,'body',TEXT,limit=limit)

    def row(self,after,focus,top,tag):
        before='before_'+after
        assert self.record['frames'][before]==self.record['frames'][after]
        self.columns(top,'BEFORE   /   PASS 1','AFTER   /   PASS 2',tag)
        for x,key in [(M,before),(RIGHT,after)]:
            self.photo(key,x,top+13,COL,240,focus)

    def detail(self,sub,rows,note):
        self.open(sub)
        for top,(name,focus,tag) in zip([133,434],rows,strict=True):
            self.row(name,focus,top,tag)
        self.caption(M,731,note,18,W-2*M)

    def sight(self):
        self.open('Same cockpit and sight setting. Only the virtual eye moves.')
        self.columns(135,'ORIGINAL   /   DESIGN EYE','PROPOSED   /   +18 mm','MAN 025')
        for x,key in [(M,'night_center0'),(RIGHT,'night_zoom0')]:
            self.photo(key,x,150,COL,416,(720,447,648))
        self.caption(M,604,'The aperture dial hides the lower arc and two ticks.',18)
        self.caption(RIGHT,604,'The full ring and all seven ticks clear the dial.',18)
        self.box(M,646,W-2*M,1,LINE)
        self.text(M,682,'MONITOR POSITION',15,'mono',MINT)
        self.text(M,717,'Only the screen view moves. The modeled eye and sight stay fixed. Pages 5 to 9 show changes to the cockpit itself.',18,'body',INK)


    def warnings(self):
        self.open('Same instructor seat, front occupant and field of view.')
        left=240
        width=(W-M-left-GAP)*.5
        for j,key in enumerate(('DAY','NIGHT')):
            self.text(left+j*(width+GAP),133,key,15,'mono',LABEL)
        for j,(key,mm,label,notes) in enumerate([
                ('high',85,'ORIGINAL',['The coaming clips','the top of MASTER.']),
                ('brow',70,'INTERMEDIATE',['MASTER clears.','RADIO CALL clips.']),
                ('plate',50,'PROPOSED',['Both lines clear','the coaming.'])]):
            y=146+j*190
            self.text(M,y+30,label,14,'mono',MINT if j==2 else LABEL)
            self.text(M,y+72,f'+{mm} mm',29,'bold')
            for k,line in enumerate(notes):
                self.caption(M,y+111+k*23,line,17,196)
            for l,light in enumerate(('day','night')):
                self.photo(f'{light}_{key}1',left+l*(width+GAP),y,width,167,(739,364,594))
        self.caption(M,732,'At +50 mm the upper lettering is visible in both lighting conditions. A sideways lean can bring the coaming back into view.',17,W-2*M)

    def scan(self,seat):
        titles=[('ORIGINAL   /   DESIGN EYE','PROPOSED   /   +18 mm'),
                ('ORIGINAL   /   +85 mm','PROPOSED   /   +50 mm')][seat]
        self.open(['Pilot monitor height  /  76° horizontal field of view',
                   'Occupied front seat  /  74° horizontal field of view'][seat])
        width=482
        x=(W-2*width-GAP)/2
        for j,light in enumerate(('day','night')):
            top=124+j*312
            self.columns(top,*titles,description=light.capitalize(),x=x,w=width)
            for k,pose in enumerate(('scan','radio' if seat else 'trial')):
                self.photo(f'{light}_{pose}{seat}',x+k*(width+GAP),top+11,width,width*9/16)
        note=['The offset runway, sight, warnings and radar stay in view with the radar hood off.',
              'The lower view reveals more of the panel. The canopy arch covers slightly more of the central horizon.'][seat]
        self.text(W/2,741,note,16,'body',TEXT,'center',W-2*M)

    def open_item(self):
        self.open('Unchanged in Pass 2   /   Proposed for Pass 3')
        self.text(M,136,'PILOT   /   DAY',15,'mono',LABEL)
        self.text(443,136,'INSTRUCTOR   /   NIGHT',15,'mono',LABEL)
        self.photo('day_engine0',M,151,380,572,(1223,740,425))
        self.photo('night_engine1',443,151,721,300,(595,344,920))
        self.text(443,496,'WHAT STILL LOOKS UNFINISHED',15,'mono',WARM)
        items=[('Lettering','The dark rectangle behind the words reads like a sticker.'),
               ('Indicator','The flat surround gives the door display little depth.'),
               ('Plate','The bevel and screws need more distinct edges and shading.')]
        for j,(title,line) in enumerate(items):
            yy=539+47*j
            self.text(443,yy,title,18,'bold')
            self.text(571,yy,line,17,'body',TEXT,limit=593)
        self.box(443,666,721,1,LINE)
        self.caption(443,700,'Recess the window and match the plate finish in both seats.',17,721)
        self.caption(443,725,'Preserve all three indications (CLOSE, diagonal stripes and OPEN).',17,721)

    def build(self):
        self.sight()
        self.warnings()
        self.scan(0)
        self.scan(1)
        self.detail('Pilot  /  Same latch position in both versions',[
            ('day_camera0',(653,557,732),'LOAD LOCK pin'),
            ('day_camera0',(793,631,1530),'Lower edge of the camera housing')],
            'The latch has a wider bevel around its center hole. A fine recessed seam now runs beneath the film counter.')
        self.detail('Pilot  /  8,340 ft and 29.92 inHg',[
            ('day_flight0',(549,925,752),'Day'),
            ('night_flight0',(549,925,752),'Night')],
            'Follow the hand across 29.92. The thinner, dark stem separates the pressure setting from the white pointer tip.')
        self.detail('Pilot  /  Same pitch and bank within each pair',[
            ('day_lower0',(733,501,624),'Level'),
            ('turn_standby0',(712,450,717),'21° bank')],
            'The shorter white bars separate the miniature aircraft from the horizon. At level, it still covers some of the dashes.')
        self.detail('Main RPM needles and smaller units hands',[
            ('day_engine0',(656,466,1044),'Pilot  /  Day'),
            ('night_engine1',(834,833,1060),'Instructor  /  Night')],
            'The main needles now have dark stems. The thinner hands in the small upper-left dials are easiest to read up close.')
        self.detail('Instructor  /  Same cockpit lighting within each pair',[
            ('day_low1',(997,520,1035),'Main attitude indicator  /  Day'),
            ('night_lower1',(762,565,1496),'Lower instrument group  /  Night')],
            'Look for the darker inner rim around each attitude indicator and the slimmer vertical speed pointer at lower right.')
        self.open_item()
        assert self.page==len(TITLES)
        self.c.save()
        pdf=PdfReader(self.buffer)
        assert len(pdf.pages)==len(pdf.outline)==self.page
        uris=[]
        for num,page in enumerate(pdf.pages):
            assert TITLES[num] in page.extract_text()
            for ref in page['/Annots']:
                link=ref.get_object()
                if '/A' in link:
                    uris.append(link['/A']['/URI'])
                else:
                    assert '/Dest' in link
        assert uris==self.links
        self.output.write_bytes(self.buffer.getvalue())
        assert digest(self.output)==sha256(self.buffer.getvalue()).hexdigest()
        print(self.page,'pages,',len(set(uris)),'original frames,',len(uris),'linked placements,',self.output.stat().st_size,'bytes',self.output)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=DEST,help='PDF path in an existing folder')
    Review(parser.parse_args().output).build()
