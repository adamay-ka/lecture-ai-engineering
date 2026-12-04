#!/usr/bin/env python3
"""動作確認用の合成動画を取り込みフォルダに作る(手術映像ではない、色が変わるだけの動画)。

使い方: python3 tools/make_sample.py
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import store  # noqa: E402

# (色, 秒)。赤〜黄系は体内、青は体外として判定される想定。
SCENES = [("0x2a4f9a", 12), ("0x8a2a2a", 30), ("0xa8502a", 45), ("0x7a1f1f", 25), ("0xb8742a", 40),
          ("0x2a4f9a", 10), ("0x963232", 35), ("0xa05a3c", 28), ("0x6e2424", 20), ("0x2a4f9a", 8)]


def main():
    store.init()
    out = store.INBOX / "sample.mp4"
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for color, sec in SCENES:
        cmd += ["-f", "lavfi", "-i", f"color=c={color}:s=640x360:r=10:d={sec},noise=alls=12:allf=t"]
    cmd += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={sum(s for _, s in SCENES)}"]
    n = len(SCENES)
    cmd += ["-filter_complex", "".join(f"[{i}:v]" for i in range(n)) + f"concat=n={n}:v=1:a=0[v]",
            "-map", "[v]", "-map", f"{n}:a", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-shortest", str(out)]
    subprocess.run(cmd, check=True)
    print("作成しました:", out)


if __name__ == "__main__":
    main()
