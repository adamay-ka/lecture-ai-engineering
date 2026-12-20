"""MADO M3 (長円ミラー) ディスプレイ無し版 v6 — アクリル裏入れ / シャーシは低い板1枚

    python build.py   →  v8/print, v8/acrylic

作図座標(ローカル): X=横幅(正面から見て右が+), Y=高さ(-Yが底), Z=奥行き(Z=0が前面, Z=D が背面)
※ 左手系になるので、最後に全部品を X 反転して実物の向きにしている。
構成: 外装前(白, 前の縁つき, 浅い) / 外装後(白, ねじ柱・スタンド受け・留め耳つき) / シャーシ(黒, 低い板) / 裏ぶた。
外装後は内側の耳4か所を M2.5 でシャーシに留め、裏ぶたは外装後の柱に M2.5 で留める。
アクリル→ハニカム→シャーシの順に裏から入れ、シャーシを M2 ねじ6本で外装前に留める。テープ不要。
"""
import math
import os

import cadquery as cq
import ezdxf

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "v8")

# ───────── パラメータ [mm] ─────────
W, H, D = 88.0, 34.0, 38.0       # 外形 (v8: 高さ 40→34。Grove を寝かせる。幅は 84→88)
WALL = 2.4
BEZEL = 6.0                       # 見える縁の幅
BACK_R = 6.0                      # 背面の丸み
FRONT_CH = 1.0
ACR_T = float(os.environ.get("MADO_ACR_T", "3.0"))   # 前面の板厚。2層アクリル(1.6mm)版は MADO_ACR_T=1.6 python build.py
VARIANT = abs(ACR_T - 3.0) > 1e-6
PRINT_DIR = f"print_front_{ACR_T:g}mm" if VARIANT else "print"
ACR_CLR, ACR_RECESS = 0.15, 1.4      # ACR_RECESS = 前の縁(リップ)の厚み
LIP = 1.2                         # 縁がアクリルにかぶる幅 (ポケットは窓より片側 LIP 大きい)
ACR_W, ACR_H = W - 2 * (BEZEL - LIP) - 2 * ACR_CLR, H - 2 * (BEZEL - LIP) - 2 * ACR_CLR
SCR_IN, LOBE_R, NOTCH_R = 4.1, 1.3, 1.5          # シャーシ留め M2: 外面からの距離 / ねじ受けのこぶ / アクリルの切り欠き
HC_T = 5.0                        # 立体ハニカムの厚み
RING_T = ACR_RECESS + ACR_T + 0.1 + HC_T          # 前リングの厚み = シャーシの当たり面 (5.7)
FRAME_T = 2.0
COVER_T, COVER_OFF = 3.0, 5.0
COL_OFF, COL_D, COL_Z0 = 9.7, 5.2, RING_T + 3.3            # ふた用の柱 (壁から45°で生やす)
PILOT_M25, PILOT_M2, CLR_M25 = 2.1, 1.6, 2.9
ZS = 16.0                                         # 外装の分割位置 (前から16mm。背の高い物は全部 外装後 側に付ける)
LUG_ANG = 40.0                                    # 外装後→シャーシの留め耳: 両端の丸みの中、水平から±40°に計4か所
LUG_IN, LUG_W, LUG_T = 7.5, 5.2, 2.5              # ねじ中心の外面からの距離 / 耳の幅 / 厚み
LED_X = W / 2 - 3.2

# 透明→黒のつなぎ目: 六角の網点 (黒地に透明の六角の抜き。右へ行くほど小さくなる)
# 抜きはすべて閉じた六角。透明部の右端も六角の辺に沿ったギザギザで終わる。
CLEAR_BORDER = 2.5 + LIP                 # 透明部のまわりに残す黒枠
TR_ROWS = 4                        # 中心から上下それぞれの段数 (最上段の頂点が黒枠にちょうど接する)
TR_PITCH = (ACR_H / 2 - CLEAR_BORDER) / (TR_ROWS * math.sqrt(3) / 2 + 1 / math.sqrt(3))
TR_X0 = round(0.0 / TR_PITCH) * TR_PITCH      # ここまで全面透明 (網点の格子に合わせる)
TR_X1 = TR_X0 + 12.0               # ここで真っ黒
TR_MIN, TR_MAX = 0.15, 0.74        # 抜きの最小・最大比率 (黒線の最小幅 約0.3mm)
CAM_X, CAM_Y = -15.5, 0.0   # カメラは 90° 回して横向き (FPC コネクタが正面から見て右 = +X 側)          # レンズ中心 (左の柱を避けて透明部の中央よりやや右)
LENS_HOLE = 19.0       # 魚眼レンズの頭 (写真から約 17.3mm) が通る径
LENS_RING = 1.0        # ハニカムのレンズまわりのリング幅
CAM_LENS_H = 14.0     # ★基板表面→レンズ先端。実物を測って合わせる
CAM_STANDOFF = max(2.0, (ACR_RECESS + ACR_T + 0.6) + CAM_LENS_H - (RING_T + FRAME_T))
CAM_HOLE_DX, CAM_HOLE_DY = 21.0, 13.5      # 取付穴の間隔 横 / 縦 (縦は実物合わせで 12.5→13.5)
CAM_HOLE_LOW = 7.5                         # レンズ中心 → コネクタと反対側の穴列 (標準のセンサ位置。上の列は DY-7.5 = 6.0)
CAM_HOLES = [(x, sy * CAM_HOLE_DX / 2) for x in (-CAM_HOLE_LOW, CAM_HOLE_DY - CAM_HOLE_LOW) for sy in (-1, 1)]   # 横向き: +X がコネクタ側
POSTS = [(-44.5, 0.0), (44.5, 0.0), (-2.0, 15.2), (-2.0, -15.2), (14.0, 15.2), (14.0, -15.2)]   # シャーシ→裏ぶたの突っ張り柱
POST_R = 2.0

HEX_AF, HEX_WALL, HC_BORDER, HC_CLR = 6.0, 1.0, 2.5 + LIP, 0.1
HC_POCKET, HC_TAPER = 4.0, 20.0     # 六角のくぼみの深さ / 壁の傾き。表と裏から互い違いに彫り、重なった所だけ貫通する
XIAO_W, XIAO_T = 17.8, 1.2
XIAO_X, XIAO_Y = 14.0, 4.5         # XIAO も寝かせる (基板の中心。部品面が上)
GROVE_W, GROVE_H, GROVE_X, GROVE_Y = 35.0, 25.0, 13.5, -5.0   # 寝かせて置く (35 が横, 25 が奥行き, 基板の中心)
BOARD_T = 1.6
TILT = 10.0
FOOT_W, FOOT_D, FOOT_T = 54.0, 38.0, 4.0
NECK_W, NECK_D, NECK_H = 30.0, 22.0, 6.5
STAND_SCREW_X = 8.0
STAND_SCREW_Y = -7.5    # スタンドねじを後ろ寄りに (横向きのカメラ基板の下を避ける)
PAD_Z0, PAD_Z1 = 24.4, 30.4
PAD_T = 4.0


def slot(w, h, z=0.0):
    return cq.Workplane("XY").workplane(offset=z).slot2D(w, h)


def stad(off, z=0.0):
    return slot(W + 2 * off, H + 2 * off, z)


def col_positions():
    """裏ぶたねじの柱: 両端の中央に1本ずつ (x, y, 壁の向き[deg])"""
    return [(sx * (W / 2 - COL_OFF), 0.0, 0.0 if sx > 0 else 180.0) for sx in (-1, 1)]


def lug_positions():
    """留め耳のねじ位置 (x, y, 外向きの角度[deg])"""
    cx, r = (W - H) / 2, H / 2 - LUG_IN
    out = []
    for a in (LUG_ANG, -LUG_ANG, 180 - LUG_ANG, 180 + LUG_ANG):
        c, sn = math.cos(math.radians(a)), math.sin(math.radians(a))
        out.append(((cx if c > 0 else -cx) + r * c, r * sn, a))
    return out


def clamp_positions():
    """シャーシを外装前に留める M2 ねじ 6か所 (アクリルとハニカムはここを切り欠く)"""
    r = H / 2 - SCR_IN
    cx = (W - H) / 2
    a = math.radians(15)
    return ([(sx * cx, sy * r) for sx in (-1, 1) for sy in (-1, 1)]
            + [(sx * (cx + r * math.cos(a)), -r * math.sin(a)) for sx in (-1, 1)])


def notches(r, t):
    return cq.Workplane("XY").pushPoints(clamp_positions()).circle(r).extrude(t)


def acrylic_solid():
    return slot(ACR_W, ACR_H).extrude(ACR_T).cut(notches(NOTCH_R, ACR_T))


def stand_cutters():
    """スタンドねじ(ワールドで垂直)の穴をローカル座標で返す: (通し穴, 下穴)"""
    def cyl(d):
        c = None
        for sx in (-1, 1):
            k = (cq.Workplane("XY").workplane(offset=FOOT_T + NECK_H - 3).center(sx * STAND_SCREW_X, STAND_SCREW_Y)
                 .circle(d / 2).extrude(11.5))
            c = k if c is None else c.union(k)
        return to_local(c)
    return cyl(CLR_M25), cyl(PILOT_M25)


def outer_solid():
    b = stad(0).extrude(D)
    b = b.faces("<Z").edges().chamfer(FRONT_CH)
    return b.faces(">Z").edges().fillet(BACK_R)


# ───────── 外装 (一体の形。分割版はこれを ZS で切る) ─────────
def make_skin():
    b = outer_solid()
    b = b.cut(stad(-BEZEL).extrude(RING_T))                                   # 窓
    b = b.cut(stad(-BEZEL + 0.6).extrude(0.6, taper=45))
    b = b.cut(stad(-(BEZEL - LIP), ACR_RECESS).extrude(RING_T - ACR_RECESS))   # アクリル+ハニカムのポケット (裏から入れる)
    z1 = D - COVER_T - (COVER_OFF - WALL)
    b = b.cut(stad(-WALL, RING_T).extrude(z1 - RING_T))
    b = b.cut(stad(-WALL, z1).extrude(COVER_OFF - WALL, taper=45))
    b = b.cut(stad(-COVER_OFF, D - COVER_T - 0.01).extrude(COVER_T + 0.01))
    # シャーシ留めねじの受け (ポケットに少し張り出すこぶ。縁の裏に隠れる)
    b = b.union(notches(LOBE_R, RING_T - ACR_RECESS).translate((0, 0, ACR_RECESS)))
    b = b.cut(notches(PILOT_M2 / 2, 7.0).translate((0, 0, RING_T - 7.0)))
    b = b.cut(notches(2.2, FRAME_T + 4.0).translate((0, 0, RING_T)))           # ねじ頭の逃げ
    xw = COL_OFF - WALL
    for x, y, ang in col_positions():                       # 裏ぶたねじ M2.5 の柱 (外装後の内壁, 割り面から立つ)
        h = D - COVER_T - ZS
        col = cq.Workplane("XY").workplane(offset=ZS).circle(COL_D / 2).extrude(h)
        rib = cq.Workplane("XY").workplane(offset=ZS).center((xw + 1.2) / 2, 0).rect(xw + 1.2, 2.6).extrude(h)
        b = b.union(col.union(rib).rotate((0, 0, 0), (0, 0, 1), ang).translate((x, y, 0)))
        b = b.cut(cq.Workplane("XY").workplane(offset=D - COVER_T - 12).center(x, y).circle(PILOT_M25 / 2).extrude(12))
    for x, y, ang in lug_positions():                       # 留め耳 (割り面=印刷の底面から立つ)
        ln = LUG_IN - WALL + 0.4 + 2.4
        tab = cq.Workplane("XY").workplane(offset=ZS).center(ln / 2 - 2.4, 0).rect(ln, LUG_W).extrude(LUG_T)
        b = b.union(tab.rotate((0, 0, 0), (0, 0, 1), ang).translate((x, y, 0)))
        b = b.cut(cq.Workplane("XY").workplane(offset=ZS).center(x, y).circle(CLR_M25 / 2).extrude(LUG_T))
    b = b.union(cq.Workplane("XY").workplane(offset=PAD_Z0)   # スタンドねじの受け (底の壁を厚くする。下面は45°でサポート不要)
                .center(0, -H / 2 + WALL + PAD_T / 2 - 0.05).rect(26.0, PAD_T + 0.1).extrude(PAD_Z1 - PAD_Z0))
    b = b.union(cq.Workplane("YZ").polyline([(-H / 2 + WALL - 0.05, PAD_Z0 - PAD_T), (-H / 2 + WALL - 0.05, PAD_Z0),
                                             (-H / 2 + WALL + PAD_T, PAD_Z0)]).close().extrude(13.0, both=True))
    b = b.intersect(outer_solid())
    # 撮影ランプ φ2.0 の導光穴 (裏から φ3 LED)
    b = b.cut(cq.Workplane("XY").center(LED_X, 0).circle(1.0).extrude(RING_T))
    b = b.cut(cq.Workplane("XY").workplane(offset=RING_T).center(LED_X, 0).circle(1.7).extrude(6))
    return b.cut(stand_cutters()[1])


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
    f = f.cut(cq.Workplane("XY").workplane(offset=z0).center(LED_X + 2, 0).rect(8.8, 5.0).extrude(FRAME_T))
    f = f.cut(notches(1.2, FRAME_T).translate((0, 0, z0)))    # 外装前に留める M2 の通し穴
    f = f.cut(cq.Workplane("XY").workplane(offset=z0)        # 寝かせた Grove 基板の先端の逃がし (黒印刷の裏で見えない)
              .center(GROVE_X, GROVE_Y + 1.6).rect(GROVE_W + 1.2, BOARD_T + 4.6).extrude(FRAME_T))
    zt = z0 + FRAME_T
    for x, y, _ in lug_positions():                           # 外装後の耳を受ける低いボス (M2.5)
        f = f.union(cq.Workplane("XY").workplane(offset=zt).center(x, y).circle(3.0).extrude(ZS - 0.1 - zt))
        f = f.cut(cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(PILOT_M25 / 2).extrude(ZS - z0))
    for dx, dy in CAM_HOLES:
        f = f.union(cq.Workplane("XY").workplane(offset=zt).center(CAM_X + dx, CAM_Y + dy).circle(2.4).extrude(CAM_STANDOFF))
    for dx, dy in CAM_HOLES:
        f = f.cut(cq.Workplane("XY").workplane(offset=zt + CAM_STANDOFF - 6).center(CAM_X + dx, CAM_Y + dy)
                  .circle(PILOT_M2 / 2).extrude(6))
    f = f.cut(cq.Workplane("XY").workplane(offset=z0).center(CAM_X, CAM_Y).circle(LENS_HOLE / 2).extrude(FRAME_T + CAM_STANDOFF))
    return f


def make_honeycomb():
    """立体ハニカム (1部品): 表から六角すい台のくぼみ、裏から半ピッチずらした同じくぼみ。
    2つが重なった所だけが貫通し、1つのセルの奥に3つのひし形の穴が見える。"""
    w, h = ACR_W - 2 * HC_CLR, ACR_H - 2 * HC_CLR
    plate = slot(w, h).extrude(HC_T)
    inner = slot(w - 2 * HC_BORDER, h - 2 * HC_BORDER).extrude(HC_T)
    pitch = HEX_AF + HEX_WALL
    dx, dy = pitch, pitch * math.sqrt(3) / 2

    def pockets(oy):
        pts = [(i * dx + (dx / 2 if j % 2 else 0), j * dy + oy) for j in range(-5, 6) for i in range(-9, 10)]
        return (cq.Workplane("XY").pushPoints([(y, -x) for x, y in pts])
                .polygon(6, HEX_AF / math.cos(math.radians(30))).extrude(HC_POCKET, taper=HC_TAPER)
                .rotate((0, 0, 0), (0, 0, 1), 90))
    front = pockets(0.0)
    back = pockets(pitch / math.sqrt(3)).mirror("XY").translate((0, 0, HC_T))
    cutter = front.union(back).intersect(inner)
    cutter = cutter.cut(cq.Workplane("XY").center(CAM_X, CAM_Y).circle(LENS_HOLE / 2 + LENS_RING).extrude(HC_T))
    cutter = cutter.union(cq.Workplane("XY").center(CAM_X, CAM_Y).circle(LENS_HOLE / 2).extrude(HC_T))
    return plate.cut(cutter).cut(notches(NOTCH_R + 0.1, HC_T))


def make_cover():
    z0 = D - COVER_T
    c = stad(-COVER_OFF - 0.2, z0).extrude(COVER_T)
    for x, y, _ in col_positions():
        c = c.cut(cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(CLR_M25 / 2).extrude(COVER_T))
    c = c.cut(cq.Workplane("XY").workplane(offset=z0).center(XIAO_X, XIAO_Y + 2.2).slot2D(13.5, 8.0, 0).extrude(COVER_T))   # USB-C
    # 基板は寝かせて、左右の柱の溝に差し込む (溝は奥行き方向)
    for bx, by, bw, ln in ((XIAO_X, XIAO_Y, XIAO_W, 12.0), (GROVE_X, GROVE_Y, GROVE_W, 10.0)):
        for sx in (-1, 1):
            post = cq.Workplane("XY").workplane(offset=z0 - ln).center(bx + sx * (bw / 2 + 0.95), by - 0.5).rect(3.5, 5.0).extrude(ln)
            groove = (cq.Workplane("XY").workplane(offset=z0 - ln)
                      .center(bx + sx * (bw / 2 - 0.3), by).rect(1.001, BOARD_T + 0.3).extrude(ln))
            c = c.union(post).cut(groove)
    vents = [(-32.0 + 4.0 * i, y) for y in (-8.0, -4.5, 4.5, 8.0) for i in range(7)]      # カメラの後ろ側
    c = c.cut(cq.Workplane("XY").workplane(offset=z0).pushPoints(vents).circle(1.0).extrude(COVER_T))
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


def make_stand():
    above = to_world(cq.Workplane("XY").box(300, 100, 300, centered=(True, False, True)).translate((0, -H / 2, 0)))
    neck = slot(NECK_W, NECK_D, FOOT_T).extrude(NECK_H + 6).cut(above)
    foot = slot(FOOT_W, FOOT_D).extrude(FOOT_T).translate((0, -3.0, 0))
    foot = foot.faces(">Z").edges().fillet(1.5)
    for sx in (-1, 1):
        x = sx * STAND_SCREW_X
        thru = cq.Workplane("XY").center(x, STAND_SCREW_Y).circle(CLR_M25 / 2).extrude(FOOT_T + NECK_H + 6)
        foot = foot.cut(thru).cut(cq.Workplane("XY").center(x, STAND_SCREW_Y).circle(2.7).extrude(1.45, taper=45))
        neck = neck.cut(thru)
    return neck, foot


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
    from shapely.geometry import Point
    outline = st(0).difference(unary_union([Point(x, y).buffer(NOTCH_R, quad_segs=32) for x, y in clamp_positions()]))
    clear = clear.intersection(outline)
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
    # --- DXF (カットのみ / 1:1 mm。切り欠き6か所つき。線と円弧) ---
    cut = os.path.join(d, "MADO_acrylic_cut.dxf")
    cq.exporters.exportDXF(acrylic_solid().translate((0, 0, -ACR_T / 2)).section(), cut)
    doc = ezdxf.readfile(cut)
    doc.units = ezdxf.units.MM
    doc.header["$MEASUREMENT"] = 1
    doc.layers.add("CUT", color=1)
    for e in doc.modelspace():
        e.dxf.layer = "CUT"
    doc.saveas(cut)
    # --- DXF (カット + 印刷範囲) ---
    doc.layers.add("PRINT_BLACK_OPENING", color=5)
    msp = doc.modelspace()
    outline_s, clear, black = print_shapes()
    for p in getattr(clear, "geoms", [clear]):
        for ring in [p.exterior] + list(p.interiors):
            msp.add_lwpolyline(list(ring.coords)[:-1], close=True, dxfattribs={"layer": "PRINT_BLACK_OPENING"})
    doc.saveas(os.path.join(d, "MADO_acrylic_cut_and_print_layout.dxf"))
    # --- SVG / PDF (印刷入稿用。表から見た図) ---
    pad = 10
    vw, vh = aw + 2 * pad, ah + 2 * pad
    outline = _svg_path(outline_s)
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


def dummies():
    """基板のダミー (干渉チェック用, 公称寸法)"""
    zc = RING_T + FRAME_T + CAM_STANDOFF
    z0 = D - COVER_T
    box = lambda x0, x1, y0, y1, za, zb: cq.Workplane("XY").workplane(offset=za).center((x0 + x1) / 2, (y0 + y1) / 2).rect(x1 - x0, y1 - y0).extrude(zb - za)
    t = BOARD_T / 2
    return {"d_camera": box(CAM_X - 9.5, CAM_X + 14.5, CAM_Y - 12.5, CAM_Y + 12.5, zc, zc + 1.6 + 1.5),      # 基板 + 裏のコネクタ
            "d_grove": box(GROVE_X - 17.5, GROVE_X + 17.5, GROVE_Y - t, GROVE_Y + t, z0 - 25.0, z0)
            .union(box(GROVE_X - 16.5, GROVE_X + 16.5, GROVE_Y, GROVE_Y + t + 3.0, z0 - 25.0, z0)),           # 部品 3mm (上面)
            "d_xiao": box(XIAO_X - 8.9, XIAO_X + 8.9, XIAO_Y - 0.6, XIAO_Y + 0.6, z0 - 21.0, z0)
            .union(box(XIAO_X - 7.9, XIAO_X + 7.9, XIAO_Y, XIAO_Y + 0.6 + 3.3, z0 - 21.0, z0))}


def build_all():
    """全部品を『実物の向き(X反転済み)・組立位置(ローカル座標)』で返す。neck/foot はワールド座標。"""
    neck, foot = make_stand()
    front, rear = split_skin(make_skin())
    zh = ACR_RECESS + ACR_T + 0.1
    p = {"skin_front": front, "skin_rear": rear, "chassis": make_chassis(),
         "hc": make_honeycomb().translate((0, 0, zh)),
         "cover": make_cover(), "acrylic": acrylic_solid().translate((0, 0, ACR_RECESS))}
    p.update(dummies())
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
    export(p["skin_front"], PRINT_DIR, "MADO_S11_skin_front_white")                     # 前面が下
    export(p["skin_rear"].translate((0, 0, -ZS)), PRINT_DIR, "MADO_S12_skin_rear_white")  # 割り面が下
    export(p["chassis"].translate((0, 0, -RING_T)), PRINT_DIR, "MADO_P02_chassis_black")
    export(p["hc"].translate((0, 0, -zh)), PRINT_DIR, "MADO_P03_honeycomb")
    export(flip(p["cover"], D), PRINT_DIR, "MADO_P05_back_cover_darkgrey")                  # 外面が下
    export(p["neck"].translate((0, 0, -FOOT_T)), PRINT_DIR, "MADO_P06_neck_black")
    export(p["foot"], PRINT_DIR, "MADO_P07_foot_black")
    if not VARIANT:
        export(p["acrylic"].translate((0, 0, -ACR_RECESS)), "acrylic", "MADO_A01_acrylic_3mm_reference", stl=False)
    # 干渉チェック
    loc = dict(p)
    loc["neck"], loc["foot"] = to_local(p["neck"]), to_local(p["foot"])
    for variant in (["skin_front", "skin_rear"],):
        names = variant + ["chassis", "hc", "cover", "acrylic", "neck", "foot", "d_camera", "d_grove", "d_xiao"]
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                v = loc[names[i]].intersect(loc[names[j]]).val().Volume()
                if v > 0.01:
                    print(f"  !! interference {names[i]} x {names[j]}: {v:.2f} mm3")
    print(f"acrylic {ACR_W:.1f} x {ACR_H:.1f}  clear to x {TR_X0:.2f}, black from x {TR_X1:.2f}, pitch {TR_PITCH:.3f}  "
          f"CAM_STANDOFF {CAM_STANDOFF:.1f}  ZS {ZS}")
    if not VARIANT:
        make_acrylic_files()


if __name__ == "__main__":
    main()
