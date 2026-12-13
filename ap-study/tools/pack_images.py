#!/usr/bin/env python3
"""claude.ai 公開用: dist/data/am・pm の画像を data URI の JSON にまとめ、dist-claude/ に出力する。
使い方: npm run build && python3 tools/pack_images.py
"""
import base64
import json
import re
import shutil
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC, OUT = ROOT / "dist", ROOT / "dist-claude"

shutil.rmtree(OUT, ignore_errors=True)
shutil.copytree(SRC, OUT, ignore=shutil.ignore_patterns("am", "pm", "sw.js", "manifest.webmanifest"))
packs: dict[str, dict[str, str]] = defaultdict(dict)
for f in sorted((SRC / "data").glob("[ap]m/*/*.webp")):
    rel = f.relative_to(SRC).as_posix()
    if m := re.match(r"data/am/(\w+)/(\d+)\.webp$", rel):
        key = f"am-{m[1]}-{(int(m[2]) - 1) // 10}"
    elif m := re.match(r"data/pm/(\w+)/(\d+)-\d+\.webp$", rel):
        key = f"pm-{m[1]}-{m[2]}"
    else:
        raise SystemExit(f"想定外のファイル: {rel}")
    packs[key][rel] = "data:image/webp;base64," + base64.b64encode(f.read_bytes()).decode()
(OUT / "data" / "pack").mkdir(parents=True)
for key, items in packs.items():
    (OUT / "data" / "pack" / f"{key}.json").write_text(json.dumps(items))
files = sorted(p for p in OUT.rglob("*") if p.is_file())
print(f"{len(packs)} パック / 全 {len(files)} ファイル / {sum(p.stat().st_size for p in files) / 2**20:.1f} MiB")
