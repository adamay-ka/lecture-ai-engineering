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
# ── ファジースキンの見た目の再現 (FUZZY=none|classic|perlin|billow|ridged|voronoi) ──
# 外装の白い面に、積層の筋 + スライサーのノイズと同じ考え方の凹凸をバンプで付ける。寸法は mm。
FUZZY=os.environ.get('FUZZY','')
if FUZZY:
    LH=float(os.environ.get('FZ_LAYER','0.16')); TH=float(os.environ.get('FZ_THICK','0.2'))
    PD=float(os.environ.get('FZ_POINT','0.4')); FS=float(os.environ.get('FZ_SCALE','1.0'))
    W_=mat('white',(0.88,0.87,0.85),0.72)
    nt=W_.node_tree; N=nt.nodes; L=nt.links; bsdf=N['Principled BSDF']
    def math_(op,a,b=None,c=None):
        n=N.new('ShaderNodeMath'); n.operation=op
        for i,v in enumerate((a,b,c)):
            if v is None: continue
            if isinstance(v,(int,float)): n.inputs[i].default_value=v
            else: L.new(v,n.inputs[i])
        return n.outputs[0]
    geo=N.new('ShaderNodeNewGeometry')
    sc_=N.new('ShaderNodeVectorMath'); sc_.operation='SCALE'; L.new(geo.outputs['Position'],sc_.inputs[0]); sc_.inputs['Scale'].default_value=1000.0
    rot=N.new('ShaderNodeVectorRotate'); rot.rotation_type='X_AXIS'; rot.inputs['Angle'].default_value=-math.radians(100)   # ワールド → 印刷の向き (z = 積層方向)
    L.new(sc_.outputs[0],rot.inputs['Vector'])
    sep=N.new('ShaderNodeSeparateXYZ'); L.new(rot.outputs[0],sep.inputs[0])
    layer=math_('FLOOR',math_('DIVIDE',sep.outputs['Z'],LH))
    comb=N.new('ShaderNodeCombineXYZ')
    if FUZZY=='classic':      # 経路上の点ごとにばらばらな乱数
        # 点の間隔 PD ごとに値が変わり、層ごとに無関係 (層番号を大きくずらして読む)
        L.new(sep.outputs['X'],comb.inputs[0]); L.new(sep.outputs['Y'],comb.inputs[1]); L.new(math_('MULTIPLY',layer,7.31),comb.inputs[2])
        t=N.new('ShaderNodeTexNoise'); t.noise_dimensions='3D'; t.inputs['Scale'].default_value=1.0/PD
        t.inputs['Detail'].default_value=0.0; L.new(comb.outputs[0],t.inputs['Vector'])
        v=math_('MINIMUM',math_('MAXIMUM',math_('ADD',math_('MULTIPLY',math_('SUBTRACT',t.outputs['Fac'],0.5),2.6),0.5),0.0),1.0)
    else:                     # つながりのあるノイズを、層ごとの高さで読む
        L.new(sep.outputs['X'],comb.inputs[0]); L.new(sep.outputs['Y'],comb.inputs[1]); L.new(math_('MULTIPLY',layer,LH),comb.inputs[2])
        if FUZZY=='voronoi':
            t=N.new('ShaderNodeTexVoronoi'); t.voronoi_dimensions='3D'; t.feature='SMOOTH_F1'; t.inputs['Smoothness'].default_value=0.12; t.inputs['Scale'].default_value=1.0/FS   # 区画の境目に細い斜面を付けて段差を描く
            L.new(comb.outputs[0],t.inputs['Vector'])
            sp=N.new('ShaderNodeSeparateColor'); L.new(t.outputs['Color'],sp.inputs[0]); v=sp.outputs[0]
        elif FUZZY!='none':
            t=N.new('ShaderNodeTexNoise'); t.noise_dimensions='3D'; t.inputs['Scale'].default_value=1.0/FS
            t.inputs['Detail'].default_value=3.0; t.inputs['Roughness'].default_value=0.5; L.new(comb.outputs[0],t.inputs['Vector'])
            f=math_('MULTIPLY',math_('SUBTRACT',t.outputs['Fac'],0.5),2.6)            # およそ -1..1
            f=math_('MINIMUM',math_('MAXIMUM',f,-1.0),1.0)
            if FUZZY=='perlin': v=math_('ADD',math_('MULTIPLY',f,0.5),0.5)
            elif FUZZY=='billow': v=math_('ABSOLUTE',f)
            else:
                r=math_('SUBTRACT',1.0,math_('ABSOLUTE',f)); v=math_('MULTIPLY',r,r)   # ridged: 尖った筋
        else: v=None
    lay=math_('MULTIPLY',math_('ABSOLUTE',math_('SINE',math_('MULTIPLY',sep.outputs['Z'],math.pi/LH))),float(os.environ.get('FZ_RIDGE','0.035')))   # 積層の筋 (山の高さ 0.035mm)
    h=lay if v is None else math_('ADD',lay,math_('MULTIPLY',math_('SUBTRACT',v,0.5),TH))
    # 前面・背面の平らな面 (積層方向を向いた面) には掛けない
    ax=(0.0,-math.sin(math.radians(100)),math.cos(math.radians(100)))
    dot=N.new('ShaderNodeVectorMath'); dot.operation='DOT_PRODUCT'; L.new(geo.outputs['True Normal'],dot.inputs[0]); dot.inputs[1].default_value=ax
    mr=N.new('ShaderNodeMapRange'); mr.interpolation_type='SMOOTHSTEP'; L.new(math_('ABSOLUTE',dot.outputs['Value']),mr.inputs['Value'])
    mr.inputs['From Min'].default_value=0.80; mr.inputs['From Max'].default_value=0.97; mr.inputs['To Min'].default_value=1.0; mr.inputs['To Max'].default_value=0.0
    h=math_('MULTIPLY',math_('MULTIPLY',h,mr.outputs[0]),0.001)                         # mm → m
    bump=N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value=1.0; bump.inputs['Distance'].default_value=1.0
    L.new(h,bump.inputs['Height']); L.new(bump.outputs['Normal'],bsdf.inputs['Normal'])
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
if FUZZY:   # 表面の凹凸が見えるよう、低い角度の斜め光を主にする
    area((0.55,-0.30,0.16),0.25,26,(1,0.97,0.93)); area((-0.5,0.5,0.7),0.6,10); area((0,-0.3,0.6),0.5,3)
else:
    area((-0.5,0.5,0.7),0.6,40,(1,0.96,0.9)); area((0.6,0.3,0.4),0.5,8); area((0,-0.3,0.6),0.5,6); area((0.15,0.25,0.25),0.15,3)
def cam(name, loc, lens, f=2.8, target=(0,0,0.034)):
    c=bpy.data.cameras.new(name); c.lens=lens; c.dof.use_dof=True; c.dof.aperture_fstop=f
    o=bpy.data.objects.new(name,c); o.location=loc; sc.collection.objects.link(o)
    d=Vector(target)-Vector(loc); o.rotation_euler=d.to_track_quat('-Z','Y').to_euler(); c.dof.focus_distance=d.length-0.02
    return o
cams={'front':cam('front',(0,0.37,0.065),70,f=11,target=(0,0,0.034)),'threequarter':cam('tq',(-0.24,0.30,0.12),70,f=8),'back':cam('bk',(0.25,-0.33,0.14),70,f=8),'close':cam('cl',(0.02,0.2,0.07),100,f=11,target=(0.022,0,0.037)),'backclose':cam('bc',(0.20,-0.17,0.085),110,f=11,target=(-0.012,-0.012,0.036)),
      'macro':cam('mc',(0.14,-0.13,0.115),135,f=22,target=(0.028,-0.012,0.044)),'backq':cam('bq',(0.22,-0.26,0.13),85,f=16,target=(0,0,0.036))}
# 6 方向の図 (v_front, v_back, v_left, v_right, v_top, v_bottom): 机と壁を消し、カメラ側から照らす
C6=(0,0,0.031); R6=0.42
for n_,d_ in (('front',(0,1,0)),('back',(0,-1,0)),('left',(1,0,0)),('right',(-1,0,0)),('top',(0,0.001,1)),('bottom',(0,0.001,-1))):
    cams['v_'+n_]=cam('v_'+n_,tuple(C6[i]+R6*d_[i] for i in range(3)),105,f=16,target=C6)
for c_ in cams.values(): c_.data.dof.use_dof=False    # 全体にピントを合わせる (以前は被写界深度が浅くてぼけていた)
sc.render.engine='CYCLES'; sc.cycles.samples=SAMPLES; sc.cycles.use_denoising=True; sc.cycles.device='CPU'
sc.cycles.max_bounces=12; sc.cycles.transparent_max_bounces=16; sc.cycles.transmission_bounces=12
sc.render.resolution_x=1280; sc.render.resolution_y=960; sc.render.image_settings.file_format='PNG'
if FUZZY: sc.view_settings.exposure=-0.45
try: sc.view_settings.view_transform='AgX'
except Exception: pass
for k in OUT.split(','):
    six=k.startswith('v_')
    for o_ in bpy.data.objects:
        if o_.name.startswith('Plane'): o_.hide_render=six
    w.node_tree.nodes['Background'].inputs['Strength'].default_value=0.55 if six else 0.3
    if six:
        l_=bpy.data.lights.new('six','AREA'); l_.size=0.35; l_.energy=22; lo_=bpy.data.objects.new('six',l_); sc.collection.objects.link(lo_)
        cl_=cams[k].location; lo_.location=(cl_[0]*0.75+0.30,cl_[1]*0.75+0.10,cl_[2]*0.75+0.32)   # 映り込まないよう、カメラから大きく外す
        lo_.rotation_euler=(Vector(C6)-lo_.location).to_track_quat('-Z','Y').to_euler()
    if k=='back': bpy.data.objects['wall'] if False else None
    sc.camera=cams[k]; sc.render.filepath=S+'r_'+(('fz_'+FUZZY+os.environ.get('FZ_TAG','')) if FUZZY else os.environ.get('FRONT',os.environ.get('HC','black')))+'_'+k+'.png'; bpy.ops.render.render(write_still=True)
    if six: bpy.data.objects.remove(lo_)
