// claude.ai のアプリページとして開かれたときに使える機能(Claude への問い合わせ)。
// 通常のブラウザでは window.claude が無いので、どれも null になり API キー方式に戻る。

export interface SampleFn {
  (input: string, opts?: { onText?: (e: { text: string }) => void; images?: Blob[]; modelTier?: "quick" | "default" | "complex" }): Promise<{ text: string; truncated?: boolean }>;
  json(input: string, opts?: { images?: Blob[]; modelTier?: "quick" | "default" | "complex" }): Promise<unknown>;
  limits(): Promise<{ images?: boolean | number }>;
}

type Runtime = { use(name: string): Promise<unknown> };
const rt = (window as unknown as { claude?: Runtime }).claude;

/** claude.ai 上で開かれているか */
export const onClaude = typeof rt?.use === "function";

let samplePromise: Promise<SampleFn | null> | null = null;
export function getSample(): Promise<SampleFn | null> {
  if (!onClaude) return Promise.resolve(null);
  samplePromise ??= rt!.use("sample").then((s) => (s as SampleFn) ?? null, () => null);
  return samplePromise;
}

export function sampleError(e: unknown): string | null {
  const code = (e as { code?: string })?.code;
  if (code === "not_granted") return "Claude への問い合わせが許可されませんでした。";
  if (code === "rate_limited") return "利用が混み合っています。少し待ってから再試行してください。";
  return null;
}
