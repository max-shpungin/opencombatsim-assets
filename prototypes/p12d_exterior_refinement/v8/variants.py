# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Separate cockpit and shading controls, including actual editor UV0 readback."""
from owner_views import comparison
from records import *
from plates import compare
import sys


def controls(current,prior,glass,stock,panel,grid):
    flat=load(grid.path/'uv_precision.json')
    totals=flat['totals']
    assert flat['source']==current.data['sha256'] and not flat['unmatched']
    assert all(a==b for rows in flat['uv_triangles'].values() for mat,a,b in rows)
    assert not totals['flat'] and totals['triangles']==load(OUT/'audit.json')['engine']['static_triangles']
    assert prior.data['sha256']==glass.data['sha256']
    assert prior.data['unavailable']==glass.data['unavailable']
    recorded={}
    for job in (prior,glass,stock,panel,grid):
        for k,v in job.frames.items():
            assert matches(v,current.frames[k]) and v['t']==current.frames[k]['t']
            place(job.png(k),OWNER/'Controls'/job.data['case']/(k+'.png'))
        recorded[job.data['case']]=dict(id=job.id,source=job.data['sha256'],motion=job.data['motion'],
                                       frames=job.frames,absent=job.data['unavailable'])
    recorded.update(panel=panel.data['reference'],checker=grid.data['uv_chart'],static_uv0=totals)
    dump(OWNER/'Controls'/'register.json',recorded)
    dump(OWNER/'Controls'/'UV0.json',flat)
    def pair(tag,title,keys,left,right,before,after):
        rows=[comparison(left,right,key,label,before,after) for key,label in keys]
        compare(OWNER/'Controls'/(tag+'.png'),title,rows,'CONTROL','AIRCRAFT     /     49')
    views=[('bow036_down','Oblique'),('bow084_up','Raised hood'),('e3_shut','Pilot bay')]
    pair('V7-Glass','V7  /  Glass material test',views,prior,glass,'V7    /    Interchange','V7    /    Editor glass')
    pair('V8-Glass','V8  /  Glass material test',views,stock,current,'V8    /    Interchange','V8    /    Editor glass')
    pair('Stock','Unmodified import materials',views,prior,stock,'V7    /    Interchange','V8    /    Interchange')
    pair('Same-glass','Both stations with the editor material',views,glass,current,'V7    /    Editor glass','V8    /    Editor glass')
    pair('Station','Panel  /  Front compartment',[
          ('near_open','Oblique'),('e3_shut','Closed'),('crown_open','Overhead')],panel,current,
          'P-08    /    Detailed panel in V8','V8    /    Exterior panel')
    pair('Panel','Panel  /  From the port quarter',[
          ('panel_bow','Closed'),('panel_bow_up','Raised'),('e3_open','Open sightline')],panel,current,
          'P-08    /    Detailed panel in V8','V8    /    Exterior panel')
    pair('Charts','UV0  /  Skin and engine',[
          ('root_plan_L','Port root'),('at_liner','Inlet'),('at_aperture','Nozzle')],grid,current,
          'UV0    /    Opaque mapped surfaces','V8    /    Installed')
    pair('Charts-station','UV0  /  Equipment and gear',[
          ('e3_open','Panel'),('port_2','Seat'),('at_main','Gear')],grid,current,
          'UV0    /    Opaque mapped surfaces','V8    /    Installed')
    keys=['# Diagnostic controls','',
          'The left and right images in each row share the same camera, pose and light. These are separate editor imports.','',
          '- [V7 material switch](V7-Glass.png) and [v8 material switch](V8-Glass.png) hold geometry fixed within a pair.',
          '- [Both with imported materials](Stock.png) and [both with editor glass](Same-glass.png) hold the material path fixed. The earlier source has seven separate diagnostic motion nodes outside the glass study that exist only on its motion derivative. The matched motion register uses that derivative and binds all seven.',
          '- [Reflection through the open bow](Aperture/Inside.png) holds the lighting constant. [Diffuse light near the aft hinge](Aperture/Shoulder.png) holds the material constant. These separate v8 trials include [camera settings and full frames](Aperture/controls.json) and [alignment with the film](Aperture/film.json). The registered comparisons against v7 retain the same light on both sides.',
          '- [Panel replacement](Station.png) and [port view](Panel.png) place the original project P-08 GLB at the aircraft datum. The detailed casting replaces the exterior E-3 group for the left column. Both use the same seat, tub, canopy, viewing glass and one combiner. The right column uses the passive exterior station.',
          '- [Airframe checker](Charts.png) and [station checker](Charts-station.png) use 64 repeats on UV0 of mapped opaque slots. Small material swatches may show almost constant colour. Translucent glazing, alpha transfers and solid colours retain their materials.',
          f"- [Static buffer readback](UV0.json) found {totals['flat']:,} collapsed UV0 triangles among {totals['triangles']:,} triangles in {len(flat['sections'])} LOD0 mesh buffers. This covers {totals['active']:,} triangles in mapped slots. Each material section also matches the source set of UV triangles, counting repeats. The test sorts each triangle’s three float32 UV pairs and ignores vertex order. The three deforming carcasses are outside this buffer query.",
          '- [Position and UV correspondence](../Technical/corners.json) also matches each individual static corner’s UV to its own XYZ coordinates within the triangle on both the shaded and checker imports.',
          '- [Camera and specimen ledger](register.json) records the full inputs. Original files are indexed below.','']
    for job in (prior,glass,stock,panel,grid):
        key=job.data['case']
        keys.extend(['## '+key.capitalize(),'',' · '.join(f'[{k}]({key}/{k}.png)' for k in job.frames),''])
    write(OWNER/'Controls'/'INDEX.md','\n'.join(keys))
    print('PANELS AND MATERIALS',totals)


if __name__=='__main__':
    audit=load(OUT/'audit.json')
    cases=['v8','baseline','optics','stock','reference','grid']
    controls(*[Job(code,case,audit) for code,case in zip(sys.argv[1:],cases,strict=True)])
