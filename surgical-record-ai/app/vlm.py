"""区間の内容を記述するバックエンド。

- demo   : 映像を見ない擬似結果(画面確認用)。実解析ではない。
- ollama : Ollama の /api/chat
- openai : OpenAI 互換 API(vLLM, llama.cpp server など)の /v1/chat/completions
"""
import base64
import hashlib
import ipaddress
import json
import re
import urllib.error
import urllib.parse
import urllib.request

UNKNOWN = "unknown"


class BackendError(Exception):
    pass


def is_local_url(url):
    host = urllib.parse.urlparse(url).hostname or ""
    if host == "localhost":
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_private


def _http_json(url, payload=None, timeout=600, headers=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise BackendError(f"モデルサーバーがエラーを返しました (HTTP {e.code}): "
                           + e.read().decode("utf-8", "replace")[:300])
    except (urllib.error.URLError, OSError) as e:
        raise BackendError(f"モデルサーバーに接続できません ({url}): {getattr(e, 'reason', e)}")
    except json.JSONDecodeError:
        raise BackendError("モデルサーバーの応答を解釈できません。")


def parse_json_text(text):
    """モデル出力から JSON オブジェクトを取り出す(コードフェンスや前置きを許容)。"""
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    a, b = text.find("{"), text.rfind("}")
    if a >= 0 and b > a:
        try:
            return json.loads(text[a:b + 1])
        except json.JSONDecodeError:
            pass
    raise BackendError("モデルの出力が JSON ではありません: " + text[:200])


class OllamaBackend:
    kind = "ollama"

    def __init__(self, url, model, text_model=""):
        self.url, self.model, self.text_model = url.rstrip("/"), model, text_model or model

    def models(self):
        return [m["name"] for m in _http_json(self.url + "/api/tags", timeout=10).get("models", [])]

    def chat_json(self, prompt, schema, images=None):
        msg = {"role": "user", "content": prompt}
        if images:
            msg["images"] = [base64.b64encode(i).decode() for i in images]
        res = _http_json(self.url + "/api/chat", {
            "model": self.model if images else self.text_model,
            "messages": [msg], "stream": False, "format": schema,
            "options": {"temperature": 0.1},
        })
        return parse_json_text(res.get("message", {}).get("content", ""))


class OpenAIBackend:
    kind = "openai"

    def __init__(self, url, model, text_model="", api_key=""):
        self.url, self.model, self.text_model = url.rstrip("/"), model, text_model or model
        self.headers = {"Authorization": "Bearer " + api_key} if api_key else {}

    def models(self):
        res = _http_json(self.url + "/v1/models", timeout=10, headers=self.headers)
        return [m["id"] for m in res.get("data", [])]

    def chat_json(self, prompt, schema, images=None):
        content = [{"type": "text", "text": prompt}]
        for i in images or []:
            content.append({"type": "image_url", "image_url": {
                "url": "data:image/jpeg;base64," + base64.b64encode(i).decode()}})
        res = _http_json(self.url + "/v1/chat/completions", {
            "model": self.model if images else self.text_model,
            "messages": [{"role": "user", "content": content}],
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
        }, headers=self.headers)
        try:
            return parse_json_text(res["choices"][0]["message"]["content"])
        except (KeyError, IndexError, TypeError):
            raise BackendError("モデルサーバーの応答形式が想定と異なります。")


def make_backend(settings):
    kind = settings.get("backend", "demo")
    if kind == "demo":
        return None
    if not settings.get("model"):
        raise BackendError("設定画面で画像言語モデル名を指定してください。")
    if kind == "ollama":
        return OllamaBackend(settings["ollama_url"], settings["model"], settings.get("text_model", ""))
    if kind == "openai":
        return OpenAIBackend(settings["openai_url"], settings["model"],
                             settings.get("text_model", ""), settings.get("api_key", ""))
    raise BackendError("不明なバックエンドです: " + str(kind))


# ---------- 区間の記述 ----------

def fmt_time(sec):
    sec = int(round(sec))
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def segment_schema(template):
    return {
        "type": "object",
        "properties": {
            "phase": {"type": "string", "enum": [p["id"] for p in template["phases"]] + [UNKNOWN]},
            "instruments": {"type": "array", "items": {
                "type": "string", "enum": [i["id"] for i in template["instruments"]]}},
            "anatomy": {"type": "array", "items": {"type": "string"}},
            "action": {"type": "string"},
            "events": {"type": "array", "items": {
                "type": "string", "enum": [e["id"] for e in template["events"]]}},
            "findings": {"type": "string"},
            "confidence": {"type": "number"},
        },
        "required": ["phase", "instruments", "anatomy", "action", "events", "findings", "confidence"],
    }


def segment_prompt(template, start, end, n_images, prev_phase):
    phases = "\n".join(f"- {p['id']}: {p['name']} — {p['description']}" for p in template["phases"])
    insts = "\n".join(f"- {i['id']}: {i['name']}" for i in template["instruments"])
    events = "\n".join(f"- {e['id']}: {e['name']}" for e in template["events"])
    names = {p["id"]: p["name"] for p in template["phases"]}
    prev = names.get(prev_phase, "なし(最初の区間、または不明)")
    return f"""あなたは腹腔鏡手術の映像を記録する補助者です。
これは「{template['name']}」の手術映像のうち {fmt_time(start)}〜{fmt_time(end)} の区間から、時系列順に等間隔で抜き出した {n_images} 枚の静止画です。
画像に実際に写っている内容だけを根拠に、次の JSON で答えてください。
判別できない項目は phase を "{UNKNOWN}"、配列は空、文字列は空にしてください。推測で埋めないでください。

フェーズ候補(通常はこの順に進む):
{phases}

器具候補:
{insts}

イベント候補:
{events}

直前の区間のフェーズ: {prev}

出力する JSON:
{{"phase": フェーズ id, "instruments": [写っている器具 id], "anatomy": [写っている臓器・構造(日本語)],
 "action": "行っている操作を日本語 1 文で", "events": [起きているイベント id],
 "findings": "癒着・炎症など記録すべき所見(なければ空)", "confidence": 0〜1 の確信度}}"""


def normalize_segment(raw, template):
    """モデル出力を語彙に合わせて整える。語彙外は捨てる。"""
    phase_ids = {p["id"] for p in template["phases"]}
    inst_ids = {i["id"] for i in template["instruments"]}
    event_ids = {e["id"] for e in template["events"]}
    raw = raw if isinstance(raw, dict) else {}

    def strs(v):
        return [str(x).strip() for x in v if str(x).strip()] if isinstance(v, list) else []

    try:
        conf = max(0.0, min(1.0, float(raw.get("confidence", 0))))
    except (TypeError, ValueError):
        conf = 0.0
    phase = raw.get("phase") if raw.get("phase") in phase_ids else UNKNOWN
    return {
        "phase": phase,
        "instruments": [i for i in dict.fromkeys(strs(raw.get("instruments"))) if i in inst_ids],
        "anatomy": strs(raw.get("anatomy"))[:8],
        "action": str(raw.get("action") or "").strip()[:300],
        "events": [e for e in dict.fromkeys(strs(raw.get("events"))) if e in event_ids],
        "findings": str(raw.get("findings") or "").strip()[:300],
        "confidence": round(conf, 2),
    }


def describe_segment(backend, template, start, end, images, prev_phase):
    raw = backend.chat_json(segment_prompt(template, start, end, len(images), prev_phase),
                            segment_schema(template), images)
    return normalize_segment(raw, template)


def demo_segment(template, position, key):
    """映像を見ずに、手術全体の中での位置だけから擬似結果を作る。"""
    acc, phase = 0.0, template["phases"][-1]
    for p in template["phases"]:
        acc += p["fraction"]
        if position < acc:
            phase = p
            break
    h = hashlib.sha256(key.encode()).digest()
    events = [template["events"][h[1] % len(template["events"])]["id"]] if h[0] % 5 == 0 else []
    return {
        "phase": phase["id"],
        "instruments": phase["instruments"][:2],
        "anatomy": [],
        "action": "(デモ)" + phase["description"],
        "events": events,
        "findings": "",
        "confidence": round(0.45 + (h[2] % 50) / 100, 2),
    }
