// Google Drive 同期。アプリ専用の隠し領域(appDataFolder)に学習記録を1ファイルで保存する。
// 利用者自身の OAuth クライアント ID を設定画面で入力して使う。
import { merge, type State } from "./store";

const SCOPE = "https://www.googleapis.com/auth/drive.appdata";
const FILE = "ap-study-state.json";

interface TokenClient {
  requestAccessToken(o?: { prompt?: string }): void;
  callback: (r: { access_token?: string; error?: string }) => void;
}
declare global {
  interface Window {
    google?: { accounts: { oauth2: { initTokenClient(c: object): TokenClient } } };
  }
}

let token: { value: string; exp: number } | null = null;

function loadGis(): Promise<void> {
  if (window.google?.accounts) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = "https://accounts.google.com/gsi/client";
    s.onload = () => resolve();
    s.onerror = () => reject(new Error("Google のログイン部品を読み込めませんでした。"));
    document.head.appendChild(s);
  });
}

async function getToken(clientId: string): Promise<string> {
  if (token && token.exp > Date.now() + 60_000) return token.value;
  await loadGis();
  return new Promise((resolve, reject) => {
    const tc = window.google!.accounts.oauth2.initTokenClient({
      client_id: clientId,
      scope: SCOPE,
      callback: (r: { access_token?: string; error?: string; expires_in?: number }) => {
        if (!r.access_token) return reject(new Error(`Google ログインに失敗しました: ${r.error ?? "不明"}`));
        token = { value: r.access_token, exp: Date.now() + (r.expires_in ?? 3600) * 1000 };
        resolve(r.access_token);
      },
      error_callback: (e: { type?: string }) => reject(new Error(`Google ログインが完了しませんでした(${e.type ?? "中断"})`)),
    });
    tc.requestAccessToken({ prompt: "" });
  });
}

async function api(tok: string, url: string, init: RequestInit = {}): Promise<Response> {
  const res = await fetch(url, { ...init, headers: { ...(init.headers ?? {}), Authorization: `Bearer ${tok}` } });
  if (!res.ok) throw new Error(`Google Drive エラー (${res.status}): ${(await res.text()).slice(0, 200)}`);
  return res;
}

/** Drive 上の記録と手元の記録をマージし、結果を Drive に書き戻して返す */
export async function syncDrive(clientId: string, local: State): Promise<State> {
  const tok = await getToken(clientId);
  const list = await (
    await api(tok, `https://www.googleapis.com/drive/v3/files?spaces=appDataFolder&q=${encodeURIComponent(`name='${FILE}'`)}&fields=files(id)`)
  ).json();
  const id: string | undefined = list.files?.[0]?.id;

  let merged = local;
  if (id) {
    const remote = (await (await api(tok, `https://www.googleapis.com/drive/v3/files/${id}?alt=media`)).json()) as State;
    if (remote?.v === 1) merged = merge(local, remote);
  }

  const body = JSON.stringify(merged);
  if (id) {
    await api(tok, `https://www.googleapis.com/upload/drive/v3/files/${id}?uploadType=media`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body,
    });
  } else {
    const form = new FormData();
    form.append("metadata", new Blob([JSON.stringify({ name: FILE, parents: ["appDataFolder"] })], { type: "application/json" }));
    form.append("file", new Blob([body], { type: "application/json" }));
    await api(tok, "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart", { method: "POST", body: form });
  }
  return merged;
}
