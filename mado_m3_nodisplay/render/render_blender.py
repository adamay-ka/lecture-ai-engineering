import bpy, math, sys, os
from mathutils import Vector
S=os.path.join(os.path.dirname(os.path.abspath(__file__)),'_stl')+os.sep
VAR=sys.argv[-3]; OUT=sys.argv[-2]; SAMPLES=int(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
def mat(name, col, rough=0.5, metal=0.0, trans=0.0, alpha=1.0, ior=1.49):
    m=bpy.data.materials.new(name); m.use_nodes=True
    b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough
    b.inputs['Metallic'].default_value=metal; b.inputs['Transmission Weight'].default_value=trans
    b.inputs['Alpha'].default_value=alpha; b.inputs['IOR'].default_value=ior
    return m
W_=mat('white',(0.86,0.85,0.82),0.55)
M={**({'skin_onepiece':W_} if VAR=='onepiece' else {'skin_front':W_,'skin_rear':W_}),'neck':mat('blk',(0.008,0.008,0.009),0.45),'foot':mat('blk2',(0.008,0.008,0.009),0.45),
   'chassis':mat('frame',(0.012,0.012,0.012),0.7),'cover':mat('cover',(0.08,0.08,0.09),0.6),
   'hc':(mat('hcs',(0.72,0.73,0.75),0.32,metal=0.85) if os.environ.get('HC')=='silver' else mat('hcb',(0.012,0.012,0.012),0.6)),
   'acrylic':mat('acr',(1,1,1),0.02,trans=1.0),'blackprint':mat('bp',(0.004,0.004,0.004),0.15),
   'camboard':mat('cb',(0.01,0.08,0.03),0.5),'camlens':mat('cl',(0.006,0.006,0.006),0.25),'camglass':mat('cg',(0.02,0.02,0.05),0.02,metal=0.6)}
if os.environ.get('FRONT')=='metal':   # 前面を2層アクリル(銀/黒)にした比較案
    for k in ('acrylic','blackprint','hc'): M.pop(k)
    M.update({'panel':mat('panel',(0.74,0.75,0.76),0.42,metal=1.0),'engrave':mat('eng',(0.006,0.006,0.006),0.55),
              'holewall':mat('hw',(0.006,0.006,0.006),0.5),'lensmask':mat('lm',(0.005,0.005,0.005),0.4),
              'lenscover':mat('lc',(1,1,1),0.02,trans=1.0)})
for k,m in M.items():
    bpy.ops.wm.stl_import(filepath=S+k+'.stl', global_scale=0.001)
    o=bpy.context.selected_objects[0]; o.name=k; o.data.materials.append(m)
    if k in('skin_onepiece','skin_front','skin_rear','neck','foot','cover'):
        bpy.ops.object.shade_auto_smooth(angle=math.radians(35))
# table (wood) and wall
bpy.ops.mesh.primitive_plane_add(size=4, location=(0,0,0)); t=bpy.context.object
wm=bpy.data.materials.new('wood'); wm.use_nodes=True; nt=wm.node_tree; b=nt.nodes['Principled BSDF']
tc=nt.nodes.new('ShaderNodeTexCoord'); mp=nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(1.5,40,1)
mp.inputs['Rotation'].default_value=(0,0,0.25)
nz=nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=6; nz.inputs['Detail'].default_value=8
cr=nt.nodes.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].position=0.3; cr.color_ramp.elements[0].color=(0.20,0.10,0.045,1)
cr.color_ramp.elements[1].position=0.75; cr.color_ramp.elements[1].color=(0.42,0.25,0.12,1)
nt.links.new(tc.outputs['Object'],mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'],nz.inputs['Vector'])
nt.links.new(nz.outputs['Fac'],cr.inputs['Fac']); nt.links.new(cr.outputs['Color'],b.inputs['Base Color'])
b.inputs['Roughness'].default_value=0.45; t.data.materials.append(wm)
bpy.ops.mesh.primitive_plane_add(size=6, location=(0,-1.2,1), rotation=(math.radians(90),0,0))
bpy.context.object.data.materials.append(mat('wall',(0.62,0.61,0.58),0.9))
# something for the mirror to reflect (window-ish bright panel + blue block in front of device, behind camera)
bpy.ops.mesh.primitive_plane_add(size=1.6, location=(0.3,2.2,0.7), rotation=(math.radians(90),0,0))
em=bpy.data.materials.new('em'); em.use_nodes=True; e=em.node_tree.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value=(0.75,0.85,1,1); e.inputs['Strength'].default_value=1.5
em.node_tree.links.new(e.outputs[0], em.node_tree.nodes['Material Output'].inputs['Surface']); bpy.context.object.data.materials.append(em)
# world + lights
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs['Color'].default_value=(0.75,0.75,0.75,1); w.node_tree.nodes['Background'].inputs['Strength'].default_value=0.3
def area(loc,size,power,col=(1,1,1)):
    l=bpy.data.lights.new('a','AREA'); l.size=size; l.energy=power; l.color=col
    o=bpy.data.objects.new('a',l); o.location=loc; sc.collection.objects.link(o)
    d=Vector((0,0,0.04))-Vector(loc); o.rotation_euler=d.to_track_quat('-Z','Y').to_euler()
area((-0.5,0.5,0.7),0.6,40,(1,0.96,0.9)); area((0.6,0.3,0.4),0.5,8); area((0,-0.3,0.6),0.5,6); area((0.15,0.25,0.25),0.15,3)
def cam(name, loc, lens, f=2.8, target=(0,0,0.034)):
    c=bpy.data.cameras.new(name); c.lens=lens; c.dof.use_dof=True; c.dof.aperture_fstop=f
    o=bpy.data.objects.new(name,c); o.location=loc; sc.collection.objects.link(o)
    d=Vector(target)-Vector(loc); o.rotation_euler=d.to_track_quat('-Z','Y').to_euler(); c.dof.focus_distance=d.length-0.02
    return o
cams={'front':cam('front',(0,0.37,0.065),70,f=11,target=(0,0,0.034)),'threequarter':cam('tq',(-0.24,0.30,0.12),70,f=8),'back':cam('bk',(0.25,-0.33,0.14),70,f=8),'close':cam('cl',(0.02,0.2,0.07),100,f=11,target=(0.022,0,0.037)),'backclose':cam('bc',(0.20,-0.17,0.085),110,f=11,target=(-0.012,-0.012,0.036))}
sc.render.engine='CYCLES'; sc.cycles.samples=SAMPLES; sc.cycles.use_denoising=True; sc.cycles.device='CPU'
sc.cycles.max_bounces=12; sc.cycles.transparent_max_bounces=16; sc.cycles.transmission_bounces=12
sc.render.resolution_x=1280; sc.render.resolution_y=960; sc.render.image_settings.file_format='PNG'
try: sc.view_settings.view_transform='AgX'
except Exception: pass
for k in OUT.split(','):
    if k=='back': bpy.data.objects['wall'] if False else None
    sc.camera=cams[k]; sc.render.filepath=S+'r_'+os.environ.get('FRONT',os.environ.get('HC','black'))+'_'+k+'.png'; bpy.ops.render.render(write_still=True)
