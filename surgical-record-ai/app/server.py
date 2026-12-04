"""HTTP サーバー(標準ライブラリのみ)。既定では 127.0.0.1 だけで待ち受ける。"""
import argparse
import json
import mimetypes
import re
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import exports, media, pipeline, store, vlm

WEB = Path(__file__).resolve().parent.parent / "web"
MAX_JSON = 20 * 1024 * 1024


class HttpError(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "SurgRec"

    def log_message(self, fmt, *args):
        pass

    # ---- 共通 ----
    def send_bytes(self, body, ctype, status=200, headers=None):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_json(self, obj, status=200):
        self.send_bytes(json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8", status)

    def read_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_JSON:
            raise HttpError(413, "データが大きすぎます。")
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError:
            raise HttpError(400, "JSON が不正です。")

    def send_file(self, path, ctype=None):
        """Range 対応のファイル送信(動画のシーク用)。"""
        size = path.stat().st_size
        ctype = ctype or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        start, end, status = 0, size - 1, 200
        m = re.match(r"bytes=(\d*)-(\d*)$", self.headers.get("Range") or "")
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                start = int(m.group(1))
                end = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
            else:
                start = max(0, size - int(m.group(2)))
            if start > end or start >= size:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            status = 206
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("X-Content-Type-Options", "nosniff")
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        if self.command == "HEAD":
            return
        with open(path, "rb") as f:
            f.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = f.read(min(1 << 20, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)

    # ---- ルーティング ----
    def dispatch(self):
        url = urllib.parse.urlparse(self.path)
        self.query = {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}
        parts = [urllib.parse.unquote(p) for p in url.path.split("/") if p]
        try:
            self.check_origin()
            if parts[:1] == ["api"]:
                self.api(parts[1:])
            elif parts[:1] == ["media"]:
                self.media(parts[1:])
            else:
                self.static(parts)
        except HttpError as e:
            self.send_json({"error": e.message}, e.status)
        except store.NotFound:
            self.send_json({"error": "見つかりません。"}, 404)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception as e:
            self.close_connection = True
            self.send_json({"error": f"内部エラー: {type(e).__name__}: {e}"}, 500)

    do_GET = do_HEAD = do_POST = do_PUT = do_DELETE = dispatch

    def check_origin(self):
        """他サイトのページからの書き込み要求を拒否する。"""
        origin = self.headers.get("Origin")
        if self.command in ("POST", "PUT", "DELETE") and origin:
            if urllib.parse.urlparse(origin).netloc != self.headers.get("Host"):
                raise HttpError(403, "許可されていない送信元です。")

    def static(self, parts):
        if self.command not in ("GET", "HEAD"):
            raise HttpError(405, "許可されていない操作です。")
        path = (WEB / "/".join(parts or ["index.html"])).resolve()
        if WEB not in path.parents or not path.is_file():
            raise HttpError(404, "見つかりません。")
        self.send_bytes(path.read_bytes(), (mimetypes.guess_type(path.name)[0] or "text/plain") + "; charset=utf-8")

    def media(self, parts):
        if self.command not in ("GET", "HEAD") or len(parts) < 2:
            raise HttpError(404, "見つかりません。")
        d = store.case_dir(parts[0])
        if parts[1] == "video":
            path = store.playback_path(parts[0])
            if not path.exists():
                raise HttpError(404, "動画ファイルが見つかりません。")
            self.send_file(path)
        elif parts[1] == "frames" and len(parts) == 3 and re.match(r"^s\d+_\d+\.jpg$", parts[2]):
            path = d / "frames" / parts[2]
            if not path.exists():
                raise HttpError(404, "見つかりません。")
            self.send_file(path, "image/jpeg")
        else:
            raise HttpError(404, "見つかりません。")

    def api(self, p):
        m = self.command
        if p == ["status"] and m == "GET":
            return self.send_json({"tools": media.tools_available(), "settings": store.get_settings(),
                                   "inbox_dir": str(store.INBOX), "data_dir": str(store.DATA)})
        if p == ["procedures"] and m == "GET":
            return self.send_json(store.procedures())
        if p == ["settings"] and m == "PUT":
            return self.send_json(store.save_settings(self.read_json()))
        if p == ["settings", "test"] and m == "POST":
            return self.test_backend()
        if p == ["inbox"] and m == "GET":
            return self.send_json(store.list_inbox())
        if p == ["cases"] and m == "GET":
            return self.send_json([self.with_job(c) for c in store.list_cases()])
        if p == ["cases"] and m == "POST":
            body = self.read_json()
            try:
                case = store.create_case(str(body.get("title") or ""), body.get("procedure"),
                                         source_path=store.inbox_path(str(body.get("inbox_file") or "")))
            except ValueError as e:
                raise HttpError(400, str(e))
            return self.send_json(case, 201)
        if p == ["cases", "upload"] and m == "POST":
            return self.upload()
        if len(p) >= 2 and p[0] == "cases":
            return self.case_api(p[1], p[2:])
        raise HttpError(404, "見つかりません。")

    def with_job(self, case):
        return {**case, "job": pipeline.progress_of(case["id"]), "video": Path(case["video"]).name}

    def test_backend(self):
        s = {**store.get_settings(), **self.read_json()}
        if s.get("backend") == "demo":
            return self.send_json({"ok": True, "message": "デモモードです。モデルは使いません。", "models": []})
        url = s["ollama_url"] if s["backend"] == "ollama" else s["openai_url"]
        try:
            models = vlm.make_backend({**s, "model": s.get("model") or "-"}).models()
        except vlm.BackendError as e:
            return self.send_json({"ok": False, "message": str(e), "models": []})
        msg = f"接続できました。利用可能なモデル: {len(models)} 個"
        if s.get("model") and s["model"] not in models:
            msg += f"。ただし「{s['model']}」は一覧にありません"
        return self.send_json({"ok": True, "message": msg, "models": models, "local": vlm.is_local_url(url)})

    def upload(self):
        size = int(self.headers.get("Content-Length") or 0)
        ext = Path(self.query.get("filename", "")).suffix.lower()
        if ext not in store.VIDEO_EXTS:
            raise HttpError(400, "対応していない動画形式です。")
        if size <= 0:
            raise HttpError(400, "ファイルが空です。")
        try:
            case = store.create_case(self.query.get("title", ""), self.query.get("procedure"), ext=ext)
        except ValueError as e:
            raise HttpError(400, str(e))
        try:
            with open(case["video"], "wb") as f:
                left = size
                while left > 0:
                    chunk = self.rfile.read(min(1 << 20, left))
                    if not chunk:
                        raise HttpError(400, "アップロードが途中で切れました。")
                    f.write(chunk)
                    left -= len(chunk)
        except Exception:
            store.delete_case(case["id"])
            self.close_connection = True
            raise
        self.send_json(case, 201)

    def case_api(self, case_id, rest):
        m = self.command
        case = store.get_case(case_id)
        template = store.procedures().get(case["procedure"])
        if rest == [] and m == "GET":
            return self.send_json({"case": self.with_job(case), "analysis": store.get_analysis(case_id),
                                   "review": store.get_review(case_id)})
        if rest == [] and m == "DELETE":
            if case["status"] == "processing":
                raise HttpError(409, "解析中の症例は削除できません。")
            store.delete_case(case_id)
            return self.send_json({"ok": True})
        if rest == ["analyze"] and m == "POST":
            if case["status"] == "processing":
                raise HttpError(409, "すでに解析中です。")
            if case["status"] == "approved":
                raise HttpError(409, "承認済みです。再解析するには承認を取り消してください。")
            pipeline.enqueue(case_id)
            return self.send_json({"ok": True})
        analysis = store.get_analysis(case_id)
        if analysis is None or case["status"] == "processing":
            raise HttpError(409, "解析結果がまだありません。")
        review = store.get_review(case_id) or {"segments": {}, "record": None, "manual": {}, "approved": None}
        if rest == ["review"] and m == "PUT":
            if review.get("approved"):
                raise HttpError(409, "承認済みのため編集できません。")
            new = exports.sanitize_review(self.read_json(), template, analysis)
            new.update(approved=None, updated=store.now())
            store.save_review(case_id, new)
            return self.send_json({"ok": True, "updated": new["updated"]})
        if rest == ["approve"] and m == "POST":
            by = str(self.read_json().get("by") or "").strip()[:50]
            if not by:
                raise HttpError(400, "承認者名を入力してください。")
            review["approved"] = {"by": by, "at": store.now()}
            store.save_review(case_id, review)
            store.update_case(case_id, status="approved")
            return self.send_json({"ok": True})
        if rest == ["unapprove"] and m == "POST":
            review["approved"] = None
            store.save_review(case_id, review)
            store.update_case(case_id, status="analyzed")
            return self.send_json({"ok": True})
        if rest == ["export"] and m == "GET":
            fmt = self.query.get("format")
            if fmt == "md":
                body = exports.markdown(case, template, analysis, review).encode()
                return self.send_bytes(body, "text/markdown; charset=utf-8", headers={
                    "Content-Disposition": f'attachment; filename="record_{case_id}.md"'})
            if fmt == "labels":
                body = json.dumps(exports.labels(case, template, analysis, review), ensure_ascii=False, indent=1).encode()
                return self.send_bytes(body, "application/json; charset=utf-8", headers={
                    "Content-Disposition": f'attachment; filename="labels_{case_id}.json"'})
            raise HttpError(400, "format は md か labels を指定してください。")
        raise HttpError(404, "見つかりません。")


def main(argv=None):
    ap = argparse.ArgumentParser(description="手術記録ドラフト作成アプリ")
    ap.add_argument("--host", default="127.0.0.1", help="待ち受けアドレス(既定: この PC のみ)")
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args(argv)
    store.init()
    pipeline.recover_interrupted()
    tools = media.tools_available()
    if not all(tools.values()):
        print("警告: ffmpeg / ffprobe が見つかりません。解析には ffmpeg が必要です。", file=sys.stderr)
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    httpd.daemon_threads = True
    print(f"起動しました: http://{args.host}:{args.port}/  (終了は Ctrl+C)")
    print(f"データ保存先: {store.DATA}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n終了します。")


if __name__ == "__main__":
    main()
