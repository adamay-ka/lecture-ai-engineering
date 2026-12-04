"""教師なしのシーン分割と体外フレームの推定(標準ライブラリのみ)。"""

GRID = 4


def frame_features(buf, size=16):
    """size×size の RGB から (GRID×GRID の平均色 48 次元, 暖色率 or None) を返す。"""
    cell = size // GRID
    sums = [0] * (GRID * GRID * 3)
    warm = lit = 0
    for y in range(size):
        row = (y // cell) * GRID
        for x in range(size):
            i = (y * size + x) * 3
            r, g, b = buf[i], buf[i + 1], buf[i + 2]
            c = (row + x // cell) * 3
            sums[c] += r
            sums[c + 1] += g
            sums[c + 2] += b
            if r + g + b > 90:  # 暗部(視野外の黒枠)は判定から除く
                lit += 1
                if r > b * 1.2 and r >= g * 0.9:
                    warm += 1
    norm = cell * cell * 255.0
    feat = [s / norm for s in sums]
    total = size * size
    warm_ratio = warm / lit if lit >= total * 0.1 else None
    return feat, warm_ratio


def _median_smooth(flags, w=2):
    out = []
    for i in range(len(flags)):
        win = flags[max(0, i - w): i + w + 1]
        out.append(sum(win) * 2 > len(win))
    return out


def detect_out_of_body(warm_ratios, threshold=0.25, min_run=5):
    """暖色(体内の赤〜黄)が少ない秒を体外候補とする。簡易な推定であり要確認。"""
    raw, last = [], False
    for w in warm_ratios:
        if w is not None:
            last = w < threshold
        raw.append(last)
    flags = _median_smooth(raw)
    i = 0
    while i < len(flags):  # 短すぎる体外区間は無視する
        j = i
        while j < len(flags) and flags[j] == flags[i]:
            j += 1
        if flags[i] and j - i < min_run:
            for k in range(i, j):
                flags[k] = False
        i = j
    return flags


def _mean(vectors):
    n = len(vectors)
    return [sum(col) / n for col in zip(*vectors)]


def change_scores(feats, window=8):
    scores = [0.0] * len(feats)
    for t in range(window, len(feats) - window + 1):
        a = _mean(feats[t - window:t])
        b = _mean(feats[t:t + window])
        scores[t] = sum(abs(x - y) for x, y in zip(a, b))
    return scores


def split_segments(feats, oob, min_len=15, max_len=90, window=8, sensitivity=1.0):
    """[(start, end, out_of_body)] を秒単位で返す。end は排他的。"""
    n = len(feats)
    if n == 0:
        return []
    cuts = {0, n}
    for t in range(1, n):
        if oob[t] != oob[t - 1]:
            cuts.add(t)
    # 変化点は体内の連続区間ごとに探す(体外との境目の大きな変化にしきい値を引っ張られないため)
    scores = [0.0] * n
    run_bounds = sorted(cuts)
    for a, b in zip(run_bounds, run_bounds[1:]):
        if not oob[a]:
            scores[a:b] = change_scores(feats[a:b], window)
    nz = [s for s in scores if s > 0]
    if nz:
        mean = sum(nz) / len(nz)
        std = (sum((s - mean) ** 2 for s in nz) / len(nz)) ** 0.5
        thr = mean + sensitivity * std
        peaks = [t for t in range(1, n - 1)
                 if scores[t] > thr and scores[t] >= scores[t - 1] and scores[t] >= scores[t + 1]]
        for t in sorted(peaks, key=lambda t: -scores[t]):
            if all(abs(t - c) >= min_len for c in cuts):
                cuts.add(t)
    bounds = sorted(cuts)
    segs = []
    for a, b in zip(bounds, bounds[1:]):
        parts = max(1, -(-(b - a) // max_len))  # 長すぎる区間は等分する
        step = (b - a) / parts
        for k in range(parts):
            s, e = a + round(k * step), a + round((k + 1) * step)
            if e > s:
                segs.append((s, e, oob[s]))
    return segs
