// 公開 URL 用の簡易パスワード。パスワードそのものは置かず、PBKDF2 のハッシュだけを持つ。
// 画面を開けなくするだけの仕組みで、配信ファイル自体を秘匿するものではない。
const HASH = "20092b68159b33d915123f29193448f9fe29531e7898f258b1d655b308620068";
const SALT = "ap-study-gate-v1";
const KEY = "ap-study-gate";

async function derive(password: string): Promise<string> {
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: new TextEncoder().encode(SALT), iterations: 200000 }, key, 256);
  return [...new Uint8Array(bits)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export const isUnlocked = () => {
  try {
    return localStorage.getItem(KEY) === HASH;
  } catch {
    return false;
  }
};

export async function unlock(password: string): Promise<boolean> {
  if ((await derive(password)) !== HASH) return false;
  try {
    localStorage.setItem(KEY, HASH);
  } catch {
    /* 保存できなくてもこの回は開く */
  }
  return true;
}
