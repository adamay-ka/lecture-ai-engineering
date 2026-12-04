"""通し試験。実行: python3 -m unittest discover -s tests -v (ffmpeg が必要)"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
_tmp = tempfile.TemporaryDirectory()
os.environ["SURGREC_DATA"] = _tmp.name

from app import exports, pipeline, record, segment, server, store, vlm  # noqa: E402
from tests.fake_ollama import FakeOllama  # noqa: E402


def make_video(path, scenes, audio=True):
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for color, sec in scenes:
        cmd += ["-f", "lavfi", "-i", f"color=c={color}:s=320x180:r=5:d={sec}"]
    n = len(scenes)
    fc = "".join(f"[{i}:v]" for i in range(n)) + f"concat=n={n}:v=1:a=0[v]"
    if audio:
        cmd += ["-f", "lavfi", "-i", f"sine=duration={sum(s for _, s in scenes)}"]
    cmd += ["-filter_complex", fc, "-map", "[v]"] + (["-map", f"{n}:a", "-c:a", "aac"] if audio else [])
    subprocess.run(cmd + ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-shortest", str(path)], check=True)


class SegmentTest(unittest.TestCase):
    def test_split_and_out_of_body(self):
        red, blue, orange = bytes([150, 40, 40] * 256), bytes([40, 80, 160] * 256), bytes([180, 120, 40] * 256)
        frames = [blue] * 10 + [red] * 30 + [orange] * 30
        feats, warm = zip(*(segment.frame_features(f) for f in frames))
        oob = segment.detect_out_of_body(warm)
        self.assertEqual(oob, [True] * 10 + [False] * 60)
        segs = segment.split_segments(list(feats), oob)
        self.assertEqual(segs, [(0, 10, True), (10, 40, False), (40, 70, False)])

    def test_dark_frames_are_not_out_of_body(self):
        _, w = segment.frame_features(bytes(768))
        self.assertIsNone(w)
        self.assertEqual(segment.detect_out_of_body([None] * 20), [False] * 20)

    def test_long_segment_is_split(self):
        f, _ = segment.frame_features(bytes([150, 40, 40] * 256))
        segs = segment.split_segments([f] * 200, [False] * 200)
        self.assertEqual(len(segs), 3)
        self.assertEqual((segs[0][0], segs[-1][1]), (0, 200))


class VlmTest(unittest.TestCase):
    tpl = store.procedures()["lap_chole"]

    def test_parse_json_text(self):
        self.assertEqual(vlm.parse_json_text('<think>x</think>はい ```json\n{"a": 1}\n```'), {"a": 1})
        with self.assertRaises(vlm.BackendError):
            vlm.parse_json_text("JSON ではない")

    def test_normalize_drops_unknown_vocabulary(self):
        out = vlm.normalize_segment({"phase": "appendectomy", "instruments": ["hook", "laser", "hook"],
                                     "events": "bleeding", "confidence": "9", "action": None}, self.tpl)
        self.assertEqual(out["phase"], vlm.UNKNOWN)
        self.assertEqual(out["instruments"], ["hook"])
        self.assertEqual((out["events"], out["confidence"], out["action"]), ([], 1.0, ""))

    def test_local_url(self):
        self.assertTrue(vlm.is_local_url("http://127.0.0.1:11434"))
        self.assertTrue(vlm.is_local_url("http://192.168.1.5:8000"))
        self.assertFalse(vlm.is_local_url("https://api.example.com"))

    def test_smoothing_fixes_isolated_low_confidence(self):
        def seg(i, phase, conf):
            return {"id": f"s{i}", "start": i, "end": i + 1, "out_of_body": False,
                    "ai": {"phase": phase, "confidence": conf}}
        segs = [seg(1, "a", 0.9), seg(2, "b", 0.3), seg(3, "a", 0.9), seg(4, "b", 0.9), seg(5, "a", 0.9)]
        record.smooth_phases(segs)
        self.assertEqual([s["ai"]["phase"] for s in segs], ["a", "a", "a", "b", "a"])
        self.assertEqual(segs[1]["ai"]["phase_raw"], "b")


class EndToEndTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        store.init()
        cls.video = store.INBOX / "t.mp4"
        make_video(cls.video, [("0x2a4f9a", 10), ("0x8a2a2a", 30), ("0xb8742a", 30), ("0x7a1f1f", 30)])
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def req(self, method, path, body=None, headers=None, raw=False):
        data = body if isinstance(body, bytes) else json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(self.base + path, data=data, method=method, headers=headers or {})
        try:
            with urllib.request.urlopen(r) as res:
                out = res.read()
                return res.status, (out if raw else json.loads(out)), res.headers
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}"), e.headers

    def analyze(self, case_id):
        self.assertEqual(self.req("POST", f"/api/cases/{case_id}/analyze")[0], 200)
        for _ in range(300):
            c = self.req("GET", f"/api/cases/{case_id}")[1]
            if c["case"]["status"] != "processing":
                return c
            time.sleep(0.2)
        self.fail("解析が終わりません")

    def new_case(self, procedure="lap_chole"):
        status, case, _ = self.req("POST", "/api/cases", {"title": "試験", "procedure": procedure, "inbox_file": "t.mp4"})
        self.assertEqual(status, 201)
        return case["id"]

    def test_demo_flow_review_approve_export(self):
        store.save_settings({"backend": "demo"})
        cid = self.new_case("liver_cyst_fenestration")
        data = self.analyze(cid)
        self.assertEqual(data["case"]["status"], "analyzed", data["case"].get("error"))
        a = data["analysis"]
        self.assertTrue(a["meta"]["demo"])
        self.assertEqual([(s["start"], s["out_of_body"]) for s in a["segments"]],
                         [(0, True), (10, False), (40, False), (70, False)])
        self.assertIsNone(a["segments"][0]["ai"])
        self.assertTrue(all(len(s["frames"]) == 6 for s in a["segments"][1:]))
        self.assertTrue(a["record"] and all(i["evidence"] for i in a["record"]))
        # 音声付きなので再生用動画が作られ、音声が除かれている
        info = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0",
                               str(store.playback_path(cid))], capture_output=True, text=True).stdout.split()
        self.assertEqual(info, ["video"])
        # 動画の Range 取得と静止画
        st, body, hd = self.req("GET", f"/media/{cid}/video", headers={"Range": "bytes=0-99"}, raw=True)
        self.assertEqual((st, len(body)), (206, 100))
        self.assertTrue(hd["Content-Range"].startswith("bytes 0-99/"))
        self.assertEqual(self.req("GET", f"/media/{cid}/frames/s002_1.jpg", raw=True)[1][:2], b"\xff\xd8")
        self.assertEqual(self.req("GET", f"/media/{cid}/frames/..%2Fcase.json")[0], 404)
        # 修正の保存(語彙外は捨てられる)
        review = {"segments": {"s002": {"phase": "deroofing", "instruments": ["hook", "evil"], "anatomy": ["肝"],
                                        "action": "嚢胞壁を切除", "events": [], "findings": "", "out_of_body": False},
                               "s999": {"phase": "deroofing"}},
                  "record": [{"id": a["record"][0]["id"], "section": "手術手順", "text": "修正した文", "evidence": ["s002"], "origin": "ai"},
                             {"id": "u1", "section": "術中所見", "text": "追記", "evidence": ["s003"], "origin": "user"}],
                  "manual": {"blood_loss": "少量", "bogus": "x"}}
        self.assertEqual(self.req("PUT", f"/api/cases/{cid}/review", review)[0], 200)
        saved = self.req("GET", f"/api/cases/{cid}")[1]["review"]
        self.assertEqual(list(saved["segments"]), ["s002"])
        self.assertEqual(saved["segments"]["s002"]["instruments"], ["hook"])
        self.assertEqual(saved["manual"], {"blood_loss": "少量"})
        # 承認と書き出し
        self.assertEqual(self.req("POST", f"/api/cases/{cid}/approve", {"by": ""})[0], 400)
        self.assertEqual(self.req("POST", f"/api/cases/{cid}/approve", {"by": "山田"})[0], 200)
        self.assertEqual(self.req("PUT", f"/api/cases/{cid}/review", review)[0], 409)
        self.assertEqual(self.req("POST", f"/api/cases/{cid}/analyze")[0], 409)
        md = self.req("GET", f"/api/cases/{cid}/export?format=md", raw=True)[1].decode()
        for text in ("デモモードの擬似結果", "承認済み(山田", "修正した文", "出血量: 少量", "嚢胞壁の切除(開窓)", "| 体外 |"):
            self.assertIn(text, md)
        labels = json.loads(self.req("GET", f"/api/cases/{cid}/export?format=labels", raw=True)[1])
        mod = {s["id"]: s["modified"] for s in labels["segments"]}
        self.assertEqual(mod, {"s001": False, "s002": True, "s003": False, "s004": False})
        self.assertEqual(labels["segments"][1]["final"]["phase"], "deroofing")
        self.assertEqual([(r["origin"], r["modified"]) for r in labels["record"]], [("ai", True), ("user", True)])
        self.assertEqual(len(labels["deleted_ai_items"]), len(a["record"]) - 1)
        self.assertEqual(self.req("POST", f"/api/cases/{cid}/unapprove")[0], 200)
        self.assertEqual(self.req("DELETE", f"/api/cases/{cid}")[0], 200)
        self.assertTrue(self.video.exists())  # 取り込みフォルダの元動画は残る

    def test_ollama_flow(self):
        fake = FakeOllama(["calot_dissection", "clipping_cutting", "gb_dissection"])
        try:
            store.save_settings({"backend": "ollama", "ollama_url": fake.url, "model": "fake-vlm", "frames_per_segment": 3})
            st, res, _ = self.req("POST", "/api/settings/test", {})
            self.assertTrue(res["ok"] and res["local"] and res["models"] == ["fake-vlm"])
            data = self.analyze(self.new_case())
            self.assertEqual(data["case"]["status"], "analyzed", data["case"].get("error"))
            a = data["analysis"]
            self.assertEqual([s["ai"]["phase"] for s in a["segments"][1:]], ["calot_dissection", "clipping_cutting", "gb_dissection"])
            self.assertEqual(a["segments"][1]["ai"]["instruments"], ["grasper"])  # 語彙外は除去
            vlm_calls = [c for c in fake.calls if "images" in c["messages"][0]]
            self.assertEqual(len(vlm_calls), 3)  # 体外区間は送らない
            self.assertEqual(len(vlm_calls[0]["messages"][0]["images"]), 3)
            self.assertIn("Calot三角の剥離", vlm_calls[1]["messages"][0]["content"].split("直前の区間のフェーズ")[1])
            # LLM の記録: 根拠のない文と存在しない区間 id は除かれる
            self.assertEqual(a["meta"]["record_source"], "llm")
            self.assertEqual([(i["text"], i["evidence"]) for i in a["record"]],
                             [("胆嚢を把持した。", ["s002"]), ("出血を認めた。", ["s003"])])
        finally:
            fake.close()

    def test_llm_record_failure_falls_back_to_rules(self):
        fake = FakeOllama(["calot_dissection"], fail_first=1, bad_record=True)
        try:
            store.save_settings({"backend": "ollama", "ollama_url": fake.url, "model": "fake-vlm"})
            a = self.analyze(self.new_case())["analysis"]
            self.assertIsNotNone(a["segments"][1]["error"])  # 1 回の失敗では中断しない
            self.assertEqual(a["segments"][1]["ai"]["phase"], vlm.UNKNOWN)
            self.assertEqual(a["meta"]["record_source"], "rule")
            self.assertIn("規則ベース", a["meta"]["record_note"])
            self.assertTrue(a["record"])
        finally:
            fake.close()

    def test_unreachable_backend_reports_error(self):
        store.save_settings({"backend": "ollama", "ollama_url": "http://127.0.0.1:9", "model": "x"})
        data = self.analyze(self.new_case())
        self.assertEqual(data["case"]["status"], "error")
        self.assertIn("接続できません", data["case"]["error"])
        self.assertFalse(self.req("POST", "/api/settings/test", {})[1]["ok"])

    def test_upload_and_validation(self):
        store.save_settings({"backend": "demo"})
        body = self.video.read_bytes()
        st, case, _ = self.req("POST", "/api/cases/upload?title=up&procedure=lap_chole&filename=a.mp4", body)
        self.assertEqual(st, 201)
        self.assertEqual(Path(store.get_case(case["id"])["video"]).read_bytes(), body)
        self.assertEqual(self.req("POST", "/api/cases/upload?procedure=lap_chole&filename=a.exe", b"x")[0], 400)
        self.assertEqual(self.req("POST", "/api/cases", {"procedure": "lap_chole", "inbox_file": "../settings.json"})[0], 404)
        self.assertEqual(self.req("POST", "/api/cases", {"procedure": "nope", "inbox_file": "t.mp4"})[0], 400)
        self.assertEqual(self.req("GET", "/api/cases/..%2F..")[0], 404)
        self.assertEqual(self.req("GET", "/%2e%2e/app/server.py")[0], 404)
        self.assertEqual(self.req("POST", f"/api/cases/{case['id']}/analyze", headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.req("PUT", f"/api/cases/{case['id']}/review", {})[0], 409)  # 解析前


if __name__ == "__main__":
    unittest.main()
