"""Ollama の API を真似る試験用サーバー。画像の有無でレスポンスを変える。"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class FakeOllama:
    def __init__(self, phases, fail_first=0, bad_record=False):
        self.phases, self.calls, self.fail_first, self.bad_record = phases, [], fail_first, bad_record
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, obj, status=200):
                body = json.dumps(obj).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                self._send({"models": [{"name": "fake-vlm"}]})

            def do_POST(self):
                req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.calls.append(req)
                msg = req["messages"][0]
                if "images" in msg:
                    n = sum(1 for c in outer.calls if "images" in c["messages"][0])
                    if n <= outer.fail_first:
                        return self._send({"error": "boom"}, 500)
                    phase = outer.phases[min(n - 1, len(outer.phases) - 1)]
                    content = "```json\n" + json.dumps({
                        "phase": phase, "instruments": ["grasper", "<script>alert(1)</script>"],
                        "anatomy": ["胆嚢"], "action": "<img src=x onerror=alert(1)>把持している",
                        "events": ["bleeding"] if n == 2 else [], "findings": "軽度の癒着" if n == 1 else "",
                        "confidence": 0.8}, ensure_ascii=False) + "\n```"
                elif outer.bad_record:
                    content = json.dumps({"items": [{"section": "手術手順", "text": "根拠なしの文", "evidence": ["s999"]}]})
                else:
                    content = json.dumps({"items": [
                        {"section": "手術手順", "text": "胆嚢を把持した。", "evidence": ["s002"]},
                        {"section": "手術手順", "text": "根拠のない文。", "evidence": []},
                        {"section": "イベント", "text": "出血を認めた。", "evidence": ["s003", "s999"]}]}, ensure_ascii=False)
                self._send({"message": {"role": "assistant", "content": content}})

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()
