"""症例データの保存(JSON ファイル)。"""
import json
import os
import re
import secrets
import shutil
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("SURGREC_DATA") or ROOT / "data")
CASES = DATA / "cases"
INBOX = DATA / "inbox"
PROCEDURES = ROOT / "procedures"
VIDEO_EXTS = {".mp4", ".m4v", ".mov", ".mkv", ".avi", ".mpg", ".mpeg", ".mts", ".m2ts", ".ts", ".wmv", ".webm"}
ID_RE = re.compile(r"^[a-z0-9_]+$")
DEFAULT_SETTINGS = {
    "backend": "demo",
    "ollama_url": "http://127.0.0.1:11434",
    "openai_url": "http://127.0.0.1:8000",
    "model": "",
    "text_model": "",
    "api_key": "",
    "frames_per_segment": 6,
    "use_llm_record": True,
}
_lock = threading.RLock()


class NotFound(Exception):
    pass


def init():
    CASES.mkdir(parents=True, exist_ok=True)
    INBOX.mkdir(parents=True, exist_ok=True)


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def write_json(path, obj):
    with _lock:
        tmp = Path(str(path) + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)


def case_dir(case_id):
    if not ID_RE.match(case_id or ""):
        raise NotFound(case_id)
    d = CASES / case_id
    if not (d / "case.json").exists():
        raise NotFound(case_id)
    return d


def procedures():
    out = {}
    for p in sorted(PROCEDURES.glob("*.json")):
        t = read_json(p)
        out[t["id"]] = t
    return out


def get_settings():
    return {**DEFAULT_SETTINGS, **(read_json(DATA / "settings.json") or {})}


def save_settings(new):
    s = get_settings()
    for k, default in DEFAULT_SETTINGS.items():
        if k in new and isinstance(new[k], type(default)):
            s[k] = new[k]
    s["frames_per_segment"] = max(1, min(16, s["frames_per_segment"]))
    if s["backend"] not in ("demo", "ollama", "openai"):
        s["backend"] = "demo"
    write_json(DATA / "settings.json", s)
    return s


def list_inbox():
    return sorted(p.name for p in INBOX.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXTS)


def inbox_path(name):
    p = (INBOX / name).resolve()
    if p.parent != INBOX.resolve() or not p.is_file() or p.suffix.lower() not in VIDEO_EXTS:
        raise NotFound(name)
    return p


def create_case(title, procedure, ext=None, source_path=None):
    """ext を渡すとアップロード先のパスを返す。source_path は取り込みフォルダ内の動画。"""
    if procedure not in procedures():
        raise ValueError("術式が不正です。")
    with _lock:
        case_id = time.strftime("%Y%m%d_%H%M%S_") + secrets.token_hex(2)
        d = CASES / case_id
        (d / "frames").mkdir(parents=True)
        video = str(source_path) if source_path else str(d / ("source" + ext))
        case = {"id": case_id, "title": title.strip()[:100] or "無題の症例", "procedure": procedure,
                "created": now(), "status": "new", "video": video, "owns_video": source_path is None,
                "job": None}
        write_json(d / "case.json", case)
    return case


def get_case(case_id):
    return read_json(case_dir(case_id) / "case.json")


def update_case(case_id, **fields):
    with _lock:
        case = get_case(case_id)
        case.update(fields)
        write_json(case_dir(case_id) / "case.json", case)
        return case


def list_cases():
    cases = [read_json(p) for p in CASES.glob("*/case.json")]
    return sorted((c for c in cases if c), key=lambda c: c["id"], reverse=True)


def delete_case(case_id):
    shutil.rmtree(case_dir(case_id))  # 取り込みフォルダの元動画は消さない


def get_analysis(case_id):
    return read_json(case_dir(case_id) / "analysis.json")


def save_analysis(case_id, analysis):
    d = case_dir(case_id)
    review = d / "review.json"
    if review.exists():  # 再解析では以前の修正を退避する
        os.replace(review, d / f"review.{time.strftime('%Y%m%d_%H%M%S')}.bak.json")
    write_json(d / "analysis.json", analysis)


def get_review(case_id):
    return read_json(case_dir(case_id) / "review.json")


def save_review(case_id, review):
    write_json(case_dir(case_id) / "review.json", review)


def playback_path(case_id):
    d = case_dir(case_id)
    proxy = d / "proxy.mp4"
    return proxy if proxy.exists() else Path(get_case(case_id)["video"])
