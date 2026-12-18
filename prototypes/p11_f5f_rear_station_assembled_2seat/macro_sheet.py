"""Local reference study only. Keep this contact sheet outside the offline viewer.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
from pathlib import Path
import sys
from PIL import Image, PngImagePlugin

HERE = Path(__file__).resolve().parent
OUT = HERE/'_renders'
ROOT = HERE.parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0,str(ROOT/'tools/blender'))
from render_ref_comparison import fit_tile, REF_COMPARISON_MARKER_KEY

pack = 'f5e_f2_full_cockpit_2seat'
views = ROOT/'reference_docs/visual_refs/packs'/pack/'views'
pairs = [('02_manual','wso','seat','grip'),('04_manual','repeat','gear','gear_up'),
         ('18_manual','rear_left_open','radar_override','rear_right'),
         ('06_manual','left','power_travel','right'),
         ('21_manual','pedestal','aft_pull','saddle'),
         ('08_manual','radio','pedestal','rear_left'),
         ('13_photo','canopy','arch','canopy_travel'),
         ('14_photo','hero','hero_travel','wso'),
         ('owner_03','pilot','fuel','batt'),
         ('owner_24','grip','pull','aft_pull'),
         ('owner_27','placard','lever','pedals'),
         ('owner_29','chute','aft_chute','fuel_open'),
         ('owner_26','floor','web','aft_web'),
         ('owner_30','striker','placard','card')]
w,h = 560,400
page = Image.new('RGB',(4*w,len(pairs)*h))
for i,(ref,*shots) in enumerate(pairs):
    file = next(views.glob(ref+'*'))
    page.paste(fit_tile(file,file.stem,w,h),(0,i*h))
    for j,key in enumerate(shots,1):
        page.paste(fit_tile(OUT/f'web_{key}.png','WebGL2  /  '+key,w,h),(j*w,i*h))
meta = PngImagePlugin.PngInfo()
meta.add_text(REF_COMPARISON_MARKER_KEY,'1')
meta.add_text('OCS_REF_PACK_ID',pack)
page.save(OUT/'macro_comparison.png',pnginfo=meta)
