import sys; sys.path.insert(0,'.')
import build as B, cadquery as cq
O='/tmp/claude-0/s/175544147194/scratchpad/rd/'
p=B.build_all()
zb=B.ACR_RECESS+B.ACR_T
outline=lambda z,t: B.slot(B.ACR_W,B.ACR_H,z).extrude(t)
mw=B.MIR_X1-B.MIR_X0
opening=lambda z,t,m=0: cq.Workplane("XY").workplane(offset=z).center((B.MIR_X0+B.MIR_X1)/2,0).slot2D(mw+2*m,B.MIR_H+2*m).extrude(t)
p['smoke']=outline(zb,0.03).cut(opening(zb,0.03)).mirror("YZ")
p['mirror']=opening(zb+0.03,0.03,1).mirror("YZ")
for k,o in p.items():
    w = o if k in('neck','foot') else B.to_world(o)
    cq.exporters.export(w,O+k+'.stl',tolerance=0.01,angularTolerance=0.05)
print('ok')
