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
DEST = Path('G:/My Drive/Game Stuff/OCS/F-5F Cockpit/F-5F-Pass-3-Revision-2.pdf')
INDEX = HERE / 'pass3.json'
FROZEN = '56c2680b0630de01efb87ad15e1336c42f8ad4da4834391c1484ab24915f58fd'
W, H = 1200, 810
M, GAP = 36, 20
COL = (W-2*M-GAP)/2
RIGHT = M+COL+GAP
BASE, INK, TEXT = '#10171C', '#F1F5F6', '#C3CDD0'
LINE, LABEL, MINT, WARM = '#34464D', '#A5B7BE', '#74DEC7', '#F3BB79'
TITLES = ['Pilot heel plates', 'Instructor heel plates', 'Pedal castings', 'Seat cushions',
          'Harness and latch','Headrests','Throttle grips','Lighting knobs',
          'Jettison and intercom', 'Pilot sight housing', 'Pilot intake indicator', 'Instructor intake indicator']
SECTIONS = [(1,'Floor'),(4,'Seats'),(7,'Controls')]


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


class Review:
    def __init__(self,output=DEST):
        assert digest(INDEX)==FROZEN
        self.record=json.loads(INDEX.read_bytes())
        assert len(self.record['ue_captures'])==284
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
        self.c.setTitle('F-5F cockpit  |  Pass 3 visual review')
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
        self.text(M+247,32,'PASS 3 OF 4   /   REVISION 2   /   FOR REVIEW',15,'mono',MINT)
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
        rel=f'evidence/p3/{name}.png'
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
                if focus is None or region.width>2*w:
                    region.thumbnail((round(2*w),round(2*h)),Image.Resampling.LANCZOS)
                region.save(buf,'JPEG',quality=90 if focus else 88,subsampling=0,optimize=True)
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


    def pair(self,base,focus,y,label,before='r1_'):
        old,new=before+base,'p3_'+base
        assert self.record['frames'][old]==self.record['frames'][new]
        self.columns(y,'RETURNED PASS 3' if before=='sent_' else 'REVISION 1','REVISION 2',label)
        for x,key in [(M,old),(RIGHT,new)]:
            self.photo(key,x,y+13,COL,267,focus)

    def plate(self,seat):
        self.open('AUX INTAKE DOORS    /    Daylight')
        wide=(730,535,1290) if seat else (746,536,1350)
        corner=(300,327,300) if seat else (595,217,300)
        detail=(534,583,360) if seat else (724,664,360)
        key='day_aux'+str(seat)
        self.columns(132,'RETURNED PASS 3','REVISION 2','Installed plate')
        assert self.record['frames']['sent_'+key]==self.record['frames']['p3_'+key]
        for x,prefix in [(M,'sent_'),(RIGHT,'p3_')]:
            self.photo(prefix+key,x,145,COL,333,wide)
        for x,prefix in [(M,'sent_'),(RIGHT,'p3_')]:
            for j,(focus,label) in enumerate([(corner,'Top corner'),(detail,'Window')]):
                left=x+j*282
                self.text(left,506,label,15,'bold',LABEL)
                self.photo(prefix+key,left,517,272,184,focus)
        self.caption(M,735,'Follow the outer corners, then the lip around CLOSE. The window now has straight sides and a separate circular rim.',18,W-2*M)

    def build(self):
        for i in ('0','1'):
            self.open('Inspection light   /   Contact surface and surrounding fasteners')
            self.pair('bench_foot'+i,(733,525,1250),133,'Right heel')
            self.pair('feet_bench_heel'+i,(707,525,1250),431,'Left heel')
            self.caption(M,737,'Compare the worn paint at each pivot, the plate perimeter and the two rows of fasteners.',18,W-2*M)
        pages=[
            ('bench_toe',(715,320,1060),'Toe plate and rolled lip','Look for a change in sheen between the lower lip, the recessed lettering and the surrounding brackets.'),
            ('bench_cushion',(721,780,1190),'Cushion and side seams','Check the seams around the opening and the short folds that radiate from each inside corner.'),
            ('bench_buckle',(655,576,1220),'Lap belts and latch','Check the stitching, the change in direction at the buckles and the contact between the latch and the pad.'),
            ('bench_head',(719,476,1290),'Headrest and edge seam','Compare the surface texture at the center with the highlight around the outside edge.'),
            ('bench_throttle',(672,555,1174),'Throttle switches','Read MIC between the switches and compare the finish of the ribs with the cast grip.'),
            ('bench_deck',(714,525,1370),'Console lighting','Follow each white index from its crown to the end of the knob.'),
        ]
        for key,focus,subject,caption in pages:
            self.open('Inspection light   /   '+subject)
            for i,seat in enumerate(['Pilot','Instructor']):
                self.pair(key+str(i),focus,133+298*i,seat)
            self.caption(M,737,caption,18,W-2*M)
        self.open('Pilot   /   Inspection light')
        self.pair('bench_lower0',(775,518,1250),133,'Installed location')
        self.pair('bench_lower0',(840,604,414),431,'Panel joint')
        self.caption(M,737,'Read ALL PYLONS above the intercom cover and check the lower right screw. Read INTERCOM below it.',18,W-2*M)
        self.open('Daylight   /   Film camera')
        self.pair('day_high0',(720,420,1440),133,'Installed location')
        self.pair('day_high0',(558,355,660),431,'Load slot and top edge')
        self.caption(M,737,'Check the finish around LOAD LOCK and where the paint wears through along the edge of the slot.',18,W-2*M)
        self.plate(0)
        self.plate(1)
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
