#!/usr/bin/env python3
"""IPA 公開の応用情報技術者試験 過去問 PDF を、アプリ用データ(public/data)に変換する。

使い方:
    pip install pymupdf pillow numpy   # ほかに tesseract-ocr と日本語データ(jpn)が必要
    python tools/build_data.py --download      # PDF を tools/pdf/ に取得してから変換
    python tools/build_data.py                 # 取得済みの PDF だけを変換

科目A(午前)は 1 問ごとに切り出した画像と正解、科目B(午後)は 1 問ごとのページ画像と
解答例・採点講評のテキストを出力する。出典は IPA(https://www.ipa.go.jp/shiken/mondai-kaiotu/)。
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pymupdf as fitz
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PDF_DIR = Path(__file__).resolve().parent / "pdf"
OUT = ROOT / "public" / "data"
BASE = "https://www.ipa.go.jp/shiken/mondai-kaiotu/"

# 試験回 → IPA サイト上のディレクトリ
EXAMS = {
    "2025r07a": "nl10bi0000009lh8-att",
    "2025r07h": "nl10bi0000009lh8-att",
    "2024r06a": "m42obm000000afqx-att",
    "2024r06h": "m42obm000000afqx-att",
    "2023r05a": "ps6vr70000010d6y-att",
    "2023r05h": "ps6vr70000010d6y-att",
    "2022r04a": "gmcbt80000008smf-att",
    "2022r04h": "gmcbt80000009sgk-att",
    "2021r03a": "gmcbt8000000apad-att",
    "2021r03h": "gmcbt8000000d5ru-att",
    "2020r02o": "gmcbt8000000d05l-att",
    "2019r01a": "gmcbt8000000dict-att",
    "2019h31h": "gmcbt8000000ddiw-att",
}
PM_EXAMS = 8
DEBUG = False
KINDS = ["am_qs", "am_ans", "pm_qs", "pm_ans", "pm_cmnt"]

PM_FIELDS = {
    1: "情報セキュリティ", 2: "経営戦略", 3: "プログラミング", 4: "システムアーキテクチャ",
    5: "ネットワーク", 6: "データベース", 7: "組込みシステム開発", 8: "情報システム開発",
    9: "プロジェクトマネジメント", 10: "サービスマネジメント", 11: "システム監査",
}

# 午前の問番号 → 分野(出題順はほぼ固定だが回によって 1 問前後するため目安)
AM_CATS = [
    (7, "kiso"), (14, "comp"), (23, "soft"), (30, "db"), (35, "nw"), (45, "sec"),
    (50, "dev"), (54, "pm"), (60, "sm"), (66, "st"), (74, "mg"), (80, "law"),
]
KANA = "アイウエ"


def exam_label(exam: str) -> str:
    era = {"h31": "平成31年度", "r01": "令和元年度"}.get(exam[4:7]) or f"令和{int(exam[5:7])}年度"
    season = {"h": "春期", "a": "秋期", "o": "10月"}[exam[7]]
    return f"{era} {season}"


def am_cat(no: int) -> str:
    return next(c for upper, c in AM_CATS if no <= upper)


def download() -> None:
    PDF_DIR.mkdir(exist_ok=True)
    for exam, d in EXAMS.items():
        for kind in KINDS:
            dest = PDF_DIR / f"{exam}_ap_{kind}.pdf"
            if dest.exists() and dest.stat().st_size > 0:
                continue
            url = f"{BASE}{d}/{dest.name}"
            print("取得:", url)
            with urllib.request.urlopen(url) as r:
                dest.write_bytes(r.read())


def page_image(page: fitz.Page) -> Image.Image:
    """問題冊子はスキャン画像なので、埋め込み画像の解像度でグレースケール化して取り出す"""
    imgs = page.get_images()
    zoom = imgs[0][2] / page.rect.width if imgs else 2.78
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), colorspace=fitz.csGRAY)
    return Image.frombytes("L", (pix.width, pix.height), pix.samples)


def save_webp(img: Image.Image, dest: Path, width: int, quality: int) -> None:
    if img.width > width:
        img = img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, "WEBP", quality=quality, method=6)


def ocr(img: Image.Image, psm: int) -> str:
    with tempfile.NamedTemporaryFile(suffix=".png") as f:
        img.save(f.name)
        r = subprocess.run(["tesseract", f.name, "-", "-l", "jpn", "--psm", str(psm)], capture_output=True, text=True, env={**os.environ, "OMP_THREAD_LIMIT": "1"})
    return r.stdout.replace(" ", "")


def ink_mask(img: Image.Image) -> np.ndarray:
    """黒画素のマスク。スキャンの縁に出る影は本文ではないので消す"""
    ink = np.asarray(img) < 140
    mx, my = int(img.width * 0.04), int(img.height * 0.02)
    ink[:, :mx] = ink[:, -mx:] = False
    ink[:my] = ink[-my:] = False
    return ink


def left_edge(ink: np.ndarray) -> int | None:
    """本文の左端(ゴミを無視して、縦にある程度インクがある最初の列)"""
    cols = np.flatnonzero(ink.sum(axis=0) >= 12)
    return int(cols[0]) if len(cols) else None


def content_bottom(ink: np.ndarray) -> int:
    """ページ番号(フッター)を除いた本文の下端"""
    rows = np.flatnonzero(ink[: int(ink.shape[0] * 0.915)].sum(axis=1) >= 2)
    return int(rows[-1]) if len(rows) else 0


def trim(img: Image.Image, ink: np.ndarray, top: int, bottom: int, left: int) -> Image.Image:
    part = ink[top:bottom]
    rows = np.flatnonzero(part.sum(axis=1) >= 2)
    cols = np.flatnonzero(part.sum(axis=0) >= 2)
    if not len(rows):
        return img.crop((0, top, img.width, bottom))
    pad = 14
    return img.crop((
        max(0, left - pad), top + max(0, int(rows[0]) - pad),
        min(img.width, int(cols[-1]) + pad), top + min(bottom - top, int(rows[-1]) + pad),
    ))


# 令和4年度春期の解答例 PDF だけ文字情報がないため、画像を目で読んで転記した正解
AM_ANSWERS_MANUAL = {
    "2022r04h": "アアウアアエエエイエイウアアエウイウイエ" "ウウウウアウアウアアイウイアエエウエアイ"
                "エウイウウエイアエアエアウアウエイアイア" "アエイウアアウウエエウウアウイエエアウエ",
}


def parse_am_answers(pdf: Path) -> dict[int, int]:
    manual = AM_ANSWERS_MANUAL.get(pdf.name[:8])
    if manual:
        return {i + 1: KANA.index(c) for i, c in enumerate(manual)}
    text = "\n".join(p.get_text() for p in fitz.open(pdf))
    ans = {}
    for m in re.finditer(r"問\s*(\d{1,2})\s+([アイウエ])", text):
        ans.setdefault(int(m.group(1)), KANA.index(m.group(2)))
    return ans


def build_am(exam: str) -> list[dict]:
    """午前は「問N」だけが左余白にはみ出す組版なので、左端の帯にインクがある行を問題の開始とみなす"""
    qs_pdf, ans_pdf = PDF_DIR / f"{exam}_ap_am_qs.pdf", PDF_DIR / f"{exam}_ap_am_ans.pdf"
    if not (qs_pdf.exists() and ans_pdf.exists()):
        return []
    answers = parse_am_answers(ans_pdf)
    pages = []
    for page in fitz.open(qs_pdf):
        img = page_image(page)
        ink = ink_mask(img)
        pages.append((img, ink, left_edge(ink)))
    lefts = sorted(l for _, _, l in pages[2:] if l is not None)
    base = lefts[len(lefts) // 10]  # 「問」の左端のおおよその位置

    out, no = [], 0
    for img, ink, page_left in pages:
        scale = img.width / 1432
        # スキャンの位置はページごとに少しずれるので、ページ自身の左端を優先する
        if page_left is None or page_left > base + 50 * scale:
            continue
        left = page_left if page_left > base - 25 * scale else base
        band = ink[:, max(0, left - int(8 * scale)): left + int(34 * scale)].sum(axis=1) >= 2
        rows = np.flatnonzero(band)
        runs, start, prev = [], None, None
        for r in rows:
            if start is None:
                start = prev = r
            elif r - prev > 6:
                runs.append((start, prev))
                start = r
            prev = r
        if start is not None:
            runs.append((start, prev))
        starts = []
        for top, bot in runs:
            if not (16 * scale <= bot - top <= 50 * scale):
                continue
            label = ocr(img.crop((max(0, left - 12), top - 10, left + int(120 * scale), bot + 10)).resize((int(132 * scale) * 2, (bot - top + 20) * 2)), 7)
            if DEBUG:
                print("   ", len(starts), top, bot, repr(label), file=sys.stderr)
            # 左余白にはみ出す行は「問N」か、表紙・注意事項の見出しと箇条書きだけ。OCR は「問」を
            # 別の字に読むことがあるので、表紙側の行(数字始まり・既知の見出し)を除外する形で判定する
            if re.match(r"[^\x00-\x7f]", label) and not re.match(r"注意|各問|試験|なお", label):
                starts.append(int(top))
        bottom = content_bottom(ink)
        # スキャンがわずかに傾いていて行の右側が上下にずれるため、「問」の少し上にある
        # 完全な空白行を問題どうしの境界にする
        blank = ink.sum(axis=1) == 0
        cuts = []
        for top in starts:
            r = top
            while r > max(0, top - 60) and not blank[r]:
                r -= 1
            cuts.append(r if blank[r] else max(0, top - 4))
        for i, top in enumerate(cuts):
            no += 1
            end = cuts[i + 1] if i + 1 < len(cuts) else bottom + 4
            rel = f"am/{exam}/{no}.webp"
            save_webp(trim(img, ink, top, end, left), OUT / rel, 1000, 50)
            if no in answers:
                out.append({
                    "id": f"{exam}-{no}", "exam": exam, "examLabel": exam_label(exam), "no": no,
                    "cat": am_cat(min(no, 80)), "img": f"data/{rel}", "answer": answers[no],
                })
    if no != 80 or len(out) != 80:
        print(f"  警告: {exam} 科目A は {no} 問を検出(正解と対応 {len(out)} 問)", file=sys.stderr)
    return out


def split_by_question(pdf: Path) -> dict[int, str]:
    """解答例・採点講評 PDF のテキストを「問N」ごとに分ける"""
    if not pdf.exists():
        return {}
    text = "\n".join(p.get_text() for p in fitz.open(pdf))
    marks = [(int(m.group(1)), m.start()) for m in re.finditer(r"^\s*問\s*(\d{1,2})\s*$", text, re.M)]
    seq, expect = [], 1
    for no, pos in marks:
        if no == expect:
            seq.append((no, pos))
            expect += 1
    return {no: text[pos: seq[i + 1][1] if i + 1 < len(seq) else len(text)].strip() for i, (no, pos) in enumerate(seq)}


def build_pm(exam: str) -> list[dict]:
    """午後は各問が新しいページから始まる。ページ上部を OCR して「問N …設問に答えよ」を探す"""
    qs_pdf = PDF_DIR / f"{exam}_ap_pm_qs.pdf"
    if not qs_pdf.exists():
        return []
    doc = fitz.open(qs_pdf)
    imgs = [page_image(p) for p in doc]
    first_page, expect = {}, 1
    for idx, img in enumerate(imgs):
        head = ocr(img.crop((0, 0, img.width, int(img.height * 0.2))), 6)
        # 問1・問2 は前に案内文が付く。「問10」の 0 を読み落とすことがあるので番号は出現順に振る
        m = re.search(r"(?m)^[問間]\d{0,2}[^\d\n(（]", head)
        if m and re.search(r"読ん|設問に答え", head[m.start(): m.start() + 160]):
            first_page[expect] = idx
            expect += 1
    answers = split_by_question(PDF_DIR / f"{exam}_ap_pm_ans.pdf")
    comments = split_by_question(PDF_DIR / f"{exam}_ap_pm_cmnt.pdf")
    out = []
    for no, start in first_page.items():
        end = first_page.get(no + 1, len(imgs))
        pages = []
        for idx in range(start, end):
            img = imgs[idx]
            ink = ink_mask(img)
            bottom = content_bottom(ink)
            if ink[:bottom].sum() < 2000:
                continue  # 白紙ページ
            rel = f"pm/{exam}/{no}-{len(pages) + 1}.webp"
            save_webp(trim(img, ink, 0, bottom + 4, left_edge(ink) or 0), OUT / rel, 1000, 45)
            pages.append(f"data/{rel}")
        if no not in answers:
            print(f"  警告: {exam} 科目B 問{no} の解答例が見つかりません", file=sys.stderr)
            continue
        item = {
            "id": f"{exam}-pm{no}", "exam": exam, "examLabel": exam_label(exam), "no": no,
            "field": PM_FIELDS.get(no, "その他"), "pages": pages, "answerText": answers[no],
        }
        if no in comments:
            item["commentText"] = comments[no]
        out.append(item)
    if len(out) != 11:
        print(f"  警告: {exam} 科目B は {len(out)} 問しか取り出せませんでした", file=sys.stderr)
    return out


def build_exam(exam: str, with_pm: bool) -> tuple[list[dict], list[dict]]:
    print("変換:", exam, flush=True)
    return build_am(exam), build_pm(exam) if with_pm else []


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--download", action="store_true", help="IPA から PDF を取得する")
    ap.add_argument("--only", nargs="*", help="指定した試験回だけ変換する(確認用)")
    ap.add_argument("--skip-pm", action="store_true", help="科目B を作り直さず既存の pm.json を残す")
    ap.add_argument("--keep-sample", action="store_true", help="サンプル問題を残す")
    args = ap.parse_args()
    if args.download:
        download()

    exams = [e for e in EXAMS if not args.only or e in args.only]
    jobs = [(e, not args.skip_pm and (i < PM_EXAMS or bool(args.only))) for i, e in enumerate(exams)]  # 科目B は容量を抑えるため新しい回だけ
    am, pm = [], []
    with Pool(min(4, len(jobs))) as pool:
        for a, b in pool.starmap(build_exam, jobs):
            am += a
            pm += b
    if not am and not pm:
        sys.exit("PDF がありません。--download を付けて実行してください。")

    for name, items in (("questions.json", am), ("pm.json", pm)):
        path = OUT / name
        if name == "pm.json" and args.skip_pm:
            continue
        if args.keep_sample and path.exists():
            items = [x for x in json.loads(path.read_text()) if x["exam"] == "sample"] + items
        path.write_text(json.dumps(items, ensure_ascii=False))
    print(f"科目A {len(am)} 問 / 科目B {len(pm)} 問 を出力しました")


if __name__ == "__main__":
    main()
