import sys; sys.path.insert(0,'.')
import build as B, cadquery as cq
O='/tmp/claude-0/s/175544147194/scratchpad/rd/'
p=B.build_all()
zb=B.ACR_RECESS+B.ACR_T
mw=B.MIR_X1-B.MIR_X0
opening=cq.Workplane("XY").workplane(offset=zb).center((B.MIR_X0+B.MIR_X1)/2,0).slot2D(mw,B.MIR_H).extrude(0.03)
p['blackprint']=B.slot(B.ACR_W,B.ACR_H,zb).extrude(0.03).cut(opening).mirror("YZ")
zc=B.RING_T+B.FRAME_T+B.CAM_STANDOFF
p['camboard']=cq.Workplane("XY").workplane(offset=zc).center(B.CAM_X,B.CAM_Y+2.5).rect(25,24).extrude(1.6).mirror("YZ")
lens=cq.Workplane("XY").workplane(offset=zb+0.8).center(B.CAM_X,B.CAM_Y).circle(6.5).extrude(zc-zb-0.8)
lens=lens.cut(cq.Workplane("XY").workplane(offset=zb+0.8).center(B.CAM_X,B.CAM_Y).circle(4.5).extrude(1.5))
p['camlens']=lens.mirror("YZ")
p['camglass']=cq.Workplane("XY").workplane(offset=zb+1.6).center(B.CAM_X,B.CAM_Y).sphere(4.6).intersect(cq.Workplane("XY").workplane(offset=zb+1.2).center(B.CAM_X,B.CAM_Y).circle(4.5).extrude(6)).mirror("YZ") if False else cq.Workplane("XY").workplane(offset=zb+1.8).center(B.CAM_X,B.CAM_Y).circle(4.5).extrude(0.5).mirror("YZ")
for k,o in p.items():
    w = o if k in('neck','foot') else B.to_world(o)
    cq.exporters.export(w,O+k+'.stl',tolerance=0.01,angularTolerance=0.05)
print('ok')
