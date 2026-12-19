"""Matched camera stations in Blender mm, with vertical fields of view.
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
"""
VIEWS = {
    'pilot': ('Seat 0', (0,0,0), (0,668,-300), 56),
    'wso': ('Seat 1', (0,-1430,130), (0,-762,-173), 56),
    'hero': ('Tandem', (1720,1140,1280), (0,-260,-216), 52),
    'canopy': ('Clamshell', (-3260,-340,1070), (0,-257,352), 50),
    'groove': ('Normal relief', (-345,634.5,-294.5), (-345,694.5,-294.5), 50),
    'main': ('Pilot panel', (0,66,-235), (0,700,-235), 50),
    'aft_main': ('Rear panel', (0,-1364,-105), (0,-730,-105), 50),
    'mount': ('Gear plate', (-210,544,-277), (-346,696,-323), 50),
    'aft_mount': ('Rear gear plate', (-210,-886,-147), (-346,-734,-193), 50),
    'hood': ('Hood curve', (145,263,-120), (253,694,-167), 50),
    'aft_hood': ('Rear hood', (-148,-1167,10), (-253,-736,-37), 50),
    'engines': ('Engine dials', (215,377,-210), (288,700,-248), 50),
    'aft_engines': ('Rear engines', (212,-1042,-85), (303,-730,-138), 50),
    'switches': ('Switches', (251,528,-405), (268,678,-460), 50),
    'jettison': ('Jettison', (323,533,-486), (366,659,-479), 52),
    'aoa': ('AoA', (-113,553,-16), (-98,660,-16), 50),
    'instructor_aoa': ('Rear AoA', (11,-878,71), (0,-770,74), 50),
    'mirror': ('Mirror', (-267,300,-7), (-348,487,-26), 52),
    'swivel': ('Mount', (171,539,31), (338,514,-22), 52),
    'rear_mirror': ('Rear mirror', (-225,-1113,149), (-349,-914,115), 52),
    'gen': ('L GEN', (221,507,-560), (317,679,-560), 54),
    'skirt': ('Rack skirt', (174,355,-674), (36,516,-685), 54),
    'cowl': ('Cowl', (-166,470,-265), (0,624,-400), 52),
    'flaps': ('Flap fit', (-392,584,-172), (-299,695,-159), 50),
    'shoulder': ('Panel joint', (164,370,-204), (361,700,-224), 55),
    'bow': ('Bow seal', (-220,400,385), (0,544,169), 50),
    'rail': ('Sill seal', (1112,-229,189), (429,-221,-148), 54),
    'shoe': ('Rail joint', (617,300,-101), (434,525,-192), 53),
    'centre_arch': ('Centre bow', (684,-1060,330), (347,-866,162), 50),
    'hinge': ('Aft seal', (739,-1982,198), (346,-1721,41), 53),
    'screen': ('Windblast', (511,145,175), (6,-379,17), 56),
    'arch': ('Glare arch', (-1100,-970,700), (0,-560,24), 54),
    'chute': ('Flaps & chute', (-238,510,-133), (-321,692,-195), 52),
    'saddle': ('Pedestal', (-247,303,-414), (0,605,-593), 56),
    'fuel': ('Fuel shutoff', (-246,419,-390), (-349,669,-560), 52),
    'batt': ('Electrical', (241,423,-380), (349,676,-552), 52),
    'radio': ('ARC-164', (-26,330,-429), (0,569,-500), 54),
    'pull': ('Pedal adjust', (-4,322,-611), (0,515,-673), 54),
    'web': ('Siderail', (-102,477,-599), (-290,397,-705), 55),
    'floor': ('Heel pan', (142,389,-563), (162,661,-826), 55),
    'placard': ('Canopy lever', (196,338,-263), (435,431,-376), 56),
    'card': ('Compass card', (-302,101,-300), (-435,94,-327), 52),
    'striker': ('Striker', (306,184,-315), (430,248,-274), 50),
    'rear_left': ('Overrides', (-169,-1006,-241), (-223,-750,-337), 54),
    'rear_right': ('Systems', (203,-1050,-183), (257,-746,-347), 54),
    'repeat': ('APQ-159', (14,-1035,-62), (82,-756,-138), 55),
    'gear': ('Rear gear', (-197,-1020,-94), (-319,-747,-153), 52),
    'power': ('Twin J85', (-138,-1247,12), (-352,-1077,-282), 54),
    'left': ('Rear port', (-146,-1386,66), (-336,-1240,-356), 58),
    'right': ('Rear starboard', (132,-1436,60), (365,-1250,-351), 58),
    'pedestal': ('Sequence', (188,-1140,-271), (15,-877,-408), 55),
    'pedals': ('Pedals', (-180,-1010,-421), (-175,-599,-589), 55),
    'aft_pull': ('Rear adjust', (26,-1090,-478), (0,-915,-543), 54),
    'aft_web': ('Rear siderail', (102,-953,-469), (290,-1033,-575), 55),
    'aft_chute': ('Rear chute', (-238,-920,-3), (-321,-738,-65), 52),
    'lever': ('Rear lever', (164,-1123,-110), (428,-982,-236), 52),
    'grip': ('Rear B-8', (52,-1347,-187), (0,-1153,-304), 54),
    'seat': ('Rear seat', (-32,-801,68), (0,-1460,-230), 58),
    'spine': ('01  Canopy profile', (-1837,-602,277), (0,-600,165), 50),
    'bow_curve': ('01  Front bow tangent', (-542,289,302), (0,285,228), 50),
    'rack_top': ('02  Saddle and radio', (-142,432,-344), (0,597,-408), 50),
    'rack_foot': ('02  Boot and flange', (188,362,-720), (30,534,-794), 50),
    'headbox': ('03  Headrest and port cover', (-321,166,11), (-50,-168,-35), 51),
    'harness': ('03  Shoulder exits', (42,-1168,64), (0,-1540,-135), 54),
    'hip': ('03  Hip and release', (-90,400,-468), (-141,90,-641), 50),
    'oxygen': ('03  Oxygen hose', (22,234,-248), (169,-46,-410), 58),
    'anti_g': ('03  Anti-G hose', (-27,-1222,-92), (-174,-1475,-182), 51),
    'inlet': ('04  LOX and inlet', (306,549,-526), (371,680,-553), 50),
    'aft_inlet': ('04  Instructor inlet', (333,-886,-392), (341,-748,-425), 50),
    'camera': ('05  Camera latch', (8,451,-35), (0,619,-79), 50),
    'trim': ('06  Radio call and trim', (-222,528,-123), (-182,694,-154), 50),
    'aft_trim': ('06  Instructor casting', (-200,-917,48), (-146,-731,-24), 50),
    'brow': ('07  Rear brow and indexer', (109,-1046,138), (0,-761,50), 50),
    'fairing': ('07  Windblast closeout', (317,-63,150), (36,-496,-48), 55),
    'video': ('08  Video trim and modes', (65,-876,-6), (68,-736,-41), 50),
    'scope_case': ('08  Repeater case', (-117,-938,-54), (61,-750,-149), 52),
    'capsules': ('09  Fuel and canopy pull', (278,-953,-343), (279,-752,-350), 50),
    'aft_corner': ('10  Aft corner seal', (278,-1528,4), (417,-1729,-84), 50),
    'aft_post': ('10  Aft sill post', (192,-1352,-138), (405,-1692,-241), 54),
    'foot_post': ('10  Lower chine', (122,937,-720), (299,1055,-735), 54),
    'cheek': ('11  Starboard return', (203,364,-316), (420,690,-380), 53),
    'aft_cheek': ('11  Instructor return', (-228,-1063,-158), (-417,-750,-238), 54),
    'well': ('12  Generator well', (216,482,-403), (348,598,-583), 50),
    'aft_well': ('12  Fuel shutoff well', (-210,-953,-273), (-345,-824,-452), 50),
    'bow_rail': ('Front bow foot', (238,361,-146), (427,548,-193), 51),
    'mid_rail': ('Tandem arch foot', (-222,-1141,18), (-421,-862,-57), 50),
    'tail_rail': ('Aft arch foot', (246,-1511,14), (423,-1720,-65), 50),
    'seal_low': ('Front sill seal', (257,403,-248), (428,519,-220), 50),
    'seal_slope': ('Sloping seal', (-260,-24,-164), (-429,-192,-159), 51),
    'seal_rear': ('Aft sill seal', (239,-1246,-111), (432,-1147,-91), 50),
    'bow_shoe': ('Windscreen shoe', (-272,385,-205), (-424,575,-216), 52),
    'pilot_port': ('Pilot port corner', (-232,413,-225), (-414,680,-244), 50),
    'pilot_stbd': ('Pilot starboard corner', (257,393,-243), (416,679,-234), 50),
    'rear_port': ('Instructor port corner', (-237,-1035,-115), (-414,-752,-111), 50),
    'rear_stbd': ('Instructor starboard corner', (257,-1042,-122), (416,-750,-107), 50),
    'rear_cap': ('Repeater underside', (161,-1014,-294), (50,-796,-238), 50),
    'pilot_six_l': ('Pilot aft left', (-231,-91,1), (-391,-371,-100), 51),
    'pilot_six_r': ('Pilot aft right', (232,-102,-35), (400,-371,-106), 51),
    'rear_six_l': ('Instructor aft left', (-280,-1483,35), (-397,-1731,-104), 52),
    'rear_six_r': ('Instructor aft right', (278,-1459,-37), (404,-1726,-149), 52),
    'pilot_mirror_r': ('Pilot right mirror', (221,281,-52), (347,485,-26), 51),
    'rear_mirror_r': ('Instructor right mirror', (221,-1113,105), (346,-915,116), 52),
}
PAIRS = ('pilot','wso','hero','groove')
# Keep the original views unchanged. These additional views include the
# horizon at the fixed design eyes, the whole seated enclosure and both
# shoulder checks with a torso shift. The detail views face into the wells.
ENCLOSURE = {}
for seat, label, dy, dz in (('pilot','Pilot',0,0),('rear','Instructor',-1430,130)):
    for name, caption, eye, aim, fov in (
        ('level','horizon',(0,0,0),(0,700,0),58),
        ('enclosure','enclosure',(0,0,0),(0,700,-309),84),
        ('down','pedal bay',(68,175,-136),(0,714,-683),58),
        ('footwell','heel & link',(-131,445,-584),(-199,820,-733),55),
        ('wall','inner liner',(46,47,-123),(431,253,-389),58),
        ('shoulder_l','left shoulder',(-207,-18,15),(-363,-353,-134),58),
        ('shoulder_r','right shoulder',(207,-18,15),(363,-353,-134),58),
        ('lip','brow return',(-209,368,-36),(-90,649,-97),51)):
        def world(p):
            return (p[0],p[1]+dy,p[2]+dz)
        ENCLOSURE[f'{seat}_{name}'] = (label+' '+caption,world(eye),world(aim),fov)
ENCLOSURE.update({
    'keeper': ('Canopy catch',(-294,127,-288),(-418,248,-238),54),
    'actuator': ('Hinge ear',(620,-1989,-47),(429,-1799,-129),54),
    'windblast': ('Divider foot',(-135,-71,12),(-318,-370,-94),53),
    'aft_rib': ('Aft canopy return',(57,-1469,175),(264,-1730,17),58),
})
VIEWS.update(ENCLOSURE)
# The pressure pair is a 72 mm stereo observation at the actual design eyes.
# Narrow fields there magnify the view without moving the eye toward the panel.
INSTRUMENTS = {}
for seat, label, dy, dz in (('pilot','Pilot',0,0), ('rear','Instructor',-1430,130)):
    for key,caption,eye,aim in (
        ('flight','AVU and attitude',(-173,533,-167),(-182,690,-197)),
        ('nav','Altitude and HSI',(-190,538,-272),(-185,692,-285)),
        ('cage','Standby row',(-202,520,-321),(-188,690,-363)),
        ('raking','Oblique instruments',(-58,481,-135),(-190,690,-261)),
        ('uhf','ARC and TACAN',(-51,374,-447),(0,563,-515)),
        ('transfer','Transfer and intercom',(128,374,-441),(16,556,-497)),
        ('switches','Warning lamps',(205,182,-245),(363,215,-510)),
        ('caution','Caution matrix',(343,382,-377),(355,409,-511)),
        ('test','Lamp test and rheostats',(319,36 if not dy else 244,-289),
                                             (355,76 if not dy else 286,-510)),
        ('tacan','Channel selectors',(-7,425,-524),(0,549,-545)),
        ('outboard','Quadrant outboard',(-287,283,-225),(-409,413,-360)),
        ('mode','Palm rest and radar',(-342,147,-333),(-352,195,-506)),
        ('hook','Hook and gear',(-260,545,-212),(-285,689,-286 if not dy else -340)),
        ('quantity','Oxygen quantity',(327,550,-511),(364,684,-572 if not dy else -567)),
        ('regulator','Oxygen regulator',(338,426,-374),(355,492,-510)),
        ('light','Lighting panel',(290,132,-303),(351,202,-513)),
        ('manuv','Flap controls',(-233,299,-301),(-355,280,-513))):
        def shifted(p):
            return (p[0], p[1]+dy, p[2]+dz)
        INSTRUMENTS[seat+'_'+key] = (label+' '+caption, shifted(eye), shifted(aim),50)
INSTRUMENTS.update({
    'pilot_iff': ('IFF and code wheels', (341,282,-344), (355,305,-510), 50),
    'pilot_antenna': ('Antenna and transfer', (339,156,-341), (358,210,-508), 50),
    'pilot_aux': ('Gauge test', (333,162,-359), (410,215,-461), 50),
    'pilot_compass': ('Magnetic compass', (241,448,-25), (269,560,-43), 50),
    'pilot_stores': ('Stores selection', (-257,437,-395), (-245,675,-455), 50),
    'pilot_program': ('ALE-40 and trim', (-346,21,-321), (-355,71,-510), 50),
    'pilot_env': ('Cabin controls', (222,439,-398), (177,676,-455), 50),
    'apq': ('APQ-159', (14,382,-244), (0,664,-298), 50),
    'alr': ('IP-1310/ALR', (120,519,-237), (143,690,-251), 50),
    'pilot_fuel': ('Fuel and oil', (263,528,-302), (295,692,-347), 50),
    'pilot_jett': ('Emergency release', (-151,452,-331), (-200,665,-442), 50),
    'rear_jett': ('Overrides and release', (-147,-946,-252), (-192,-758,-323), 50),
    'rear_fuel': ('Fuel and oil repeater', (225,-908,-248), (225,-756,-326), 50),
    'rear_gyro': ('Gyro warning', (-289,-921,-344), (-336,-745,-412), 50),
    'rear_drum': ('Instructor flap drum', (-244,-913,-142), (-296,-741,-175), 50),
    'rear_sequence': ('Ejection sequence', (148,-1000,-306), (98,-884,-396), 50),
    'rear_pressure_l': ('Pressure, left eye', (-36,-1430,130), (132,-752,-338), 8),
    'rear_pressure_r': ('Pressure, right eye', (36,-1430,130), (132,-752,-338), 8),
    'pilot_pressure_l': ('Engine scales, left eye', (-36,0,0), (298,688,-235), 21),
    'pilot_pressure_r': ('Engine scales, right eye', (36,0,0), (298,688,-235), 21),
})
VIEWS.update(INSTRUMENTS)
# Additional matched proofs stay local to preserve the offline packet budget.
POLISH = ('spine','bow_curve','rack_top','rack_foot','headbox','harness','hip',
          'oxygen','anti_g','inlet','aft_inlet','camera','trim','aft_trim','brow','fairing',
          'video','scope_case','capsules','aft_corner','striker','aft_post','foot_post',
          'cheek','aft_cheek','well','aft_well')
VR_DETAILS = ('bow_rail','mid_rail','tail_rail','seal_low','seal_slope','seal_rear','bow_shoe',
              'pilot_port','pilot_stbd','rear_port','rear_stbd','rear_cap',
              'pilot_six_l','pilot_six_r','rear_six_l','rear_six_r',
              'mirror','pilot_mirror_r','rear_mirror','rear_mirror_r')
PANEL_DETAILS = ('main','aft_main','flaps','aft_chute','mount','aft_mount',
                 'hood','aft_hood','engines','aft_engines') + POLISH + VR_DETAILS + tuple(ENCLOSURE) + tuple(INSTRUMENTS)


def lean_views():
    """Cyan-background inspection cameras. Include both sides at each eye."""
    views = {k:VIEWS[k] for k in VR_DETAILS}
    for seat,dy,dz in ((0,0,0),(1,-1430,130)):
        for side,sign in (('L',-1),('R',1)):
            for label,eye,aim in (
                ('low',(206,124,-204),(428,450,-221)),
                ('high',(155,95,91),(407,611,-189)),
                ('aft',(190,-28,44),(420,-333,-213))):
                def offset(p):
                    return (sign*p[0],p[1]+dy,p[2]+dz)
                key = f'lean_{seat}_{side}_{label}'
                views[key] = (f'Seat {seat} {side} {label}',offset(eye),offset(aim),56)
    assert len(views)==32
    views.update(enclosure_views())
    assert len(views)==64
    return views


def enclosure_views():
    """Additional mechanical views and stereo pairs for both render paths."""
    views = dict(ENCLOSURE)
    # Parallel eyes 64 mm apart. Move along each camera's horizontal
    # right vector, including the rotated over-shoulder views.
    for seat in ('pilot','rear'):
        for detail in ('lip','shoulder_l','shoulder_r'):
            key = seat+'_'+detail
            caption,eye,aim,fov = ENCLOSURE[key]
            dx,dy = aim[0]-eye[0],aim[1]-eye[1]
            for name,offset_mm in (('left',-32),('right',32)):
                k = offset_mm/(dx*dx+dy*dy)**.5
                def shift(p):
                    return (p[0]+dy*k,p[1]-dx*k,p[2])
                views[key+'_'+name] = (caption+' / '+name+' eye',shift(eye),shift(aim),fov)
    assert len(views)==32
    return views
