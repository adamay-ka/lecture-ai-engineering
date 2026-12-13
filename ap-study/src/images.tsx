// 問題画像の読み込み。claude.ai 上では画像ファイルを個別に置けないため、
// 試験回ごとにまとめた JSON(data URI の辞書)から取り出す。通常のブラウザではファイルを直接読む。
import { useEffect, useState } from "react";
import { onClaude } from "./claude";

const packs = new Map<string, Promise<Record<string, string>>>();

function packOf(path: string): string | null {
  const am = path.match(/^data\/am\/(\w+)\/(\d+)\.webp$/);
  if (am) return `data/pack/am-${am[1]}-${Math.floor((Number(am[2]) - 1) / 10)}.json`;
  const pm = path.match(/^data\/pm\/(\w+)\/(\d+)-\d+\.webp$/);
  if (pm) return `data/pack/pm-${pm[1]}-${pm[2]}.json`;
  return null;
}

export async function imageUrl(path: string): Promise<string> {
  const pack = onClaude ? packOf(path) : null;
  if (!pack) return path;
  if (!packs.has(pack)) {
    const p = fetch(pack).then((r) => {
      if (!r.ok) throw new Error(`画像を読み込めませんでした (${r.status})`);
      return r.json() as Promise<Record<string, string>>;
    });
    p.catch(() => packs.delete(pack));
    packs.set(pack, p);
  }
  const url = (await packs.get(pack)!)[path];
  if (!url) throw new Error("画像が見つかりません");
  return url;
}

/** AI に渡すための Blob(data URI は fetch できない環境があるので自前で変換する) */
export async function imageBlob(path: string): Promise<Blob> {
  const url = await imageUrl(path);
  if (!url.startsWith("data:")) return (await fetch(url)).blob();
  const [head, b64] = url.split(",");
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Blob([bytes], { type: head.slice(5).split(";")[0] });
}

export function QImg(p: { src: string; alt: string }) {
  const [url, setUrl] = useState<string | null>(onClaude ? null : p.src);
  const [err, setErr] = useState("");
  useEffect(() => {
    let alive = true;
    setErr("");
    imageUrl(p.src).then((u) => alive && setUrl(u), (e) => alive && setErr(e instanceof Error ? e.message : String(e)));
    return () => {
      alive = false;
    };
  }, [p.src]);
  if (err) return <p className="ng">{err}</p>;
  if (!url) return <div className="qimg loading">問題を読み込み中…</div>;
  return <img className="qimg" src={url} alt={p.alt} />;
}
