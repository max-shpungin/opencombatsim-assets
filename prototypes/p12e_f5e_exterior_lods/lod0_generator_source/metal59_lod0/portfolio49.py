# SPDX-License-Identifier: LGPL-3.0-only
# Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors
"""Fit the parked outline in a sixteen by nine image, leaving a review margin."""
from metric49 import *
sys.path.insert(0,str(src))
from angles10 import point
import math
p=np.vstack([tri.reshape(-1,3) for key,rows in triangles(Read(runtime)).items()for _,tri,_ in rows])
p=p[:,[0,2,1]]*[1.,-1.,1.]+[0.,origin,0.]
out={}
def install(name,v,r,t,d,rig='sky',air=False,fill=.20,span=.859):
    v=normalize(np.asarray(v,dtype=float))
    x=normalize(np.array([-v[1],v[0],0]))
    y=np.cross(x,-v)
    aim=np.array([0.,0.,1.6])
    for k in range(6):
        ray=p-aim
        uv=ray@np.stack([x,y],1)/(r-ray@v)[:,None]
        offset=(uv.min(0)+uv.max(0))*.5*r
        aim+=offset[0]*x+offset[1]*y
    bound=max(abs(uv[:,0]).max(),abs(uv[:,1]).max()*16/9)
    lens=round(math.degrees(2*math.atan(bound/span)),2)
    out['portrait_'+name]=dict(point(aim.tolist(),v,r,lens,t,rig,1.75,air),direction=d,apron=True,ramp_fill=fill)
install('apron',(-1.,1.,.086),22.,0.,(-675,430,582),'day',False,.34)
install('arrival',(-.675,1.,.258),19.,0.,(-830,446,395),'sky',False,.19,.80)
install('ladder',(.678,1.,.128),23.,2.6,(586,575,549),'day',False,.43,.83)
install('front',(0.,1.,.039),22.,0.,(-686,505,487),'sky',False,.22,.845)
install('side',(-1.,.003,.002),48.,0.,(-474,561,702),'day',False,.41,.908)
install('clean',(-1.,.55,.49),25.,22.4,(-455,651,569),'sky',True,.12,.899)
install('three_quarter',(-1.,.838,.021),27.,22.4,(-532,462,731),'sky',True,.22,.88)
install('tail',(.77,-1.,.221),21.,0.,(610,-685,570),'day',False,.35,.855)
install('top',(-.365,.001,1.),33.,22.4,(-523,618,597),'sky',True,.13,.88)
install('slope',(.725,1.,.456),26.,0.,(490,682,685),'day',False,.33,.819)
install('aft',(-1.,-.9,.034),21.,0.,(-390,-733,457),'day',False,.25)
install('underside',(-.73,.021,-.77),36.,22.4,(-503,542,-380),'hangar',True,.13,.87)
install('line',(-1.,.787,-.042),20.,0.,(-445,697,742),'day',False,.27,.90)
install('walk',(-.54,1.,-.012),17.,0.,(-643,236,576),'day',False,.29,.844)
install('sun',(-1.,.925,-.008),20.,22.4,(-735,207,549),'day',True,.26,.886)
install('orbit',(.918,.689,.231),27.,22.4,(425,522,782),'sky',True,.085,.855)
dump(here/'portfolio.json',out)

