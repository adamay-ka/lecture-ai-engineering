#!/usr/bin/env python3
"""IPA 公開の応用情報技術者試験 過去問 PDF を、アプリ用データ(public/data)に変換する。

使い方:
    pip install pymupdf pillow
    python tools/build_data.py --download      # PDF を tools/pdf/ に取得してから変換
    python tools/build_data.py                 # 取得済みの PDF だけを変換

科目A(午前)は 1 問ごとに切り出した画像と正解、科目B(午後)は 1 問ごとのページ画像と
解答例・採点講評のテキストを出力する。出典は IPA(https://www.ipa.go.jp/shiken/mondai-kaiotu/)。
"""
import argparse
import io
import json
import re
import sys
import urllib.request
from pathlib import Path

import fitz  # PyMuPDF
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


def save_webp(page: fitz.Page, clip: fitz.Rect, dest: Path, zoom: float, quality: int) -> None:
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=clip, colorspace=fitz.csGRAY)
    img = Image.open(io.BytesIO(pix.tobytes("png")))
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, "WEBP", quality=quality, method=6)


def question_starts(page: fitz.Page) -> list[tuple[int, float]]:
    """ページ内で行頭が「問N」の行を探し、(問番号, 上端 y) を返す"""
    out = []
    left = min((b[0] for b in page.get_text("blocks") if b[6] == 0), default=0)
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            text = "".join(s["text"] for s in line["spans"]).strip()
            m = re.match(r"^問\s*(\d{1,2})(?!\d)", text)
            if m and line["bbox"][0] < left + 25:
                out.append((int(m.group(1)), line["bbox"][1]))
    return sorted(out, key=lambda t: t[1])


def content_bottom(page: fitz.Page) -> float:
    """ページ番号などのフッターを除いた本文の下端"""
    limit = page.rect.height * 0.93
    ys = [b[3] for b in page.get_text("blocks") if b[3] < limit]
    ys += [d["rect"].y1 for d in page.get_drawings() if d["rect"].y1 < limit]
    return max(ys, default=limit)


def parse_am_answers(pdf: Path) -> dict[int, int]:
    text = "\n".join(p.get_text() for p in fitz.open(pdf))
    ans = {}
    for m in re.finditer(r"問\s*(\d{1,2})\s+([アイウエ])", text):
        ans.setdefault(int(m.group(1)), KANA.index(m.group(2)))
    return ans


def build_am(exam: str) -> list[dict]:
    qs_pdf, ans_pdf = PDF_DIR / f"{exam}_ap_am_qs.pdf", PDF_DIR / f"{exam}_ap_am_ans.pdf"
    if not (qs_pdf.exists() and ans_pdf.exists()):
        return []
    answers = parse_am_answers(ans_pdf)
    doc = fitz.open(qs_pdf)
    out, expect = [], 1
    for page in doc:
        # 連番になっているものだけを問題の開始とみなす(本文中の「問3 の…」などを除外)
        starts = []
        for no, y in question_starts(page):
            if no == expect:
                starts.append((no, y))
                expect += 1
        bottom = content_bottom(page)
        for i, (no, y) in enumerate(starts):
            y1 = starts[i + 1][1] - 6 if i + 1 < len(starts) else bottom + 6
            clip = fitz.Rect(page.rect.x0 + 30, y - 6, page.rect.x1 - 30, y1)
            rel = f"am/{exam}/{no}.webp"
            save_webp(page, clip, OUT / rel, zoom=2.0, quality=60)
            if no not in answers:
                print(f"  警告: {exam} 問{no} の正解が見つかりません", file=sys.stderr)
                continue
            out.append({
                "id": f"{exam}-{no}", "exam": exam, "examLabel": exam_label(exam), "no": no,
                "cat": am_cat(no), "img": f"data/{rel}", "answer": answers[no],
            })
    if len(out) != 80:
        print(f"  警告: {exam} 科目A は {len(out)} 問しか取り出せませんでした", file=sys.stderr)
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
    qs_pdf = PDF_DIR / f"{exam}_ap_pm_qs.pdf"
    if not qs_pdf.exists():
        return []
    doc = fitz.open(qs_pdf)
    first_page, expect = {}, 1
    for idx, page in enumerate(doc):
        head = page.get_text()[:400]
        m = re.search(r"問\s*(\d{1,2})\s", head)
        if m and int(m.group(1)) == expect and "設問" in head + page.get_text():
            first_page[expect] = idx
            expect += 1
    answers = split_by_question(PDF_DIR / f"{exam}_ap_pm_ans.pdf")
    comments = split_by_question(PDF_DIR / f"{exam}_ap_pm_cmnt.pdf")
    out = []
    for no, start in first_page.items():
        end = first_page.get(no + 1, len(doc))
        pages = []
        for k, idx in enumerate(range(start, end)):
            page = doc[idx]
            if not page.get_text().strip():
                continue  # 白紙ページ
            rel = f"pm/{exam}/{no}-{k + 1}.webp"
            clip = fitz.Rect(page.rect.x0 + 30, page.rect.y0 + 30, page.rect.x1 - 30, content_bottom(page) + 6)
            save_webp(page, clip, OUT / rel, zoom=1.8, quality=55)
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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--download", action="store_true", help="IPA から PDF を取得する")
    ap.add_argument("--keep-sample", action="store_true", help="サンプル問題を残す")
    args = ap.parse_args()
    if args.download:
        download()

    am, pm = [], []
    for exam in EXAMS:
        print("変換:", exam)
        am += build_am(exam)
        pm += build_pm(exam)
    if not am and not pm:
        sys.exit("PDF がありません。--download を付けて実行してください。")

    for name, items in (("questions.json", am), ("pm.json", pm)):
        path = OUT / name
        if args.keep_sample and path.exists():
            items = [x for x in json.loads(path.read_text()) if x["exam"] == "sample"] + items
        path.write_text(json.dumps(items, ensure_ascii=False))
    print(f"科目A {len(am)} 問 / 科目B {len(pm)} 問 を出力しました")


if __name__ == "__main__":
    main()
