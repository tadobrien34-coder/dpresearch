#!/usr/bin/env python3
"""Findings for the MONTHLY AI paper, computed only from our own files. Prints text; changes no file.

A. December's rank changes split into new scores and rows entering/leaving, under method 1.0.0 and the current method.
B. Arena style control: the ranking if Arena's style-controlled scores (first 100 rows, published 20 Dec) replaced ours.
C. Trend of the best Artificial Analysis score by release date (running best, straight line, bootstrap over models).
D. List price against score, and the price of a fixed score over time (log-linear, bootstrap over models).
E. Repricing on OpenRouter over the month.  F. Agreement of the two ranking inputs.  G. Arena: what moved in December.

  python scripts/monthly_findings.py --start 2026-12-09 --end 2027-01-01
"""
from __future__ import annotations

import argparse
import collections
import contextlib
import copy
import datetime as dt
import io
import json
import math
import pathlib
import re
import statistics
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_rankings as br  # noqa: E402
import weekly_decomposition as wd  # noqa: E402
from weekly_findings import spearman  # noqa: E402

LB = ROOT / "data/raw/leaderboards"
LABS = ["OpenAI", "Anthropic", "Google", "Meta", "Alibaba", "Z.ai", "Moonshot", "Baidu", "Xiaomi", "DeepSeek"]
load = wd.load


def spec_pair():
    now = load(ROOT / "ai_method.json")["ranking"]
    old = copy.deepcopy(now)
    old.pop("missing_input_percentile", None)
    old.pop("carry_forward_days", None)
    return {"1.0.0": old, load(ROOT / "ai_method.json")["version"]: now}


def best_by_lab(rows):
    out = {}
    for i, m in enumerate(rows, 1):
        out.setdefault(m["lab"], (i, m["model"]))
    return out


def part_a(a):
    al = br.aliases_of(ROOT)
    for v, spec in spec_pair().items():
        then, o = br.score_asof(ROOT, spec, {i: a.start for i in spec["inputs"]}, al)
        now, n = br.score_asof(ROOT, spec, {i: a.end for i in spec["inputs"]}, al)
        carr = br.carried_rows(ROOT, spec, o, lambda x: al[0].get(br.norm(x), x))
        same = br.scores_only(spec, o, n, al, carr)
        r0, r1 = ({m["model"]: i for i, m in enumerate(x, 1)} for x in (then, now))
        both = [m for m in same if m in r1]
        s = [r0[m] - same[m] for m in both]
        e = [same[m] - r1[m] for m in both]
        t = [r0[m] - r1[m] for m in both]
        print(f"\n== A. {a.start} -> {a.end}, method {v}: {len(r0)} -> {len(r1)} models, {len(both)} in both")
        for name, d in (("total", t), ("scores", s), ("entries", e)):
            print(f"  {name}: mean |change| {statistics.mean(map(abs, d)):.2f}, median {statistics.median(d):+g}, moved {sum(x != 0 for x in d)}, biggest rise {max(d)}, biggest fall {min(d)}")
        b0, b1 = best_by_lab(then), best_by_lab(now)
        for lab in LABS:
            print(f"  {lab}: {b0.get(lab)} -> {b1.get(lab)}")
        print("  top 12 now: " + "; ".join(f"{i} {m['model']} {m['composite_score']}{'*' if m['low_coverage'] else ''}" for i, m in enumerate(now[:12], 1)))


def part_b(a):
    sc = load(ROOT / "data/desk/arena_style_control_2026-12-20.json")
    day = "2026-12-23"
    al = br.aliases_of(ROOT)
    site = {r["model"]: r["arena_elo_style_control"] for r in sc["rows"]}
    raw = load(LB / day / "lmarena.json")
    own = {r["model"]: r["arena_elo"] for r in raw["rows"]}
    low, lo_own = min(site.values()), max(v for m, v in own.items() if m not in site)
    # Only ranks matter: rows outside the public first 100 keep their own order, placed below row 100.
    swap = {**raw, "rows": [{**r, "arena_elo": site.get(r["model"], low - 1 - (lo_own - r["arena_elo"]))} for r in raw["rows"]]}
    print(f"\n== B. Style control, Arena published {sc['publish_date']}, raw files of {day}; {len(site)} scores replaced; best of the rest without style control: {lo_own:.1f}")
    fam = {"Claude": "claude", "GPT": "gpt-", "Gemini": "gemini", "Muse": "muse", "Qwen": "qwen", "Grok": "grok"}
    o100 = {m for m, _ in sorted(own.items(), key=lambda kv: -kv[1])[:100]} & set(site)
    for f, k in fam.items():
        d = [site[m] - own[m] for m in o100 if m.lower().startswith(k)]
        if len(d) > 2:
            print(f"  {f}: {len(d)} models in both first hundreds, mean difference {statistics.mean(d):+.1f}, range {min(d):+.1f} to {max(d):+.1f}")
    for v, spec in spec_pair().items():
        snaps = br.read_inputs(ROOT, spec, {i: day for i in spec["inputs"]})
        carr = br.carried_rows(ROOT, spec, snaps, lambda x: al[0].get(br.norm(x), x))
        base, alt = (br.score(spec, {**snaps, "arena_elo": x}, al, carr) for x in (snaps["arena_elo"], swap))
        for tag, rows in (("ours", base), ("style-controlled", alt)):
            b = best_by_lab(rows)
            top = collections.Counter(m["lab"] for m in rows[:20])
            print(f"  method {v}, {tag}: " + "; ".join(f"{i} {m['model']}" for i, m in enumerate(rows[:6], 1)))
            print("     best rank: " + ", ".join(f"{x} {b[x][0]}" for x in LABS[:5]) + f"; top-20 rows: {dict(top)}")


def boot_line(fn, n, k=1000, seed=20270101):
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(k):
        r = fn(rng.integers(0, n, n))
        if r is not None:
            out.append(r)
    return np.percentile(np.array(out), [2.5, 97.5], axis=0), len(out)


def frontier(rows, since):
    """Slope in points per 30 days of the running best score at each release date on or after `since`."""
    best, pts = -1, []
    for d, v in sorted(rows):
        if v > best:
            best = v
            if d >= since:
                pts.append((d, v))
    if len({d for d, _ in pts}) < 3:
        return None, pts
    x = np.array([dt.date.fromisoformat(d).toordinal() for d, _ in pts], float)
    return float(np.polyfit(x, [v for _, v in pts], 1)[0] * 30), pts


def frontier_by_date(day, since):
    """Running best with a single point per release date (many effort settings share a date)."""
    rows = json.loads((ROOT / f"data/raw/leaderboards/{day}/artificial_analysis.json").read_text())["rows"]
    best, out = {}, []
    for r in rows:
        if r.get("release_date") and r["release_date"] >= since and r["aa_intelligence_index"] is not None:
            best[r["release_date"]] = max(best.get(r["release_date"], 0), r["aa_intelligence_index"])
    for d in sorted(best):
        if not out or best[d] > out[-1][1]:
            out.append((d, best[d]))
    return out


def slope_by_date(p):
    import datetime
    x = [datetime.date.fromisoformat(d).toordinal() for d, _ in p]
    return float(np.polyfit(np.array(x) - x[0], [v for _, v in p], 1)[0] * 30)


def part_c(a):
    print("\n== C. Best AA score by release date (running best; line through the record-setting models)")
    for day, ver, since in (("2026-12-17", "v5.0, last file before the change", "2026-07-01"), (a.end, "v5.1.x", "2026-09-01")):
        rows = [(r["release_date"], r["aa_intelligence_index"]) for r in load(LB / day / "artificial_analysis.json")["rows"] if r.get("release_date")]
        s, pts = frontier(rows, since)
        ci, n = boot_line(lambda ix: frontier([rows[i] for i in ix], since)[0], len(rows))
        print(f"  {day} ({ver}), {len(rows)} dated rows, since {since}: {len(pts)} records {pts}")
        print(f"     slope {s:.2f} points per 30 days, 95% interval {ci[0]:.2f} to {ci[1]:.2f} ({n} usable resamples)")
    A, B = (dict((r["model"], r["aa_intelligence_index"]) for r in load(LB / d / "artificial_analysis.json")["rows"]) for d in ("2026-12-17", "2026-12-18"))
    d = [B[m] - A[m] for m in A.keys() & B.keys()]
    print(f"  change of index version, 17 -> 18 Dec: {len(d)} models in both, mean {statistics.mean(d):+.2f}, lower {sum(x < 0 for x in d)}, higher {sum(x > 0 for x in d)}")
    print("  new in December by release date (end file): " + "; ".join(f"{r['release_date']} {r['model']} {r['aa_intelligence_index']:g}" for r in sorted(load(LB / a.end / "artificial_analysis.json")["rows"], key=lambda r: -r["aa_intelligence_index"]) if (r.get("release_date") or "") >= "2026-12-01"))
    # exploratory, added 2027-01-01 after seeing the slopes: one record per release date, and the slope without the first date
    for day, since in (("2026-12-17", "2026-07-01"), (a.end, "2026-09-01")):
        pts = frontier_by_date(day, since)
        for p in (pts, pts[1:]):
            print(f"  one record per date, {day}: {p} slope {slope_by_date(p):.2f} points per 30 days")


def family(n):
    n = re.sub(r"^[^:]+: ", "", n)
    return br.norm(re.sub(r"\s*\((?!free|batch|tee).*?\)", "", n, flags=re.I).replace("Tencent ", ""))


def priced(day):
    px = {family(r["model"]): r for r in load(ROOT / f"data/raw/api_prices/{day}/openrouter.json")["rows"]
          if not re.search(r":(free|batch|tee)", r["model_id"]) and not r["model_id"].startswith("~") and (r["price_out_usd_per_1m"] or 0) > 0}
    best = {}
    for r in load(LB / day / "artificial_analysis.json")["rows"]:
        f = family(r["model"])
        if f in px and r.get("release_date") and (f not in best or r["aa_intelligence_index"] > best[f][0]):
            p = px[f]
            best[f] = (r["aa_intelligence_index"], (3 * p["price_in_usd_per_1m"] + p["price_out_usd_per_1m"]) / 4, r["release_date"], r["lab"])
    return best


def part_d(a):
    best = priced(a.end)
    f = sorted(best)
    s = np.array([best[k][0] for k in f])
    y = np.log10([best[k][1] for k in f])
    t = np.array([dt.date.fromisoformat(best[k][2]).toordinal() for k in f], float) - dt.date.fromisoformat(a.end).toordinal()
    print(f"\n== D. Price (3 parts input to 1 part output, USD per million tokens) against a model's best AA score, {a.end}: {len(f)} models with both")
    X = np.column_stack([np.ones(len(f)), s])
    X2 = np.column_stack([X, t / 30])

    def fit(M, ix):
        return None if np.linalg.matrix_rank(M[ix]) < M.shape[1] else np.linalg.lstsq(M[ix], y[ix], rcond=None)[0]
    allx = np.arange(len(f))
    b = fit(X, allx)
    ci, _ = boot_line(lambda ix: fit(X, ix), len(f))
    res = y - X @ b
    print(f"  ten more points multiplies price by {10 ** (10 * b[1]):.2f} (95% interval {10 ** (10 * ci[0][1]):.2f} to {10 ** (10 * ci[1][1]):.2f}); R2 {1 - res.var() / y.var():.2f}; typical miss a factor of {10 ** res.std(ddof=2):.1f}")
    for q in (30, 40, 50, 60):
        c, _ = boot_line(lambda ix: None if (g := fit(X, ix)) is None else g[0] + g[1] * q, len(f))
        print(f"  fitted price at {q}: ${10 ** (b[0] + b[1] * q):.2f} (95% interval of the line ${10 ** c[0]:.2f} to ${10 ** c[1]:.2f})")
    b2 = fit(X2, allx)
    c2, _ = boot_line(lambda ix: fit(X2, ix), len(f))
    print(f"  same score, released 30 days later: price x {10 ** b2[2]:.2f} (95% interval {10 ** c2[0][2]:.2f} to {10 ** c2[1][2]:.2f})")
    for q in (30, 40, 50, 60):
        ok = sorted((v[1], k, v[0], v[2]) for k, v in best.items() if v[0] >= q)
        print(f"  cheapest at {q} or more: " + "; ".join(f"{k} ${p:.3f} (score {sc:g}, released {d})" for p, k, sc, d in ok[:3]))
    old = priced(a.start)
    for q in (40, 50, 60):
        ok = sorted((v[1], k, v[0]) for k, v in old.items() if v[0] >= q)
        print(f"  {a.start} (index v5.0, not comparable in level), cheapest at {q} or more: {[(k, round(p, 3), sc) for p, k, sc in ok[:2]]}")


def part_f(a):
    spec = spec_pair()["1.0.0"]
    rows, _ = br.score_asof(ROOT, spec, {i: a.end for i in spec["inputs"]})
    two = [(m["model"], m["inputs"]["arena_elo"]["value"], m["inputs"]["aa_intelligence_index"]["value"]) for m in rows if not m["low_coverage"]]
    e, q = ([t[i] for t in two] for i in (1, 2))
    ci, _ = boot_line(lambda ix: spearman([e[i] for i in ix], [q[i] for i in ix]), len(two))
    print(f"\n== F. Agreement of the inputs, {a.end}: {len(two)} models with both, Spearman {spearman(e, q):.2f} (95% interval {ci[0]:.2f} to {ci[1]:.2f})")
    re_, rq = ({m: i for i, (m, *_) in enumerate(sorted(two, key=lambda t: -t[k]), 1)} for k in (1, 2))
    for m, x, y in sorted(two, key=lambda t: -abs(re_[t[0]] - rq[t[0]]))[:6]:
        print(f"  {m}: Arena {x:.0f} (place {re_[m]} of {len(two)}), AA {y:g} (place {rq[m]})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2026-12-09")
    ap.add_argument("--end", required=True)
    a = ap.parse_args()
    part_a(a)
    part_b(a)
    part_c(a)
    part_d(a)
    print("\n== E and G use scripts/weekly_decomposition.py")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        wd.price_stability()
        wd.drift()
    print("\n".join(x for x in buf.getvalue().split("\n") if re.match(r"==|group|all vendors|  20|  new|most", x)))
    part_f(a)


if __name__ == "__main__":
    main()
