"""解析パイプライン: 動画 → 区間 → 区間ごとの記述 → 記録の下書き。"""
import queue
import threading
import traceback
from pathlib import Path

from . import media, record, segment, store, vlm

_queue = queue.Queue()
_progress = {}  # case_id -> {"stage", "progress", "message"}
_started = False


def progress_of(case_id):
    return _progress.get(case_id)


def enqueue(case_id):
    global _started
    _progress[case_id] = {"stage": "queued", "progress": 0.0, "message": "順番待ち"}
    store.update_case(case_id, status="processing", error=None)
    _queue.put(case_id)
    if not _started:
        _started = True
        threading.Thread(target=_worker, daemon=True).start()


def _worker():
    while True:
        case_id = _queue.get()
        try:
            run(case_id)
            store.update_case(case_id, status="analyzed", error=None)
        except store.NotFound:
            pass  # 解析中に症例が削除された
        except (media.MediaError, vlm.BackendError) as e:
            _fail(case_id, str(e))
        except Exception as e:  # 想定外のエラーも画面に出す
            traceback.print_exc()
            _fail(case_id, f"内部エラー: {type(e).__name__}: {e}")
        finally:
            _progress.pop(case_id, None)


def _fail(case_id, message):
    try:
        store.update_case(case_id, status="error", error=message)
    except store.NotFound:
        pass


def recover_interrupted():
    """前回の起動中に止まった解析をエラー表示にする。"""
    for c in store.list_cases():
        if c["status"] == "processing":
            store.update_case(c["id"], status="error", error="解析中にアプリが終了しました。もう一度実行してください。")


def run(case_id):
    def step(stage, message, p=0.0):
        _progress[case_id] = {"stage": stage, "progress": round(p, 3), "message": message}

    case = store.get_case(case_id)
    d = store.case_dir(case_id)
    template = store.procedures()[case["procedure"]]
    settings = store.get_settings()
    backend = vlm.make_backend(settings)  # demo のときは None
    src = Path(case["video"])
    if not src.exists():
        raise media.MediaError("動画ファイルが見つかりません: " + src.name)

    step("probe", "動画を確認中")
    info = media.probe(src)
    duration = info["duration"]

    proxy = d / "proxy.mp4"
    if media.needs_proxy(info, src.suffix) and not proxy.exists():
        tmp = d / "proxy.tmp.mp4"
        media.make_proxy(src, tmp, duration, lambda p: step("proxy", "再生用動画を作成中(音声を除去)", p),
                         copy=info["vcodec"] == "h264")
        tmp.replace(proxy)

    feats, warm = [], []
    for i, buf in enumerate(media.iter_tiny_frames(src)):
        f, w = segment.frame_features(buf)
        feats.append(f)
        warm.append(w)
        if i % 30 == 0:
            step("scan", "映像を走査中", min(1.0, i / duration))
    if not feats:
        raise media.MediaError("映像フレームを読み取れませんでした。")
    oob = segment.detect_out_of_body(warm)
    raw_segments = segment.split_segments(feats, oob)

    for old in (d / "frames").glob("*.jpg"):
        old.unlink()
    k = settings["frames_per_segment"]
    body_total = sum(e - s for s, e, o in raw_segments if not o) or 1
    body_done = 0
    segments, prev_phase, failures, succeeded, last_error = [], None, 0, 0, None
    for n, (s, e, is_oob) in enumerate(raw_segments):
        seg = {"id": f"s{n + 1:03d}", "start": s, "end": min(float(e), duration), "out_of_body": is_oob,
               "frames": [], "ai": None, "error": None}
        step("describe", f"区間を解析中 ({n + 1}/{len(raw_segments)})", n / len(raw_segments))
        count = 1 if is_oob else k
        for j in range(count):
            name = f"{seg['id']}_{j + 1}.jpg"
            if media.extract_frame(src, s + (j + 0.5) * (e - s) / count, d / "frames" / name):
                seg["frames"].append(name)
        if not is_oob:
            if backend is None:
                seg["ai"] = vlm.demo_segment(template, (body_done + (e - s) / 2) / body_total, seg["id"])
            else:
                try:
                    images = [(d / "frames" / f).read_bytes() for f in seg["frames"]]
                    if not images:
                        raise vlm.BackendError("フレームを抽出できませんでした。")
                    seg["ai"] = vlm.describe_segment(backend, template, s, e, images, prev_phase)
                    failures = 0
                    succeeded += 1
                except vlm.BackendError as err:
                    failures += 1
                    last_error = err
                    if failures >= 3:  # 連続失敗はサーバー側の問題とみなして中断
                        raise
                    seg["ai"] = vlm.normalize_segment({}, template)
                    seg["error"] = str(err)
            if seg["ai"]["phase"] != vlm.UNKNOWN:
                prev_phase = seg["ai"]["phase"]
            body_done += e - s
        segments.append(seg)

    if last_error is not None and succeeded == 0:  # 1 区間も解析できなければ失敗として扱う
        raise last_error
    record.smooth_phases(segments)
    record_source, record_note = "rule", None
    items = record.build_rule_based(template, segments)
    if backend is not None and settings["use_llm_record"]:
        step("record", "記録の下書きを作成中", 0.5)
        try:
            items = record.build_with_llm(backend, template, segments)
            record_source = "llm"
        except vlm.BackendError as err:
            record_note = f"LLM での文章化に失敗したため、規則ベースの下書きを表示しています({err})"

    store.save_analysis(case_id, {
        "meta": {"created": store.now(), "demo": backend is None, "backend": settings["backend"],
                 "model": "" if backend is None else settings["model"],
                 "text_model": "" if backend is None else (settings["text_model"] or settings["model"]),
                 "template": template["id"], "template_version": template["version"],
                 "duration": duration, "width": info["width"], "height": info["height"],
                 "record_source": record_source, "record_note": record_note},
        "segments": segments,
        "record": items,
    })
