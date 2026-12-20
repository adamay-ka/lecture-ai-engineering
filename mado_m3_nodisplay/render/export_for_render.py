import os, sys
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.dirname(HERE))
import build as B, cadquery as cq
O=os.path.join(HERE,'_stl')+os.sep; os.makedirs(O,exist_ok=True)
p=B.build_all()
zb=B.ACR_RECESS+B.ACR_T
from collections import defaultdict
g=defaultdict(list)
for x,y,af,_ in B.clear_hexes(): g[round(af,4)].append((y,-x))
clear=cq.Workplane("XY").workplane(offset=zb).center(B.TR_X0-B.TR_PITCH/2+0.002-100,0).rect(200,200).extrude(0.03)
for af,pts in g.items():
    clear=clear.union(cq.Workplane("XY").workplane(offset=zb).pushPoints(pts).polygon(6,af/0.8660254).extrude(0.03).rotate((0,0,0),(0,0,1),90))
clear=clear.intersect(B.slot(B.ACR_W-2*B.CLEAR_BORDER,B.ACR_H-2*B.CLEAR_BORDER,zb).extrude(0.03))
p['blackprint']=B.slot(B.ACR_W,B.ACR_H,zb).extrude(0.03).cut(clear).translate((B.ACR_SX,0,0)).mirror("YZ")
zc=B.RING_T+B.FRAME_T+B.CAM_STANDOFF
p['camboard']=cq.Workplane("XY").workplane(offset=zc).center(B.CAM_X+2.5,B.CAM_Y).rect(24,25).extrude(1.6).mirror("YZ")
lens=cq.Workplane("XY").workplane(offset=zb+0.8).center(B.CAM_X,B.CAM_Y).circle(8.6).extrude(zc-zb-0.8)
lens=lens.cut(cq.Workplane("XY").workplane(offset=zb+0.8).center(B.CAM_X,B.CAM_Y).circle(6.0).extrude(1.5))
p['camlens']=lens.mirror("YZ")
p['camglass']=cq.Workplane("XY").workplane(offset=zb+1.6).center(B.CAM_X,B.CAM_Y).sphere(4.6).intersect(cq.Workplane("XY").workplane(offset=zb+1.2).center(B.CAM_X,B.CAM_Y).circle(4.5).extrude(6)).mirror("YZ") if False else cq.Workplane("XY").workplane(offset=zb+1.8).center(B.CAM_X,B.CAM_Y).circle(6.0).extrude(0.5).mirror("YZ")
for k,o in p.items():
    w = o if k in('neck','foot') else B.to_world(o)
    cq.exporters.export(w,O+k+'.stl',tolerance=0.01,angularTolerance=0.05)
print('ok')
