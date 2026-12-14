"""ACCEA 入稿用データ (透明アクリル 3mm・裏面 黒印刷・レーザーカット) を v8/accea/ に出力する。

    python make_accea_data.py

形状は build.py の print_shapes() / acrylic_solid() から取る (先に python build.py を実行しておく)。
PDF はベクター・原寸(mm)・CMYK。黒は K100、カット線は特色 "CutContour" (M100) の細線。
※ ACCEA の入稿規定はこちらで確認できていない。レイヤー名・特色名・塗り足し量は店舗の指示に合わせて直すこと。
"""
import os
import shutil

from reportlab.lib.colors import CMYKColor, CMYKColorSep
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

import build as B

OUT = os.path.join(B.OUT, "accea")
BLEED = 2.0        # 塗り足し (カット線の外へ黒をはみ出させる量)
MARGIN = 10.0      # アートボードの余白
K100 = CMYKColor(0, 0, 0, 1)
CUT = CMYKColorSep(0, 1, 0, 0, spotName="CutContour")


def rings(geom, mirror=False):
    sx = -1 if mirror else 1
    for p in getattr(geom, "geoms", [geom]):
        for r in [p.exterior] + list(p.interiors):
            yield [(sx * x, y) for x, y in list(r.coords)[:-1]]


def path(c, geom, mirror=False):
    p = c.beginPath()
    for pts in rings(geom, mirror):
        p.moveTo(pts[0][0] * mm, pts[0][1] * mm)
        for x, y in pts[1:]:
            p.lineTo(x * mm, y * mm)
        p.close()
    return p


def page(name, title):
    w, h = B.ACR_W + 2 * MARGIN, B.ACR_H + 2 * MARGIN
    c = canvas.Canvas(os.path.join(OUT, name), pagesize=(w * mm, h * mm))
    c.setTitle(title)
    c.translate(w / 2 * mm, h / 2 * mm)          # 原点 = アクリルの中心
    return c


def fill(c, geom, mirror=False):
    c.setFillColor(K100)
    c.drawPath(path(c, geom, mirror), fill=1, stroke=0, fillMode=0)     # 0 = even-odd


def cutline(c, outline, mirror=False):
    c.setStrokeColor(CUT)
    c.setLineWidth(0.1 * mm)
    c.drawPath(path(c, outline, mirror), fill=0, stroke=1)


def main():
    os.makedirs(OUT, exist_ok=True)
    outline, clear, black = B.print_shapes()
    black_bleed = outline.buffer(BLEED, quad_segs=32).difference(clear)
    for mirror, tag in ((False, "front_view"), (True, "MIRRORED_for_back_print")):
        c = page(f"01_print_black_K100_{tag}.pdf", "MADO acrylic print (black K100)")
        fill(c, black_bleed, mirror)
        c.save()
        c = page(f"02_white_plate_{tag}.pdf", "MADO acrylic white plate (same area as black, no bleed)")
        fill(c, black, mirror)
        c.save()
        c = page(f"03_cut_path_{tag}.pdf", "MADO acrylic cut path")
        cutline(c, outline, mirror)
        c.save()
        c = page(f"04_all_in_one_{tag}.pdf", "MADO acrylic print + cut path")
        fill(c, black_bleed, mirror)
        cutline(c, outline, mirror)
        c.save()
    shutil.copy(os.path.join(B.OUT, "acrylic", "MADO_acrylic_cut.dxf"), os.path.join(OUT, "03_cut_path_front_view.dxf"))
    # 確認用の画像 (表から見た仕上がり)
    import cairosvg
    vw, vh = B.ACR_W + 2 * MARGIN, B.ACR_H + 2 * MARGIN
    d = lambda g: " ".join("M" + " L".join(f"{x:.3f},{-y:.3f}" for x, y in pts) + " Z" for pts in rings(g))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{vw}mm" height="{vh}mm" viewBox="{-vw / 2} {-vh / 2} {vw} {vh}">'
           f'<rect x="{-vw / 2}" y="{-vh / 2}" width="{vw}" height="{vh}" fill="#fff"/>'
           f'<path d="{d(black_bleed)}" fill="#000" fill-rule="evenodd"/>'
           f'<path d="{d(outline)}" fill="none" stroke="#e6007e" stroke-width="0.15"/></svg>')
    cairosvg.svg2png(bytestring=svg.encode(), write_to=os.path.join(OUT, "preview_front_view.png"), dpi=600)
    b = outline.bounds
    hx = [af for _, _, af, m in B.clear_hexes() if not m]
    spec = f"""MADO 前面アクリル  入稿メモ (ACCEA 向け)
==========================================
※ ACCEA の入稿規定は未確認です。下の「確認してほしいこと」を店舗に聞いてから入稿してください。

■ 仕様
  材料      : 透明アクリル 厚さ 3 mm
  仕上がり  : {b[2] - b[0]:.1f} x {b[3] - b[1]:.1f} mm の長円 (両端 R{B.ACR_H / 2:.2f}) + 外周に R{B.NOTCH_R} の半円の切り欠き 6 か所
  印刷      : 裏面に黒ベタ (K100)。表から見て左側は透明 (インク無し)。
              透明と黒の境目は六角形の抜き (ピッチ {B.TR_PITCH:.2f} mm, 抜きの大きさ {min(hx):.2f}～{max(hx):.2f} mm, 黒の線の最小幅 約 {B.TR_PITCH * (1 - B.TR_MAX) / 2:.2f} mm)
  カット    : レーザーカット。希望公差 ±0.15 mm (本体のポケットは片側 0.15 mm の余裕)
  数量      : 1 枚 (試作)

■ ファイル (すべて原寸・ベクター・CMYK。原点はアートボード中央、余白 {MARGIN:.0f} mm)
  01_print_black_K100_*.pdf   黒の印刷データ。カット線の外へ {BLEED:.0f} mm の塗り足しつき
  02_white_plate_*.pdf        白版が必要な場合用 (黒と同じ範囲・塗り足し無し)。不要なら使わない
  03_cut_path_*.pdf / .dxf    カット線のみ (特色 CutContour, 線幅 0.1 mm)。DXF は円弧つき
  04_all_in_one_*.pdf         黒 + カット線を重ねた確認用
  preview_front_view.png      表から見た仕上がりイメージ

  *_front_view              = 表 (お客さんが見る側) から見た向き
  *_MIRRORED_for_back_print = 裏面に刷るために左右反転済み
  → どちらを渡すかは店舗の指定に合わせる。両方渡すと二重に反転される恐れがあるので片方だけ。

■ 確認してほしいこと
  1. 透明アクリル 3 mm への裏刷り (UV 印刷) + 自由形状のレーザーカットを 1 枚から頼めるか
  2. 入稿形式 (AI 必須か、PDF でよいか)。レイヤー名・カット線の色や線幅の指定
  3. 反転はどちらがやるか (表から見た図で入稿するか、反転済みで入稿するか)
  4. 黒ベタの裏に白版が要るか (黒だけで透けないか)
  5. 印刷できる最小の線幅・抜き (このデータは黒線 最小 約 {B.TR_PITCH * (1 - B.TR_MAX) / 2:.2f} mm, 抜き 最小 {min(hx):.2f} mm)
  6. カット線ぎりぎりまでの印刷 (フチなし) と、塗り足し量の指定
  7. カットの寸法公差と、R{B.NOTCH_R} の切り欠きが加工できるか
  8. 印刷とカットの位置ずれの目安 (透明部のまわりの黒枠は {B.CLEAR_BORDER:.1f} mm 幅。うち約 1 mm は本体の縁に隠れる)
"""
    open(os.path.join(OUT, "README_入稿メモ.txt"), "w", encoding="utf-8").write(spec)
    print(spec)


if __name__ == "__main__":
    main()
