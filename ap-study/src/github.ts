// GitHub 同期。学習記録を、リポジトリの専用ブランチに 1 ファイル(state.json)で保存する。
// 利用者の fine-grained トークン(対象リポジトリの Contents: Read and write)を設定画面で入力して使う。
import { merge, type State } from "./store";

export const SYNC_BRANCH = "ap-study-data";
const FILE = "state.json";

async function gh(token: string, path: string, init: RequestInit = {}): Promise<Response> {
  return fetch(`https://api.github.com/repos/${path}`, {
    ...init,
    cache: "no-store",
    headers: { Accept: "application/vnd.github+json", Authorization: `Bearer ${token}`, "X-GitHub-Api-Version": "2022-11-28" },
  });
}

async function fail(res: Response, what: string): Promise<never> {
  if (res.status === 401) throw new Error("GitHub トークンが無効です。設定を確認してください。");
  if (res.status === 403 || res.status === 404) throw new Error(`${what}に失敗しました(${res.status})。トークンの権限(Contents: Read and write)とリポジトリ名を確認してください。`);
  throw new Error(`${what}に失敗しました(${res.status}): ${(await res.text()).slice(0, 150)}`);
}

const toB64 = (s: string) => {
  const bytes = new TextEncoder().encode(s);
  let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(bin);
};
const fromB64 = (b: string) => new TextDecoder().decode(Uint8Array.from(atob(b.replace(/\s/g, "")), (c) => c.charCodeAt(0)));

async function ensureBranch(token: string, repo: string): Promise<void> {
  const ref = await gh(token, `${repo}/git/ref/heads/${SYNC_BRANCH}`);
  if (ref.ok) return;
  if (ref.status !== 404) await fail(ref, "同期用ブランチの確認");
  const info = await gh(token, repo);
  if (!info.ok) await fail(info, "リポジトリの確認");
  const def = (await info.json()).default_branch as string;
  const head = await gh(token, `${repo}/git/ref/heads/${def}`);
  if (!head.ok) await fail(head, "リポジトリの確認");
  const sha = (await head.json()).object.sha as string;
  const made = await gh(token, `${repo}/git/refs`, { method: "POST", body: JSON.stringify({ ref: `refs/heads/${SYNC_BRANCH}`, sha }) });
  if (!made.ok) await fail(made, "同期用ブランチの作成");
}

/** GitHub 上の記録と手元の記録をマージし、結果を書き戻して返す */
export async function syncGitHub(token: string, repo: string, local: State): Promise<State> {
  await ensureBranch(token, repo);
  const cur = await gh(token, `${repo}/contents/${FILE}?ref=${SYNC_BRANCH}`);
  let sha: string | undefined;
  let merged = local;
  if (cur.ok) {
    const j = await cur.json();
    sha = j.sha;
    // 1MB を超えると content が空で返るので、その場合は blob API から読む
    let content: string = j.content;
    if (!content) {
      const blob = await gh(token, `${repo}/git/blobs/${sha}`);
      if (!blob.ok) await fail(blob, "記録の読み込み");
      content = (await blob.json()).content;
    }
    const remote = JSON.parse(fromB64(content)) as State;
    if (remote?.v === 1) merged = merge(local, remote);
    // 変更がなければコミットを増やさない
    if (JSON.stringify(merged) === JSON.stringify(remote)) return merged;
  } else if (cur.status !== 404) {
    await fail(cur, "記録の読み込み");
  }
  const body = JSON.stringify(merged);
  const put = await gh(token, `${repo}/contents/${FILE}`, {
    method: "PUT",
    body: JSON.stringify({ message: "学習記録を同期", content: toB64(body), branch: SYNC_BRANCH, sha }),
  });
  if (!put.ok) await fail(put, "記録の保存");
  return merged;
}
