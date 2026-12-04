"""確認結果の統合と書き出し(手術記録 Markdown / 修正ラベル JSON)。"""
from . import record
from .vlm import UNKNOWN, fmt_time

SEG_FIELDS = ("phase", "instruments", "anatomy", "action", "events", "findings")


def sanitize_review(raw, template, analysis):
    """画面から届いた確認データを検証して整える。"""
    raw = raw if isinstance(raw, dict) else {}
    phase_ids = {p["id"] for p in template["phases"]} | {UNKNOWN}
    inst_ids = {i["id"] for i in template["instruments"]}
    event_ids = {e["id"] for e in template["events"]}
    seg_ids = {s["id"] for s in analysis["segments"]}

    def strs(v, allowed=None, limit=20):
        v = [str(x).strip()[:100] for x in v] if isinstance(v, list) else []
        return [x for x in dict.fromkeys(v) if x and (allowed is None or x in allowed)][:limit]

    segs = {}
    for sid, e in (raw.get("segments") or {}).items() if isinstance(raw.get("segments"), dict) else []:
        if sid in seg_ids and isinstance(e, dict):
            segs[sid] = {
                "phase": e.get("phase") if e.get("phase") in phase_ids else UNKNOWN,
                "instruments": strs(e.get("instruments"), inst_ids),
                "anatomy": strs(e.get("anatomy")),
                "action": str(e.get("action") or "").strip()[:500],
                "events": strs(e.get("events"), event_ids),
                "findings": str(e.get("findings") or "").strip()[:500],
                "out_of_body": bool(e.get("out_of_body")),
            }
    items = None
    if isinstance(raw.get("record"), list):
        items = []
        for n, it in enumerate(raw["record"][:500]):
            if isinstance(it, dict) and it.get("section") in record.SECTIONS:
                items.append({"id": str(it.get("id") or f"u{n}")[:20], "section": it["section"],
                              "text": str(it.get("text") or "")[:2000],
                              "evidence": strs(it.get("evidence"), seg_ids, 200),
                              "origin": "user" if it.get("origin") == "user" else "ai"})
    field_ids = {f["id"] for f in template["manual_fields"]}
    manual = {k: str(v)[:2000] for k, v in (raw.get("manual") or {}).items()
              if k in field_ids} if isinstance(raw.get("manual"), dict) else {}
    return {"segments": segs, "record": items, "manual": manual}


def final_segments(analysis, review):
    """AI の結果に医師の修正を重ねた最終的な区間一覧。"""
    edits = (review or {}).get("segments", {})
    out = []
    for s in analysis["segments"]:
        ai = s.get("ai")
        e = edits.get(s["id"])
        if e:
            final = {k: e[k] for k in SEG_FIELDS}
            oob = e["out_of_body"]
        else:
            final = {k: ai[k] for k in SEG_FIELDS} if ai else None
            oob = s["out_of_body"]
        ai_cmp = {k: ai[k] for k in SEG_FIELDS} if ai else None
        out.append({"id": s["id"], "start": s["start"], "end": s["end"], "out_of_body": oob,
                    "ai_out_of_body": s["out_of_body"], "ai": ai, "final": final,
                    "modified": bool(e) and (oob != s["out_of_body"] or (not oob and final != ai_cmp))})
    return out


def final_record(analysis, review):
    items = (review or {}).get("record")
    if items is None:
        items = [{**i, "origin": "ai"} for i in analysis["record"]]
    return items


def labels(case, template, analysis, review):
    """医師の修正を学習用ラベルとして書き出す。"""
    ai_text = {i["id"]: i["text"] for i in analysis["record"]}
    final_items = final_record(analysis, review)
    kept = {i["id"] for i in final_items if i["origin"] == "ai"}
    return {
        "case_id": case["id"], "procedure": case["procedure"], "meta": analysis["meta"],
        "approved": (review or {}).get("approved"),
        "demo_warning": "デモモードの擬似結果です。学習に使わないでください。" if analysis["meta"]["demo"] else None,
        "segments": [{k: s[k] for k in ("id", "start", "end", "out_of_body", "ai_out_of_body", "ai", "final", "modified")}
                     for s in final_segments(analysis, review)],
        "record": [{"id": i["id"], "section": i["section"], "origin": i["origin"], "evidence": i["evidence"],
                    "ai_text": ai_text.get(i["id"]) if i["origin"] == "ai" else None, "final_text": i["text"],
                    "modified": i["origin"] == "user" or ai_text.get(i["id"]) != i["text"]}
                   for i in final_items],
        "deleted_ai_items": [{"id": i["id"], "section": i["section"], "ai_text": i["text"]}
                             for i in analysis["record"] if i["id"] not in kept],
    }


def markdown(case, template, analysis, review):
    review = review or {}
    meta = analysis["meta"]
    segs = final_segments(analysis, review)
    by_id = {s["id"]: s for s in segs}
    phase_names = {p["id"]: p["name"] for p in template["phases"]}
    approved = review.get("approved")
    lines = [f"# 手術記録: {case['title']}", ""]
    if meta["demo"]:
        lines += ["> **デモモードの擬似結果です。映像は解析されていません。診療記録として使用できません。**", ""]
    lines += [f"- 術式: {template['name']}",
              f"- 状態: {'承認済み(' + approved['by'] + '、' + approved['at'] + ')' if approved else '未承認の下書き'}",
              f"- 映像の長さ: {fmt_time(meta['duration'])}", ""]
    manual = review.get("manual", {})
    lines += ["## 基本情報", ""]
    for f in template["manual_fields"]:
        lines.append(f"- {f['label']}: {manual.get(f['id'], '').strip() or '(未入力)'}")
    items = final_record(analysis, review)
    for section in record.SECTIONS:
        sec = [i for i in items if i["section"] == section and i["text"].strip()]
        if not sec:
            continue
        lines += ["", f"## {section}", ""]
        for i in sec:
            ev = [by_id[e] for e in i["evidence"] if e in by_id]
            ref = f"(映像 {fmt_time(min(s['start'] for s in ev))}〜{fmt_time(max(s['end'] for s in ev))})" if ev else ""
            lines.append(f"- {i['text'].strip()}{ref}")
    lines += ["", "## フェーズ別の時間(映像上)", "", "| 開始 | 終了 | フェーズ | 時間 |", "|---|---|---|---|"]
    for b in record.phase_blocks(segs, get=lambda s: s["final"] or {}):
        name = "体外" if b["phase"] == "out_of_body" else phase_names.get(b["phase"], "不明")
        lines.append(f"| {fmt_time(b['start'])} | {fmt_time(b['end'])} | {name} | {fmt_time(b['end'] - b['start'])} |")
    model = "デモ(モデル未使用)" if meta["demo"] else f"{meta['backend']} / {meta['model']}"
    lines += ["", "---", f"AI による下書き(解析: {meta['created']}、モデル: {model}、"
              f"テンプレート: {meta['template']} v{meta['template_version']})。"
              + ("医師が確認し承認済み。" if approved else "医師による確認・承認前。")]
    return "\n".join(lines) + "\n"
