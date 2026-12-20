"""比較レンダリング用: 前面を 2層アクリル(銀/黒) 1.6mm にした案の STL を render/_stl/ に書き出す。
先に export_for_render.py を実行しておくこと (外装などはそちらの STL を使う)。build.py の形状は変えない。"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import build as B, cadquery as cq
from collections import defaultdict
O = os.path.join(HERE, '_stl') + os.sep
T, WIN_R, EN = 1.6, 9.5, 0.12          # 板厚 / 黒い丸窓の半径 / 彫刻の深さ
z0 = B.ACR_RECESS
disc = lambda r, za, zb: cq.Workplane("XY").workplane(offset=za).center(B.CAM_XA, B.CAM_Y).circle(r).extrude(zb - za)
g = defaultdict(list)
for x, y, af, merge in B.clear_hexes():
    if not merge:
        g[round(af, 4)].append((y, -x))
eng = None
for af, pts in g.items():
    h = (cq.Workplane("XY").workplane(offset=z0).pushPoints(pts).polygon(6, af / 0.8660254).extrude(EN)
         .rotate((0, 0, 0), (0, 0, 1), 90))
    eng = h if eng is None else eng.union(h)
eng = eng.intersect(B.slot(B.ACR_W - 2 * B.CLEAR_BORDER, B.ACR_H - 2 * B.CLEAR_BORDER, z0).extrude(EN))
panel = B.slot(B.ACR_W, B.ACR_H, z0).extrude(T).cut(eng).cut(disc(WIN_R, z0, z0 + T))
p = {'panel': panel, 'engrave': eng.translate((0, 0, EN * 0.6)),          # 彫った底 = 黒い層
     'holewall': disc(WIN_R + 0.02, z0 + 0.05, z0 + T).cut(disc(WIN_R - 0.15, z0, z0 + T)),   # 穴の断面 (黒)
     'lenscover': disc(WIN_R - 0.15, z0 + 0.5, z0 + 1.5),                   # 裏から貼る透明カバー
     'lensmask': disc(WIN_R + 2, z0 + T, z0 + T + 0.8).cut(disc(5.0, z0, z0 + 5))}  # レンズまわりを隠す黒リング
for k, o in p.items():
    cq.exporters.export(B.to_world(o.translate((B.ACR_SX, 0, 0)).mirror("YZ")), O + k + '.stl', tolerance=0.01, angularTolerance=0.05)
print('ok')
