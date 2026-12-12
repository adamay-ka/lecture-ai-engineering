import sys; sys.path.insert(0,'.')
import build as B, cadquery as cq
O='/tmp/claude-0/s/175544147194/scratchpad/rd/'
body0=B.make_body(); body,body_w,neck,foot=B.make_stand(body0)
zh=B.LIP_T+B.ACR_T
outline=lambda z,t: B.slot(B.ACR_W,B.ACR_H,z).extrude(t)
mw=B.MIR_X1-B.MIR_X0
opening=lambda z,t,m=0: cq.Workplane("XY").workplane(offset=z).center((B.MIR_X0+B.MIR_X1)/2,0).slot2D(mw+2*m,B.MIR_H+2*m).extrude(t)
loc={ 'frame':B.make_frame(),'cover':B.make_cover(),
 'hc_black':B.make_honeycomb(-1).translate((0,0,zh+0.1)),'hc_grey':B.make_honeycomb(1).translate((0,0,zh+0.1)),
 'acrylic':outline(B.LIP_T,B.ACR_T),'smoke':outline(zh,0.03).cut(opening(zh,0.03)),'mirror':opening(zh+0.03,0.03,1)}
world={'body':body_w.mirror("YZ"),'neck':neck,'foot':foot}
for k,o in loc.items(): world[k]=B.to_world(o.mirror("YZ"))
for k,o in world.items(): cq.exporters.export(o,O+k+'.stl',tolerance=0.01,angularTolerance=0.05)
print('ok')
