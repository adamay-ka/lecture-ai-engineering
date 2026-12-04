"""区間ごとの結果から、タイムラインと手術記録の下書きを組み立てる。"""
from .vlm import UNKNOWN, BackendError, fmt_time

SECTIONS = ["手術手順", "術中所見", "イベント"]


def smooth_phases(segments):
    """前後が同じフェーズで確信度の低い孤立区間を前後に合わせる(元の値は phase_raw に残す)。"""
    body = [s for s in segments if not s["out_of_body"] and s.get("ai")]
    for s in body:
        s["ai"].setdefault("phase_raw", s["ai"]["phase"])
    for prev, cur, nxt in zip(body, body[1:], body[2:]):
        a, c = prev["ai"]["phase"], nxt["ai"]["phase_raw"]
        if a == c and a != UNKNOWN and cur["ai"]["phase"] != a and cur["ai"]["confidence"] < 0.5:
            cur["ai"]["phase"] = a
    return segments


def phase_blocks(segments, get=lambda s: s.get("ai") or {}):
    """連続する同一フェーズの区間をまとめる。体外区間は phase='out_of_body'。"""
    blocks = []
    for s in segments:
        phase = "out_of_body" if s["out_of_body"] else (get(s).get("phase") or UNKNOWN)
        if blocks and blocks[-1]["phase"] == phase:
            blocks[-1]["end"] = s["end"]
            blocks[-1]["segments"].append(s)
        else:
            blocks.append({"phase": phase, "start": s["start"], "end": s["end"], "segments": [s]})
    return blocks


def _names(template, key):
    return {x["id"]: x["name"] for x in template[key]}


def build_rule_based(template, segments):
    """規則ベースの下書き。各項目に根拠区間を必ず付ける。"""
    phase_names, inst_names, event_names = (_names(template, k) for k in ("phases", "instruments", "events"))
    items = []

    def add(section, text, segs):
        items.append({"id": f"r{len(items) + 1:03d}", "section": section, "text": text,
                      "evidence": [s["id"] for s in segs]})

    for b in phase_blocks(segments):
        if b["phase"] in ("out_of_body", UNKNOWN):
            continue
        ais = [s["ai"] for s in b["segments"]]
        insts = list(dict.fromkeys(i for a in ais for i in a["instruments"]))
        actions = list(dict.fromkeys(a["action"] for a in ais if a["action"]))
        text = f"{phase_names[b['phase']]}({fmt_time(b['start'])}〜{fmt_time(b['end'])})。"
        if insts:
            text += "使用器具: " + "、".join(inst_names[i] for i in insts) + "。"
        if actions:
            text += " ".join(actions[:3])
        add("手術手順", text, b["segments"])
    for s in segments:
        ai = s.get("ai")
        if s["out_of_body"] or not ai:
            continue
        if ai["findings"]:
            add("術中所見", f"{fmt_time(s['start'])} {ai['findings']}", [s])
        for e in ai["events"]:
            add("イベント", f"{fmt_time(s['start'])} {event_names[e]}", [s])
    return items


def build_with_llm(backend, template, segments):
    """LLM に手順の文章化を依頼する。根拠区間 id を検証し、失敗時は例外。"""
    phase_names, inst_names, event_names = (_names(template, k) for k in ("phases", "instruments", "events"))
    lines = []
    for s in segments:
        ai = s.get("ai")
        if s["out_of_body"] or not ai or ai["phase"] == UNKNOWN:
            continue
        lines.append(
            f"{s['id']} [{fmt_time(s['start'])}〜{fmt_time(s['end'])}] {phase_names[ai['phase']]}"
            f" / 器具: {'、'.join(inst_names[i] for i in ai['instruments']) or '不明'}"
            f" / 操作: {ai['action'] or '不明'}"
            f" / イベント: {'、'.join(event_names[e] for e in ai['events']) or 'なし'}"
            f" / 所見: {ai['findings'] or 'なし'}")
    if not lines:
        raise BackendError("記録にできる区間がありません。")
    prompt = f"""以下は「{template['name']}」の手術映像を区間ごとに解析した結果です。
これをもとに手術記録の下書きを日本語で作ってください。

規則:
- 解析結果に書かれていることだけを使う。書かれていない手技・所見・数量を足さない。
- section は "手術手順" "術中所見" "イベント" のいずれか。
- 手術手順は時系列順に、フェーズごとに 1〜2 文の「である」調でまとめる。
- 各項目の evidence に、根拠にした区間 id(例: s003)を必ず入れる。

解析結果:
{chr(10).join(lines)}

出力する JSON: {{"items": [{{"section": "...", "text": "...", "evidence": ["s001"]}}]}}"""
    schema = {"type": "object", "required": ["items"], "properties": {"items": {"type": "array", "items": {
        "type": "object", "required": ["section", "text", "evidence"], "properties": {
            "section": {"type": "string", "enum": SECTIONS}, "text": {"type": "string"},
            "evidence": {"type": "array", "items": {"type": "string"}}}}}}}
    raw = backend.chat_json(prompt, schema)
    valid_ids = {s["id"] for s in segments}
    items = []
    for it in raw.get("items", []) if isinstance(raw, dict) else []:
        if not isinstance(it, dict):
            continue
        text = str(it.get("text") or "").strip()
        ev = [e for e in it.get("evidence", []) if e in valid_ids] if isinstance(it.get("evidence"), list) else []
        if text and ev and it.get("section") in SECTIONS:  # 根拠のない文は採用しない
            items.append({"section": it["section"], "text": text, "evidence": ev})
    if not any(i["section"] == "手術手順" for i in items):
        raise BackendError("LLM の出力に根拠付きの手術手順がありません。")
    items.sort(key=lambda i: SECTIONS.index(i["section"]))
    for n, it in enumerate(items, 1):
        it["id"] = f"r{n:03d}"
    return items
