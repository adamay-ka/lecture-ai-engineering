"use strict";
// 外部ライブラリなし。モデルの出力は信頼できない文字列として扱い、必ず textContent で描画する。

const app = document.getElementById("app");
const PALETTE = ["#4e79a7", "#f28e2b", "#59a14f", "#b07aa1", "#e15759", "#76b7b2", "#edc948", "#9c755f", "#ff9da7", "#86bcb6"];
const UNKNOWN_COLOR = "#cfd6dd";
const SECTIONS = ["手術手順", "術中所見", "イベント"];
const STATUS = { new: "未解析", processing: "解析中", analyzed: "確認待ち", approved: "承認済み", error: "エラー" };
let procedures = {};
let pollTimer = null;
let cleanup = null;

function h(tag, attrs, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === false || v == null) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else if (k === "style") el.style.cssText = v;
    else if (k in el && k !== "list") el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat()) if (c != null && c !== false) el.append(c);
  return el;
}
// null / false を除いて子要素を入れ替える(DOM 標準の replaceChildren は null を "null" と描画する)
function put(el, ...children) {
  el.replaceChildren(...children.flat().filter((c) => c != null && c !== false));
}
async function api(method, path, body) {
  const opt = { method, headers: {} };
  if (body !== undefined) { opt.body = JSON.stringify(body); opt.headers["Content-Type"] = "application/json"; }
  const res = await fetch(path, opt);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `エラー (${res.status})`);
  return data;
}
function toast(msg, isError) {
  const t = document.getElementById("toast");
  t.textContent = msg; t.className = "show" + (isError ? " err" : "");
  clearTimeout(toast.timer); toast.timer = setTimeout(() => (t.className = ""), isError ? 6000 : 2500);
}
const fail = (e) => toast(e.message, true);
function fmt(sec) {
  sec = Math.round(sec);
  const p = (n) => String(n).padStart(2, "0");
  return `${p(Math.floor(sec / 3600))}:${p(Math.floor(sec % 3600 / 60))}:${p(sec % 60)}`;
}
function badge(status) { return h("span", { class: "badge " + status }, STATUS[status] || status); }

// ---------- ルーティング ----------
async function route() {
  clearTimeout(pollTimer);
  if (cleanup) { cleanup(); cleanup = null; }
  const [, name, id] = location.hash.split("/");
  try {
    if (!Object.keys(procedures).length) procedures = await api("GET", "/api/procedures");
    if (name === "case" && id) await caseView(id);
    else if (name === "settings") await settingsView();
    else await homeView();
  } catch (e) {
    put(app, h("div", { class: "banner error" }, e.message), h("a", { href: "#/" }, "症例一覧へ戻る"));
  }
}
window.addEventListener("hashchange", route);

// ---------- 症例一覧 ----------
async function homeView() {
  const [status, cases, inbox] = await Promise.all([api("GET", "/api/status"), api("GET", "/api/cases"), api("GET", "/api/inbox")]);
  const s = status.settings;
  const title = h("input", { type: "text", placeholder: "例: 2026-12-04 症例A(患者氏名は入れない)", maxLength: 100 });
  const proc = h("select", {}, Object.values(procedures).map((p) => h("option", { value: p.id }, p.name)));
  const file = h("input", { type: "file", accept: "video/*,.mts,.m2ts,.mkv,.avi,.mpg,.ts" });
  const inboxSel = h("select", {}, h("option", { value: "" }, "(選択しない)"), inbox.map((n) => h("option", { value: n }, n)));
  const bar = h("div", { class: "progress", hidden: true }, h("div", { style: "width:0" }));
  const submit = h("button", { class: "primary", type: "submit" }, "症例を登録");

  async function onSubmit(ev) {
    ev.preventDefault();
    if (!file.files[0] && !inboxSel.value) return toast("動画を選んでください。", true);
    submit.disabled = true;
    try {
      let created;
      if (inboxSel.value) {
        created = await api("POST", "/api/cases", { title: title.value, procedure: proc.value, inbox_file: inboxSel.value });
      } else {
        bar.hidden = false;
        created = await upload(file.files[0], title.value, proc.value, (p) => (bar.firstChild.style.width = p * 100 + "%"));
      }
      location.hash = "#/case/" + created.id;
    } catch (e) { fail(e); submit.disabled = false; bar.hidden = true; }
  }

  const rows = cases.map((c) => h("tr", { class: "clickable", onclick: () => (location.hash = "#/case/" + c.id) },
    h("td", {}, h("a", { href: "#/case/" + c.id }, c.title)),
    h("td", {}, procedures[c.procedure]?.name || c.procedure),
    h("td", {}, badge(c.status)), h("td", { class: "muted" }, c.created)));

  put(app, 
    !status.tools.ffmpeg || !status.tools.ffprobe
      ? h("div", { class: "banner error" }, "ffmpeg が見つかりません。解析には ffmpeg のインストールが必要です(README 参照)。") : null,
    s.backend === "demo"
      ? h("div", { class: "banner warn" }, "現在はデモモードです。映像は解析されず、画面確認用の擬似結果が表示されます。実際に解析するには ",
          h("a", { href: "#/settings" }, "設定"), " でローカルのモデルを指定してください。") : null,
    h("form", { class: "panel", onsubmit: onSubmit },
      h("h2", {}, "新しい症例"),
      h("div", { class: "form-grid" },
        h("label", { class: "field" }, h("span", {}, "症例名"), title),
        h("label", { class: "field" }, h("span", {}, "術式"), proc),
        h("label", { class: "field" }, h("span", {}, "動画ファイルを選ぶ"), file),
        h("label", { class: "field" }, h("span", {}, "または取り込みフォルダから選ぶ(大きな動画向け・コピーしません)"), inboxSel)),
      h("p", { class: "muted small" }, "取り込みフォルダ: " + status.inbox_dir),
      bar, submit),
    h("div", { class: "panel" },
      h("h2", {}, "症例一覧"),
      cases.length
        ? h("table", {}, h("thead", {}, h("tr", {}, ["症例名", "術式", "状態", "登録日時"].map((t) => h("th", {}, t)))), h("tbody", {}, rows))
        : h("p", { class: "muted" }, "まだ症例がありません。上のフォームから動画を登録してください。")));
  if (cases.some((c) => c.status === "processing")) pollTimer = setTimeout(route, 3000);
}

function upload(file, title, procedure, onProgress) {
  return new Promise((resolve, reject) => {
    const q = new URLSearchParams({ title, procedure, filename: file.name });
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/cases/upload?" + q);
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
    xhr.onload = () => {
      let data = {};
      try { data = JSON.parse(xhr.responseText); } catch (_) { /* 下で処理 */ }
      xhr.status < 300 ? resolve(data) : reject(new Error(data.error || `アップロードに失敗しました (${xhr.status})`));
    };
    xhr.onerror = () => reject(new Error("アップロードに失敗しました。"));
    xhr.send(file);
  });
}

// ---------- 設定 ----------
async function settingsView() {
  const { settings: s, data_dir } = await api("GET", "/api/status");
  const f = {
    backend: h("select", {},
      h("option", { value: "demo" }, "デモ(モデルを使わない・画面確認用)"),
      h("option", { value: "ollama" }, "Ollama"),
      h("option", { value: "openai" }, "OpenAI 互換 API(vLLM / llama.cpp など)")),
    ollama_url: h("input", { type: "text" }), openai_url: h("input", { type: "text" }),
    model: h("input", { type: "text", placeholder: "インストール済みの画像言語モデル名", list: "models" }),
    text_model: h("input", { type: "text", placeholder: "空欄なら上と同じモデル", list: "models" }),
    api_key: h("input", { type: "text", placeholder: "通常は不要" }),
    frames_per_segment: h("input", { type: "number", min: 1, max: 16 }),
    use_llm_record: h("input", { type: "checkbox" }),
  };
  for (const [k, el] of Object.entries(f)) el.type === "checkbox" ? (el.checked = s[k]) : (el.value = s[k]);
  const values = () => Object.fromEntries(Object.entries(f).map(([k, el]) =>
    [k, el.type === "checkbox" ? el.checked : el.type === "number" ? Number(el.value) : el.value.trim()]));
  const models = h("datalist", { id: "models" });
  const result = h("p", { class: "small" });
  const rows = { ollama: null, openai: null };
  const sync = () => {
    rows.ollama.hidden = f.backend.value !== "ollama";
    rows.openai.hidden = f.backend.value !== "openai";
    modelBox.hidden = f.backend.value === "demo";
  };
  rows.ollama = h("label", { class: "field" }, h("span", {}, "Ollama の URL"), f.ollama_url);
  rows.openai = h("div", {},
    h("label", { class: "field" }, h("span", {}, "API の URL(/v1 の手前まで)"), f.openai_url),
    h("label", { class: "field" }, h("span", {}, "API キー"), f.api_key));
  const modelBox = h("div", {}, rows.ollama, rows.openai,
    h("label", { class: "field" }, h("span", {}, "画像言語モデル(区間の解析)"), f.model),
    h("label", { class: "field" }, h("span", {}, "文章生成モデル(記録の文章化)"), f.text_model),
    h("label", { class: "field" }, h("span", {}, "1 区間あたりモデルに渡す画像の枚数(1〜16)"), f.frames_per_segment),
    h("label", { class: "row" }, f.use_llm_record, "記録の文章化に LLM を使う(オフなら規則ベース)"), models);
  f.backend.addEventListener("change", sync);
  sync();

  async function test() {
    result.textContent = "確認中…";
    try {
      const r = await api("POST", "/api/settings/test", values());
      result.textContent = (r.ok ? "✔ " : "✖ ") + r.message
        + (r.ok && r.local === false ? "。注意: この URL はこの PC・院内 LAN の外です。映像が外部に送信されます。" : "");
      result.style.color = r.ok && r.local !== false ? "var(--ok)" : "var(--danger)";
      put(models, ...r.models.map((m) => h("option", { value: m })));
    } catch (e) { result.textContent = e.message; }
  }
  async function save() {
    try { await api("PUT", "/api/settings", values()); toast("保存しました"); } catch (e) { fail(e); }
  }
  put(app, h("div", { class: "panel", style: "max-width:720px" },
    h("h2", {}, "解析に使うモデル"),
    h("label", { class: "field" }, h("span", {}, "バックエンド"), f.backend), modelBox,
    h("div", { class: "row", style: "margin-top:14px" },
      h("button", { class: "primary", onclick: save }, "保存"), h("button", { onclick: test }, "接続を確認")),
    result,
    h("p", { class: "muted small" }, "データ保存先: " + data_dir)));
}

// ---------- 症例画面 ----------
async function caseView(id) {
  const { case: c, analysis, review: saved } = await api("GET", "/api/cases/" + id);
  const tpl = procedures[c.procedure];
  const head = h("div", { class: "case-head" },
    h("a", { href: "#/" }, "← 一覧"), h("h1", {}, c.title), h("span", { class: "muted" }, tpl.name), badge(c.status));
  const analyze = async () => {
    if (analysis && !confirm("再解析すると、これまでの修正内容は使われなくなります(バックアップは残ります)。続けますか?")) return;
    try { await api("POST", `/api/cases/${id}/analyze`); route(); } catch (e) { fail(e); }
  };
  const remove = async () => {
    if (!confirm("この症例を削除しますか?(取り込みフォルダの元動画は残ります)")) return;
    try { await api("DELETE", "/api/cases/" + id); location.hash = "#/"; } catch (e) { fail(e); }
  };

  if (c.status === "processing") {
    const job = c.job || { message: "準備中", progress: 0 };
    put(app, head, h("div", { class: "panel" }, h("h2", {}, "解析中"), h("p", {}, job.message),
      h("div", { class: "progress" }, h("div", { style: `width:${job.progress * 100}%` })),
      h("p", { class: "muted small" }, "このページを閉じても解析は続きます。")));
    pollTimer = setTimeout(route, 1500);
    return;
  }
  if (!analysis) {
    put(app, head,
      c.status === "error" ? h("div", { class: "banner error" }, "解析に失敗しました: " + (c.error || "")) : null,
      h("div", { class: "panel" }, h("h2", {}, "解析"), h("p", {}, "動画: " + c.video),
        h("div", { class: "row" }, h("button", { class: "primary", onclick: analyze }, "解析を実行"),
          h("button", { class: "danger", onclick: remove }, "症例を削除"))));
    return;
  }

  // --- 状態 ---
  const meta = analysis.meta;
  const approved = saved?.approved || null;
  const locked = !!approved;
  const review = { segments: saved?.segments || {}, record: saved?.record || null, manual: saved?.manual || {} };
  const segs = analysis.segments;
  const phaseIdx = Object.fromEntries(tpl.phases.map((p, i) => [p.id, i]));
  const phaseName = (id) => tpl.phases[phaseIdx[id]]?.name || "不明";
  const phaseColor = (id) => (id in phaseIdx ? PALETTE[phaseIdx[id] % PALETTE.length] : UNKNOWN_COLOR);
  const EMPTY = { phase: "unknown", instruments: [], anatomy: [], action: "", events: [], findings: "", confidence: 0 };
  const finalOf = (s) => review.segments[s.id] || { ...(s.ai || EMPTY), out_of_body: s.out_of_body };
  const isEdited = (s) => s.id in review.segments;
  let current = segs[0];
  let tab = "record";
  const saveState = h("span", { class: "muted small" }, saved?.updated ? "保存済み " + saved.updated : "");
  let saveTimer = null;
  let saving = Promise.resolve();
  function flush() {
    clearTimeout(saveTimer); saveTimer = null;
    saving = saving.then(() => api("PUT", `/api/cases/${id}/review`, review))
      .then((r) => (saveState.textContent = "保存済み " + r.updated))
      .catch((e) => { saveState.textContent = "保存に失敗しました"; fail(e); });
    return saving;
  }
  function changed() {
    saveState.textContent = "保存中…";
    clearTimeout(saveTimer); saveTimer = setTimeout(flush, 700);
  }
  cleanup = () => { if (saveTimer) flush(); };

  // --- 動画とタイムライン ---
  const video = h("video", { src: `/media/${id}/video`, controls: true, muted: true, preload: "metadata" });
  const playhead = h("div", { class: "playhead" });
  const timeline = h("div", { class: "timeline", title: "クリックでその時刻へ移動" });
  const duration = meta.duration;
  const segAt = (t) => segs.find((s) => t >= s.start && t < s.end) || segs[segs.length - 1];
  function seek(t) { video.currentTime = Math.min(Math.max(0, t), duration - 0.1); setCurrent(segAt(t)); }
  timeline.addEventListener("click", (e) => {
    const r = timeline.getBoundingClientRect();
    seek((e.clientX - r.left) / r.width * duration);
  });
  video.addEventListener("timeupdate", () => {
    playhead.style.left = video.currentTime / duration * 100 + "%";
    const s = segAt(video.currentTime);
    if (s !== current && !segPanel.contains(document.activeElement)) setCurrent(s);
  });
  function drawTimeline() {
    video.classList.toggle("blur", finalOf(current).out_of_body);
    put(timeline, playhead, ...segs.map((s) => {
      const f = finalOf(s);
      return h("div", {
        class: "seg" + (f.out_of_body ? " oob" : "") + (!isEdited(s) && s.ai && s.ai.confidence < 0.5 ? " lowconf" : "") + (s === current ? " current" : ""),
        style: `left:${s.start / duration * 100}%;width:${(s.end - s.start) / duration * 100}%;background:${phaseColor(f.phase)}`,
        title: `${fmt(s.start)}〜${fmt(s.end)} ${f.out_of_body ? "体外" : phaseName(f.phase)}`,
      });
    }));
  }
  const legend = h("div", { class: "legend" },
    tpl.phases.map((p) => h("span", {}, h("i", { style: "background:" + phaseColor(p.id) }), p.name)),
    h("span", {}, h("i", { style: "background:" + UNKNOWN_COLOR }), "不明"),
    h("span", {}, h("i", { style: "background:repeating-linear-gradient(45deg,#9aa5b1 0 3px,#c5ccd4 3px 6px)" }), "体外"),
    h("span", { class: "muted" }, "斜線 = AI の確信度が低い区間"));

  // --- 区間の詳細・修正 ---
  const segPanel = h("div", { class: "panel" });
  function chipGroup(options, selected, onChange) {
    return h("div", { class: "chips" }, options.map((o) => {
      const box = h("input", { type: "checkbox", checked: selected.includes(o.id), disabled: locked });
      const chip = h("label", { class: "chip" + (box.checked ? " on" : "") }, box, o.name);
      box.addEventListener("change", () => {
        chip.classList.toggle("on", box.checked);
        onChange(options.filter((x, i) => chip.parentNode.children[i].firstChild.checked).map((x) => x.id));
      });
      return chip;
    }));
  }
  function drawSegPanel() {
    const s = current, f = finalOf(s);
    const edit = (patch) => {
      review.segments[s.id] = { ...finalOf(s), ...patch };
      delete review.segments[s.id].confidence; delete review.segments[s.id].phase_raw;
      changed(); drawTimeline(); if (tab === "segments") drawTab();
      editedBadge.hidden = false; resetBtn.hidden = locked;
    };
    const editedBadge = h("span", { class: "badge edited", hidden: !isEdited(s) }, "修正済み");
    const resetBtn = h("button", { class: "link", hidden: !isEdited(s) || locked, onclick: () => {
      delete review.segments[s.id]; changed(); drawTimeline(); drawSegPanel(); if (tab === "segments") drawTab();
    } }, "AI の結果に戻す");
    const oob = h("input", { type: "checkbox", checked: f.out_of_body, disabled: locked,
      onchange: () => { edit({ out_of_body: oob.checked }); drawSegPanel(); } });
    const film = h("div", { class: "filmstrip" }, s.frames.map((name) => h("img", {
      src: `/media/${id}/frames/${name}`, alt: "区間の静止画", loading: "lazy", class: f.out_of_body ? "blur" : "",
      onclick: (e) => !f.out_of_body && lightbox(e.target.src) })));
    const body = f.out_of_body
      ? h("p", { class: "muted" }, "体外と判定された区間です。解析と記録の対象から外れ、静止画はぼかして表示します。誤判定ならチェックを外してください。")
      : h("div", {},
          h("label", { class: "field" }, h("span", {}, "フェーズ"),
            h("select", { disabled: locked, onchange: (e) => edit({ phase: e.target.value }) },
              [...tpl.phases, { id: "unknown", name: "不明" }].map((p) => h("option", { value: p.id, selected: p.id === f.phase }, p.name)))),
          h("label", { class: "field" }, h("span", {}, "操作"),
            h("textarea", { rows: 2, value: f.action, disabled: locked, oninput: (e) => edit({ action: e.target.value }) })),
          h("div", { class: "field" }, h("span", { class: "muted small" }, "器具"), chipGroup(tpl.instruments, f.instruments, (v) => edit({ instruments: v }))),
          h("div", { class: "field", style: "margin-top:10px" }, h("span", { class: "muted small" }, "イベント"), chipGroup(tpl.events, f.events, (v) => edit({ events: v }))),
          h("div", { class: "form-grid", style: "margin-top:10px" },
            h("label", { class: "field" }, h("span", {}, "臓器・構造(読点区切り)"),
              h("input", { type: "text", value: f.anatomy.join("、"), disabled: locked,
                oninput: (e) => edit({ anatomy: e.target.value.split(/[、,]/).map((x) => x.trim()).filter(Boolean) }) })),
            h("label", { class: "field" }, h("span", {}, "所見"),
              h("input", { type: "text", value: f.findings, disabled: locked, oninput: (e) => edit({ findings: e.target.value }) }))));
    put(segPanel, 
      h("div", { class: "row" },
        h("h2", { style: "margin:0" }, `区間 ${Number(s.id.slice(1))}(${fmt(s.start)}〜${fmt(s.end)})`),
        s.ai && !s.out_of_body ? h("span", { class: "badge" }, `AI 確信度 ${Math.round(s.ai.confidence * 100)}%`) : null,
        editedBadge, resetBtn,
        h("span", { class: "grow" }), h("label", { class: "row small" }, oob, "体外(解析対象外)")),
      s.error ? h("div", { class: "banner error", style: "margin:8px 0" }, "この区間は解析に失敗しました: " + s.error) : null,
      film, body);
  }
  function setCurrent(s) {
    if (s === current) return;
    current = s; drawTimeline(); drawSegPanel(); if (tab === "segments") drawTab();
  }

  // --- 右側のタブ ---
  const tabBody = h("div", { class: "scroll" });
  const tabDefs = [["record", "手術記録"], ["segments", "区間一覧"], ["manual", "基本情報"]];
  const tabBar = h("div", { class: "tabs", role: "tablist" }, tabDefs.map(([k, label]) =>
    h("button", { role: "tab", "aria-selected": String(k === tab), onclick: (e) => {
      tab = k; [...tabBar.children].forEach((b) => b.setAttribute("aria-selected", String(b === e.target))); drawTab();
    } }, label)));
  const evidenceRange = (ids) => {
    const ev = segs.filter((s) => ids.includes(s.id));
    return ev.length ? [Math.min(...ev.map((s) => s.start)), Math.max(...ev.map((s) => s.end))] : null;
  };
  const autosize = (ta) => { ta.style.height = "auto"; ta.style.height = ta.scrollHeight + 2 + "px"; };
  const aiText = Object.fromEntries(analysis.record.map((i) => [i.id, i.text]));
  const items = () => review.record || (review.record = analysis.record.map((i) => ({ ...i, origin: "ai" })));
  function drawRecord() {
    const list = review.record || analysis.record.map((i) => ({ ...i, origin: "ai" }));
    const out = [];
    if (meta.record_note) out.push(h("div", { class: "banner warn" }, meta.record_note));
    out.push(h("p", { class: "muted small" }, "各項目の時刻を押すと根拠の映像へ移動します。文章は自由に修正でき、修正内容は自動保存されます。区間のフェーズを直しても、ここの文章は自動では変わりません。"));
    for (const section of SECTIONS) {
      out.push(h("h3", {}, section));
      for (const it of list.filter((i) => i.section === section)) {
        const range = evidenceRange(it.evidence);
        const state = h("span", { class: "badge" + (it.origin === "user" || aiText[it.id] !== it.text ? " edited" : "") },
          it.origin === "user" ? "追記" : aiText[it.id] !== it.text ? "修正済み" : "AI");
        const ta = h("textarea", { rows: 1, value: it.text, disabled: locked, "aria-label": section + "の記載", oninput: () => {
          items().find((x) => x.id === it.id).text = ta.value; it.text = ta.value; autosize(ta); changed();
          if (it.origin === "ai") { const m = aiText[it.id] !== ta.value; state.textContent = m ? "修正済み" : "AI"; state.classList.toggle("edited", m); }
        } });
        out.push(h("div", { class: "rec-item" }, ta, h("div", { class: "meta" }, state,
          range ? h("button", { class: "evidence", onclick: () => seek(range[0]) }, `▶ ${fmt(range[0])}〜${fmt(range[1])}`)
                : h("span", { class: "muted" }, "根拠の区間なし"),
          h("span", { class: "grow" }),
          locked ? null : h("button", { class: "link", onclick: () => { review.record = items().filter((x) => x.id !== it.id); changed(); drawTab(); } }, "削除"))));
        queueMicrotask(() => autosize(ta));
      }
      if (!locked) out.push(h("button", { class: "link", onclick: () => {
        items().push({ id: "u" + Date.now().toString(36), section, text: "", evidence: [current.id], origin: "user" });
        changed(); drawTab();
        const tas = tabBody.querySelectorAll("textarea"); // 追加した項目へフォーカス
        [...tas].reverse().find((t) => t.value === "")?.focus();
      } }, `+ ${section}に項目を追加(根拠: 表示中の区間)`));
    }
    return out;
  }
  function drawSegments() {
    return h("table", {}, h("thead", {}, h("tr", {}, ["時刻", "フェーズ", "操作", ""].map((t) => h("th", {}, t)))),
      h("tbody", {}, segs.map((s) => {
        const f = finalOf(s);
        return h("tr", { class: "seg-row clickable" + (s === current ? " current" : ""), onclick: () => seek(s.start) },
          h("td", {}, fmt(s.start)),
          h("td", {}, h("span", { class: "swatch", style: "background:" + (f.out_of_body ? "#9aa5b1" : phaseColor(f.phase)) }), f.out_of_body ? "体外" : phaseName(f.phase)),
          h("td", {}, f.out_of_body ? "" : f.action),
          h("td", {}, isEdited(s) ? h("span", { class: "badge edited" }, "修正済み")
            : s.ai && !f.out_of_body && s.ai.confidence < 0.5 ? h("span", { class: "badge" }, "要確認") : null));
      })));
  }
  function drawManual() {
    return [h("p", { class: "muted small" }, "映像からは分からない項目です。手入力してください。"),
      ...tpl.manual_fields.map((fd) => h("label", { class: "field" }, h("span", {}, fd.label),
        h(fd.type === "textarea" ? "textarea" : "input", { type: fd.type === "textarea" ? null : "text", value: review.manual[fd.id] || "",
          disabled: locked, oninput: (e) => { review.manual[fd.id] = e.target.value; changed(); } })))];
  }
  function drawTab() {
    const top = tabBody.scrollTop;
    put(tabBody, ...[tab === "record" ? drawRecord() : tab === "segments" ? drawSegments() : drawManual()].flat());
    tabBody.scrollTop = top;
  }

  // --- 承認と書き出し ---
  async function approve() {
    const by = prompt("内容を確認し、この記録を承認します。承認者名を入力してください。");
    if (!by || !by.trim()) return;
    try { await flush(); await api("POST", `/api/cases/${id}/approve`, { by: by.trim() }); cleanup = null; route(); } catch (e) { fail(e); }
  }
  async function unapprove() {
    try { await api("POST", `/api/cases/${id}/unapprove`); route(); } catch (e) { fail(e); }
  }
  const exportLink = (format, label) => h("a", { class: "btn", href: `/api/cases/${id}/export?format=${format}`,
    onclick: async (e) => { if (saveTimer) { e.preventDefault(); await flush(); location.href = e.target.href; } } }, label);
  head.append(...[h("span", { class: "grow" }), saveState,
    locked ? h("button", { onclick: unapprove }, "承認を取り消す") : h("button", { class: "primary", onclick: approve }, "確認して承認"),
    exportLink("md", "記録を書き出す"), exportLink("labels", "修正ラベルを書き出す"),
    locked ? null : h("button", { onclick: analyze }, "再解析"),
    h("button", { class: "danger", onclick: remove }, "削除")].filter(Boolean));

  const modelNote = meta.demo ? "デモ(モデル未使用)" : `${meta.backend} / ${meta.model}`;
  put(app, head,
    meta.demo ? h("div", { class: "banner demo" }, "デモモードの擬似結果です。映像は解析されていません。画面と操作の確認専用で、診療記録には使えません。") : null,
    approved ? h("div", { class: "banner warn" }, `承認済み(${approved.by}、${approved.at})。編集するには承認を取り消してください。`) : null,
    c.status === "error" ? h("div", { class: "banner error" }, "直近の再解析に失敗しました: " + (c.error || "") + "(表示は前回の結果です)") : null,
    h("div", { class: "case-grid" },
      h("div", {}, h("div", { class: "panel" }, h("div", { class: "video-wrap" }, video), timeline, legend,
        h("p", { class: "muted small", style: "margin:8px 0 0" }, `解析: ${meta.created} / モデル: ${modelNote} / ${segs.length} 区間`)), segPanel),
      h("div", { class: "panel" }, tabBar, tabBody)));
  drawTimeline(); drawSegPanel(); drawTab();
}

function lightbox(src) {
  const box = h("div", { class: "lightbox", onclick: () => box.remove() }, h("img", { src, alt: "拡大した静止画" }));
  document.body.append(box);
}

route();
