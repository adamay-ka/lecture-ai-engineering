"""カメラまわりの修正箇所の図 (修正前 = v8 初版の値をここに直書き, 修正後 = build.py の現在値)。
    python render/diagram_camera_fix.py  →  render/v8_camera_fix.png"""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Circle, Rectangle, FancyBboxPatch, FancyArrowPatch
import build as B

for f in ("/usr/share/fonts/opentype/ipafont-gothic/ipagp.ttf", "/usr/share/fonts/truetype/fonts-japanese-gothic.ttf"):
    if os.path.exists(f):
        font_manager.fontManager.addfont(f)
        plt.rcParams["font.family"] = font_manager.FontProperties(fname=f).get_name()
        break

OLD = dict(cx=-17.5, cy=-0.5, lens=15.0, holes=[(-10.5, 0.0), (10.5, 0.0), (-10.5, 12.5), (10.5, 12.5)],
           board=(-12.5, 12.5, -9.5, 14.5), conn="top", screw_z="中央")
NEW = dict(cx=B.CAM_X, cy=B.CAM_Y, lens=B.LENS_HOLE, holes=B.CAM_HOLES,
           board=(-9.5, 14.5, -12.5, 12.5), conn="right", screw_z="後ろ寄り")
RED, GRN, GREY = "#d1242f", "#1a7f37", "#8c959f"


def draw(ax, P, col, title):
    w, h = B.W - 2 * (B.WALL + 0.3), B.H - 2 * (B.WALL + 0.3)
    r, c = h / 2, w / 2 - h / 2
    t = [math.radians(-90 + 180 * i / 40) for i in range(41)]
    xs = [c + r * math.cos(u) for u in t] + [-c - r * math.cos(u) for u in t[::-1]]
    ys = [r * math.sin(u) for u in t] + [r * math.sin(u) for u in t]
    ys = [r * math.sin(u) for u in t] + [-r * math.sin(u) for u in t[::-1]][::-1]
    ax.fill(xs, [r * math.sin(u) for u in t] + [r * math.sin(u) for u in t[::-1]], fc="#f3f4f6", ec="#24292f", lw=1.2)
    cx, cy = P["cx"], P["cy"]
    ax.add_patch(Circle((cx, cy), P["lens"] / 2, fc="white", ec=col, lw=2))
    ax.add_patch(Circle((cx, cy), 17.3 / 2, fc="none", ec=GREY, lw=1, ls=":"))
    ax.plot([cx - 2, cx + 2], [cy, cy], color=GREY, lw=0.8); ax.plot([cx, cx], [cy - 2, cy + 2], color=GREY, lw=0.8)
    b = P["board"]
    ax.add_patch(Rectangle((cx + b[0], cy + b[2]), b[1] - b[0], b[3] - b[2], fc="none", ec="#0969da", lw=1.2, ls="--"))
    if P["conn"] == "top":
        ax.add_patch(Rectangle((cx - 9, cy + b[3] - 3.2), 18, 3.2, fc="#0969da", alpha=0.35, ec="none"))
        ax.add_patch(FancyArrowPatch((cx, cy + b[3]), (cx, cy + b[3] + 5.5), arrowstyle="-|>", mutation_scale=14, color="#0969da", lw=2))
        ax.text(cx + 1.5, cy + b[3] + 3.6, "ケーブルが上へ出る → 内壁に当たる", color="#0969da", fontsize=10, va="center")
    else:
        ax.add_patch(Rectangle((cx + b[1] - 3.2, cy - 9), 3.2, 18, fc="#0969da", alpha=0.35, ec="none"))
        ax.add_patch(FancyArrowPatch((cx + b[1], cy), (cx + b[1] + 8, cy), arrowstyle="-|>", mutation_scale=14, color="#0969da", lw=2))
        ax.text(cx + b[1] + 1.0, cy + 2.2, "ケーブル →", color="#0969da", fontsize=9)
    for hx, hy in P["holes"]:
        ax.add_patch(Circle((cx + hx, cy + hy), 2.4, fc=col, alpha=0.30, ec=col, lw=1.5))
        ax.add_patch(Circle((cx + hx, cy + hy), 0.8, fc="white", ec=col, lw=1))
    for x, y in B.clamp_positions():
        ax.add_patch(Circle((x, y), 1.2, fc="white", ec=GREY, lw=0.8))
    ax.axhline(B.H / 2 - B.WALL, color="#24292f", lw=0.6, ls="-."); ax.axhline(-B.H / 2 + B.WALL, color="#24292f", lw=0.6, ls="-.")
    ax.text(45, B.H / 2 - B.WALL + 0.4, "外装の内壁", fontsize=8, ha="right", va="bottom", color="#24292f")
    ax.set_xlim(-46, 46); ax.set_ylim(-20, 22); ax.set_aspect("equal"); ax.axis("off")
    ax.set_title(title, fontsize=13, color=col, loc="left", fontweight="bold")


def dim(ax, p0, p1, txt, col, off=(0, 0), ha="center", va="center"):
    ax.annotate("", p0, p1, arrowprops=dict(arrowstyle="<->", color=col, lw=1.2))
    ax.text((p0[0] + p1[0]) / 2 + off[0], (p0[1] + p1[1]) / 2 + off[1], txt, color=col, fontsize=10, ha=ha, va=va,
            bbox=dict(fc="white", ec="none", pad=1.0))


fig, axs = plt.subplots(2, 1, figsize=(11, 10.6), gridspec_kw=dict(hspace=0.10))
draw(axs[0], OLD, RED, "修正前（印刷していただいたシャーシ）")
cx, cy = OLD["cx"], OLD["cy"]
dim(axs[0], (cx - 10.5, cy + 6.3), (cx + 10.5, cy + 6.3), "21", RED, (0, 0))
dim(axs[0], (cx - 15.5, cy), (cx - 15.5, cy + 12.5), "12.5", RED, (-2.6, 0))
axs[0].text(cx + 14, cy - 6.5, "レンズ穴 φ15\n（レンズの頭 φ17.3 が通らない）", color=RED, fontsize=10, va="center")
axs[0].text(cx + 14, cy + 2.5, "← 穴の1列がレンズの真横\n   （実物はレンズが2列の間）", color=RED, fontsize=10, va="center")
draw(axs[1], NEW, GRN, "修正後（カメラを 90° 回して横向き ＝ A案）")
cx, cy = NEW["cx"], NEW["cy"]
dim(axs[1], (cx - 7.5, cy - 15.3), (cx + 6.0, cy - 15.3), "13.5（12.5 から +1）", GRN, (0, -1.6))
dim(axs[1], (cx - 12.0, cy - 10.5), (cx - 12.0, cy + 10.5), "21", GRN, (-2.0, 0))
dim(axs[1], (cx - 7.5, cy + 15.3), (cx, cy + 15.3), "7.5", GRN, (0, 1.4))
dim(axs[1], (cx, cy + 15.3), (cx + 6.0, cy + 15.3), "6.0", GRN, (0, 1.4))
axs[1].text(cx + 26, cy - 6, "レンズ穴 φ19\nレンズは穴の2列の間\n（コネクタ側の列から 6.0）", color=GRN, fontsize=10, va="center")
axs[1].text(cx + 26, cy + 8.5, f"レンズ中心: 板の中心から左へ {-cx:.1f}\n（前は 17.5）。上下は中央（前は 0.5 下）", color=GRN, fontsize=10, va="center", ha="left")
leg = ("凡例:  色つきの丸 = カメラ取付のスタンドオフ（M2）   青の破線 = カメラ基板 25×24   青の帯 = ケーブルのコネクタ\n"
       "        灰色の点線 = レンズの頭 φ17.3   灰色の小丸 = シャーシを外装に留める M2 穴（変更なし）   図は正面から見た向き、単位 mm")
fig.text(0.06, 0.035, leg, fontsize=9, color="#57606a", va="bottom")
fig.suptitle("MADO v8 シャーシ：カメラ取付の修正箇所", fontsize=15, x=0.06, ha="left", y=0.965)
fig.savefig(os.path.join(HERE, "v8_camera_fix.png"), dpi=130, bbox_inches="tight", facecolor="white")
print("ok")
