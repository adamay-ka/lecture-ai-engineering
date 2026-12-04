"""ffmpeg / ffprobe の薄いラッパー。"""
import json
import shutil
import subprocess

BROWSER_VCODECS = {"h264", "vp8", "vp9", "av1"}
BROWSER_EXTS = {".mp4", ".m4v", ".webm", ".mov"}


class MediaError(Exception):
    pass


def tools_available():
    return {name: shutil.which(name) is not None for name in ("ffmpeg", "ffprobe")}


def probe(path):
    cmd = ["ffprobe", "-v", "error", "-print_format", "json",
           "-show_format", "-show_streams", str(path)]
    try:
        out = subprocess.run(cmd, capture_output=True, check=True, timeout=120).stdout
    except FileNotFoundError:
        raise MediaError("ffprobe が見つかりません。ffmpeg をインストールしてください。")
    except subprocess.CalledProcessError as e:
        raise MediaError("動画を読み込めません: " + e.stderr.decode("utf-8", "replace")[-300:])
    info = json.loads(out)
    video = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
    if video is None:
        raise MediaError("映像ストリームがありません。")
    duration = float(info.get("format", {}).get("duration") or video.get("duration") or 0)
    if duration <= 0:
        raise MediaError("動画の長さを取得できません。")
    return {
        "duration": duration,
        "vcodec": video.get("codec_name", ""),
        "width": int(video.get("width") or 0),
        "height": int(video.get("height") or 0),
        "has_audio": any(s.get("codec_type") == "audio" for s in info.get("streams", [])),
    }


def needs_proxy(info, suffix):
    """ブラウザで再生できない形式、または音声を含む動画は変換する(音声は破棄)。"""
    return (info["vcodec"] not in BROWSER_VCODECS
            or suffix.lower() not in BROWSER_EXTS
            or info["has_audio"])


def make_proxy(src, dst, duration, on_progress=None, copy=False):
    """再生用の MP4 を作る。音声は個人情報保護のため含めない。

    copy=True なら映像は再エンコードせず詰め替えるだけ(H.264 の場合)。
    """
    if copy:
        codec = ["-c:v", "copy"]
    else:
        codec = ["-vf", "scale=-2:'min(720,ih)'", "-c:v", "libx264", "-preset", "veryfast",
                 "-crf", "26", "-pix_fmt", "yuv420p"]
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-map", "0:v:0", "-an",
           *codec, "-movflags", "+faststart", "-progress", "pipe:1", str(dst)]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as proc:
        for line in proc.stdout:
            if line.startswith("out_time_ms=") and on_progress:
                try:
                    on_progress(min(1.0, int(line.split("=")[1]) / 1e6 / duration))
                except ValueError:
                    pass
        err = proc.stderr.read()
    if proc.returncode != 0:
        raise MediaError("再生用動画の変換に失敗しました: " + err[-300:])


def iter_tiny_frames(path, size=16, fps=1):
    """1 秒ごとに size×size の RGB 生データを返す(シーン分割用)。"""
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0",
           "-vf", f"fps={fps},scale={size}:{size}", "-pix_fmt", "rgb24",
           "-f", "rawvideo", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    n = size * size * 3
    try:
        while True:
            buf = proc.stdout.read(n)
            if len(buf) < n:
                break
            yield buf
    finally:
        proc.stdout.close()
        err = proc.stderr.read()
        proc.stderr.close()
        if proc.wait() != 0 and err:
            raise MediaError("映像の走査に失敗しました: " + err.decode("utf-8", "replace")[-300:])


def extract_frame(path, t, out, width=768):
    cmd = ["ffmpeg", "-y", "-v", "error", "-ss", f"{max(0.0, t):.3f}", "-i", str(path),
           "-map", "0:v:0", "-frames:v", "1", "-vf", f"scale='min({width},iw)':-2",
           "-q:v", "4", str(out)]
    r = subprocess.run(cmd, capture_output=True, timeout=120)
    return r.returncode == 0
