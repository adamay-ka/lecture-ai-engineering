"""MADO M3 (長円ミラー) ディスプレイ無し版 v4 — 細縁・横長 / 外装2分割・一体 の両案

    python build.py   →  v4/common, v4/skin_split, v4/skin_onepiece, v4/acrylic

作図座標(ローカル): X=横幅(正面から見て右が+), Y=高さ(-Yが底), Z=奥行き(Z=0が前面, Z=D が背面)
※ 左手系になるので、最後に全部品を X 反転して実物の向きにしている。
構成: 外装(白, ねじ受け柱つき) / シャーシ(黒, 前リングと裏ぶたで挟む) / 裏ぶた。
アクリルは前から入れてハニカムの枠に両面テープで貼る。
"""
import math
import os

import cadquery as cq
import ezdxf

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "v4")

# ───────── パラメータ [mm] ─────────
W, H, D = 110.0, 48.0, 40.0      # 外形 (v4: 幅 130→110, 高さ 48)
WALL = 2.4
BEZEL = 6.0                       # 見える縁の幅
BACK_R = 8.0                      # 背面の丸み
FRONT_CH = 1.0
ACR_T, ACR_CLR, ACR_RECESS = 3.0, 0.15, 0.6
ACR_W, ACR_H = W - 2 * BEZEL - 2 * ACR_CLR, H - 2 * BEZEL - 2 * ACR_CLR      # 117.7 x 51.7
HC_T = 5.0                        # 立体ハニカムの厚み
RING_T = ACR_RECESS + ACR_T + 0.1 + HC_T          # 前リングの厚み = シャーシの当たり面 (5.7)
FRAME_T = 2.0
COVER_T, COVER_OFF = 3.0, 6.5
COL_OFF, COL_D, COL_Z0 = 9.7, 5.2, RING_T + 3.3            # ふた用の柱 (壁から45°で生やす)
PILOT_M25, PILOT_M2, CLR_M25 = 2.1, 1.6, 2.9
ZS = D - BACK_R - 2.0                             # 外装の分割位置 (丸みの2mm手前)
LED_X = W / 2 - 3.6

# 透明→黒のつなぎ目: 六角の網点 (黒地に透明の六角の抜き。右へ行くほど小さくなる)
# 抜きはすべて閉じた六角。透明部の右端も六角の辺に沿ったギザギザで終わる。
CLEAR_BORDER = 2.5                 # 透明部のまわりに残す黒枠
TR_ROWS = 7                        # 中心から上下それぞれの段数 (最上段の頂点が黒枠にちょうど接する)
TR_PITCH = (ACR_H / 2 - CLEAR_BORDER) / (TR_ROWS * math.sqrt(3) / 2 + 1 / math.sqrt(3))
TR_X0 = round(-8.0 / TR_PITCH) * TR_PITCH      # ここまで全面透明 (網点の格子に合わせる)
TR_X1 = TR_X0 + 16.0               # ここで真っ黒
TR_MIN, TR_MAX = 0.15, 0.74        # 抜きの最小・最大比率 (黒線の最小幅 約0.3mm)
CAM_X, CAM_Y = -24.0, 0.0          # レンズ中心 (左の柱を避けて透明部の中央よりやや右)
LENS_HOLE = 15.0
CAM_LENS_H = 14.0     # ★基板表面→レンズ先端。実物を測って合わせる
CAM_STANDOFF = max(2.0, (ACR_RECESS + ACR_T + 0.6) + CAM_LENS_H - (RING_T + FRAME_T))
CAM_HOLES = [(-10.5, 0.0), (10.5, 0.0), (-10.5, 12.5), (10.5, 12.5)]
POSTS = [(-44.5, 0.0), (44.5, 0.0), (-2.0, 15.2), (-2.0, -15.2), (14.0, 15.2), (14.0, -15.2)]   # シャーシ→裏ぶたの突っ張り柱
POST_R = 2.0

HEX_AF, HEX_WALL, HC_BORDER, HC_CLR = 7.0, 1.2, 2.5, 0.1
HC_POCKET, HC_TAPER = 4.0, 20.0     # 六角のくぼみの深さ / 壁の傾き。表と裏から互い違いに彫り、重なった所だけ貫通する
XIAO_W, XIAO_T = 17.8, 1.2
USB_X = W / 2 - 21.0
GROVE_W, GROVE_H, GROVE_X, GROVE_Y = 35.0, 25.0, 6.5, 0.0
TILT = 10.0
FOOT_W, FOOT_D, FOOT_T = 66.0, 44.0, 4.0
NECK_W, NECK_D, NECK_H = 34.0, 22.0, 6.5
STAND_SCREW_X = 8.0
PAD_T = 4.0


def slot(w, h, z=0.0):
    return cq.Workplane("XY").workplane(offset=z).slot2D(w, h)


def stad(off, z=0.0):
    return slot(W + 2 * off, H + 2 * off, z)


def col_positions():
    r = H / 2 - COL_OFF
    cx = (W - H) / 2
    k = math.sqrt(0.5)
    return [(sx * (cx + r * k), sy * r * k, math.degrees(math.atan2(sy, sx))) for sx in (-1, 1) for sy in (-1, 1)]


def outer_solid():
    b = stad(0).extrude(D)
    b = b.faces("<Z").edges().chamfer(FRONT_CH)
    return b.faces(">Z").edges().fillet(BACK_R)


# ───────── 外装 (一体の形。分割版はこれを ZS で切る) ─────────
def make_skin():
    b = outer_solid()
    b = b.cut(stad(-BEZEL).extrude(RING_T))
    b = b.cut(stad(-BEZEL + 0.6).extrude(0.6, taper=45))
    z1 = D - COVER_T - (COVER_OFF - WALL)
    b = b.cut(stad(-WALL, RING_T).extrude(z1 - RING_T))
    b = b.cut(stad(-WALL, z1).extrude(COVER_OFF - WALL, taper=45))
    b = b.cut(stad(-COVER_OFF, D - COVER_T - 0.01).extrude(COVER_T + 0.01))
    xw = COL_OFF - WALL                                     # 柱中心→内壁
    for x, y, ang in col_positions():
        h = D - COVER_T - COL_Z0
        col = cq.Workplane("XY").workplane(offset=COL_Z0).circle(COL_D / 2).extrude(h)
        rib = cq.Workplane("XY").workplane(offset=COL_Z0).center((xw + 1.2) / 2, 0).rect(xw + 1.2, 2.6).extrude(h)
        wedge = (cq.Workplane("XZ").polyline([(-3, COL_Z0 - 1), (xw + 1, COL_Z0 - 1), (-3, COL_Z0 + xw + 3)])
                 .close().extrude(4, both=True))            # 下側を45°に落としてサポート不要に
        part = col.union(rib).cut(wedge).rotate((0, 0, 0), (0, 0, 1), ang).translate((x, y, 0))
        b = b.union(part)
        b = b.cut(cq.Workplane("XY").workplane(offset=D - COVER_T - 12).center(x, y)
                  .circle(PILOT_M25 / 2).extrude(12))
    b = b.intersect(outer_solid())
    # 撮影ランプ φ2.2 (裏から φ3 LED)
    b = b.cut(cq.Workplane("XY").center(LED_X, 0).circle(1.1).extrude(RING_T))
    b = b.cut(cq.Workplane("XY").workplane(offset=1.6).center(LED_X, 0).circle(1.6).extrude(RING_T))
    b = b.cut(cq.Workplane("XY").workplane(offset=RING_T).center(LED_X, 0).circle(2.1).extrude(7))
    pad = (cq.Workplane("XY").workplane(offset=RING_T)
           .center(0, -H / 2 + WALL + PAD_T / 2 - 0.05).rect(26.0, PAD_T + 0.1).extrude(28 - RING_T))
    return b.union(pad)


def split_skin(skin):
    big = lambda z0, z1: cq.Workplane("XY").workplane(offset=z0).rect(400, 400).extrude(z1 - z0)
    cav = stad(-WALL, ZS - 1).extrude(6)

    def lap(off, dz):   # 内側の舌 (上を45°に落とす)
        s = stad(off, ZS).extrude(1.0 + dz)
        s = s.union(stad(off, ZS + 1.0 + dz).extrude(1.2, taper=45))
        return s.cut(cav)
    front = skin.intersect(big(-1, ZS)).union(lap(-1.2, 0))
    front = front.cut(stad(0, ZS - 0.3).extrude(0.3).cut(stad(-0.4, ZS - 0.3).extrude(0.3)))   # 見せ溝
    rear = skin.intersect(big(ZS, D + 1)).cut(lap(-1.05, 0.15))
    return front, rear


# ───────── シャーシ(黒) ─────────
def make_chassis():
    z0 = RING_T
    f = stad(-WALL - 0.3, z0).extrude(FRAME_T)
    xw = COL_OFF - WALL
    for x, y, ang in col_positions():
        cut = cq.Workplane("XY").workplane(offset=z0).circle(COL_D / 2 + 0.4).extrude(FRAME_T)
        ribc = cq.Workplane("XY").workplane(offset=z0).center(xw / 2 + 1, 0).rect(xw + 2, 3.6).extrude(FRAME_T)
        f = f.cut(cut.union(ribc).rotate((0, 0, 0), (0, 0, 1), ang).translate((x, y, 0)))
    f = f.cut(cq.Workplane("XY").workplane(offset=z0).center(LED_X + 2, 0).rect(8.8, 5.0).extrude(FRAME_T))
    f = f.cut(cq.Workplane("XY").workplane(offset=z0).center(0, -H / 2 + 2.5).rect(27.2, 9.0).extrude(FRAME_T))
    zt = z0 + FRAME_T
    for dx, dy in CAM_HOLES:
        f = f.union(cq.Workplane("XY").workplane(offset=zt).center(CAM_X + dx, CAM_Y + dy).circle(2.4).extrude(CAM_STANDOFF))
    for dx, dy in CAM_HOLES:
        f = f.cut(cq.Workplane("XY").workplane(offset=zt + CAM_STANDOFF - 6).center(CAM_X + dx, CAM_Y + dy)
                  .circle(PILOT_M2 / 2).extrude(6))
    f = f.cut(cq.Workplane("XY").workplane(offset=z0).center(CAM_X, CAM_Y).circle(LENS_HOLE / 2).extrude(FRAME_T + CAM_STANDOFF))
    for x, y in POSTS:                                       # 裏ぶたに当たる突っ張り柱 (根元は円すい)
        f = f.union(cq.Workplane("XY").workplane(offset=zt).center(x, y).circle(POST_R).extrude(D - COVER_T - zt))
        f = f.union(cq.Workplane("XY").workplane(offset=zt).center(x, y).circle(POST_R + 0.3).extrude(0.3, taper=45))
    return f


def make_honeycomb(side):
    """立体ハニカム: 表から六角すい台のくぼみ、裏から半ピッチずらした同じくぼみ。
    2つが重なった所だけが貫通し、1つのセルの奥に3つのひし形の穴が見える。"""
    w, h = ACR_W - 2 * HC_CLR, ACR_H - 2 * HC_CLR
    half = cq.Workplane("XY").center(side * 50, 0).rect(100 - 0.3, 100).extrude(HC_T)
    plate = slot(w, h).extrude(HC_T).intersect(half)
    inner = (slot(w - 2 * HC_BORDER, h - 2 * HC_BORDER).extrude(HC_T)
             .intersect(cq.Workplane("XY").center(side * 50, 0).rect(100 - 2 * 2.0, 100).extrude(HC_T)))
    pitch = HEX_AF + HEX_WALL
    dx, dy = pitch, pitch * math.sqrt(3) / 2

    def pockets(oy):
        pts = []
        for j in range(-6, 7):
            for i in range(-9, 10):
                x = i * dx + (dx / 2 if j % 2 else 0)
                if side * x > -pitch:
                    pts.append((x, j * dy + oy))
        return (cq.Workplane("XY").pushPoints([(y, -x) for x, y in pts])
                .polygon(6, HEX_AF / math.cos(math.radians(30))).extrude(HC_POCKET, taper=HC_TAPER)
                .rotate((0, 0, 0), (0, 0, 1), 90))
    front = pockets(0.0)
    back = pockets(pitch / math.sqrt(3)).mirror("XY").translate((0, 0, HC_T))
    cutter = front.union(back).intersect(inner)
    if side < 0:
        cutter = cutter.cut(cq.Workplane("XY").center(CAM_X, CAM_Y).circle(LENS_HOLE / 2 + 2).extrude(HC_T))
        cutter = cutter.union(cq.Workplane("XY").center(CAM_X, CAM_Y).circle(LENS_HOLE / 2).extrude(HC_T))
    return plate.cut(cutter)


def make_cover():
    z0 = D - COVER_T
    c = stad(-COVER_OFF - 0.2, z0).extrude(COVER_T)
    for x, y, _ in col_positions():
        c = c.cut(cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(CLR_M25 / 2).extrude(COVER_T))
    c = c.cut(cq.Workplane("XY").workplane(offset=z0).center(USB_X, 0).slot2D(13.5, 8.0, 90).extrude(COVER_T))
    vy = H / 2 - COVER_OFF - 4.0
    vents = [(i * 4.0, sy * y) for y in (vy, vy - 3.5) for sy in (-1, 1) for i in range(-6, 7)]
    px = USB_X - 2.2
    for sy in (-1, 1):
        post = cq.Workplane("XY").workplane(offset=z0 - 12).center(px, sy * (XIAO_W / 2 + 0.95)).rect(7.0, 3.5).extrude(12)
        groove = (cq.Workplane("XY").workplane(offset=z0 - 12)
                  .center(px, sy * (XIAO_W / 2 - 0.3)).rect(XIAO_T + 0.3, 1.001).extrude(12))
        c = c.union(post).cut(groove)
    gw, gh = GROVE_W + 0.4, GROVE_H + 0.4
    wp = lambda a, b: cq.Workplane("XY").workplane(offset=z0 - 2.0).center(GROVE_X, GROVE_Y).rect(a, b).extrude(2.0)
    c = c.union(wp(gw + 3, gh + 3).cut(wp(gw, gh)).cut(wp(gw - 12, gh + 4)).cut(wp(gw + 4, gh - 12)))
    c = c.cut(cq.Workplane("XY").workplane(offset=z0 - 2).pushPoints(vents).circle(1.0).extrude(COVER_T + 2))
    return c


def _tw():
    th = math.radians(90 + TILT)
    py, pz = -H / 2, D / 2
    return py * math.cos(th) - pz * math.sin(th), py * math.sin(th) + pz * math.cos(th)


def to_world(obj):
    y2, z2 = _tw()
    return obj.rotate((0, 0, 0), (1, 0, 0), 90 + TILT).translate((0, -y2, -z2 + FOOT_T + NECK_H))


def to_local(obj):
    y2, z2 = _tw()
    return obj.translate((0, y2, z2 - FOOT_T - NECK_H)).rotate((0, 0, 0), (1, 0, 0), -(90 + TILT))


def make_stand(body):
    body_w = to_world(body)
    above = to_world(cq.Workplane("XY").box(300, 100, 300, centered=(True, False, True)).translate((0, -H / 2, 0)))
    neck = slot(NECK_W, NECK_D, FOOT_T).extrude(NECK_H + 6).cut(above)
    foot = slot(FOOT_W, FOOT_D).extrude(FOOT_T).translate((0, -3.0, 0))
    foot = foot.faces(">Z").edges().fillet(1.5)
    for sx in (-1, 1):
        x = sx * STAND_SCREW_X
        thru = cq.Workplane("XY").center(x, 0).circle(CLR_M25 / 2).extrude(FOOT_T + NECK_H + 6)
        foot = foot.cut(thru).cut(cq.Workplane("XY").center(x, 0).circle(2.7).extrude(1.45, taper=45))
        neck = neck.cut(thru)
        body_w = body_w.cut(cq.Workplane("XY").workplane(offset=FOOT_T + NECK_H - 3).center(x, 0)
                            .circle(PILOT_M25 / 2).extrude(10.5))
    return to_local(body_w), neck, foot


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


def clear_hexes():
    """六角の抜き [(x, y, 対辺寸法, 全面透明部につながるか)]。頂点が上を向く六角。"""
    out = []
    p = TR_PITCH
    dy = p * math.sqrt(3) / 2
    for j in range(-TR_ROWS, TR_ROWS + 1):
        off = -p / 2 if j % 2 else 0.0
        out.append((TR_X0 + off, j * dy, p + 0.004, True))          # 透明部の右端になる列 (実寸の六角)
        for i in range(1, 40):
            x = TR_X0 + off + i * p
            sc = min(TR_MAX, (TR_X1 - x) / (TR_X1 - TR_X0))
            if sc >= TR_MIN:
                out.append((x, j * dy, p * sc, False))
    return out


def print_shapes():
    """(アクリル外形, 透明部, 黒印刷部) を shapely で返す。表から見た図, Y上向き。"""
    from shapely.geometry import LineString, Polygon, box
    from shapely.ops import unary_union

    def st(inset):
        r = ACR_H / 2 - inset
        cx = ACR_W / 2 - ACR_H / 2
        return LineString([(-cx, 0), (cx, 0)]).buffer(r, quad_segs=64)
    hexes = []
    for x, y, af, _ in clear_hexes():
        rr = af / math.sqrt(3)
        hexes.append(Polygon([(x + rr * math.cos(math.radians(30 + 60 * k)),
                               y + rr * math.sin(math.radians(30 + 60 * k))) for k in range(6)]))
    clear = unary_union([box(-ACR_W, -ACR_H, TR_X0 - TR_PITCH / 2 + 0.002, ACR_H)] + hexes).intersection(st(CLEAR_BORDER))
    outline = st(0)
    return outline, clear, outline.difference(clear)


def _svg_path(geom):
    polys = getattr(geom, "geoms", [geom])
    d = []
    for p in polys:
        for ring in [p.exterior] + list(p.interiors):
            pts = list(ring.coords)
            d.append("M" + " L".join(f"{x:.3f},{-y:.3f}" for x, y in pts[:-1]) + " Z")
    return " ".join(d)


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
    doc.layers.add("PRINT_BLACK_OPENING", color=5)
    dxf_stadium(msp, -aw / 2, aw / 2, ah, "CUT")
    _, clear, black = print_shapes()
    for p in getattr(clear, "geoms", [clear]):
        for ring in [p.exterior] + list(p.interiors):
            msp.add_lwpolyline(list(ring.coords)[:-1], close=True, dxfattribs={"layer": "PRINT_BLACK_OPENING"})
    doc.saveas(os.path.join(d, "MADO_acrylic_cut_and_print_layout.dxf"))
    # --- SVG / PDF (印刷入稿用。表から見た図) ---
    pad = 10
    vw, vh = aw + 2 * pad, ah + 2 * pad
    outline = stadium_path(-aw / 2, aw / 2, ah)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{vw}mm" height="{vh}mm" viewBox="{-vw / 2} {-vh / 2} {vw} {vh}">
<!-- MADO M3 no-display : front view, 1:1 mm. Print goes on the BACK face (mirror when printing). -->
<g id="PRINT_BLACK"><path d="{_svg_path(black)}" fill="#000000" fill-rule="evenodd"/></g>
<g id="CUT"><path d="{outline}" fill="none" stroke="#ff0000" stroke-width="0.1"/></g>
</svg>
'''
    p = os.path.join(d, "MADO_acrylic_print_front_view.svg")
    open(p, "w").write(svg)
    import cairosvg
    cairosvg.svg2pdf(bytestring=svg.encode(), write_to=os.path.join(d, "MADO_acrylic_print_front_view.pdf"))
    # 裏刷り用(左右反転済み)
    svg_m = svg.replace('<g id="PRINT_BLACK">', '<g id="PRINT_BLACK" transform="scale(-1,1)">').replace(
        "front view, 1:1 mm. Print goes on the BACK face (mirror when printing).",
        "ALREADY MIRRORED for printing on the back face, 1:1 mm.")
    open(os.path.join(d, "MADO_acrylic_print_mirrored_for_back.svg"), "w").write(svg_m)
    cairosvg.svg2pdf(bytestring=svg_m.encode(), write_to=os.path.join(d, "MADO_acrylic_print_mirrored_for_back.pdf"))


def build_all():
    """全部品を『実物の向き(X反転済み)・組立位置(ローカル座標)』で返す。neck/foot はワールド座標。"""
    skin, neck, foot = make_stand(make_skin())
    front, rear = split_skin(skin)
    zh = ACR_RECESS + ACR_T + 0.1
    p = {"skin_onepiece": skin, "skin_front": front, "skin_rear": rear, "chassis": make_chassis(),
         "hc_black": make_honeycomb(-1).translate((0, 0, zh)), "hc_grey": make_honeycomb(1).translate((0, 0, zh)),
         "cover": make_cover(), "acrylic": slot(ACR_W, ACR_H, ACR_RECESS).extrude(ACR_T)}
    p = {k: v.mirror("YZ") for k, v in p.items()}
    p["neck"], p["foot"] = neck, foot
    return p


def export(obj, sub, name, stl=True):
    d = os.path.join(OUT, sub)
    os.makedirs(d, exist_ok=True)
    cq.exporters.export(obj, os.path.join(d, name + ".step"))
    if stl:
        cq.exporters.export(obj, os.path.join(d, name + ".stl"), tolerance=0.02, angularTolerance=0.1)
    bb = obj.val().BoundingBox()
    print(f"{sub + '/' + name:48s} {bb.xlen:7.2f} x {bb.ylen:6.2f} x {bb.zlen:6.2f}  vol={obj.val().Volume() / 1000:6.1f} cm3"
          f"  solids={obj.solids().size()}")


def main():
    p = build_all()
    zh = ACR_RECESS + ACR_T + 0.1
    flip = lambda o, z: o.rotate((0, 0, 0), (0, 1, 0), 180).translate((0, 0, z))
    # 印刷向きに置き直して書き出し (すべてサポート無し)
    export(p["skin_onepiece"], "skin_onepiece", "MADO_S10_skin_onepiece_white")            # 前面が下
    export(p["skin_front"], "skin_split", "MADO_S11_skin_front_white")                     # 前面が下
    export(p["skin_rear"].translate((0, 0, -ZS)), "skin_split", "MADO_S12_skin_rear_white")  # 割り面が下
    export(p["chassis"].translate((0, 0, -RING_T)), "common", "MADO_P02_chassis_black")
    export(p["hc_black"].translate((0, 0, -zh)), "common", "MADO_P03_honeycomb_left_black")
    export(p["hc_grey"].translate((0, 0, -zh)), "common", "MADO_P04_honeycomb_right_black")
    export(flip(p["cover"], D), "common", "MADO_P05_back_cover_darkgrey")                  # 外面が下
    export(p["neck"].translate((0, 0, -FOOT_T)), "common", "MADO_P06_neck_black")
    export(p["foot"], "common", "MADO_P07_foot_black")
    export(p["acrylic"].translate((0, 0, -ACR_RECESS)), "acrylic", "MADO_A01_acrylic_3mm_reference", stl=False)
    # 干渉チェック
    loc = dict(p)
    loc["neck"], loc["foot"] = to_local(p["neck"]), to_local(p["foot"])
    for variant in (["skin_onepiece"], ["skin_front", "skin_rear"]):
        names = variant + ["chassis", "hc_black", "hc_grey", "cover", "acrylic", "neck", "foot"]
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                v = loc[names[i]].intersect(loc[names[j]]).val().Volume()
                if v > 0.01:
                    print(f"  !! interference {names[i]} x {names[j]}: {v:.2f} mm3")
    print(f"acrylic {ACR_W:.1f} x {ACR_H:.1f}  clear to x {TR_X0:.2f}, black from x {TR_X1:.2f}, pitch {TR_PITCH:.3f}  "
          f"CAM_STANDOFF {CAM_STANDOFF:.1f}  ZS {ZS}")
    make_acrylic_files()


if __name__ == "__main__":
    main()
