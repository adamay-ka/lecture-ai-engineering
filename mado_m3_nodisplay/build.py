"""MADO M3 (長円ミラー) ディスプレイ無し版 — 3Dプリント / アクリル発注データ生成

    python build.py   →  print/*.stl, step/*.step, acrylic/*.dxf|svg|pdf

座標系(本体ローカル): X=横幅(正面から見て右が+), Y=高さ(-Yが底), Z=奥行き(Z=0が前面, Z=D が背面)
※ 上は左手系になるので、モデリング後に main() で全部品を X 反転して右手系の実物にしている。
寸法はレンダリング画像からの推定値。下のパラメータを変えて再生成できる。
"""
import math
import os

import cadquery as cq
import ezdxf

OUT = os.path.dirname(os.path.abspath(__file__))

# ───────── パラメータ [mm] ─────────
W, H, D = 130.0, 64.0, 40.0      # カプセル本体 外形 (幅, 高さ, 奥行き)
WALL = 2.4                        # 側壁の厚み
BACK_R = 5.0                      # 背面側の外周フィレット
FRONT_CH = 1.0                    # 前面外周の面取り

ACR_W, ACR_H, ACR_T = 108.0, 42.0, 3.0   # アクリル (長円, 両端 R=ACR_H/2)
ACR_CLR = 0.2                     # アクリル外周のすきま(片側)
LIP = 1.5                         # 前面リップがアクリルに被る量(片側)
LIP_T = 1.2                       # リップの厚み
HC_T = 2.0                        # ハニカム板の厚み
STACK_SLACK = 0.1                 # ミラーフィルム等の厚み分
POCKET_Z = LIP_T + ACR_T + HC_T + STACK_SLACK   # 面フレームの当たり面 (=6.3)

FRAME_T = 2.0                     # 面フレーム厚
COVER_T = 3.0                     # 裏ぶた厚
COVER_OFF = 5.0                   # 背面開口の外形からのオフセット
COL_OFF, COL_D = 8.0, 5.2         # 裏ぶた用ボス(柱) 位置オフセット / 直径
PILOT_M25, PILOT_M2 = 2.1, 1.6    # セルフタップ下穴
CLR_M25, CLR_M2 = 2.9, 2.4        # ばか穴

FRAME_SCREWS = [(sx * 20.0, sy * (H / 2 - 6.6)) for sx in (-1, 1) for sy in (-1, 1)]
LED_X = W / 2 - 6.0               # 撮影ランプ穴 (φ2.2, 裏からφ3 LED)

# ミラー / カメラ
MIR_X0, MIR_X1, MIR_H = -50.0, -2.0, 34.0    # スモーク印刷の抜き(=ミラーの見える範囲)
MIR_FILM_MARGIN = 1.0                         # フィルムは抜きより片側1mm大きく
CAM_X, CAM_Y = -26.0, 0.0                     # レンズ中心
LENS_HOLE = 15.0                              # フレーム/ハニカムのレンズ穴径
CAM_LENS_H = 14.0     # ★基板表面→レンズ先端の高さ。手持ちのOV5647を測って合わせる
CAM_STANDOFF = max(2.0, (LIP_T + ACR_T + 0.6) + CAM_LENS_H - (POCKET_Z + FRAME_T))
CAM_HOLES = [(-10.5, 0.0), (10.5, 0.0), (-10.5, 12.5), (10.5, 12.5)]  # RPiカメラ互換 21x12.5

# ハニカム
HEX_AF, HEX_WALL, HC_BORDER = 7.0, 1.2, 2.5
HC_CLR = 0.2

# 裏ぶた上の基板 (★実物を測って確認)
XIAO_W, XIAO_T = 17.8, 1.2        # XIAO ESP32S3 基板幅 / 厚み
USB_X = 44.0                      # USB-C 開口の中心X
GROVE_W, GROVE_H = 35.0, 25.0     # Grove Vision AI V2 外形
GROVE_X, GROVE_Y = -8.0, 0.0

# スタンド
TILT = 10.0                       # 上向き角度
FOOT_W, FOOT_D, FOOT_T = 66.0, 44.0, 4.0
NECK_W, NECK_D, NECK_H = 34.0, 22.0, 6.5     # NECK_H=ねじ位置での首の高さ
STAND_SCREW_X = 8.0               # M2.5x16 皿ねじ ×2 (X=±8)
PAD_T = 4.0                       # 本体底の内側の肉盛り


def slot(w, h, z=0.0):
    return cq.Workplane("XY").workplane(offset=z).slot2D(w, h)


def stad(off, z=0.0):
    return slot(W + 2 * off, H + 2 * off, z)


def col_positions():
    r = H / 2 - COL_OFF
    cx = (W - H) / 2
    k = math.sqrt(0.5)
    return [(sx * (cx + r * k), sy * r * k, sx, sy) for sx in (-1, 1) for sy in (-1, 1)]


# ───────── 1. カプセル本体 ─────────
def make_body():
    b = stad(0).extrude(D)
    b = b.faces("<Z").edges().chamfer(FRONT_CH)
    b = b.faces(">Z").edges().fillet(BACK_R)
    # 窓(リップ開口) + 前面側の面取り
    b = b.cut(slot(ACR_W - 2 * LIP, ACR_H - 2 * LIP).extrude(LIP_T))
    b = b.cut(slot(ACR_W - 2 * LIP + 1.2, ACR_H - 2 * LIP + 1.2).extrude(0.6, taper=45))
    # アクリル+ハニカムのポケット (裏から入れる)
    b = b.cut(slot(ACR_W + 2 * ACR_CLR, ACR_H + 2 * ACR_CLR, LIP_T).extrude(POCKET_Z - LIP_T))
    # 内部空間 → 背面開口へ45°で絞る(サポート不要)
    z1 = D - COVER_T - (COVER_OFF - WALL)
    b = b.cut(stad(-WALL, POCKET_Z).extrude(z1 - POCKET_Z))
    b = b.cut(stad(-WALL, z1).extrude(COVER_OFF - WALL, taper=45))
    b = b.cut(stad(-COVER_OFF, D - COVER_T - 0.01).extrude(COVER_T + 0.01))
    # 裏ぶた用の柱 ×4 (リブで壁につなぐ)
    k = math.sqrt(0.5)
    for x, y, sx, sy in col_positions():
        ang = math.degrees(math.atan2(sy, sx))
        col = cq.Workplane("XY").workplane(offset=POCKET_Z).circle(COL_D / 2).extrude(D - COVER_T - POCKET_Z)
        rib = (cq.Workplane("XY").workplane(offset=POCKET_Z).center(3.0, 0).rect(6.0, 2.4)
               .extrude(D - COVER_T - POCKET_Z))
        part = col.union(rib).rotate((0, 0, 0), (0, 0, 1), ang).translate((x, y, 0))
        b = b.union(part)
        b = b.cut(cq.Workplane("XY").workplane(offset=D - COVER_T - 10).center(x, y)
                  .circle(PILOT_M25 / 2).extrude(10))
    # 外形からはみ出したリブを削る
    outer = stad(0).extrude(D).faces(">Z").edges().fillet(BACK_R)
    b = b.intersect(outer)
    # 面フレーム用 M2 下穴
    for x, y in FRAME_SCREWS:
        b = b.cut(cq.Workplane("XY").workplane(offset=POCKET_Z - 4.5).center(x, y)
                  .circle(PILOT_M2 / 2).extrude(4.5))
    # 撮影ランプ穴 φ2.2 (裏から φ3 LED)
    b = b.cut(cq.Workplane("XY").center(LED_X, 0).circle(1.1).extrude(POCKET_Z))
    b = b.cut(cq.Workplane("XY").workplane(offset=1.6).center(LED_X, 0).circle(1.6).extrude(POCKET_Z))
    # スタンド用の肉盛り
    pad = (cq.Workplane("XY").workplane(offset=POCKET_Z)
           .center(0, -H / 2 + WALL + PAD_T / 2 - 0.05).rect(26.0, PAD_T + 0.1).extrude(28 - POCKET_Z))
    b = b.union(pad)
    return b


# ───────── 2. 面フレーム(黒) ─────────
def make_frame():
    f = stad(-3.0, POCKET_Z).extrude(FRAME_T)
    for x, y, sx, sy in col_positions():
        ang = math.degrees(math.atan2(sy, sx))
        cut = cq.Workplane("XY").workplane(offset=POCKET_Z).circle(COL_D / 2 + 0.4).extrude(FRAME_T)
        ribc = cq.Workplane("XY").workplane(offset=POCKET_Z).center(4.0, 0).rect(8.0, 3.4).extrude(FRAME_T)
        f = f.cut(cut.union(ribc).rotate((0, 0, 0), (0, 0, 1), ang).translate((x, y, 0)))
    for x, y in FRAME_SCREWS:
        f = f.cut(cq.Workplane("XY").workplane(offset=POCKET_Z).center(x, y).circle(CLR_M2 / 2).extrude(FRAME_T))
    # LED逃げ / 底の肉盛り逃げ
    f = f.cut(cq.Workplane("XY").workplane(offset=POCKET_Z).center(LED_X + 2, 0).rect(8.0, 5.6).extrude(FRAME_T))
    f = f.cut(cq.Workplane("XY").workplane(offset=POCKET_Z).center(0, -H / 2 + 2.5).rect(27.2, 9.0).extrude(FRAME_T))
    # カメラ: レンズ穴 + スタンドオフ
    zt = POCKET_Z + FRAME_T
    for dx, dy in CAM_HOLES:
        f = f.union(cq.Workplane("XY").workplane(offset=zt).center(CAM_X + dx, CAM_Y + dy)
                    .circle(2.4).extrude(CAM_STANDOFF))
    for dx, dy in CAM_HOLES:
        f = f.cut(cq.Workplane("XY").workplane(offset=zt + CAM_STANDOFF - 6).center(CAM_X + dx, CAM_Y + dy)
                  .circle(PILOT_M2 / 2).extrude(6))
    f = f.cut(cq.Workplane("XY").workplane(offset=POCKET_Z).center(CAM_X, CAM_Y)
              .circle(LENS_HOLE / 2).extrude(FRAME_T + CAM_STANDOFF))
    return f


# ───────── 3. ハニカム(黒=左/ミラー奥, 灰=右/スモーク奥) ─────────
def make_honeycomb(side):
    w, h = ACR_W - 2 * HC_CLR, ACR_H - 2 * HC_CLR
    half = cq.Workplane("XY").center(side * 50, 0).rect(100 - 0.3, 100).extrude(HC_T)   # 分割 x=0 (すきま0.15)
    plate = slot(w, h).extrude(HC_T).intersect(half)
    inner = (slot(w - 2 * HC_BORDER, h - 2 * HC_BORDER).extrude(HC_T)
             .intersect(cq.Workplane("XY").center(side * 50, 0).rect(100 - 2 * 2.0, 100).extrude(HC_T)))
    pitch = HEX_AF + HEX_WALL
    pts = []
    dx, dy = pitch, pitch * math.sqrt(3) / 2          # 頂点が上を向く六角 (flat側が左右)
    for j in range(-4, 5):
        for i in range(-8, 9):
            x = i * dx + (dx / 2 if j % 2 else 0)
            y = j * dy
            if side * x > -pitch:
                pts.append((x, y))
    # polygon()は頂点が+X方向 → 30°回して頂点を上に
    hexes = (cq.Workplane("XY").pushPoints([(y, -x) for x, y in pts])
             .polygon(6, HEX_AF / math.cos(math.radians(30))).extrude(HC_T)
             .rotate((0, 0, 0), (0, 0, 1), 90))
    cutter = hexes.intersect(inner)
    if side < 0:   # カメラのレンズ穴(まわりにリング)
        cutter = cutter.cut(cq.Workplane("XY").center(CAM_X, CAM_Y).circle(LENS_HOLE / 2 + 2).extrude(HC_T))
        cutter = cutter.union(cq.Workplane("XY").center(CAM_X, CAM_Y).circle(LENS_HOLE / 2).extrude(HC_T))
    return plate.cut(cutter)


# ───────── 4. 裏ぶた ─────────
def make_cover():
    z0 = D - COVER_T
    c = stad(-COVER_OFF - 0.2, z0).extrude(COVER_T)
    for x, y, _, _ in col_positions():
        c = c.cut(cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(CLR_M25 / 2).extrude(COVER_T))
    # USB-C 開口 (XIAOを立てて、コネクタを直接ここに出す)
    c = c.cut(cq.Workplane("XY").workplane(offset=z0).center(USB_X, 0).slot2D(13.5, 8.0, 90).extrude(COVER_T))
    # 通気穴
    for y in (-18, -14, 14, 18):
        for i in range(-8, 9):
            c = c.cut(cq.Workplane("XY").workplane(offset=z0).center(i * 4.0, y).circle(1.0).extrude(COVER_T))
    # XIAO用レール (基板の両縁を溝で挟む。基板中心は USB中心から2.2mm 左)
    px = USB_X - 2.2
    for sy in (-1, 1):
        yc = sy * (XIAO_W / 2 + 0.2 + 1.25 - 0.5)
        post = cq.Workplane("XY").workplane(offset=z0 - 12).center(px, yc).rect(7.0, 3.5).extrude(12)
        groove = (cq.Workplane("XY").workplane(offset=z0 - 12)
                  .center(px, sy * (XIAO_W / 2 + 0.2 - 0.5)).rect(XIAO_T + 0.3, 1.0 + 0.001).extrude(12))
        c = c.union(post).cut(groove)
    # Grove Vision AI V2 用の位置決めコーナー (両面テープ固定)
    gw, gh = GROVE_W + 0.4, GROVE_H + 0.4
    outer = cq.Workplane("XY").workplane(offset=z0 - 2.0).center(GROVE_X, GROVE_Y).rect(gw + 3, gh + 3).extrude(2.0)
    outer = outer.cut(cq.Workplane("XY").workplane(offset=z0 - 2.0).center(GROVE_X, GROVE_Y).rect(gw, gh).extrude(2.0))
    outer = outer.cut(cq.Workplane("XY").workplane(offset=z0 - 2.0).center(GROVE_X, GROVE_Y).rect(gw - 12, gh + 4).extrude(2.0))
    outer = outer.cut(cq.Workplane("XY").workplane(offset=z0 - 2.0).center(GROVE_X, GROVE_Y).rect(gw + 4, gh - 12).extrude(2.0))
    # 通気穴を塞がないよう穴を再度抜く
    c = c.union(outer)
    for y in (-18, -14, 14, 18):
        for i in range(-8, 9):
            c = c.cut(cq.Workplane("XY").workplane(offset=z0 - 2).center(i * 4.0, y).circle(1.0).extrude(2))
    return c


# ───────── 5. 首 + 円盤の足 (ワールド座標: Z上, 前面は+Y) ─────────
def to_world(obj):
    th = math.radians(90 + TILT)
    py, pz = -H / 2, D / 2
    y2 = py * math.cos(th) - pz * math.sin(th)
    z2 = py * math.sin(th) + pz * math.cos(th)
    return obj.rotate((0, 0, 0), (1, 0, 0), 90 + TILT).translate((0, -y2, -z2 + FOOT_T + NECK_H))


def to_local(obj):
    th = math.radians(90 + TILT)
    py, pz = -H / 2, D / 2
    y2 = py * math.cos(th) - pz * math.sin(th)
    z2 = py * math.sin(th) + pz * math.cos(th)
    return obj.translate((0, y2, z2 - FOOT_T - NECK_H)).rotate((0, 0, 0), (1, 0, 0), -(90 + TILT))


def make_stand(body):
    body_w = to_world(body)
    above = to_world(cq.Workplane("XY").box(300, 100, 300, centered=(True, False, True))
                     .translate((0, -H / 2, 0)))                    # 本体底面より上の半空間
    neck = slot(NECK_W, NECK_D, FOOT_T).extrude(NECK_H + 6).cut(above)
    foot = slot(FOOT_W, FOOT_D).extrude(FOOT_T).translate((0, -3.0, 0))
    foot = foot.faces(">Z").edges().fillet(1.5)
    for sx in (-1, 1):
        x = sx * STAND_SCREW_X
        thru = cq.Workplane("XY").center(x, 0).circle(CLR_M25 / 2).extrude(FOOT_T + NECK_H + 6)
        foot = foot.cut(thru)
        neck = neck.cut(thru)
        csk = cq.Workplane("XY").center(x, 0).circle(2.7).extrude(1.45, taper=45)   # M2.5皿 (φ5.4→)
        foot = foot.cut(csk)
        pilot = cq.Workplane("XY").workplane(offset=FOOT_T + NECK_H - 3).center(x, 0).circle(PILOT_M25 / 2).extrude(10.5)
        body_w = body_w.cut(pilot)
    return to_local(body_w), body_w, neck, foot


# ───────── アクリル発注データ ─────────
def stadium_path(x0, x1, h, y=0.0):
    r = h / 2
    return (f"M{x0 + r:.3f},{y - r:.3f} L{x1 - r:.3f},{y - r:.3f} A{r:.3f},{r:.3f} 0 0 1 {x1 - r:.3f},{y + r:.3f} "
            f"L{x0 + r:.3f},{y + r:.3f} A{r:.3f},{r:.3f} 0 0 1 {x0 + r:.3f},{y - r:.3f} Z")


def dxf_stadium(msp, x0, x1, h, layer, y=0.0):
    r = h / 2
    msp.add_line((x0 + r, y - r), (x1 - r, y - r), dxfattribs={"layer": layer})
    msp.add_line((x0 + r, y + r), (x1 - r, y + r), dxfattribs={"layer": layer})
    msp.add_arc((x1 - r, y), r, -90, 90, dxfattribs={"layer": layer})
    msp.add_arc((x0 + r, y), r, 90, 270, dxfattribs={"layer": layer})


def make_acrylic_files():
    d = os.path.join(OUT, "acrylic")
    os.makedirs(d, exist_ok=True)
    aw, ah = ACR_W, ACR_H
    # --- DXF (カットのみ / 1:1 mm) ---
    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.MM
    doc.header["$MEASUREMENT"] = 1
    msp = doc.modelspace()
    doc.layers.add("CUT", color=1)
    dxf_stadium(msp, -aw / 2, aw / 2, ah, "CUT")
    doc.saveas(os.path.join(d, "MADO_acrylic_cut.dxf"))
    # --- DXF (カット + 印刷範囲 + ミラーフィルム型) ---
    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.MM
    doc.header["$MEASUREMENT"] = 1
    msp = doc.modelspace()
    doc.layers.add("CUT", color=1)
    doc.layers.add("PRINT_SMOKE_OPENING", color=5)
    doc.layers.add("MIRROR_FILM_TEMPLATE", color=3)
    dxf_stadium(msp, -aw / 2, aw / 2, ah, "CUT")
    dxf_stadium(msp, MIR_X0, MIR_X1, MIR_H, "PRINT_SMOKE_OPENING")
    m = MIR_FILM_MARGIN
    dxf_stadium(msp, MIR_X0 - m, MIR_X1 + m, MIR_H + 2 * m, "MIRROR_FILM_TEMPLATE", y=-60)
    doc.saveas(os.path.join(d, "MADO_acrylic_cut_and_print_layout.dxf"))
    # --- SVG / PDF (印刷入稿用。表から見た図) ---
    pad = 10
    vw, vh = aw + 2 * pad, ah + 2 * pad
    outline = stadium_path(-aw / 2, aw / 2, ah)
    opening = stadium_path(MIR_X0, MIR_X1, MIR_H)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{vw}mm" height="{vh}mm" viewBox="{-vw / 2} {-vh / 2} {vw} {vh}">
<!-- MADO M3 no-display : front view, 1:1 mm. Print goes on the BACK face (mirror when printing). -->
<g id="PRINT_SMOKE"><path d="{outline} {opening}" fill="#000000" fill-opacity="0.80" fill-rule="evenodd"/></g>
<g id="CUT"><path d="{outline}" fill="none" stroke="#ff0000" stroke-width="0.1"/></g>
</svg>
'''
    p = os.path.join(d, "MADO_acrylic_print_front_view.svg")
    open(p, "w").write(svg)
    import cairosvg
    cairosvg.svg2pdf(bytestring=svg.encode(), write_to=os.path.join(d, "MADO_acrylic_print_front_view.pdf"))
    # 裏刷り用(左右反転済み)
    svg_m = svg.replace('<g id="PRINT_SMOKE">', '<g id="PRINT_SMOKE" transform="scale(-1,1)">').replace(
        "front view, 1:1 mm. Print goes on the BACK face (mirror when printing).",
        "ALREADY MIRRORED for printing on the back face, 1:1 mm.")
    open(os.path.join(d, "MADO_acrylic_print_mirrored_for_back.svg"), "w").write(svg_m)
    cairosvg.svg2pdf(bytestring=svg_m.encode(), write_to=os.path.join(d, "MADO_acrylic_print_mirrored_for_back.pdf"))
    # ミラーフィルム型紙
    fw, fh = (MIR_X1 - MIR_X0) + 2 * m, MIR_H + 2 * m
    svg_f = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{fw + 20}mm" height="{fh + 20}mm" viewBox="{-fw / 2 - 10} {-fh / 2 - 10} {fw + 20} {fh + 20}">
<path d="{stadium_path(-fw / 2, fw / 2, fh)}" fill="none" stroke="#000" stroke-width="0.1"/></svg>
'''
    open(os.path.join(d, "MADO_mirror_film_template.svg"), "w").write(svg_f)
    cairosvg.svg2pdf(bytestring=svg_f.encode(), write_to=os.path.join(d, "MADO_mirror_film_template.pdf"))


def export(obj, name, step_only=False):
    os.makedirs(os.path.join(OUT, "print"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "step"), exist_ok=True)
    cq.exporters.export(obj, os.path.join(OUT, "step", name + ".step"))
    if not step_only:
        cq.exporters.export(obj, os.path.join(OUT, "print", name + ".stl"), tolerance=0.02, angularTolerance=0.1)
    bb = obj.val().BoundingBox()
    print(f"{name:34s} {bb.xlen:7.2f} x {bb.ylen:6.2f} x {bb.zlen:6.2f}  vol={obj.val().Volume() / 1000:6.1f} cm3"
          f"  solids={obj.solids().size()}")


def main():
    body0 = make_body()
    body, body_w, neck, foot = make_stand(body0)
    frame = make_frame()
    hc_black = make_honeycomb(-1)
    hc_grey = make_honeycomb(+1)
    cover = make_cover()
    acrylic = slot(ACR_W, ACR_H, LIP_T).extrude(ACR_T)
    # 「正面から見て右が+X」で作図したので、ここで鏡像にして実物の向きにする
    body, body_w, neck, foot, frame, hc_black, hc_grey, cover = [
        o.mirror("YZ") for o in (body, body_w, neck, foot, frame, hc_black, hc_grey, cover)]

    # 印刷向きに置き直して書き出し (すべてサポート無しで刷れる向き)
    export(body, "MADO_P01_capsule_body_white")                                   # 前面が下
    export(frame.translate((0, 0, -POCKET_Z)), "MADO_P02_face_frame_black")       # 平面が下
    export(hc_black, "MADO_P03_honeycomb_left_black")
    export(hc_grey, "MADO_P04_honeycomb_right_lightgrey")
    export(cover.rotate((0, 0, 0), (0, 1, 0), 180).translate((0, 0, D)), "MADO_P05_back_cover_darkgrey")  # 外面が下
    export(neck.translate((0, 0, -FOOT_T)), "MADO_P06_neck_black")
    export(foot, "MADO_P07_foot_black")
    export(acrylic.translate((0, 0, -LIP_T)), "MADO_A01_acrylic_3mm_reference", step_only=True)

    # 組立確認用
    asm = cq.Assembly()
    asm.add(body_w, name="body", color=cq.Color(0.95, 0.95, 0.93))
    for nm, o, col in (("frame", frame, (0.1, 0.1, 0.1)), ("hc_black", hc_black.translate((0, 0, LIP_T + ACR_T + STACK_SLACK)), (0.05, 0.05, 0.05)),
                       ("hc_grey", hc_grey.translate((0, 0, LIP_T + ACR_T + STACK_SLACK)), (0.75, 0.75, 0.75)),
                       ("cover", cover, (0.3, 0.3, 0.32)), ("acrylic", acrylic, (0.2, 0.2, 0.25))):
        asm.add(to_world(o), name=nm, color=cq.Color(*col))
    asm.add(neck, name="neck", color=cq.Color(0.15, 0.15, 0.15))
    asm.add(foot, name="foot", color=cq.Color(0.15, 0.15, 0.15))
    asm.save(os.path.join(OUT, "step", "MADO_assembly.step"))

    # 干渉チェック
    parts = {"body": body, "frame": frame, "hc_black": hc_black.translate((0, 0, LIP_T + ACR_T + STACK_SLACK)),
             "hc_grey": hc_grey.translate((0, 0, LIP_T + ACR_T + STACK_SLACK)), "cover": cover, "acrylic": acrylic,
             "neck": to_local(neck), "foot": to_local(foot)}
    names = list(parts)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            v = parts[names[i]].intersect(parts[names[j]]).val().Volume()
            if v > 0.01:
                print(f"  !! interference {names[i]} x {names[j]}: {v:.2f} mm3")
    print(f"CAM_STANDOFF = {CAM_STANDOFF:.1f} mm (CAM_LENS_H={CAM_LENS_H})")
    make_acrylic_files()


if __name__ == "__main__":
    main()
