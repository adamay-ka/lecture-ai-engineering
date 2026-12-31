"""MADO M3 (長円ミラー) ディスプレイ無し版 v9 — アクリル裏入れ / シャーシは低い板1枚 / 実物の基板寸法に合わせた裏側

    python build.py   →  v9/print, v9/acrylic

作図座標(ローカル): X=横幅(正面から見て右が+), Y=高さ(-Yが底), Z=奥行き(Z=0が前面, Z=D が背面)
※ 左手系になるので、最後に全部品を X 反転して実物の向きにしている。
構成: 外装前(白, 前の縁つき, 浅い) / 外装後(白, ねじ柱・スタンド受け・留め耳つき) / シャーシ(黒, 低い板) / 裏ぶた。
裏ぶた → 外装後の柱 → シャーシを M2.5x25 の通しねじ4本でまとめて締める。
Vision AI V2 (40x20) は裏ぶたのレールに差し込み、XIAO は Type-C の口 (裏ぶたの穴) と反対端の受け (シャーシ) で留める。
アクリル→ハニカム→シャーシの順に裏から入れ、シャーシを M2 ねじ6本で外装前に留める。テープ不要。
"""
import math
import os

import cadquery as cq
import ezdxf

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "v10")

# ───────── パラメータ [mm] ─────────
W, H, D = 96.0, 34.0, 38.0       # 外形 (v9: 幅 88→96。Vision 40x20 と XIAO を実寸で入れるため)
WALL = 2.4
BEZEL = 6.0                       # 見える縁の幅
BACK_R = 6.0                      # 背面の丸み
# 背面の角の形: 「立った曲線」(幅 BACK_RX x 奥行き BACK_RZ のだ円)。面が寝ないので、側面と同じようにファジースキンが掛かる。
# MADO_BACK=round で以前の真円 R6 に戻せる (比較用)。
BACK_ELLIPSE = os.environ.get("MADO_BACK", "") != "round"
GROOVE_W, GROOVE_D = 0.8, 0.5     # 外装の継ぎ目の見せ溝 (ファジースキンで潰れない幅)
BACK_RX, BACK_RZ = 3.5, 6.0
FRONT_CH = 1.0
ACR_T = float(os.environ.get("MADO_ACR_T", "3.0"))   # 前面の板厚。2層アクリル(1.6mm)版は MADO_ACR_T=1.6 python build.py
VARIANT = abs(ACR_T - 3.0) > 1e-6
PRINT_DIR = f"print_front_{ACR_T:g}mm" if VARIANT else "print"
ACR_CLR, ACR_RECESS = 0.15, 1.4      # ACR_RECESS = 前の縁(リップ)の厚み
LIP = 1.2                         # 縁がアクリルにかぶる幅 (ポケットは窓より片側 LIP 大きい)
# アクリルは発注済みの v8 の板 (78.1 x 24.1, 切り欠き 6 か所) をそのまま使う。本体は幅 96 だが、窓まわりは幅 AW=88 の
# ときと同じ形を左へ 4mm 寄せて置く → 縁は 左 6 / 上下 6 / 右 14 mm。アクリル・ハニカム・印刷は「アクリル座標」(板の中心が原点) で作る。
AW = W                            # 最終版 (v10): アクリルを本体幅いっぱいに戻し、縁を全周同じ幅にする。v9 までは発注済みアクリルに合わせた 88
# アクリルの中心の位置 (本体の中心から。負 = 正面から見て左)。
# 透明 3mm 版は 0 = 左右対称 (縁 左右 10 / 上下 6)。レンズはアクリルの中心から左へ 19.5mm (透明部の中)。ねじは 5 本。
# 2層 1.6mm 版は板の丸穴 (-15.5) にレンズを合わせるため -4 (縁 左 6 / 右 14)。MADO_ACR_SX で上書きできる。
ACR_SX = float(os.environ.get("MADO_ACR_SX", "0"))   # 最終版はずらさない
ACR_W, ACR_H = AW - 2 * (BEZEL - LIP) - 2 * ACR_CLR, H - 2 * (BEZEL - LIP) - 2 * ACR_CLR
SCR_IN, LOBE_R, NOTCH_R = 4.1, 1.3, 1.5          # シャーシ留め M2: 外面からの距離 / ねじ受けのこぶ / アクリルの切り欠き
HC_T = 5.0                        # 立体ハニカムの厚み
RING_T = ACR_RECESS + ACR_T + 0.1 + HC_T          # 前リングの厚み = シャーシの当たり面 (5.7)
FRAME_T = 2.0
COVER_T, COVER_OFF = 3.0, 5.0
COL_D = 5.2                                       # 通しねじの柱の径
TS_STRAIGHT = (20.0, 8.4)                         # 通しねじ: 右は直線部 (x, ±y)
TS_CAP_ANG, TS_CAP_R = 105.0, 8.5                 # 通しねじ: 左は丸みの中 (丸みの中心からの角度と半径)
TS_HEAD_R, TS_HEAD_D = 2.5, 1.5                   # 裏ぶたのねじ頭の座ぐり (M2.5 なべ頭)
PILOT_M25, PILOT_M2, CLR_M25 = 2.1, 1.8, 2.9          # M2 の下穴は印刷で縮むので 1.6→1.8
CLR_M2, HEAD_M2 = 2.6, 4.6                           # M2 の通し穴 / ねじ頭とドライバーの通り道 (頭 φ3.8)
PILOT_CAM = 2.0                                      # カメラの柱の M2 下穴。細い柱の穴は特に縮む (1.6 では入らなかった) ので設計値 2.0
CAM_POST_R, CAM_WEB_T, CAM_WEB_DROP = 3.0, 3.0, 6.5   # カメラの柱の半径 / 柱の間の低いリブの厚み / リブを柱の頭より下げる量 (レンズ横の突起 5〜6mm を避ける)
WIRE_COMB, WIRE_COMB_X = (5.0, 4.1, 7.0), (-2.0, 12.0)   # 線のくし (長さ, 奥行き, 高さ) / 置く位置 x
FPC_TUCK_W, FPC_TUCK_X = 17.2, (10.0, 16.0)             # フラットケーブル (幅 16) をしまうかぎの内幅 / x の範囲
CAM_RIM_T = 1.4                                       # 柱どうしをつなぐ外側の壁の厚み (カメラ基板 25mm の外を通す)
ZS = 16.0                                         # 外装の分割位置 (前から16mm。背の高い物は全部 外装後 側に付ける)
LED_X = W / 2 - 3.2

# 透明→黒のつなぎ目: 六角の網点 (黒地に透明の六角の抜き。右へ行くほど小さくなる)
# 抜きはすべて閉じた六角。透明部の右端も六角の辺に沿ったギザギザで終わる。
CLEAR_BORDER = 2.5 + LIP                 # 透明部のまわりに残す黒枠
TR_ROWS = 4                        # 中心から上下それぞれの段数 (最上段の頂点が黒枠にちょうど接する)
TR_PITCH = (ACR_H / 2 - CLEAR_BORDER) / (TR_ROWS * math.sqrt(3) / 2 + 1 / math.sqrt(3))
TR_X0 = round(0.0 / TR_PITCH) * TR_PITCH      # ここまで全面透明 (網点の格子に合わせる)
TR_X1 = TR_X0 + 12.0               # ここで真っ黒
TR_MIN, TR_MAX = 0.15, 0.74        # 抜きの最小・最大比率 (黒線の最小幅 約0.3mm)
CAM_X, CAM_Y = -19.5, 0.0   # カメラは 90° 回して横向き (FPC コネクタが正面から見て右 = +X 側)          # レンズ中心 (左の柱を避けて透明部の中央よりやや右)
CAM_XA = CAM_X - ACR_SX   # アクリル座標でのレンズ中心 (対称版 -19.5 / 2層版 -15.5)
CAM_XA_2L = CAM_XA        # 2層アクリルの丸穴の位置 (最終版は透明版と同じ)
LENS_HOLE = 19.0       # 魚眼レンズの頭 (写真から約 17.3mm) が通る径
LENS_RING = 1.0        # ハニカムのレンズまわりのリング幅
CAM_LENS_H = 14.0     # ★基板表面→レンズ先端。実物を測って合わせる
CAM_STANDOFF = max(2.0, (ACR_RECESS + ACR_T + 0.6) + CAM_LENS_H - (RING_T + FRAME_T))
CAM_HOLE_DX, CAM_HOLE_DY = 21.0, 13.5      # 取付穴の間隔 横 / 縦 (縦は実物合わせで 12.5→13.5)
CAM_HOLE_LOW = 7.5                         # レンズ中心 → コネクタと反対側の穴列 (標準のセンサ位置。上の列は DY-7.5 = 6.0)
CAM_HOLES = [(x, sy * CAM_HOLE_DX / 2) for x in (-CAM_HOLE_LOW, CAM_HOLE_DY - CAM_HOLE_LOW) for sy in (-1, 1)]   # 横向き: +X がコネクタ側

HEX_AF, HEX_WALL, HC_BORDER, HC_CLR = 6.0, 1.0, 2.5 + LIP, 0.1
HC_POCKET, HC_TAPER = 4.0, 20.0     # 六角のくぼみの深さ / 壁の傾き。表と裏から互い違いに彫り、重なった所だけ貫通する
# XIAO ESP32S3 (21 x 17.8): 板を水平に寝かせ、Type-C を真後ろへ。部品面が下、ピン/配線が上。
XIAO_W, XIAO_L, XIAO_T = 17.8, 21.0, 1.2
XIAO_X, XIAO_Y = 32.2, -2.5        # 基板の中心 (x) / 板厚の中心 (y)
XIAO_USB_OUT = 1.5                 # Type-C の金属の口が基板の端から出る量 → 口が裏ぶたの外面とそろう
XIAO_Z1 = D - XIAO_USB_OUT         # 基板の Type-C 側の端
XIAO_Z0 = XIAO_Z1 - XIAO_L         # 反対側 (アンテナ側) の端
USB_W, USB_H = 9.3, 3.6            # 裏ぶたの Type-C 穴 (口 8.94 x 3.26 に片側 0.17)
USB_Y = XIAO_Y - XIAO_T / 2 - 3.26 / 2
XIAO_GRIP = 1.8                    # 反対端を受けに差し込む深さ
XIAO_BLK_X, XIAO_BLK_W = 29.9, 5.8   # 受けの位置と幅 (右隣の M2 ねじ頭を避けて、基板の中心より左寄り)
# Grove Vision AI V2 (40 x 20 x 1.2, KiCad 図面より): 正面と平行に立て、裏面 (Grove コネクタ) を裏ぶた側へ。
# USB-C/Grove の端が左、カメラ用 FPC コネクタの端が右。
VIS_L, VIS_H, VIS_T = 40.0, 20.0, 1.2
VIS_X0 = -28.0                     # 基板の左端
VIS_Z0 = 28.0                      # 基板の表 (部品面, カメラ側) の位置。裏面〜裏ぶたの間は 5.8mm (Grove コネクタ)
VIS_RAIL = (2.0, 24.0)             # レールがつかむ範囲 (基板の左端から)。ボタン・FPC コネクタを避ける
VIS_GAP_Y = 0.5                    # 基板の長い辺と位置決めの壁のすき間
VIS_RAIL_T, VIS_FOOT = 1.2, 3.0   # 壁の厚み / 土台の根元を内側へ張り出す幅
VIS_HOLE, VIS_POST_R = (22.4, 1.75), 2.0   # 取付穴 (基板の左端から, 長い辺から。基板図面より) / 柱の半径 (SD スロットを避ける)
VIS_FOOT_TOP, VIS_FOOT_CLEAR = 1.2, 3.5   # 基板のすぐ裏で受ける幅 (はんだは端から約 2mm) / はんだの先を逃がす高さ
TILT = float(os.environ.get("MADO_TILT", "20"))   # 仰角 [deg]。最初は 10 (下向きすぎた) → 20 と 30 の 2 種類を作る
TILT_TAG = f"_tilt{TILT:.0f}"
FOOT_W, FOOT_D, FOOT_T = 54.0, 38.0, 4.0
NECK_W, NECK_D = 30.0, 22.0
STAND_SCREW_X = 8.0
STAND_SCREW_Y = -7.5    # スタンドねじを後ろ寄りに (横向きのカメラ基板の下を避ける)
PAD_Z0, PAD_Z1 = 24.4, 30.4
# 首の高さ: 角度を変えても、スタンドねじが本体に入る深さが 10° のときと同じ (M2.5x14 のまま) になるように決める
NECK_H = 6.5 + abs(STAND_SCREW_Y) * (math.tan(math.radians(TILT)) - math.tan(math.radians(10.0)))
# ── 外装の前後を留める M2 ねじ + ナット (長い通しねじの代わり) ──
# 外装前から後ろへ伸ばした舌 (壁の厚みの中) と外装後の壁を、外から M2 ねじで貫き、内側のナットで締める。
# 位置 (x, 外向きの角度): 底面 2 か所 (1 つは首の下に隠れる) + 左下の丸い所 1 か所
LOCK_X, LOCK_Y, LOCK_R, LOCK_H = 8.0, 6.0, 2.0, 1.5   # 首のピン: 左右位置 / 前寄りの位置 / 半径 / 出る高さ
JT_W, JT_H, JT_Z, JT_HOLE = 7.0, 5.0, 3.0, 2.3
JOINTS = [("flat", -3.5, -90.0), ("flat", 11.0, -90.0)]   # 2 か所とも首の下に隠す (左はカメラ基板の端 x=-5 を避けた位置)
# ── 裏ぶたを留める M2 ねじ + ナット: 外装後の柱を四角く太らせ、横からナットを差す溝を付ける ──
COLB_W, NUT_W, NUT_T, NUT_DEPTH = 6.0, 4.2, 1.9, 2.2     # 柱の幅 / ナット溝の幅 (M2 ナット対辺 4.0) / 溝の厚み / 柱の上面から溝まで
PAD_T = 2.6             # 下のレールを避けるため薄め (ねじは壁 2.4 + 受け 2.6 = 5mm に効く)


def slot(w, h, z=0.0):
    return cq.Workplane("XY").workplane(offset=z).slot2D(w, h)


def stad(off, z=0.0):
    return slot(W + 2 * off, H + 2 * off, z)


def ts_positions():
    """通しねじ M2.5x25 の位置 (x, y, 壁へ向かう角度[deg])"""
    cx = (W - H) / 2
    out = [(TS_STRAIGHT[0], sy * TS_STRAIGHT[1], 90.0 * sy) for sy in (1, -1)]
    for sg in (1, -1):
        a = math.radians(TS_CAP_ANG * sg)
        out.append((-cx + TS_CAP_R * math.cos(a), TS_CAP_R * math.sin(a), TS_CAP_ANG * sg))
    return out


def clamp_positions(acr=False):
    """シャーシを外装前に留める M2 ねじ 6か所 (アクリルとハニカムはここを切り欠く)。acr=True はアクリル座標"""
    r = H / 2 - SCR_IN
    cx = (AW - H) / 2
    a = math.radians(15)
    pts = ([(sx * cx, sy * r) for sx in (-1, 1) for sy in (-1, 1)]
           + [(sx * (cx + r * math.cos(a)), -r * math.sin(a)) for sx in (-1, 1)])
    if acr:
        return pts
    if abs(ACR_SX) < 1e-6 and AW < W - 1e-6:      # v9 の対称版 (幅 88 のアクリルを幅 96 の本体に入れる場合): カメラの柱に当たる左上・左下の切り欠きは使わず、左端の縁の中に 1 本足す
        return [(cx, r), (cx, -r), pts[4], pts[5], (-41.8, 3.9)]
    return [(x + ACR_SX, y) for x, y in pts]


def notches(r, t, acr=False):
    return cq.Workplane("XY").pushPoints(clamp_positions(acr)).circle(r).extrude(t)


def astad(off, z=0.0):
    """窓まわりの長円 (幅 AW の外形を off だけずらした形, 本体座標)"""
    return cq.Workplane("XY").workplane(offset=z).center(ACR_SX, 0).slot2D(AW + 2 * off, H + 2 * off)


def acrylic_solid():
    """アクリル座標"""
    return slot(ACR_W, ACR_H).extrude(ACR_T).cut(notches(NOTCH_R, ACR_T, True))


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
    if not BACK_ELLIPSE:
        b = stad(0).extrude(D)
        b = b.faces("<Z").edges().chamfer(FRONT_CH)
        return b.faces(">Z").edges().fillet(BACK_R)
    k = BACK_RZ / BACK_RX                       # 真円の丸みを奥行き方向に引き伸ばして、だ円にする
    cap = stad(0).extrude(BACK_RX + 1.0).faces(">Z").edges().fillet(BACK_RX)
    cap = cap.val().transformGeometry(cq.Matrix([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, k, 0]]))
    zc = D - (BACK_RX + 1.0) * k
    b = stad(0).extrude(zc + 0.01).faces("<Z").edges().chamfer(FRONT_CH)
    return b.union(cq.Workplane("XY").add(cap).translate((0, 0, zc)))


# ───────── 外装 (一体の形。分割版はこれを ZS で切る) ─────────
def make_skin():
    b = outer_solid()
    b = b.cut(astad(-BEZEL).extrude(RING_T))                                   # 窓
    b = b.cut(astad(-BEZEL + 0.6).extrude(0.6, taper=45))
    b = b.cut(astad(-(BEZEL - LIP), ACR_RECESS).extrude(RING_T - ACR_RECESS))   # アクリル+ハニカムのポケット (裏から入れる)
    z1 = D - COVER_T - (COVER_OFF - WALL)
    b = b.cut(stad(-WALL, RING_T).extrude(z1 - RING_T))
    b = b.cut(stad(-WALL, z1).extrude(COVER_OFF - WALL, taper=45))
    b = b.cut(stad(-COVER_OFF, D - COVER_T - 0.01).extrude(COVER_T + 0.01))
    # シャーシ留めねじの受け (ポケットに少し張り出すこぶ。縁の裏に隠れる)
    b = b.union(notches(LOBE_R, RING_T - ACR_RECESS).translate((0, 0, ACR_RECESS)))
    b = b.cut(notches(PILOT_M2 / 2, 7.0).translate((0, 0, RING_T - 7.0)))
    b = b.cut(notches(2.2, FRAME_T + 4.0).translate((0, 0, RING_T)))           # ねじ頭の逃げ
    h = D - COVER_T - ZS
    for x, y, ang in cover_positions():                     # 裏ぶたねじの柱 (外装後の内壁, 割り面=印刷の底面から立つ)
        col = (cq.Workplane("XY").workplane(offset=ZS).circle(COLB_W / 2).extrude(h)          # 内側は丸める (Grove プラグを避ける)
               .union(cq.Workplane("XY").workplane(offset=ZS).center(4.0, 0).rect(8.0, COLB_W).extrude(h)))
        col = col.cut(cq.Workplane("XY").workplane(offset=ZS).circle(CLR_M2 / 2).extrude(h))
        zn = D - COVER_T - NUT_DEPTH - NUT_T                # ナット溝: 壁と反対側 (内側) から差し込む
        col = col.cut(cq.Workplane("XY").workplane(offset=zn).center((2.4 - COLB_W / 2 - 0.1) / 2, 0)
                      .rect(2.4 + COLB_W / 2 + 0.1, NUT_W).extrude(NUT_T))
        b = b.union(col.rotate((0, 0, 0), (0, 0, 1), ang).translate((x, y, 0)))
    b = b.union(cq.Workplane("XY").workplane(offset=PAD_Z0)   # スタンドねじの受け (底の壁を厚くする。下面は45°でサポート不要)
                .center(0, -H / 2 + WALL + PAD_T / 2 - 0.05).rect(26.0, PAD_T + 0.1).extrude(PAD_Z1 - PAD_Z0))
    b = b.union(cq.Workplane("YZ").polyline([(-H / 2 + WALL - 0.05, PAD_Z0 - PAD_T), (-H / 2 + WALL - 0.05, PAD_Z0),
                                             (-H / 2 + WALL + PAD_T, PAD_Z0)]).close().extrude(13.0, both=True))
    b = b.intersect(outer_solid())
    # 撮影ランプ φ2.0 の導光穴 (裏から φ3 LED)
    b = b.cut(cq.Workplane("XY").center(LED_X, 0).circle(1.0).extrude(RING_T))
    b = b.cut(cq.Workplane("XY").workplane(offset=RING_T).center(LED_X, 0).circle(1.7).extrude(6))
    return b.cut(stand_cutters()[1])


def cover_positions():
    """裏ぶたを留める M2 ねじ + ナット 2 本 (右上と左下の対角)。シャーシの 4 本の柱 (ts_positions) のうち 2 か所の真上"""
    t = ts_positions()
    return [t[0], t[3]]


def lock_pins(r, h):
    """首のピン (ワールドで垂直な円柱) を、本体の底面から深さ h ぶんだけ切り出してローカル座標で返す"""
    c = None
    for sx in (-1, 1):
        k = cq.Workplane("XY").center(sx * LOCK_X, LOCK_Y).circle(r).extrude(FOOT_T + NECK_H + 40)
        c = k if c is None else c.union(k)
    c = to_local(c).mirror("YZ")
    return c.intersect(cq.Workplane("XY").box(200, h + 5, 200, centered=(True, False, True)).translate((0, -H / 2 - 5, 0)))


def joint_frames():
    """前後を留めるねじの位置: (外面上の点 x, y, 外向きの角度[deg])"""
    out = []
    for kind, x, ang in JOINTS:
        a = math.radians(ang)
        if kind == "flat":
            out.append((x, H / 2 * math.sin(a), ang))
        else:
            out.append((x * (W - H) / 2 + H / 2 * math.cos(a), H / 2 * math.sin(a), ang))
    return out


def joint_box(w, depth_out, depth_in, z0, z1):
    """各ねじ位置に、幅 w・外へ depth_out・内へ depth_in の箱を置く"""
    r = None
    for x, y, ang in joint_frames():
        k = (cq.Workplane("XY").workplane(offset=z0).center((depth_out - depth_in) / 2, 0).rect(depth_out + depth_in, w).extrude(z1 - z0)
             .rotate((0, 0, 0), (0, 0, 1), ang).translate((x, y, 0)))
        r = k if r is None else r.union(k)
    return r


def joint_cyl(r, depth_out, depth_in):
    """各ねじ位置に、外面を貫く円柱 (ねじ穴・ねじ頭) を置く"""
    out = None
    for x, y, ang in joint_frames():
        k = (cq.Workplane("YZ").workplane(offset=-depth_in).center(0, ZS + JT_Z).circle(r).extrude(depth_in + depth_out)
             .rotate((0, 0, 0), (0, 0, 1), ang).translate((x, y, 0)))
        out = k if out is None else out.union(k)
    return out


def split_skin(skin):
    big = lambda z0, z1: cq.Workplane("XY").workplane(offset=z0).rect(400, 400).extrude(z1 - z0)
    cav = stad(-WALL, ZS - 1).extrude(6)

    def lap(off, dz):   # 内側の舌 (上を45°に落とす)
        s = stad(off, ZS).extrude(1.0 + dz)
        s = s.union(stad(off, ZS + 1.0 + dz).extrude(1.2, taper=45))
        return s.cut(cav)
    front = skin.intersect(big(-1, ZS)).union(lap(-1.2, 0))
    front = front.cut(stad(0, ZS - GROOVE_W).extrude(GROOVE_W).cut(stad(-GROOVE_D, ZS - GROOVE_W).extrude(GROOVE_W)))   # 見せ溝
    # 上下の M2 ねじは壁に近く、ねじ頭とドライバーが壁の内面と合わせ目の舌に当たるので、そこだけ丸く逃がす
    front = front.cut(notches(HEAD_M2 / 2, ZS + 3.0 - (RING_T + FRAME_T)).translate((0, 0, RING_T + FRAME_T)))
    rear = skin.intersect(big(ZS, D + 1)).cut(lap(-1.05, 0.15))
    # 前後の固定: 首の上面に立てたピン 2 本が、外装前の底のくぼみにはまる。首はスタンドねじで外装後に留まるので、
    # 首を付けると外装前が前へ抜けなくなる (舌を伸ばしてねじ + ナットで留める方式は、出っ張りが目立つのでやめた)。
    front = front.cut(lock_pins(LOCK_R + 0.15, LOCK_H + 0.25))
    return front, rear


# ───────── シャーシ(黒) ─────────
def make_chassis():
    z0 = RING_T
    f = stad(-WALL - 0.3, z0).extrude(FRAME_T)
    f = f.cut(cq.Workplane("XY").workplane(offset=z0).center(LED_X + 2, 0).rect(8.8, 5.0).extrude(FRAME_T))
    f = f.cut(notches(CLR_M2 / 2, FRAME_T).translate((0, 0, z0)))    # 外装前に留める M2 の通し穴
    zt = z0 + FRAME_T
    for x, y, _ in ts_positions():                            # 通しねじを受ける低いボス (M2.5 下穴。前の面には抜かない)
        f = f.union(cq.Workplane("XY").workplane(offset=zt).center(x, y).circle(3.0).extrude(ZS - 0.1 - zt))
        f = f.cut(cq.Workplane("XY").workplane(offset=z0 + 0.8).center(x, y).circle(PILOT_M25 / 2).extrude(ZS - z0))
    # XIAO の反対端 (アンテナ側) の受け: 中央 8mm だけをはさむ溝。角の部品 (アンテナ端子) には触れない
    bz1 = XIAO_Z0 + XIAO_GRIP
    blk = cq.Workplane("XY").workplane(offset=zt).center(XIAO_BLK_X, XIAO_Y).rect(XIAO_BLK_W, XIAO_T + 0.4 + 4.0).extrude(bz1 - zt)
    blk = blk.cut(cq.Workplane("XY").workplane(offset=XIAO_Z0 - 0.2).center(XIAO_BLK_X, XIAO_Y).rect(XIAO_BLK_W, XIAO_T + 0.4).extrude(5))
    blk = blk.cut(cq.Workplane("YZ").polyline([(XIAO_Y - 1.6, bz1 + 0.01), (XIAO_Y + 1.6, bz1 + 0.01), (XIAO_Y, bz1 - 1.6)])
                  .close().extrude(XIAO_BLK_W / 2, both=True).translate((XIAO_BLK_X, 0, 0)))   # 差し込み口の面取り
    f = f.union(blk)
    # カメラの柱: 細い柱 4 本だと根元から折れたので、太くして、上下それぞれ 2 本を 1 つの塊にする。
    # 柱の間 (基板の真下) にはレンズ横の突起 (高さ 5〜6mm) が来るので、そこは低いリブだけにして、
    # 高い壁はカメラ基板の外側 (シャーシの縁) を通し、柱とは三角リブでつなぐ。
    for dx, dy in CAM_HOLES:
        f = f.union(cq.Workplane("XY").workplane(offset=zt).center(CAM_X + dx, CAM_Y + dy).circle(CAM_POST_R).extrude(CAM_STANDOFF))
    cxs = sorted({CAM_X + dx for dx, _ in CAM_HOLES})
    yedge = H / 2 - WALL - 0.3                                                   # シャーシの縁
    for sy in (-1, 1):
        yw = CAM_Y + sy * CAM_HOLE_DX / 2
        f = f.union(cq.Workplane("XY").workplane(offset=zt).center((cxs[0] + cxs[1]) / 2, yw)
                    .rect(cxs[1] - cxs[0], CAM_WEB_T).extrude(CAM_STANDOFF - CAM_WEB_DROP))
        f = f.union(cq.Workplane("XY").workplane(offset=zt).center((cxs[0] + cxs[1]) / 2, sy * (yedge - CAM_RIM_T / 2))
                    .rect(cxs[1] - cxs[0] + 2 * CAM_POST_R, CAM_RIM_T).extrude(CAM_STANDOFF - 0.5))
        for x in cxs:                                                           # 柱と外側の壁をつなぐ三角リブ
            g = (cq.Workplane("YZ").polyline([(yw, zt), (sy * yedge, zt), (sy * yedge, zt + CAM_STANDOFF - 0.5), (yw, zt + CAM_STANDOFF - 1.5)])
                 .close().extrude(1.0, both=True).translate((x, 0, 0)))
            f = f.union(g)
    # ── 配線ガイド ──
    # (1) 線のくし: 上の縁に沿って Grove の線やジャンパー線を上から押し込む溝 (幅 1.8、口だけ 1.4 に絞って抜け止め)
    yc0, yc1 = H / 2 - WALL - 0.3 - WIRE_COMB[1], H / 2 - WALL - 0.3
    for x in WIRE_COMB_X:
        blk = cq.Workplane("XY").workplane(offset=zt).center(x, (yc0 + yc1) / 2).rect(WIRE_COMB[0], yc1 - yc0).extrude(WIRE_COMB[2])
        blk = blk.cut(cq.Workplane("XY").workplane(offset=zt).center(x, (yc0 + yc1) / 2).rect(WIRE_COMB[0] + 1, 1.8).extrude(WIRE_COMB[2] - 1.0))
        blk = blk.cut(cq.Workplane("XY").workplane(offset=zt).center(x, (yc0 + yc1) / 2).rect(WIRE_COMB[0] + 1, 1.4).extrude(WIRE_COMB[2] + 1))
        f = f.union(blk)
    # (2) カメラのフラットケーブルの余りをしまう所: 向かい合う 2 つのかぎの下に、折りたたんだケーブルを差し込む (幅 17.2、高さ 3〜4.8)
    hw, hx0, hx1 = FPC_TUCK_W / 2, FPC_TUCK_X[0], FPC_TUCK_X[1]
    for sy in (-1, 1):
        g = (cq.Workplane("YZ").polyline([(sy * hw, zt), (sy * (hw + 2.0), zt), (sy * (hw + 2.0), zt + 5.6), (sy * (hw - 1.8), zt + 5.6),
                                          (sy * (hw - 1.8), zt + 4.8), (sy * hw, zt + 3.0)]).close().extrude(hx1 - hx0).translate((hx0, 0, 0)))
        f = f.union(g)
    f = f.cut(notches(HEAD_M2 / 2, 10.0).translate((0, 0, zt)))       # M2 ねじ頭とドライバーの通り道 (柱を足したあとで切る)
    for dx, dy in CAM_HOLES:
        hp = cq.Workplane("XY").workplane(offset=zt + CAM_STANDOFF - 6).center(CAM_X + dx, CAM_Y + dy)
        f = f.cut(hp.circle(PILOT_CAM / 2).extrude(6))
        f = f.cut(cq.Workplane("XY").workplane(offset=zt + CAM_STANDOFF).center(CAM_X + dx, CAM_Y + dy)
                  .circle(PILOT_CAM / 2 + 0.4).extrude(-0.4, taper=45))                # 入口の面取り (ねじの食いつき)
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
    cutter = cutter.cut(cq.Workplane("XY").center(CAM_XA, CAM_Y).circle(LENS_HOLE / 2 + LENS_RING).extrude(HC_T))
    cutter = cutter.union(cq.Workplane("XY").center(CAM_XA, CAM_Y).circle(LENS_HOLE / 2).extrude(HC_T))
    return plate.cut(cutter).cut(notches(NOTCH_R + 0.1, HC_T, True))


def make_cover():
    z0 = D - COVER_T
    c = stad(-COVER_OFF - 0.2, z0).extrude(COVER_T)
    pts = [(x, y) for x, y, _ in cover_positions()]
    c = c.cut(cq.Workplane("XY").workplane(offset=z0).pushPoints(pts).circle(CLR_M25 / 2).extrude(COVER_T))
    c = c.cut(cq.Workplane("XY").workplane(offset=D - TS_HEAD_D).pushPoints(pts).circle(TS_HEAD_R).extrude(TS_HEAD_D))
    # XIAO: Type-C の口がぴったり通る穴。内側に基板の端 1.5mm が入るくぼみ (抜く力はくぼみの底、差す力はシャーシの受けで止まる)
    c = c.cut(cq.Workplane("XY").workplane(offset=z0).center(XIAO_X, USB_Y).slot2D(USB_W, USB_H, 0).extrude(COVER_T))
    pz = XIAO_Z1 + 0.1 - z0
    c = c.cut(cq.Workplane("XY").workplane(offset=z0).center(XIAO_X, XIAO_Y).rect(XIAO_W + 0.6, XIAO_T + 0.6).extrude(pz))
    yb = XIAO_Y - XIAO_T / 2
    c = c.cut(cq.Workplane("XY").workplane(offset=z0).center(XIAO_X, yb - 1.75).rect(15.2, 3.5).extrude(pz))   # 口の両脇のボタン
    # Vision AI V2: 基板の取付穴 2 つを M2 ねじで柱に留める (レールで挟む方式は、きつくて入らず爪も折れたのでやめた)。
    # 基板は表側 (カメラ側) からまっすぐ置く。上下の低い壁と左端の止めは位置決めだけで、基板を挟まない。
    zb = VIS_Z0 + VIS_T                       # 基板の裏面 = 柱と土台の上面
    x0, x1 = VIS_X0 + VIS_RAIL[0], VIS_X0 + VIS_RAIL[1]
    box = lambda xa, xb, ya, yb, za, zc: (cq.Workplane("XY").workplane(offset=za).center((xa + xb) / 2, (ya + yb) / 2)
                                           .rect(xb - xa, abs(yb - ya)).extrude(zc - za))
    for sy in (-1, 1):
        ye = sy * VIS_H / 2
        yo = ye + sy * (VIS_GAP_Y + VIS_RAIL_T)
        wall = box(VIS_X0 - 1.4, x1, ye + sy * VIS_GAP_Y, yo, VIS_Z0, z0)           # 位置決めの壁 (基板の表の高さまで)
        # 土台は 2 段: 基板のすぐ裏は端から VIS_FOOT_TOP だけ (はんだの先を避ける)、裏ぶた寄りは VIS_FOOT まで広げて根元を太くする
        foot = (box(VIS_X0 - 1.4, x1, ye - sy * VIS_FOOT_TOP, ye + sy * VIS_GAP_Y, zb, z0)
                .union(box(VIS_X0 - 1.4, x1, ye - sy * VIS_FOOT, ye + sy * VIS_GAP_Y, zb + VIS_FOOT_CLEAR, z0)))
        stop = box(VIS_X0 - 1.4, VIS_X0 - 0.3, ye - sy * VIS_FOOT_TOP, yo, VIS_Z0, z0)   # 左端の止め
        hx, hy = VIS_X0 + VIS_HOLE[0], sy * (VIS_H / 2 - VIS_HOLE[1])
        post = cq.Workplane("XY").workplane(offset=zb).center(hx, hy).circle(VIS_POST_R).extrude(z0 - zb)
        c = c.union(wall).union(foot).union(stop).union(post)
        c = c.cut(cq.Workplane("XY").workplane(offset=zb).center(hx, hy).circle(PILOT_CAM / 2).extrude(6.5))   # M2 下穴 (裏ぶたへ 0.7 入る)
        c = c.cut(cq.Workplane("XY").workplane(offset=zb).center(hx, hy).circle(PILOT_CAM / 2 + 0.4).extrude(0.4, taper=45))
    vents = [(-22.0 + 5.0 * i, y) for y in (-5.0, 0.0, 5.0) for i in range(7)]
    c = c.cut(cq.Workplane("XY").workplane(offset=z0).pushPoints(vents).circle(1.0).extrude(COVER_T))
    return c.intersect(stad(-COVER_OFF - 0.2, 0).extrude(D))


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
    neck = slot(NECK_W, NECK_D, FOOT_T).extrude(NECK_H + 22).cut(above)
    for sx in (-1, 1):                                                      # 外装前をロックするピン (上面から LOCK_H 出る)
        pin = cq.Workplane("XY").workplane(offset=FOOT_T).center(sx * LOCK_X, LOCK_Y).circle(LOCK_R).extrude(NECK_H + 40)
        neck = neck.union(pin.cut(above.translate((0, 0, LOCK_H / math.cos(math.radians(TILT))))))
    foot = slot(FOOT_W, FOOT_D).extrude(FOOT_T).translate((0, -3.0, 0))
    foot = foot.faces(">Z").edges().fillet(1.5)
    for sx in (-1, 1):
        x = sx * STAND_SCREW_X
        thru = cq.Workplane("XY").center(x, STAND_SCREW_Y).circle(CLR_M25 / 2).extrude(FOOT_T + NECK_H + 22)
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
    outline = st(0).difference(unary_union([Point(x, y).buffer(NOTCH_R, quad_segs=32) for x, y in clamp_positions(True)]))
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
    zb = VIS_Z0 + VIS_T
    vx = lambda u: VIS_X0 + u                  # 基板の左端からの距離 → x
    vision = (box(vx(0), vx(VIS_L), -VIS_H / 2, VIS_H / 2, VIS_Z0, zb)
              .union(box(vx(0.1), vx(10.7), -5.2, 5.2, zb, zb + 5.3))            # Grove コネクタ (裏, 横向き)
              .union(box(vx(-8.0), vx(0.1), -5.0, 5.0, zb + 0.4, zb + 5.0))      # Grove プラグ + 線の出はじめ
              .union(box(vx(11.0), vx(31.0), -6.0, 6.0, zb, zb + 2.0))           # フラッシュ / SD スロット (裏)
              .union(box(vx(-0.5), vx(6.3), -4.6, 4.6, VIS_Z0 - 3.3, VIS_Z0))    # USB-C (表)
              .union(box(vx(6.5), vx(25.0), -6.5, 6.5, VIS_Z0 - 1.5, VIS_Z0))    # チップ類 (表)
              .union(box(vx(25.8), vx(29.2), -9.8, 9.8, VIS_Z0 - 2.0, VIS_Z0))   # BOOT / RST ボタン
              .union(box(vx(31.5), vx(36.8), -11.2, 11.2, VIS_Z0 - 2.0, VIS_Z0)))  # カメラ用 FPC コネクタ
    yb, yt = XIAO_Y - XIAO_T / 2, XIAO_Y + XIAO_T / 2
    xiao = (box(XIAO_X - 8.9, XIAO_X + 8.9, yb, yt, XIAO_Z0, XIAO_Z1)
            .union(box(XIAO_X - 6.2, XIAO_X + 6.2, yb - 3.3, yb, XIAO_Z0 + 2.5, XIAO_Z1 - 7.0))      # シールド缶など (下面)
            .union(cq.Workplane("XY").workplane(offset=XIAO_Z1 - 6.0).center(XIAO_X, USB_Y).slot2D(8.94, 3.26, 0).extrude(D - XIAO_Z1 + 6.0))   # Type-C の口
            .union(box(XIAO_X - 7.3, XIAO_X + 7.3, yb - 1.5, yb, XIAO_Z1 - 3.0, XIAO_Z1))             # 口の両脇のボタン
            .union(box(XIAO_X - 8.9, XIAO_X - 6.3, yt, yt + 12.0, XIAO_Z0 + 2.0, XIAO_Z1 - 6.0))      # ピンと配線 (上へ 12mm)
            .union(box(XIAO_X + 6.3, XIAO_X + 8.9, yt, yt + 12.0, XIAO_Z0 + 2.0, XIAO_Z1 - 6.0))
            .union(box(XIAO_X - 8.9, XIAO_X + 8.9, yt, yt + 2.5, XIAO_Z0 + 2.0, XIAO_Z1 - 2.0)))     # はんだの山 (上面)
    return {"d_camera": box(CAM_X - 9.5, CAM_X + 14.5, CAM_Y - 12.5, CAM_Y + 12.5, zc, zc + 1.6 + 1.5),      # 基板 + 裏のコネクタ
            "d_vision": vision, "d_xiao": xiao}


def build_all():
    """全部品を『実物の向き(X反転済み)・組立位置(ローカル座標)』で返す。neck/foot はワールド座標。"""
    neck, foot = make_stand()
    front, rear = split_skin(make_skin())
    zh = ACR_RECESS + ACR_T + 0.1
    p = {"skin_front": front, "skin_rear": rear, "chassis": make_chassis(),
         "hc": make_honeycomb().translate((ACR_SX, 0, zh)),
         "cover": make_cover(), "acrylic": acrylic_solid().translate((ACR_SX, 0, ACR_RECESS))}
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
    export(p["skin_front"], PRINT_DIR, "MADO_S11_skin_front_white" + TILT_TAG)                     # 前面が下
    export(p["skin_rear"].translate((0, 0, -ZS)), PRINT_DIR, "MADO_S12_skin_rear_white" + TILT_TAG)  # 割り面が下
    export(p["chassis"].translate((0, 0, -RING_T)), PRINT_DIR, "MADO_P02_chassis_black")
    export(p["hc"].translate((ACR_SX, 0, -zh)), PRINT_DIR, "MADO_P03_honeycomb")
    export(flip(p["cover"], D), PRINT_DIR, "MADO_P05_back_cover_darkgrey")                  # 外面が下
    export(p["neck"].translate((0, 0, -FOOT_T)), PRINT_DIR, "MADO_P06_neck_black" + TILT_TAG)
    export(p["foot"], PRINT_DIR, "MADO_P07_foot_black")
    if not VARIANT:
        export(p["acrylic"].translate((ACR_SX, 0, -ACR_RECESS)), "acrylic", "MADO_A01_acrylic_3mm_reference", stl=False)
    # 干渉チェック
    loc = dict(p)
    loc["neck"], loc["foot"] = to_local(p["neck"]), to_local(p["foot"])
    for variant in (["skin_front", "skin_rear"],):
        names = variant + ["chassis", "hc", "cover", "acrylic", "neck", "foot", "d_camera", "d_vision", "d_xiao"]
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
