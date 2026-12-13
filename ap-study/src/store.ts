// 学習データの型・保存・間隔反復・今日のメニュー計算

export type Choice = 0 | 1 | 2 | 3;
export const KANA = ["ア", "イ", "ウ", "エ"] as const;

export interface Question {
  id: string;
  exam: string; // 例: 2025r07a
  examLabel: string; // 例: 令和7年度 秋期
  no: number;
  cat: string;
  answer: Choice;
  img?: string; // 過去問は問題文を画像で持つ
  text?: string; // オリジナル問題はテキストで持つ
  choices?: string[];
}

export interface PmQuestion {
  id: string;
  exam: string;
  examLabel: string;
  no: number;
  field: string;
  pages?: string[]; // 過去問はページ画像
  text?: string; // オリジナル問題はテキスト
  answerText: string; // IPA 解答例(または模範解答)
  commentText?: string; // 採点講評
}

export const CATS: Record<string, string> = {
  kiso: "基礎理論・アルゴリズム",
  comp: "コンピュータ構成・システム構成",
  soft: "ソフトウェア・ハードウェア",
  db: "ヒューマンIF・マルチメディア・DB",
  nw: "ネットワーク",
  sec: "セキュリティ",
  dev: "開発技術",
  pm: "プロジェクトマネジメント",
  sm: "サービスマネジメント・監査",
  st: "システム戦略",
  mg: "経営戦略",
  law: "企業と法務",
};

export interface QRec {
  s: number; // 間隔反復のステップ
  due: number; // 次回出題日(日番号)
  last: number; // 最終解答時刻(ms)
  c: number; // 正解数
  t: number; // 解答数
  lc: boolean; // 直近が正解か
}

export interface PmAttempt {
  ts: number;
  score: number;
  max: number;
  answer: string;
  feedback: string;
}

export interface DayLog {
  a: number; // 解答数
  c: number; // 正解数
  n: number; // 新規に解いた数
  pm: number; // 科目B を解いた数
}

export interface State {
  v: 1;
  examA: string;
  examB: string;
  newPerDay: number; // 0 = 自動
  q: Record<string, QRec>;
  days: Record<string, DayLog>;
  pm: Record<string, PmAttempt[]>;
  mocks: { ts: number; exam: string; score: number; total: number; sec: number }[];
  expl: Record<string, string>;
}

// 端末ごとに持つ設定(同期しない)
export interface LocalConf {
  apiKey: string;
  ghToken: string;
  ghRepo: string;
  lastSync: number;
}

const KEY = "ap-study-state";
const LKEY = "ap-study-local";

export const emptyState = (): State => ({
  v: 1,
  examA: "2027-02-19",
  examB: "2027-03-15",
  newPerDay: 0,
  q: {},
  days: {},
  pm: {},
  mocks: [],
  expl: {},
});

export function loadState(): State {
  try {
    const raw = localStorage.getItem(KEY);
    if (raw) return { ...emptyState(), ...JSON.parse(raw) };
  } catch {
    /* 壊れていたら初期状態から */
  }
  return emptyState();
}
export const saveState = (s: State) => {
  try {
    localStorage.setItem(KEY, JSON.stringify(s));
  } catch {
    /* 保存できない環境では、開いている間だけ記録を持つ */
  }
};

const LOCAL_DEFAULT: LocalConf = { apiKey: "", ghToken: "", ghRepo: "adamay-ka/ap-study", lastSync: 0 };

export function loadLocal(): LocalConf {
  try {
    return { ...LOCAL_DEFAULT, ...JSON.parse(localStorage.getItem(LKEY) || "{}") };
  } catch {
    return LOCAL_DEFAULT;
  }
}
export const saveLocal = (c: LocalConf) => {
  try {
    localStorage.setItem(LKEY, JSON.stringify(c));
  } catch {
    /* 同上 */
  }
};

/** localStorage が使えるか(使えないと閉じたときに記録が消える) */
export const storageOk = (() => {
  try {
    localStorage.setItem("ap-study-probe", "1");
    localStorage.removeItem("ap-study-probe");
    return true;
  } catch {
    return false;
  }
})();

// ---- 日付 ----
export const dayStr = (d = new Date()) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
export const dayNum = (s = dayStr()) => {
  const [y, m, d] = s.split("-").map(Number);
  return Math.round(Date.UTC(y, m - 1, d) / 86400000);
};
export const daysUntil = (target: string) => dayNum(target) - dayNum();

// ---- 間隔反復 ----
const INTERVALS = [1, 3, 7, 14, 30, 60];

export type Grade = "wrong" | "unsure" | "right";

export function record(state: State, qid: string, grade: Grade): State {
  const today = dayNum();
  const prev = state.q[qid];
  const correct = grade !== "wrong";
  let s = prev?.s ?? 0;
  let due: number;
  if (grade === "right") {
    due = today + INTERVALS[Math.min(s, INTERVALS.length - 1)];
    s += 1;
  } else if (grade === "unsure") {
    due = today + 1; // 正解だが自信なし: 明日もう一度
  } else {
    s = 0;
    due = today + 1;
  }
  const rec: QRec = {
    s,
    due,
    last: Date.now(),
    c: (prev?.c ?? 0) + (correct ? 1 : 0),
    t: (prev?.t ?? 0) + 1,
    lc: correct,
  };
  const d = dayStr();
  const log = state.days[d] ?? { a: 0, c: 0, n: 0, pm: 0 };
  return {
    ...state,
    q: { ...state.q, [qid]: rec },
    days: {
      ...state.days,
      [d]: { ...log, a: log.a + 1, c: log.c + (correct ? 1 : 0), n: log.n + (prev ? 0 : 1) },
    },
  };
}

/** 「自信なし」を後から付ける: 直前の正解記録を明日復習に倒す */
export function markUnsure(state: State, qid: string): State {
  const r = state.q[qid];
  if (!r) return state;
  return { ...state, q: { ...state.q, [qid]: { ...r, s: Math.max(0, r.s - 1), due: dayNum() + 1 } } };
}

// ---- 今日のメニュー ----
export interface Plan {
  due: Question[];
  newTarget: number;
  newDone: number;
  unseen: Question[];
  phase: "A" | "B" | "done";
  daysA: number;
  daysB: number;
}

export function buildPlan(state: State, qs: Question[]): Plan {
  const today = dayNum();
  const daysA = daysUntil(state.examA);
  const daysB = daysUntil(state.examB);
  const due = qs
    .filter((q) => state.q[q.id] && state.q[q.id].due <= today)
    .sort((a, b) => state.q[a.id].due - state.q[b.id].due);
  // 新しい回から順に進める
  const unseen = qs.filter((q) => !state.q[q.id]).sort((a, b) => (a.exam < b.exam ? 1 : a.exam > b.exam ? -1 : a.no - b.no));
  // 試験1週間前までに全問を一巡する配分
  const auto = Math.max(10, Math.ceil(unseen.length / Math.max(1, daysA - 7)));
  const newTarget = daysA < 0 ? 0 : Math.min(state.newPerDay || auto, unseen.length + (state.days[dayStr()]?.n ?? 0));
  return {
    due,
    newTarget,
    newDone: state.days[dayStr()]?.n ?? 0,
    unseen,
    phase: daysA >= 0 ? "A" : daysB >= 0 ? "B" : "done",
    daysA,
    daysB,
  };
}

/** スキマ時間用に size 問のセットを作る。復習優先、残りを新規で埋める */
export function buildSession(state: State, qs: Question[], size: number, cat?: string): Question[] {
  const pool = cat ? qs.filter((q) => q.cat === cat) : qs;
  const plan = buildPlan(state, pool);
  const out = plan.due.slice(0, size);
  const room = size - out.length;
  // 分野指定のときはノルマに関係なく新規を出す
  const newQuota = cat ? room : Math.max(0, plan.newTarget - plan.newDone);
  out.push(...plan.unseen.slice(0, Math.min(room, newQuota)));
  // 今日のノルマを終えていても、押したら追加で解けるようにする
  if (out.length === 0) out.push(...plan.unseen.slice(0, size));
  if (out.length === 0) {
    // 全問一巡済み: 直近不正解 → 期日が近い順
    out.push(
      ...pool
        .filter((q) => state.q[q.id])
        .sort((a, b) => Number(state.q[a.id].lc) - Number(state.q[b.id].lc) || state.q[a.id].due - state.q[b.id].due)
        .slice(0, size),
    );
  }
  return out;
}

// ---- 成績 ----
export interface CatStat {
  cat: string;
  total: number;
  seen: number;
  lastCorrect: number;
}

export function catStats(state: State, qs: Question[]): CatStat[] {
  const m = new Map<string, CatStat>();
  for (const q of qs) {
    const st = m.get(q.cat) ?? { cat: q.cat, total: 0, seen: 0, lastCorrect: 0 };
    st.total++;
    const r = state.q[q.id];
    if (r) {
      st.seen++;
      if (r.lc) st.lastCorrect++;
    }
    m.set(q.cat, st);
  }
  return Object.keys(CATS)
    .filter((c) => m.has(c))
    .map((c) => m.get(c)!);
}

/** 本番得点率の目安: 解いた問題は直近の正誤、未着手は 4 割(四択の当て勘+既有知識)で見積もる */
export function estimate(stats: CatStat[]): number {
  const total = stats.reduce((a, s) => a + s.total, 0);
  if (!total) return 0;
  const pts = stats.reduce((a, s) => a + s.lastCorrect + (s.total - s.seen) * 0.4, 0);
  return pts / total;
}

export function streak(state: State): number {
  let n = 0;
  const d = new Date();
  if (!state.days[dayStr(d)]) d.setDate(d.getDate() - 1); // 今日まだでも昨日までの連続は維持
  while (state.days[dayStr(d)]) {
    n++;
    d.setDate(d.getDate() - 1);
  }
  return n;
}

// ---- 同期用マージ(端末間で新しい方・多い方を採用) ----
export function merge(a: State, b: State): State {
  const q: Record<string, QRec> = { ...a.q };
  for (const [k, r] of Object.entries(b.q)) if (!q[k] || r.last > q[k].last) q[k] = r;
  const days: Record<string, DayLog> = { ...a.days };
  for (const [k, d] of Object.entries(b.days)) {
    const x = days[k];
    days[k] = x ? { a: Math.max(x.a, d.a), c: Math.max(x.c, d.c), n: Math.max(x.n, d.n), pm: Math.max(x.pm, d.pm) } : d;
  }
  const pm: Record<string, PmAttempt[]> = {};
  for (const k of new Set([...Object.keys(a.pm), ...Object.keys(b.pm)])) {
    const byTs = new Map<number, PmAttempt>();
    for (const at of [...(a.pm[k] ?? []), ...(b.pm[k] ?? [])]) byTs.set(at.ts, at);
    pm[k] = [...byTs.values()].sort((x, y) => x.ts - y.ts);
  }
  const mocks = [...new Map([...a.mocks, ...b.mocks].map((m) => [m.ts, m])).values()].sort((x, y) => x.ts - y.ts);
  return { ...a, q, days, pm, mocks, expl: { ...b.expl, ...a.expl } };
}
