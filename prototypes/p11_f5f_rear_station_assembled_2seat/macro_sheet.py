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
from views import PANEL_DETAILS, POLISH, VR_DETAILS, ENCLOSURE, INSTRUMENTS, VIEWS, lean_views

pack = 'f5e_f2_full_cockpit_2seat'
views = ROOT/'reference_docs/visual_refs/packs'/pack/'views'
pairs = [('13_photo','spine','bow_curve','aft_corner'),
         ('owner_24','rack_top','rack_foot','saddle'),
         ('owner_33','headbox','harness','aft_post'),
         ('owner_34','hip','oxygen','anti_g'),
         ('owner_35','seat','harness','hip'),
         ('16_manual','inlet','gen','well'),
         ('owner_09','camera','trim','aoa'),
         ('02_manual','brow','fairing','aft_trim'),
         ('04_manual','video','scope_case','aft_main'),
         ('18_manual','capsules','aft_inlet','aft_well'),
         ('owner_02','cheek','aft_cheek','foot_post'),
         ('owner_03','striker','well','aft_well'),
         ('owner_21','inlet','aft_inlet','capsules'),
         ('owner_01','main','mount','engines'),
         ('owner_02','pilot','hood','shoulder'),
         ('owner_07','flaps','mount','aft_mount'),
         ('owner_10','engines','hood','main'),
         ('owner_11','engines','shoulder','main'),
         ('04_manual','aft_main','aft_engines','aft_hood'),
         ('owner_18','switches','jettison','gen'),
         ('owner_09','aoa_lit','instructor_aoa_lit','shoulder'),
         ('owner_07','flaps','chute','aft_chute'),
         ('owner_24','skirt','pull','cowl'),
         ('13_photo','mirror','swivel','rear_mirror'),
         ('14_photo','bow','centre_arch','hinge'),
         ('13_photo','shoe','rail','screen'),
         ('02_manual','wso','seat','grip'),('04_manual','repeat','gear','gear_up'),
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
         ('owner_30','striker','placard','card'),
         ('owner_01','pilot_lip','hood','camera'),
         ('owner_04','pilot_level','pilot_enclosure','bow_rail'),
         ('02_manual','rear_level','rear_enclosure','rear_lip'),
         ('owner_26','pilot_down','rear_down','pilot_footwell'),
         ('owner_29','rear_footwell','rear_footwell_travel','rear_footwell_back'),
         ('owner_30','pilot_wall','rear_wall','keeper'),
         ('owner_32','keeper_travel','pilot_shoulder_l','pilot_shoulder_r'),
         ('11_photo','rear_shoulder_l','rear_shoulder_r','aft_rib'),
         ('owner_33','actuator','actuator_travel','windblast')]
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

# Keep the original study sheet intact. A second set puts the dynamic
# evidence beside the existing views at the same field of view and scale.
studies = [
    ('owner_07','pilot_nav','pilot_nav_turn','pilot_nav_flags'),
    ('owner_08','pilot_cage','pilot_cage_trim0','pilot_cage_extended'),
    ('03_manual','pilot_flight','pilot_flight_turn','pilot_flight_flags'),
    ('04_manual','rear_flight_turn','rear_nav_turn','rear_cage_flags'),
    ('owner_09','camera','camera_turn','camera_dim'),
    ('owner_13','pilot_compass','pilot_compass_turn','pilot_compass_dim'),
    ('owner_10','engines','engines_turn','pilot_pressure_l'),
    ('owner_11','aft_engines','aft_engines_turn','aft_engines_dim'),
    ('15_manual','pilot_fuel_turn','rear_pressure_l','rear_pressure_r'),
    ('owner_02','apq','apq_turn','apq_gain'),
    ('owner_12','alr','alr_turn','alr_gain'),
    ('04_manual','repeat_turn','repeat_gain','video_test1'),
    ('owner_14','pilot_stores','pilot_stores_operate','pilot_stores_dim'),
    ('owner_15','pilot_jett','pilot_jett_operate','pilot_jett_test0'),
    ('owner_16','pilot_hook','pilot_switches','pilot_switches_test0'),
    ('owner_17','pilot_env','pilot_env_operate','pilot_env_stop1'),
    ('17_manual','pilot_fuel','pilot_quantity','pilot_outboard'),
    ('18_manual','rear_jett','rear_fuel_test1','rear_gyro_test1'),
    ('08_manual','radio','radio_open','pilot_uhf_turn'),
    ('21_manual','pedestal','pedestal_open','rear_uhf_turn'),
    ('21_manual','rear_sequence_solo','rear_sequence','rear_sequence_dual'),
    ('06_manual','rear_transfer','rear_tacan_turn','rear_light_dim'),
    ('19_manual','pilot_transfer','pilot_tacan_turn','pilot_antenna'),
    ('owner_19','pilot_program','pilot_program_turn','pilot_manuv'),
    ('owner_20','pilot_mode','rear_mode','rear_manuv'),
    ('owner_21','pilot_caution','pilot_caution_test0','rear_caution_test1'),
    ('owner_22','pilot_iff','pilot_iff_turn','pilot_iff_extended'),
    ('owner_23','pilot_light','pilot_light_dim','rear_light'),
    ('04_manual','rear_drum','rear_drum_flags','rear_hook_test1'),
    ('09_photo','aoa_slightlySlow','instructor_aoa_slightlyFast','aoa_test0')]
for i in range(0,len(studies),6):
    w,h = 730,514
    page = Image.new('RGB',(4*w,6*h))
    for j,(ref,*keys) in enumerate(studies[i:i+6]):
        path = next(views.glob(ref+'*'))
        page.paste(fit_tile(path,path.stem,w,h),(0,j*h))
        for k,key in enumerate(keys,1):
            page.paste(fit_tile(OUT/f'web_{key}.png',key,w,h),(k*w,j*h))
    page.save(OUT/f'instrument_study_{1+i//6}.png',pnginfo=meta)

# An overview of the installed geometry, using only original WebGL2 captures.
details = [
    ('switches','Fuel switches and collars'), ('jettison','Canopy jettison'), ('gen','L GEN and console cheek'),
    ('aoa','Pilot indexer'), ('aoa_lit','Pilot lamp test'), ('instructor_aoa_lit','Instructor lamp test'),
    ('mirror','Pilot mirror'), ('swivel','Dual swivel mount'), ('rear_mirror','Instructor mirror'),
    ('cowl','Radar cowl'), ('skirt','Rack skirt and rail'), ('pull','28 VOLT DC'),
    ('flaps','Pilot flap housing'), ('aft_chute','Instructor flap housing'), ('shoulder','Casting and glareshield'),
    ('bow','Front seal'), ('centre_arch','Centre gasket'), ('hinge','Aft return'),
    ('shoe','Bow and rail joint'), ('rail','Stepped sill'), ('screen','Windblast screen'),
]
w,h = 640,454
sheet = Image.new('RGB',(3*w,len(details)//3*h))
for i,(key,label) in enumerate(details):
    tile = fit_tile(OUT/f'web_{key}.png',f'{i+1:02d}  /  {label}',w,h)
    sheet.paste(tile,(i%3*w,i//3*h))
sheet.save(OUT/'polish.png')

w,h = 820,574
def compare(name,keys):
    comparison = Image.new('RGB',(2*w,len(keys)*h))
    for row,key in enumerate(keys):
        for col,(engine,label) in enumerate((('web','WebGL2'),('ue','UE 5.9'))):
            source = OUT/f'{engine}_{key}.png'
            tile = fit_tile(source,f'{label}  /  {VIEWS[key][0]}',w,h)
            comparison.paste(tile,(col*w,row*h))
    comparison.save(OUT/name)


compare('main_panels.png',[k for k in PANEL_DETAILS
                           if k not in POLISH+VR_DETAILS+tuple(ENCLOSURE)+tuple(INSTRUMENTS)])
for i in range(0,len(INSTRUMENTS),6):
    compare(f'instrument_pairs_{1+i//6}.png',list(INSTRUMENTS)[i:i+6])
for i in range(4):
    compare(f'enclosure_{i+1}.png',list(ENCLOSURE)[5*i:5*i+5])
for i in range(3):
    compare(f'polish_{i+1}.png',POLISH[9*i:9*i+9])

compare('vr_rails.png',VR_DETAILS[:7])
compare('vr_corners.png',VR_DETAILS[7:16])
compare('vr_mirrors.png',('pilot','wso')+VR_DETAILS[16:])

w,h = 580,410
sweep = Image.new('RGB',(4*w,((len(lean_views())+3)//4)*h))
for i,(key,view) in enumerate(lean_views().items()):
    tile = fit_tile(OUT/f'cyan_{key}.png',view[0],w,h)
    sweep.paste(tile,(i%4*w,i//4*h))
sweep.save(OUT/'vr_cyan.png')
