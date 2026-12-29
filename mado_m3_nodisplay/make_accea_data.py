"""ACCEA 入稿用データ (透明アクリル 3mm・裏面 黒印刷・レーザーカット) を v10/accea/ に出力する。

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


# ───────── 2層アクリル (銀/黒 1.6mm): カット + レーザー彫刻 ─────────
OUT2 = os.path.join(B.OUT, "accea_2layer")
WIN_R = B.LENS_HOLE / 2 + B.LENS_RING      # レンズの丸窓の半径 (奥のハニカムのリングと同じ径)
ENGRAVE = CMYKColor(0, 0, 0, 1)


def two_layer_shapes():
    """(外形, 丸窓, 彫刻する六角) 表から見た図"""
    import math
    from shapely.geometry import Point, Polygon
    from shapely.ops import unary_union
    outline, _, _ = B.print_shapes()
    window = Point(B.CAM_XA_2L, B.CAM_Y).buffer(WIN_R, quad_segs=64)
    hexes = []
    for x, y, af, merge in B.clear_hexes():
        if not merge:
            rr = af / math.sqrt(3)
            hexes.append(Polygon([(x + rr * math.cos(math.radians(30 + 60 * k)),
                                   y + rr * math.sin(math.radians(30 + 60 * k))) for k in range(6)]))
    return outline, window, unary_union(hexes), hexes


def main_two_layer():
    import ezdxf
    os.makedirs(OUT2, exist_ok=True)
    outline, window, eng, hexes = two_layer_shapes()

    def page2(name, title):
        w, h = B.ACR_W + 2 * MARGIN, B.ACR_H + 2 * MARGIN
        c = canvas.Canvas(os.path.join(OUT2, name), pagesize=(w * mm, h * mm))
        c.setTitle(title)
        c.translate(w / 2 * mm, h / 2 * mm)
        return c
    c = page2("01_cut_path.pdf", "MADO 2-layer acrylic cut path (outline + lens window)")
    cutline(c, outline)
    cutline(c, window)
    c.save()
    c = page2("02_engrave_K100.pdf", "MADO 2-layer acrylic engraving area (black = engrave)")
    fill(c, eng)
    c.save()
    c = page2("03_all_in_one.pdf", "MADO 2-layer acrylic cut + engrave")
    fill(c, eng)
    cutline(c, outline)
    cutline(c, window)
    c.save()
    doc = ezdxf.readfile(os.path.join(B.OUT, "acrylic", "MADO_acrylic_cut.dxf"))
    msp = doc.modelspace()
    doc.layers.add("ENGRAVE", color=5)
    msp.add_circle((B.CAM_XA_2L, B.CAM_Y), WIN_R, dxfattribs={"layer": "CUT"})
    for h in hexes:
        msp.add_lwpolyline(list(h.exterior.coords)[:-1], close=True, dxfattribs={"layer": "ENGRAVE"})
    doc.saveas(os.path.join(OUT2, "03_cut_and_engrave.dxf"))
    import cairosvg
    vw, vh = B.ACR_W + 2 * MARGIN, B.ACR_H + 2 * MARGIN
    d = lambda g: " ".join("M" + " L".join(f"{x:.3f},{-y:.3f}" for x, y in pts) + " Z" for pts in rings(g))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{vw}mm" height="{vh}mm" viewBox="{-vw / 2} {-vh / 2} {vw} {vh}">'
           f'<rect x="{-vw / 2}" y="{-vh / 2}" width="{vw}" height="{vh}" fill="#fff"/>'
           f'<path d="{d(outline)}" fill="#c4c6c8" stroke="#111" stroke-width="0.15"/>'
           f'<path d="{d(window)}" fill="#111"/><path d="{d(eng)}" fill="#111"/></svg>')
    cairosvg.svg2png(bytestring=svg.encode(), write_to=os.path.join(OUT2, "preview_front_view.png"), dpi=600)
    b = outline.bounds
    hx = [af for _, _, af, m in B.clear_hexes() if not m]
    spec = f"""MADO 前面パネル (2層アクリル 銀/黒)  入稿メモ (ACCEA 向け)
==========================================================
※ ACCEA の入稿規定と素材の仕様は未確認です。下の「確認してほしいこと」を店舗に聞いてから入稿してください。

■ 仕様
  材料      : 2層アクリル 銀/黒  厚さ 1.6 mm (表が銀、下地と断面が黒)
  仕上がり  : {b[2] - b[0]:.1f} x {b[3] - b[1]:.1f} mm の長円 (両端 R{B.ACR_H / 2:.2f}) + 外周に R{B.NOTCH_R} の半円の切り欠き 6 か所
  開口      : レンズ用の丸穴 直径 {2 * WIN_R:.1f} mm (中心は板の中心から 左へ {-B.CAM_XA_2L:.1f} mm, 下へ {-B.CAM_Y:.1f} mm)
  彫刻      : 表の銀の層を六角形に彫って黒を出す。{len(hx)} 個, 対辺 {min(hx):.2f}～{max(hx):.2f} mm, ピッチ {B.TR_PITCH:.2f} mm
              (丸穴の右に並ぶ。右へ行くほど小さい)
  カット    : 外周 + 丸穴。希望公差 ±0.15 mm
  数量      : 1 枚 (試作)

■ ファイル (すべて原寸・ベクター・表から見た向き。反転は不要。原点はアートボード中央、余白 {MARGIN:.0f} mm)
  01_cut_path.pdf          カット線 (外周と丸穴。特色 CutContour, 線幅 0.1 mm)
  02_engrave_K100.pdf      彫刻範囲 (黒 K100 で塗った所を彫る)
  03_all_in_one.pdf        カット線 + 彫刻を重ねた確認用
  03_cut_and_engrave.dxf   同じ内容の DXF (レイヤー CUT = カット, ENGRAVE = 彫刻の輪郭。円弧つき)
  preview_front_view.png   仕上がりイメージ (銀の色は仮)

■ 本体側
  この板は 1.6 mm なので、3 mm の透明アクリル用の本体には合いません。
  本体は v10/print_front_1.6mm/ の STL を使ってください (MADO_ACR_T=1.6 python build.py で出力)。
  丸穴の奥には黒いハニカム部品のリングが見えます。ハニカムは黒で印刷してください。

■ 確認してほしいこと
  1. 2層アクリル (銀/黒) の表面仕上げ (マット / ヘアライン / 光沢) と、実物サンプルの有無
  2. 外周の自由形状カット + 内側の丸穴 + 彫刻 を 1 枚から頼めるか
  3. 彫刻できる最小の大きさ (このデータは六角の対辺 最小 {min(hx):.2f} mm, 隣との間隔 最小 約 {B.TR_PITCH * (1 - B.TR_MAX) / 2:.2f} mm)
  4. 入稿形式 (AI 必須か、PDF / DXF でよいか)。カット線と彫刻の色・レイヤーの指定
  5. カットの寸法公差と、R{B.NOTCH_R} の切り欠きが加工できるか
  6. 彫った面の仕上がり (黒の濃さ、段差、ざらつき) と、切り口の色
  7. 保護フィルムの有無、表面の傷つきやすさ
"""
    open(os.path.join(OUT2, "README_入稿メモ.txt"), "w", encoding="utf-8").write(spec)
    print(spec)


if __name__ == "__main__":
    main()
    main_two_layer()
