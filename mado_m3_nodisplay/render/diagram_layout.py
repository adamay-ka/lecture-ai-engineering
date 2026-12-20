"""内部の配置図 (裏ぶたを外して後ろから見た図 + 上から見た断面)。数値は build.py の現在値。
    python render/diagram_layout.py  →  render/v9_layout.png"""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Circle, Rectangle, Polygon
import build as B

for f in ("/usr/share/fonts/opentype/ipafont-gothic/ipagp.ttf", "/usr/share/fonts/truetype/fonts-japanese-gothic.ttf"):
    if os.path.exists(f):
        font_manager.fontManager.addfont(f)
        plt.rcParams["font.family"] = font_manager.FontProperties(fname=f).get_name()
        break

CAM, VIS, XIA, SCR, GREY, INK = "#1a7f37", "#0969da", "#bc4c00", "#d1242f", "#8c959f", "#24292f"


def stadium(w, h, n=40):
    r, c = h / 2, (w - h) / 2
    pts = [(c + r * math.cos(a), r * math.sin(a)) for a in [math.pi * (-0.5 + i / n) for i in range(n + 1)]]
    pts += [(-c + r * math.cos(a), r * math.sin(a)) for a in [math.pi * (0.5 + i / n) for i in range(n + 1)]]
    return pts


fig, (a1, a2) = plt.subplots(2, 1, figsize=(13, 9.6), gridspec_kw=dict(height_ratios=[1, 1.12]))
# 後ろから見るので x を反転して描く (ローカル +x = 正面から見て右 = 後ろから見て左)
R = lambda x0, x1, y0, y1, **k: Rectangle((-x1, y0), x1 - x0, y1 - y0, **k)

# ── 図1: 後ろから ──
a1.add_patch(Polygon(stadium(B.W, B.H), closed=True, fc="#f6f8fa", ec=INK, lw=1.6))
a1.add_patch(Polygon(stadium(B.W - 2 * B.WALL, B.H - 2 * B.WALL), closed=True, fc="white", ec=GREY, lw=0.8))
a1.add_patch(Polygon(stadium(B.W - 2 * B.COVER_OFF - 0.4, B.H - 2 * B.COVER_OFF - 0.4), closed=True, fc="none", ec=GREY, lw=0.8, ls="--"))
a1.add_patch(R(B.CAM_X - 9.5, B.CAM_X + 14.5, -12.5, 12.5, fc="#dafbe1", ec=CAM, lw=1.2))
a1.add_patch(Circle((-B.CAM_X, B.CAM_Y), B.LENS_HOLE / 2, fc="none", ec=CAM, lw=0.9, ls=":"))
for dx, dy in B.CAM_HOLES:
    a1.add_patch(Circle((-(B.CAM_X + dx), B.CAM_Y + dy), 1.1, fc="white", ec=CAM, lw=1.0))
vx0, vx1 = B.VIS_X0, B.VIS_X0 + B.VIS_L
a1.add_patch(R(vx0, vx1, -10, 10, fc="#ddf4ff", ec=VIS, lw=1.6, alpha=0.85))
a1.add_patch(R(vx0 + 0.1, vx0 + 10.7, -5.2, 5.2, fc="#b6e3ff", ec=VIS, lw=1.0))
a1.add_patch(R(vx0 - 8, vx0 + 0.1, -5.0, 5.0, fc="none", ec=VIS, lw=1.0, ls="--"))
a1.add_patch(R(vx0 + 31.5, vx0 + 36.8, -11.2, 11.2, fc="none", ec=VIS, lw=1.0, ls=":"))
for sy in (-1, 1):
    a1.add_patch(R(vx0 + B.VIS_RAIL[0], vx0 + B.VIS_RAIL[1], sy * 10.6 - 1.0, sy * 10.6 + 1.0, fc=INK, ec="none", alpha=0.75))
    a1.add_patch(R(vx0 - 1.4, vx0 - 0.2, sy * 10 - (1.85 if sy > 0 else -1.85), sy * 10 + (1.6 if sy > 0 else -1.6), fc=INK, ec="none", alpha=0.75))
yb, yt = B.XIAO_Y - 0.6, B.XIAO_Y + 0.6
a1.add_patch(R(B.XIAO_X - 8.9, B.XIAO_X + 8.9, yb, yt, fc=XIA, ec=XIA))
a1.add_patch(R(B.XIAO_X - 4.47, B.XIAO_X + 4.47, yb - 3.26, yb, fc="#ffd8b5", ec=XIA, lw=1.4))
for sx in (-1, 1):
    a1.add_patch(R(B.XIAO_X + sx * 7.62 - 1.27, B.XIAO_X + sx * 7.62 + 1.27, yt, yt + 8.5, fc="none", ec=XIA, lw=1.0, ls="--"))
a1.add_patch(R(B.XIAO_BLK_X - B.XIAO_BLK_W / 2, B.XIAO_BLK_X + B.XIAO_BLK_W / 2, B.XIAO_Y - 2.8, B.XIAO_Y + 2.8, fc="none", ec=INK, lw=1.0, ls=":"))
for x, y, _ in B.ts_positions():
    a1.add_patch(Circle((-x, y), B.COL_D / 2, fc="#ffebe9", ec=SCR, lw=1.3))
    a1.add_patch(Circle((-x, y), 1.25, fc=SCR, ec="none"))
T = dict(fontsize=11, va="center")
a1.annotate("カメラ基板 (横向き)\nねじ穴 21 × 13.5", (-(B.CAM_X - 6), 11.5), (40, 23), color=CAM, ha="center", arrowprops=dict(arrowstyle="-", color=CAM), **T)
a1.annotate("Vision AI V2 (40 × 20)\n手前の面 = Grove コネクタのある裏面", (-(vx0 + 26), 4), (6, 24), color=VIS, ha="center", arrowprops=dict(arrowstyle="-", color=VIS), **T)
a1.annotate("Grove プラグと線の出口\n(右へ 8 mm の空き)", (-(vx0 - 4), 0), (56, 3), color=VIS, ha="left", arrowprops=dict(arrowstyle="-", color=VIS), **T)
a1.annotate("カメラ用 FPC コネクタ\n(Vision の奥の面)", (-(vx0 + 34), -11), (-6, -23), color=VIS, ha="center", arrowprops=dict(arrowstyle="-", color=VIS), **T)
a1.annotate("上下のレール (裏ぶた側)\nGrove 側を先頭に、横からすべらせて入れる", (-(vx0 + 13), -10.8), (34, -23), color=INK, ha="center", arrowprops=dict(arrowstyle="-", color=INK), **T)
a1.annotate("XIAO: Type-C の口\n裏ぶたの穴 9.3 × 3.6 にぴったり", (-B.XIAO_X, yb - 2), (-56, -12), color=XIA, ha="right", arrowprops=dict(arrowstyle="-", color=XIA), **T)
a1.annotate("ピンと配線は上へ\n(まわりに柱や壁なし)", (-(B.XIAO_X + 7.6), yt + 6), (-56, 10), color=XIA, ha="right", arrowprops=dict(arrowstyle="-", color=XIA), **T)
a1.annotate("通しねじ M2.5 × 25 (4本)\n裏ぶた → 外装後 → シャーシ", (-B.ts_positions()[0][0], B.ts_positions()[0][1]), (-42, 24), color=SCR, ha="center", arrowprops=dict(arrowstyle="-", color=SCR), **T)
a1.set_xlim(-82, 82); a1.set_ylim(-27, 28); a1.set_aspect("equal"); a1.axis("off")
a1.set_title("① 裏ぶたを外して、後ろから見た配置", loc="left", fontsize=14, pad=4)

# ── 図2: 上から見た断面 (y=XIAO の高さあたり)。下が前面 ──
z = lambda zz: zz
a2.add_patch(Rectangle((-B.W / 2, 0), B.W, B.D, fc="#f6f8fa", ec=INK, lw=1.6))
a2.add_patch(Rectangle((-B.W / 2 + B.WALL, B.RING_T), B.W - 2 * B.WALL, B.D - B.COVER_T - B.RING_T, fc="white", ec="none"))
a2.plot([-B.W / 2, B.W / 2], [B.ZS, B.ZS], color=GREY, lw=0.8, ls="--")
zh = B.ACR_RECESS + B.ACR_T + 0.1
a2.add_patch(Rectangle((-B.ACR_SX - B.ACR_W / 2, B.ACR_RECESS), B.ACR_W, B.ACR_T, fc="#d0ebff", ec=GREY, lw=0.6))
a2.add_patch(Rectangle((-B.ACR_SX - B.ACR_W / 2, zh), B.ACR_W, B.HC_T, fc="#d0d7de", ec=GREY, lw=0.6, hatch="xx"))
a2.add_patch(Rectangle((-(B.W / 2 - B.WALL - 0.3), B.RING_T), B.W - 2 * B.WALL - 0.6, B.FRAME_T, fc=INK, ec="none"))
zc = B.RING_T + B.FRAME_T + B.CAM_STANDOFF
a2.add_patch(R(B.CAM_X - 9.5, B.CAM_X + 14.5, zc, zc + 1.6, fc=CAM, ec=CAM))
a2.add_patch(R(B.CAM_X - 8.6, B.CAM_X + 8.6, B.ACR_RECESS + B.ACR_T + 0.6, zc, fc="#dafbe1", ec=CAM, lw=1.0))
a2.add_patch(R(B.CAM_X + 9.5, B.CAM_X + 14.5, zc - 2.5, zc, fc="#dafbe1", ec=CAM, lw=1.0))
zv = B.VIS_Z0
a2.add_patch(R(vx0, vx1, zv, zv + B.VIS_T, fc=VIS, ec=VIS))
a2.add_patch(R(vx0 + 0.1, vx0 + 10.7, zv + B.VIS_T, zv + B.VIS_T + 5.3, fc="#b6e3ff", ec=VIS, lw=1.0))
a2.add_patch(R(vx0 - 8, vx0 + 0.1, zv + B.VIS_T + 0.4, zv + B.VIS_T + 5.0, fc="none", ec=VIS, lw=1.0, ls="--"))
a2.add_patch(R(vx0 - 0.5, vx0 + 6.3, zv - 3.3, zv, fc="#b6e3ff", ec=VIS, lw=1.0))
a2.add_patch(R(vx0 + 31.5, vx0 + 36.8, zv - 2.0, zv, fc="#b6e3ff", ec=VIS, lw=1.0))
# FPC の通り道 (目安)
fx0, fx1 = -(B.CAM_X + 14.5), -(vx0 + 36.8)
xr = -(vx1 + 3.5)
a2.plot([fx0, xr + 3, xr, xr, xr + 3, fx1], [zc - 1.2, zc - 1.2, zc + 1.8, zv - 4.0, zv - 1.0, zv - 1.0], color=CAM, lw=2.2, ls=(0, (4, 2)))
a2.add_patch(R(B.XIAO_X - 8.9, B.XIAO_X + 8.9, B.XIAO_Z0, B.XIAO_Z1, fc="#ffd8b5", ec=XIA, lw=1.4))
a2.add_patch(R(B.XIAO_X - 4.47, B.XIAO_X + 4.47, B.XIAO_Z1 - 6.0, B.D, fc=XIA, ec=XIA))
a2.add_patch(R(B.XIAO_BLK_X - B.XIAO_BLK_W / 2, B.XIAO_BLK_X + B.XIAO_BLK_W / 2, B.RING_T + B.FRAME_T, B.XIAO_Z0 + B.XIAO_GRIP, fc=INK, ec="none"))
a2.add_patch(Rectangle((-(B.W / 2 - B.COVER_OFF - 0.2), B.D - B.COVER_T), B.W - 2 * B.COVER_OFF - 0.4, B.COVER_T, fc="#57606a", ec="none", alpha=0.55))
for x, y, _ in B.ts_positions()[::2]:
    a2.add_patch(Rectangle((-x - 1.25, B.D - B.TS_HEAD_D - 25), 2.5, 25, fc=SCR, ec="none", alpha=0.8))
    a2.add_patch(Rectangle((-x - 2.3, B.D - B.TS_HEAD_D), 4.6, B.TS_HEAD_D, fc=SCR, ec="none", alpha=0.8))
a2.annotate("アクリル → ハニカム → シャーシ (黒い板)", (-30, 6), (-62, 4), color=INK, ha="right", arrowprops=dict(arrowstyle="-", color=INK), **T)
a2.annotate("カメラ基板\n(レンズは前へ)", (-(B.CAM_X + 2), zc + 0.8), (62, 14), color=CAM, ha="left", arrowprops=dict(arrowstyle="-", color=CAM), **T)
a2.annotate("FPC ケーブルの通り道 (目安)\nカメラから出て U ターンし Vision へ", (xr, 23.5), (-30, 45), color=CAM, ha="center", arrowprops=dict(arrowstyle="-", color=CAM), **T)
a2.annotate("Vision AI V2\n裏ぶたとの間 5.8 mm に Grove コネクタ", (-(vx0 + 20), zv + 0.6), (62, 27), color=VIS, ha="left", arrowprops=dict(arrowstyle="-", color=VIS), **T)
a2.annotate("Grove プラグ", (-(vx0 - 4), zv + 4), (62, 35), color=VIS, ha="left", arrowprops=dict(arrowstyle="-", color=VIS), **T)
a2.annotate("XIAO (21 × 17.8)\nType-C の口が裏ぶたの外面とそろう", (-B.XIAO_X, 30), (-62, 33), color=XIA, ha="right", arrowprops=dict(arrowstyle="-", color=XIA), **T)
a2.annotate("反対端の受け (シャーシ)\n幅 5.8 mm だけを 1.8 mm はさむ", (-B.XIAO_X, 14), (-62, 15), color=INK, ha="right", arrowprops=dict(arrowstyle="-", color=INK), **T)
a2.annotate("通しねじ", (-B.ts_positions()[0][0] - 1.2, 24), (-62, 24), color=SCR, ha="right", arrowprops=dict(arrowstyle="-", color=SCR), **T)
a2.annotate("裏ぶた", (20, B.D - 1.5), (20, 45), color=INK, ha="center", arrowprops=dict(arrowstyle="-", color=INK), **T)
a2.text(0, -4.5, "↓ 前面 (アクリルの窓)", ha="center", fontsize=11, color=GREY)
a2.set_xlim(-95, 95); a2.set_ylim(-7, 49); a2.set_aspect("equal"); a2.axis("off")
a2.set_title("② 上から見た断面 (下が前面、上が背面)", loc="left", fontsize=14, pad=4)
fig.suptitle(f"MADO v9 内部の配置  外形 {B.W:.0f} × {B.H:.0f} × {B.D:.0f} mm", fontsize=15, x=0.06, ha="left", y=0.985)
fig.tight_layout(rect=(0, 0, 1, 0.97))
fig.savefig(os.path.join(HERE, "v9_layout.png"), dpi=120, bbox_inches="tight", facecolor="white")
print("ok")
