import { useEffect, useMemo, useRef, useState } from "react";
import { aiAvailable, errorMessage, explain, grade, type GradeResult } from "./ai";
import { onClaude } from "./claude";
import { QImg } from "./images";
import { isUnlocked, unlock } from "./gate";
import { SYNC_BRANCH, syncGitHub } from "./github";
import {
  CATS,
  KANA,
  buildPlan,
  buildSession,
  catStats,
  dayStr,
  emptyState,
  estimate,
  loadLocal,
  loadState,
  markUnsure,
  merge,
  record,
  saveLocal,
  saveState,
  storageOk,
  streak,
  type Choice,
  type LocalConf,
  type PmQuestion,
  type Question,
  type State,
} from "./store";

type Tab = "home" | "a" | "b" | "stats" | "settings";
type Run =
  | { kind: "drill"; qs: Question[]; title: string }
  | { kind: "mock"; qs: Question[]; title: string; exam: string }
  | { kind: "pm"; q: PmQuestion };

const pct = (x: number) => `${Math.round(x * 100)}%`;
const mmss = (sec: number) => `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, "0")}`;

export default function App() {
  const [state, setStateRaw] = useState<State>(loadState);
  const [local, setLocalRaw] = useState<LocalConf>(loadLocal);
  const [qs, setQs] = useState<Question[]>([]);
  const [pms, setPms] = useState<PmQuestion[]>([]);
  const [tab, setTab] = useState<Tab>("home");
  const [run, setRun] = useState<Run | null>(null);
  const [syncMsg, setSyncMsg] = useState("");
  const [unlocked, setUnlocked] = useState(isUnlocked);
  const [ai, setAi] = useState(false);
  useEffect(() => {
    void aiAvailable(local.apiKey).then(setAi);
  }, [local.apiKey]);

  const setState = (f: (s: State) => State) =>
    setStateRaw((s) => {
      const n = f(s);
      saveState(n);
      return n;
    });
  const setLocal = (c: LocalConf) => {
    saveLocal(c);
    setLocalRaw(c);
  };

  useEffect(() => {
    fetch("data/questions.json").then((r) => r.json()).then(setQs).catch(() => setQs([]));
    fetch("data/pm.json").then((r) => r.json()).then(setPms).catch(() => setPms([]));
  }, []);

  const canSync = !onClaude && !!(local.ghToken && local.ghRepo);
  const stateRef = useRef(state);
  stateRef.current = state;
  const sync = async () => {
    if (!canSync) return;
    setSyncMsg("同期中…");
    try {
      const merged = await syncGitHub(local.ghToken, local.ghRepo, stateRef.current);
      setState((cur) => merge(cur, merged));
      setLocal({ ...local, lastSync: Date.now() });
      setSyncMsg("同期しました");
    } catch (e) {
      setSyncMsg(e instanceof Error ? e.message : String(e));
    }
  };
  // 起動時と、演習を終えてホームに戻ったときに自動で同期する
  useEffect(() => {
    if (unlocked && !run) void sync();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [unlocked, run === null]);

  if (!unlocked) return <Gate onOk={() => setUnlocked(true)} />;
  if (run?.kind === "drill" || run?.kind === "mock") {
    return (
      <Drill
        run={run}
        state={state}
        setState={setState}
        apiKey={local.apiKey}
        ai={ai}
        onExit={() => setRun(null)}
      />
    );
  }
  if (run?.kind === "pm") {
    return <PmRun q={run.q} state={state} setState={setState} apiKey={local.apiKey} ai={ai} onExit={() => setRun(null)} />;
  }

  return (
    <div className="app">
      <main>
        {tab === "home" && <Home state={state} qs={qs} pms={pms} setRun={setRun} sync={canSync ? sync : undefined} syncMsg={syncMsg} />}
        {tab === "a" && <TabA state={state} qs={qs} setRun={setRun} />}
        {tab === "b" && <TabB state={state} pms={pms} setRun={setRun} />}
        {tab === "stats" && <Stats state={state} qs={qs} pms={pms} />}
        {tab === "settings" && (
          <Settings state={state} setState={setState} local={local} setLocal={setLocal} sync={sync} syncMsg={syncMsg} />
        )}
      </main>
      <nav className="tabs">
        {(
          [
            ["home", "ホーム"],
            ["a", "科目A"],
            ["b", "科目B"],
            ["stats", "成績"],
            ["settings", "設定"],
          ] as [Tab, string][]
        ).map(([t, label]) => (
          <button key={t} className={tab === t ? "on" : ""} onClick={() => setTab(t)}>
            {label}
          </button>
        ))}
      </nav>
    </div>
  );
}

// ---------------- ホーム ----------------
function Home(p: {
  state: State;
  qs: Question[];
  pms: PmQuestion[];
  setRun: (r: Run) => void;
  sync?: () => void;
  syncMsg: string;
}) {
  const plan = useMemo(() => buildPlan(p.state, p.qs), [p.state, p.qs]);
  const today = p.state.days[dayStr()] ?? { a: 0, c: 0, n: 0, pm: 0 };
  const newLeft = Math.max(0, plan.newTarget - plan.newDone);
  const nextPm = p.pms.find((q) => !p.state.pm[q.id]?.length) ?? p.pms[0];
  const isSample = p.qs.length > 0 && p.qs.every((q) => q.exam === "sample");

  return (
    <>
      <header className="hero">
        <div>
          <div className="big">{plan.daysA >= 0 ? `科目Aまで ${plan.daysA}日` : plan.daysB >= 0 ? `科目Bまで ${plan.daysB}日` : "試験終了"}</div>
          <div className="sub">
            科目A {p.state.examA} / 科目B {p.state.examB}
          </div>
        </div>
        <div className="streak">
          <b>{streak(p.state)}</b>日連続
        </div>
      </header>

      {dayStr() >= "2027-01-20" && dayStr() <= "2027-02-16" && (
        <div className="card warn">
          <b>受験申込み: 2027年1月27日〜2月16日</b>
          <br />
          IPA のマイページから申し込み、科目A・科目Bの日時と会場を同時に予約してください。
        </div>
      )}
      {isSample && (
        <div className="card warn">いまはオリジナルのサンプル問題だけが入っています。過去問データは未取り込みです。</div>
      )}

      <section className="card">
        <h2>今日のメニュー</h2>
        <div className="menu">
          <div>
            <b>{plan.due.length}</b>
            <span>復習</span>
          </div>
          <div>
            <b>{newLeft}</b>
            <span>新規(残り)</span>
          </div>
          <div>
            <b>{today.a}</b>
            <span>今日解いた数</span>
          </div>
        </div>
        <button className="primary" disabled={!p.qs.length} onClick={() => p.setRun({ kind: "drill", qs: buildSession(p.state, p.qs, 10), title: "今日の10問" })}>
          10問やる(約10分)
        </button>
        <button disabled={!p.qs.length} onClick={() => p.setRun({ kind: "drill", qs: buildSession(p.state, p.qs, 5), title: "スキマ5問" })}>
          スキマ5問(約5分)
        </button>
        {plan.due.length === 0 && newLeft === 0 && today.a > 0 && <p className="ok">今日の科目Aノルマは達成です。</p>}
      </section>

      {nextPm && (
        <section className="card">
          <h2>科目B(記述)</h2>
          <p className="sub">
            今日 {today.pm} 問 / 目安: {plan.phase === "A" ? "週3問" : "1日1〜2問"}
          </p>
          <button onClick={() => p.setRun({ kind: "pm", q: nextPm })}>
            {nextPm.examLabel} 問{nextPm.no} {nextPm.field} を解く
          </button>
        </section>
      )}

      {p.sync && (
        <section className="card">
          <button onClick={p.sync}>GitHub と同期</button>
          {p.syncMsg && <p className="sub">{p.syncMsg}</p>}
        </section>
      )}
    </>
  );
}

// ---------------- 科目A タブ ----------------
function TabA(p: { state: State; qs: Question[]; setRun: (r: Run) => void }) {
  const stats = useMemo(() => catStats(p.state, p.qs), [p.state, p.qs]);
  const exams = useMemo(() => {
    const m = new Map<string, { label: string; n: number }>();
    for (const q of p.qs) m.set(q.exam, { label: q.examLabel, n: (m.get(q.exam)?.n ?? 0) + 1 });
    return [...m.entries()].sort((a, b) => (a[0] < b[0] ? 1 : -1));
  }, [p.qs]);
  const wrong = p.qs.filter((q) => p.state.q[q.id] && !p.state.q[q.id].lc);

  return (
    <>
      <h1>科目A(四肢択一)</h1>
      <section className="card">
        <h2>間違えた問題</h2>
        <button disabled={!wrong.length} onClick={() => p.setRun({ kind: "drill", qs: wrong.slice(0, 10), title: "間違えた問題" })}>
          直近不正解の {wrong.length} 問から10問
        </button>
      </section>
      <section className="card">
        <h2>分野別</h2>
        {stats.map((s) => (
          <button key={s.cat} className="row" onClick={() => p.setRun({ kind: "drill", qs: buildSession(p.state, p.qs, 10, s.cat), title: CATS[s.cat] })}>
            <span>{CATS[s.cat]}</span>
            <span className="sub">
              {s.seen}/{s.total}問 {s.seen ? `正答 ${pct(s.lastCorrect / s.seen)}` : ""}
            </span>
          </button>
        ))}
      </section>
      <section className="card">
        <h2>模試(本番形式・150分)</h2>
        <p className="sub">1回分を通しで解きます。途中で正誤は出ません。</p>
        {exams.map(([exam, e]) => {
          const last = [...p.state.mocks].reverse().find((m) => m.exam === exam);
          return (
            <button
              key={exam}
              className="row"
              onClick={() =>
                p.setRun({ kind: "mock", exam, title: `模試 ${e.label}`, qs: p.qs.filter((q) => q.exam === exam).sort((a, b) => a.no - b.no) })
              }
            >
              <span>
                {e.label}({e.n}問)
              </span>
              <span className="sub">{last ? `前回 ${last.score}/${last.total}` : "未受験"}</span>
            </button>
          );
        })}
      </section>
    </>
  );
}

// ---------------- 演習・模試 ----------------
function Drill(p: {
  run: Extract<Run, { kind: "drill" | "mock" }>;
  state: State;
  setState: (f: (s: State) => State) => void;
  apiKey: string;
  ai: boolean;
  onExit: () => void;
}) {
  const [ask, dialog] = useAsk();
  const mock = p.run.kind === "mock";
  const [queue, setQueue] = useState(p.run.qs);
  const [i, setI] = useState(0);
  const [picked, setPicked] = useState<Choice | null>(null);
  const [answers, setAnswers] = useState<Record<string, Choice>>({});
  const [flags, setFlags] = useState<Record<string, boolean>>({});
  const [results, setResults] = useState<boolean[]>([]);
  const [done, setDone] = useState(false);
  const [sec, setSec] = useState(0);
  const [expl, setExpl] = useState("");
  const [explBusy, setExplBusy] = useState(false);
  const [explErr, setExplErr] = useState("");
  const LIMIT = 150 * 60;

  useEffect(() => {
    if (done) return;
    const t = setInterval(() => setSec((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [done]);

  const q = queue[i];

  const finishMock = () => {
    let score = 0;
    p.setState((s) => {
      let n = s;
      score = 0;
      for (const mq of queue) {
        const a = answers[mq.id];
        if (a === undefined) continue;
        const ok = a === mq.answer;
        if (ok) score++;
        n = record(n, mq.id, ok ? "right" : "wrong");
      }
      const exam = p.run.kind === "mock" ? p.run.exam : "";
      return { ...n, mocks: [...n.mocks, { ts: Date.now(), exam, score, total: queue.length, sec }] };
    });
    setDone(true);
  };

  useEffect(() => {
    if (mock && !done && sec >= LIMIT) finishMock();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sec]);

  if (!queue.length) {
    return (
      <div className="app run">
        <RunHeader title={p.run.title} onExit={p.onExit} />
        <main>
          <p>出題できる問題がありません。</p>
        </main>
      </div>
    );
  }

  if (done) {
    const score = mock ? queue.filter((mq) => answers[mq.id] === mq.answer).length : results.filter(Boolean).length;
    const total = mock ? queue.length : results.length;
    const wrongList = mock ? queue.filter((mq) => answers[mq.id] !== mq.answer) : [];
    return (
      <div className="app run">
        <RunHeader title={p.run.title} onExit={p.onExit} />
        <main>
          <section className="card center">
            <div className="score">
              {score} / {total}
            </div>
            <div className="sub">
              正答率 {total ? pct(score / total) : "-"}・{mmss(sec)}
            </div>
            {mock && <p className={score / total >= 0.6 ? "ok" : "ng"}>{score / total >= 0.6 ? "合格基準(60%)を超えています" : "合格基準(60%)に届いていません"}</p>}
            <button className="primary" onClick={p.onExit}>
              終了
            </button>
          </section>
          {wrongList.length > 0 && (
            <section className="card">
              <h2>間違えた・未解答の問題</h2>
              <p className="sub">明日の復習に自動で入ります。</p>
              {wrongList.map((mq) => (
                <div key={mq.id} className="row static">
                  <span>
                    問{mq.no} {CATS[mq.cat]}
                  </span>
                  <span className="sub">
                    あなた: {answers[mq.id] === undefined ? "未解答" : KANA[answers[mq.id]]} / 正解: {KANA[mq.answer]}
                  </span>
                </div>
              ))}
            </section>
          )}
        </main>
      </div>
    );
  }

  const answered = picked !== null;
  const choose = (c: Choice) => {
    if (mock) {
      setAnswers((a) => ({ ...a, [q.id]: c }));
      return;
    }
    if (answered) return;
    setPicked(c);
    const ok = c === q.answer;
    // セット末尾の解き直しは定着確認だけ。成績と復習予定は初回の結果で決める
    const retry = queue.findIndex((x) => x.id === q.id) < i;
    if (!retry) {
      setResults((r) => [...r, ok]);
      p.setState((s) => record(s, q.id, ok ? "right" : "wrong"));
      if (!ok) setQueue((qq) => [...qq, q]);
    }
    setExpl(p.state.expl[q.id] ?? "");
    setExplErr("");
  };
  const next = () => {
    if (i + 1 >= queue.length) return mock ? finishMock() : setDone(true);
    setI(i + 1);
    setPicked(null);
    setExpl("");
    setExplErr("");
    window.scrollTo(0, 0);
  };
  const askExplain = async () => {
    setExplBusy(true);
    setExplErr("");
    try {
      const text = await explain(p.apiKey, q, setExpl);
      p.setState((s) => ({ ...s, expl: { ...s.expl, [q.id]: text } }));
    } catch (e) {
      setExplErr(errorMessage(e));
    } finally {
      setExplBusy(false);
    }
  };

  const cur = mock ? answers[q.id] : picked;
  return (
    <div className="app run">
      {dialog}
      <RunHeader title={p.run.title} onExit={p.onExit} right={mock ? `残り ${mmss(Math.max(0, LIMIT - sec))}` : `${i + 1}/${queue.length}`} />
      <div className="bar">
        <div style={{ width: `${((i + (answered ? 1 : 0)) / queue.length) * 100}%` }} />
      </div>
      <main>
        <div className="sub">
          {q.examLabel} 問{q.no}・{CATS[q.cat]}
          {mock && ` (${i + 1}/${queue.length})`}
        </div>
        {q.img ? <QImg src={q.img} alt={`問${q.no}`} /> : <p className="qtext">{q.text}</p>}
        <div className={q.choices ? "choices" : "choices grid"}>
          {KANA.map((k, idx) => {
            const c = idx as Choice;
            let cls = "choice";
            if (!mock && answered) cls += c === q.answer ? " right" : c === picked ? " wrong" : "";
            else if (cur === c) cls += " sel";
            return (
              <button key={k} className={cls} onClick={() => choose(c)}>
                <b>{k}</b>
                {q.choices && <span>{q.choices[idx]}</span>}
              </button>
            );
          })}
        </div>

        {mock && (
          <div className="mocknav">
            <button disabled={i === 0} onClick={() => setI(i - 1)}>
              前へ
            </button>
            <label>
              <input type="checkbox" checked={!!flags[q.id]} onChange={(e) => setFlags((f) => ({ ...f, [q.id]: e.target.checked }))} /> 後で見直す
            </label>
            {i + 1 < queue.length ? <button onClick={() => setI(i + 1)}>次へ</button> : <span />}
          </div>
        )}
        {mock && (
          <>
            <div className="grid80">
              {queue.map((mq, idx) => (
                <button key={mq.id} className={(idx === i ? "cur " : "") + (answers[mq.id] !== undefined ? "done " : "") + (flags[mq.id] ? "flag" : "")} onClick={() => setI(idx)}>
                  {mq.no}
                </button>
              ))}
            </div>
            <button
              className="primary"
              onClick={async () => {
                const blank = queue.filter((mq) => answers[mq.id] === undefined).length;
                if (await ask(blank ? `未解答が ${blank} 問あります。採点しますか?` : "採点しますか?")) finishMock();
              }}
            >
              解答を終了して採点
            </button>
          </>
        )}

        {!mock && answered && (
          <section className="after">
            <p className={picked === q.answer ? "ok" : "ng"}>
              {picked === q.answer ? "正解" : "不正解"}(正解: {KANA[q.answer]})
            </p>
            {expl && <div className="expl">{expl}</div>}
            {explErr && <p className="ng">{explErr}</p>}
            {!expl && !explBusy && (
              <button onClick={askExplain} disabled={!p.ai}>
                {p.ai ? "AI解説を見る" : "AI解説(設定で API キーを入力)"}
              </button>
            )}
            {explBusy && !expl && <p className="sub">解説を作成中…</p>}
            <div className="nextrow">
              {picked === q.answer && queue.findIndex((x) => x.id === q.id) === i && (
                <button
                  onClick={() => {
                    p.setState((s) => markUnsure(s, q.id));
                    next();
                  }}
                >
                  自信なし(明日もう一度)
                </button>
              )}
              <button className="primary" onClick={next}>
                {i + 1 >= queue.length ? "結果を見る" : "次へ"}
              </button>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}

function RunHeader(p: { title: string; onExit: () => void; right?: string }) {
  return (
    <header className="runhead">
      <button onClick={p.onExit}>✕</button>
      <span>{p.title}</span>
      <span className="sub">{p.right}</span>
    </header>
  );
}

// ---------------- 科目B タブ ----------------
function TabB(p: { state: State; pms: PmQuestion[]; setRun: (r: Run) => void }) {
  const fields = [...new Set(p.pms.map((q) => q.field))];
  return (
    <>
      <h1>科目B(記述式)</h1>
      <p className="sub">本番は11問から5問を選んで150分(問1 情報セキュリティは必須)。1問30分が目安です。</p>
      {!p.pms.length && <p>問題データがありません。</p>}
      {fields.map((f) => (
        <section className="card" key={f}>
          <h2>{f}</h2>
          {p.pms
            .filter((q) => q.field === f)
            .map((q) => {
              const at = p.state.pm[q.id] ?? [];
              const best = at.length ? Math.max(...at.map((a) => a.score)) : null;
              return (
                <button key={q.id} className="row" onClick={() => p.setRun({ kind: "pm", q })}>
                  <span>
                    {q.examLabel} 問{q.no}
                  </span>
                  <span className="sub">{best === null ? "未着手" : `最高 ${best}/20(${at.length}回)`}</span>
                </button>
              );
            })}
        </section>
      ))}
    </>
  );
}

function PmRun(p: { q: PmQuestion; state: State; setState: (f: (s: State) => State) => void; apiKey: string; ai: boolean; onExit: () => void }) {
  const draftKey = `ap-study-draft-${p.q.id}`;
  const [answer, setAnswer] = useState(() => localStorage.getItem(draftKey) ?? "");
  const [sec, setSec] = useState(0);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [result, setResult] = useState<GradeResult | null>(null);
  const [showModel, setShowModel] = useState(false);
  const stopped = useRef(false);

  useEffect(() => {
    const t = setInterval(() => !stopped.current && setSec((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, []);
  useEffect(() => localStorage.setItem(draftKey, answer), [answer, draftKey]);

  const logAttempt = (score: number, feedback: string) =>
    p.setState((s) => {
      const d = dayStr();
      const log = s.days[d] ?? { a: 0, c: 0, n: 0, pm: 0 };
      return {
        ...s,
        pm: { ...s.pm, [p.q.id]: [...(s.pm[p.q.id] ?? []), { ts: Date.now(), score, max: 20, answer, feedback }] },
        days: { ...s.days, [d]: { ...log, pm: log.pm + 1 } },
      };
    });

  const submit = async () => {
    stopped.current = true;
    setBusy(true);
    setErr("");
    try {
      const r = await grade(p.apiKey, p.q, answer);
      setResult(r);
      logAttempt(Math.round(r.score), JSON.stringify(r));
      localStorage.removeItem(draftKey);
    } catch (e) {
      setErr(errorMessage(e));
      stopped.current = false;
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="app run">
      <RunHeader title={`${p.q.examLabel} 問${p.q.no} ${p.q.field}`} onExit={p.onExit} right={`${mmss(sec)} / 30:00`} />
      <main>
        {p.q.pages?.map((src) => <QImg key={src} src={src} alt="問題" />)}
        {p.q.text && <p className="qtext">{p.q.text}</p>}

        {!result && (
          <section className="card">
            <h2>解答</h2>
            <p className="sub">設問番号を付けて書いてください。例: 設問1(1) a: … / 設問2: …</p>
            <textarea value={answer} onChange={(e) => setAnswer(e.target.value)} rows={12} placeholder={"設問1(1) a: \n設問1(2): \n設問2: "} />
            {err && <p className="ng">{err}</p>}
            <button className="primary" disabled={busy || !answer.trim() || !p.ai} onClick={submit}>
              {busy ? "採点中…(1分ほどかかります)" : p.ai ? "AI採点する" : "AI採点(設定で API キーを入力)"}
            </button>
            <button onClick={() => { stopped.current = true; setShowModel(true); }}>解答例を見て自己採点する</button>
          </section>
        )}

        {result && (
          <section className="card">
            <div className="score">{Math.round(result.score)} / 20</div>
            <p className={result.score >= 12 ? "ok" : "ng"}>{result.score >= 12 ? "合格ライン(6割)以上" : "合格ライン(6割)未満"}</p>
            {result.items.map((it, idx) => (
              <div key={idx} className="item">
                <b>
                  {it.label}: {it.verdict}
                </b>
                <div className="sub">解答例: {it.model}</div>
                <div>{it.comment}</div>
              </div>
            ))}
            <h2>次への改善点</h2>
            <p>{result.advice}</p>
            <button className="primary" onClick={p.onExit}>
              終了
            </button>
          </section>
        )}

        {(showModel || result) && (
          <section className="card">
            <h2>IPA 解答例</h2>
            <div className="expl">{p.q.answerText}</div>
            {p.q.commentText && (
              <>
                <h2>採点講評</h2>
                <div className="expl">{p.q.commentText}</div>
              </>
            )}
            {!result && <SelfScore onSave={(n) => { logAttempt(n, "自己採点"); localStorage.removeItem(draftKey); p.onExit(); }} />}
          </section>
        )}
      </main>
    </div>
  );
}

function SelfScore(p: { onSave: (n: number) => void }) {
  const [n, setN] = useState(10);
  return (
    <div className="self">
      <label>
        自己採点: <b>{n}</b> / 20
        <input type="range" min={0} max={20} value={n} onChange={(e) => setN(Number(e.target.value))} />
      </label>
      <button className="primary" onClick={() => p.onSave(n)}>
        記録して終了
      </button>
    </div>
  );
}

// ---------------- 成績 ----------------
function Stats(p: { state: State; qs: Question[]; pms: PmQuestion[] }) {
  const stats = useMemo(() => catStats(p.state, p.qs), [p.state, p.qs]);
  const est = estimate(stats);
  const seen = stats.reduce((a, s) => a + s.seen, 0);
  const total = stats.reduce((a, s) => a + s.total, 0);
  const last14 = [...Array(14)].map((_, k) => {
    const d = new Date();
    d.setDate(d.getDate() - (13 - k));
    return { d: dayStr(d), log: p.state.days[dayStr(d)] };
  });
  const maxA = Math.max(10, ...last14.map((x) => x.log?.a ?? 0));
  const pmScores = Object.values(p.state.pm).flatMap((a) => a);
  const pmRecent = pmScores.sort((a, b) => a.ts - b.ts).slice(-5);
  const pmAvg = pmRecent.length ? pmRecent.reduce((a, x) => a + x.score / x.max, 0) / pmRecent.length : null;
  const weak = stats.filter((s) => s.seen >= 5).sort((a, b) => a.lastCorrect / a.seen - b.lastCorrect / b.seen).slice(0, 3);

  return (
    <>
      <h1>成績</h1>
      <section className="card">
        <h2>合格の目安(合格基準 各60%)</h2>
        <div className="menu">
          <div>
            <b className={est >= 0.6 ? "ok" : "ng"}>{total ? pct(est) : "-"}</b>
            <span>科目A 予測得点率</span>
          </div>
          <div>
            <b className={pmAvg !== null && pmAvg >= 0.6 ? "ok" : "ng"}>{pmAvg === null ? "-" : pct(pmAvg)}</b>
            <span>科目B 直近5問</span>
          </div>
          <div>
            <b>{total ? pct(seen / total) : "-"}</b>
            <span>科目A 消化率</span>
          </div>
        </div>
        <p className="sub">予測は、解いた問題の直近の正誤と、未着手を4割正解と仮定した目安です。</p>
      </section>

      {weak.length > 0 && (
        <section className="card">
          <h2>弱点分野</h2>
          {weak.map((s) => (
            <div key={s.cat} className="row static">
              <span>{CATS[s.cat]}</span>
              <span className="ng">{pct(s.lastCorrect / s.seen)}</span>
            </div>
          ))}
        </section>
      )}

      <section className="card">
        <h2>分野別 正答率</h2>
        {stats.map((s) => (
          <div key={s.cat} className="stat">
            <div className="row static">
              <span>{CATS[s.cat]}</span>
              <span className="sub">
                {s.seen ? pct(s.lastCorrect / s.seen) : "-"}({s.seen}/{s.total})
              </span>
            </div>
            <div className="meter">
              <div className={s.seen && s.lastCorrect / s.seen < 0.6 ? "low" : ""} style={{ width: s.seen ? pct(s.lastCorrect / s.seen) : "0%" }} />
              <i />
            </div>
          </div>
        ))}
      </section>

      <section className="card">
        <h2>直近14日の解答数</h2>
        <div className="days">
          {last14.map((x) => (
            <div key={x.d} title={`${x.d}: ${x.log?.a ?? 0}問`}>
              <span>{x.log?.a || ""}</span>
              <div style={{ height: `${((x.log?.a ?? 0) / maxA) * 100}%` }} />
              <small>{Number(x.d.slice(8))}</small>
            </div>
          ))}
        </div>
      </section>

      {p.state.mocks.length > 0 && (
        <section className="card">
          <h2>模試の履歴</h2>
          {p.state.mocks.map((m) => (
            <div key={m.ts} className="row static">
              <span>
                {dayStr(new Date(m.ts))} {p.qs.find((q) => q.exam === m.exam)?.examLabel ?? m.exam}
              </span>
              <span className={m.score / m.total >= 0.6 ? "ok" : "ng"}>
                {m.score}/{m.total}
              </span>
            </div>
          ))}
        </section>
      )}
    </>
  );
}

// ---------------- 設定 ----------------
function Settings(p: {
  state: State;
  setState: (f: (s: State) => State) => void;
  local: LocalConf;
  setLocal: (c: LocalConf) => void;
  sync: () => void;
  syncMsg: string;
}) {
  const file = useRef<HTMLInputElement>(null);
  const [ask, dialog] = useAsk();
  const [copied, setCopied] = useState("");
  const exportData = async () => {
    if (onClaude) {
      try {
        await navigator.clipboard.writeText(JSON.stringify(p.state));
        setCopied("学習記録をコピーしました。メモアプリなどに貼り付けて保存してください。");
      } catch {
        setCopied("コピーできませんでした。");
      }
      return;
    }
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(p.state)], { type: "application/json" }));
    a.download = `ap-study-${dayStr()}.json`;
    a.click();
  };
  const importData = async (f: File) => {
    try {
      const data = JSON.parse(await f.text()) as State;
      if (data.v !== 1) throw new Error("形式が違います");
      p.setState((s) => merge(s, data));
      await ask("取り込みました(手元の記録とマージ)", true);
    } catch (e) {
      await ask(`取り込めませんでした: ${e instanceof Error ? e.message : e}`, true);
    }
  };

  return (
    <>
      {dialog}
      <h1>設定</h1>
      {!storageOk && <div className="card warn">この画面では記録を保存できません。閉じると学習記録が消えます。</div>}
      <section className="card">
        <h2>試験日(予約した日に合わせる)</h2>
        <label>
          科目A
          <input type="date" value={p.state.examA} onChange={(e) => e.target.value && p.setState((s) => ({ ...s, examA: e.target.value }))} />
        </label>
        <label>
          科目B
          <input type="date" value={p.state.examB} onChange={(e) => e.target.value && p.setState((s) => ({ ...s, examB: e.target.value }))} />
        </label>
        <label>
          1日の新規問題数(0 = 試験日から自動計算)
          <input type="number" min={0} max={200} value={p.state.newPerDay} onChange={(e) => p.setState((s) => ({ ...s, newPerDay: Math.max(0, Number(e.target.value) || 0) }))} />
        </label>
      </section>

      {onClaude ? (
        <section className="card">
          <h2>AI解説・AI採点</h2>
          <p className="sub">claude.ai 上で開いているので、API キーなしで使えます(初回に利用の許可を求められます)。</p>
        </section>
      ) : (
        <>
      <section className="card">
        <h2>Claude API キー(AI解説・AI採点)</h2>
        <input type="password" autoComplete="off" placeholder="sk-ant-…" value={p.local.apiKey} onChange={(e) => p.setLocal({ ...p.local, apiKey: e.target.value.trim() })} />
        <p className="sub">この端末のブラウザ内にだけ保存され、Anthropic の API にのみ送信されます。GitHub 同期やエクスポートには含まれません。</p>
      </section>

      <section className="card">
        <h2>GitHub 同期(スマホと PC で記録を共有)</h2>
        <label>
          リポジトリ
          <input placeholder="owner/repo" value={p.local.ghRepo} onChange={(e) => p.setLocal({ ...p.local, ghRepo: e.target.value.trim() })} />
        </label>
        <label>
          アクセストークン
          <input type="password" autoComplete="off" placeholder="github_pat_…" value={p.local.ghToken} onChange={(e) => p.setLocal({ ...p.local, ghToken: e.target.value.trim() })} />
        </label>
        <button disabled={!p.local.ghToken || !p.local.ghRepo} onClick={p.sync}>
          今すぐ同期
        </button>
        <p className="sub">
          {p.syncMsg || (p.local.lastSync ? `最終同期: ${new Date(p.local.lastSync).toLocaleString("ja-JP")}` : "未同期")}
        </p>
        <p className="sub">
          学習記録を {SYNC_BRANCH} ブランチの state.json に保存します。起動時と演習の終了時に自動で同期します。トークンはこの端末内にだけ保存されます。作り方は README を参照してください。
        </p>
      </section>

        </>
      )}
      <section className="card">
        <h2>バックアップ</h2>
        <button onClick={exportData}>{onClaude ? "学習記録をコピー" : "学習記録をファイルに書き出す"}</button>
        {copied && <p className="sub">{copied}</p>}
        <button onClick={() => file.current?.click()}>ファイルから取り込む</button>
        <input ref={file} type="file" accept="application/json" hidden onChange={(e) => e.target.files?.[0] && importData(e.target.files[0])} />
        <button
          className="danger"
          onClick={() => {
            void ask("この端末の学習記録をすべて消します。元に戻せません。よろしいですか?").then((ok) => ok && p.setState(() => emptyState()));
          }}
        >
          学習記録をリセット
        </button>
      </section>
      <p className="sub">過去問の出典: 独立行政法人情報処理推進機構(IPA)応用情報技術者試験 各回の問題冊子・解答例・採点講評</p>
    </>
  );
}

// ---------------- パスワード ----------------
function Gate(p: { onOk: () => void }) {
  const [pw, setPw] = useState("");
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    const ok = await unlock(pw);
    setBusy(false);
    if (ok) p.onOk();
    else setMsg("パスワードが違います");
  };
  return (
    <div className="app run">
      <main>
        <form className="card gate" onSubmit={submit}>
          <h1>応用情報 合格アプリ</h1>
          <label>
            パスワード
            <input type="password" autoFocus autoComplete="current-password" value={pw} onChange={(e) => setPw(e.target.value)} />
          </label>
          {msg && <p className="ng">{msg}</p>}
          <button className="primary" disabled={busy || !pw}>
            開く
          </button>
        </form>
      </main>
    </div>
  );
}

// ---------------- 確認ダイアログ(confirm / alert の代わり) ----------------
function useAsk() {
  const [q, setQ] = useState<{ msg: string; okOnly: boolean; resolve: (ok: boolean) => void } | null>(null);
  const ask = (msg: string, okOnly = false) => new Promise<boolean>((resolve) => setQ({ msg, okOnly, resolve }));
  const close = (ok: boolean) => {
    q?.resolve(ok);
    setQ(null);
  };
  const el = q && (
    <div className="modal" role="dialog" aria-modal="true">
      <div className="card">
        <p>{q.msg}</p>
        <div className="nextrow">
          {!q.okOnly && <button onClick={() => close(false)}>キャンセル</button>}
          <button className="primary" onClick={() => close(true)}>
            OK
          </button>
        </div>
      </div>
    </div>
  );
  return [ask, el] as const;
}
