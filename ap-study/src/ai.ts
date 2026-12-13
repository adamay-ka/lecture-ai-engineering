// Claude API 呼び出し(解説生成・科目B 採点)。
// 1人用アプリなので、API キーは端末の localStorage に置きブラウザから直接呼ぶ。
import Anthropic from "@anthropic-ai/sdk";
import { zodOutputFormat } from "@anthropic-ai/sdk/helpers/zod";
import { z } from "zod";
import { getSample, sampleError, type SampleFn } from "./claude";
import { imageBlob } from "./images";
import { KANA, type PmQuestion, type Question } from "./store";

const MODEL = "claude-opus-5-5";
const FALLBACK_BETA = "server-side-fallback-2026-07-01";

const client = (apiKey: string) => new Anthropic({ apiKey, dangerouslyAllowBrowser: true });

type ImageBlock = Anthropic.ImageBlockParam;

async function imageBlock(path: string): Promise<ImageBlock> {
  const blob = await imageBlob(path);
  const data = await new Promise<string>((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result).split(",")[1]);
    r.onerror = () => reject(r.error);
    r.readAsDataURL(blob);
  });
  const media_type = (blob.type || "image/webp") as ImageBlock["source"] extends { media_type: infer M } ? M : never;
  return { type: "image", source: { type: "base64", media_type, data } } as ImageBlock;
}

async function blobs(paths: string[], sample: SampleFn): Promise<Blob[]> {
  const lim = await sample.limits().catch(() => ({ images: false as boolean | number }));
  const max = typeof lim.images === "number" ? lim.images : lim.images ? paths.length : 0;
  return Promise.all(paths.slice(0, max).map(imageBlob));
}

/** AI が使えるか(claude.ai 上なら API キー不要) */
export async function aiAvailable(apiKey: string): Promise<boolean> {
  return !!apiKey || !!(await getSample());
}

export function errorMessage(e: unknown): string {
  const se = sampleError(e);
  if (se) return se;
  if (e instanceof Anthropic.AuthenticationError) return "API キーが正しくありません。設定を確認してください。";
  if (e instanceof Anthropic.RateLimitError) return "API の利用制限に達しました。少し待って再試行してください。";
  if (e instanceof Anthropic.APIConnectionError) return "API に接続できません。通信状況を確認してください。";
  if (e instanceof Anthropic.APIError) return `API エラー: ${e.message}`;
  return e instanceof Error ? e.message : String(e);
}

const EXPLAIN_SYSTEM = `あなたは応用情報技術者試験(科目A・四肢択一)の講師です。受験者はこのアプリの解説だけで学習しており、教科書を持っていません。
与えられた問題と公式の正解について、スマートフォンで読みやすい日本語の解説を書いてください。
- 最初に、この問題が問うている知識を1〜2文で示す
- 正解がなぜ正しいかを、前提知識から順に説明する(計算問題は途中式を示す)
- 他の選択肢がなぜ誤りか、それぞれ何の説明なのかを1行ずつ
- 最後に「覚えるポイント」を3点以内で
公式の正解は確定事項です。記号は Markdown を使わず、見出しは【】で示してください。`;

/** 科目A の解説をストリーミングで生成する */
export async function explain(apiKey: string, q: Question, onText: (t: string) => void): Promise<string> {
  const sample = await getSample();
  if (sample) {
    const body = q.text ? `${q.text}\n${(q.choices ?? []).map((c, i) => `${KANA[i]} ${c}`).join("\n")}\n\n` : "問題は添付画像のとおり。\n";
    const r = await sample(`${EXPLAIN_SYSTEM}\n\n${body}出典: ${q.examLabel} 問${q.no}\n公式の正解: ${KANA[q.answer]}`, {
      images: q.img ? await blobs([q.img], sample) : undefined,
      onText: (e) => onText(e.text),
    });
    onText(r.text);
    return r.text;
  }
  const content: Anthropic.ContentBlockParam[] = [];
  if (q.img) content.push(await imageBlock(q.img));
  const body = q.text ? `${q.text}\n${(q.choices ?? []).map((c, i) => `${KANA[i]} ${c}`).join("\n")}\n\n` : "";
  content.push({ type: "text", text: `${body}出典: ${q.examLabel} 問${q.no}\n公式の正解: ${KANA[q.answer]}` });

  const stream = client(apiKey).beta.messages.stream({
    model: MODEL,
    max_tokens: 16000,
    betas: [FALLBACK_BETA],
    fallbacks: "default",
    output_config: { effort: "medium" },
    system: EXPLAIN_SYSTEM,
    messages: [{ role: "user", content }],
  });
  let acc = "";
  stream.on("text", (d) => {
    acc += d;
    onText(acc);
  });
  const msg = await stream.finalMessage();
  if (msg.stop_reason === "refusal") throw new Error("解説を生成できませんでした。");
  return acc;
}

const GradeSchema = z.object({
  score: z.number().describe("20点満点での得点"),
  items: z.array(
    z.object({
      label: z.string().describe("設問番号。例: 設問1(2)a"),
      verdict: z.enum(["正解", "部分点", "不正解", "未解答"]),
      model: z.string().describe("公式の解答例"),
      comment: z.string().describe("受験者の解答への具体的な添削"),
    }),
  ),
  advice: z.string().describe("次に同じ分野を解くときの改善点"),
});
export type GradeResult = z.infer<typeof GradeSchema>;

const GRADE_SYSTEM = `あなたは応用情報技術者試験(科目B・記述式)の採点者です。問題文、IPA 公表の解答例(あれば採点講評)、受験者の解答を受け取り、設問ごとに採点します。
- 1問は20点満点。設問の数と重みから配点を割り振り、合計を score に入れる
- 記述は表現が違っても、解答例と同じ趣旨で必要なキーワードを含めば正解。趣旨は合うが根拠や限定が欠ける場合は部分点
- 字数制限がある設問で大きく超過していれば部分点まで
- 受験者が触れていない設問は「未解答」とし 0 点
- comment は、何が足りないか・問題文のどこを根拠にすべきだったかを具体的に書く
採点は本番の合否判定に使う練習です。甘くせず、解答例に照らして厳密に採点してください。`;

/** 科目B の記述解答を採点する */
export async function grade(apiKey: string, q: PmQuestion, answer: string): Promise<GradeResult> {
  const sample = await getSample();
  if (sample) {
    const prompt = [
      GRADE_SYSTEM,
      `出典: ${q.examLabel} 問${q.no}(${q.field})`,
      q.text ? `【問題文】\n${q.text}` : "【問題文】添付画像のとおり",
      `【解答例】\n${q.answerText}`,
      q.commentText ? `【採点講評】\n${q.commentText}` : "",
      `【受験者の解答】\n${answer}`,
      '次の JSON だけを返してください: {"score": 数値(20点満点), "items": [{"label": "設問1(1)a", "verdict": "正解"|"部分点"|"不正解"|"未解答", "model": "解答例", "comment": "添削"}], "advice": "改善点"}',
    ]
      .filter(Boolean)
      .join("\n\n");
    const v = GradeSchema.safeParse(await sample.json(prompt, { images: await blobs(q.pages ?? [], sample), modelTier: "complex" }));
    if (!v.success) throw new Error("採点結果を読み取れませんでした。もう一度お試しください。");
    return v.data;
  }
  const content: Anthropic.ContentBlockParam[] = [];
  for (const p of q.pages ?? []) content.push(await imageBlock(p));
  content.push({
    type: "text",
    text: [
      `出典: ${q.examLabel} 問${q.no}(${q.field})`,
      q.text ? `【問題文】\n${q.text}` : "【問題文】上の画像のとおり",
      `【解答例】\n${q.answerText}`,
      q.commentText ? `【採点講評】\n${q.commentText}` : "",
      `【受験者の解答】\n${answer}`,
    ]
      .filter(Boolean)
      .join("\n\n"),
  });

  const res = await client(apiKey).beta.messages.parse({
    model: MODEL,
    max_tokens: 16000,
    betas: [FALLBACK_BETA],
    fallbacks: "default",
    output_config: { effort: "high", format: zodOutputFormat(GradeSchema) },
    system: GRADE_SYSTEM,
    messages: [{ role: "user", content }],
  });
  if (res.stop_reason === "refusal" || !res.parsed_output) throw new Error("採点結果を取得できませんでした。もう一度お試しください。");
  return res.parsed_output;
}
