#!/usr/bin/env python3
"""Original findings for the WEEKLY AI paper, computed only from our own snapshots.

Reads data/raw/leaderboards/<day>/*.json, data/raw/api_prices/<day>/openrouter.json and data/rankings/<date>.json.
Prints plain text; writes nothing.

  python scripts/weekly_findings.py --week-start 2026-12-13 --week-end 2026-12-20 \
      --rank-prev 2026-12-14 --rank-now 2026-12-21 [--rank-before-alias PATH]
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import statistics

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = {"artificial_analysis": "aa_intelligence_index", "lmarena": "arena_elo"}


def load(p):
    return json.loads(pathlib.Path(p).read_text())


def spearman(xs, ys):
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2
            i = j + 1
        return r
    rx, ry = ranks(xs), ranks(ys)
    mx, my = statistics.mean(rx), statistics.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else float("nan")


def timeline(root):
    print("== A. Raw snapshot timeline (data/raw/leaderboards)")
    print("day | AA rows | AA fetched | Arena rows (unique names) | Arena publish_date | Arena fetched")
    for d in sorted(p.name for p in (root / "data/raw/leaderboards").iterdir() if p.is_dir()):
        aa = load(root / f"data/raw/leaderboards/{d}/artificial_analysis.json")
        ar = load(root / f"data/raw/leaderboards/{d}/lmarena.json")
        pub = sorted({r.get("publish_date") for r in ar["rows"]})
        uniq = len({r["model"] for r in ar["rows"]})
        print(f"{d} | {len(aa['rows'])} | {aa['fetched']} | {len(ar['rows'])} ({uniq}) | {','.join(map(str, pub))} | {ar['fetched']}")


def week_inputs(root, a, b):
    print(f"\n== B. Input changes {a} -> {b}")
    for src, key in SRC.items():
        A, B = load(root / f"data/raw/leaderboards/{a}/{src}.json"), load(root / f"data/raw/leaderboards/{b}/{src}.json")
        va = {r["model"]: r[key] for r in A["rows"] if r.get(key) is not None}
        vb = {r["model"]: r[key] for r in B["rows"] if r.get(key) is not None}
        common = sorted(va.keys() & vb.keys())
        d = [vb[m] - va[m] for m in common]
        thr = 3 if key == "arena_elo" else 1
        print(f"{src}: rows {len(va)} -> {len(vb)}, common {len(common)}, changed {sum(abs(x) > 1e-9 for x in d)}, "
              f"|delta|>={thr}: {sum(abs(x) >= thr for x in d)}, up {sum(x > 1e-9 for x in d)}, down {sum(x < -1e-9 for x in d)}, "
              f"mean {statistics.mean(d):+.2f}, median {statistics.median(d):+.2f}; added {len(vb.keys() - va.keys())}, "
              f"removed {len(va.keys() - vb.keys())}")
        if key == "aa_intelligence_index":
            top_a = sorted(va.items(), key=lambda kv: -kv[1])[:10]
            gone = [m for m, _ in top_a if m not in vb]
            print(f"  AA top-10 on {a} that are absent on {b}: {gone}")
            labs_a = collections.Counter(r.get("lab") for r in A["rows"])
            labs_b = collections.Counter(r.get("lab") for r in B["rows"])
            print(f"  AA labs {len(labs_a)} -> {len(labs_b)}; labs dropped entirely: {sorted(set(labs_a) - set(labs_b))}")


def coverage(root):
    print("\n== C. Coverage per ranking file (data/rankings)")
    print("date | scored | both inputs | top100 low_coverage | #1 | #1 inputs")
    for p in sorted((root / "data/rankings").glob("20*.json")):
        r = load(p)
        m = r["models"]
        top = m[0]
        ins = "+".join(k.split("_")[0] for k, v in top["inputs"].items() if v)
        print(f"{p.stem} | {len(m)} | {sum(not x['low_coverage'] for x in m)} | {sum(x['low_coverage'] for x in m[:100])} | {top['model']} | {ins}")


def vals(m):
    return {k: (round(v["value"], 6) if v else None) for k, v in m["inputs"].items()}


def week_ranks(root, prev, now):
    print(f"\n== D. Ranking {prev} -> {now}: movers gated on input change")
    P, N = load(root / f"data/rankings/{prev}.json"), load(root / f"data/rankings/{now}.json")
    pm, nm = {m["model"]: m for m in P["models"]}, {m["model"]: m for m in N["models"]}
    common = sorted(pm.keys() & nm.keys())
    moved = [m for m in common if pm[m]["rank"] != nm[m]["rank"]]
    changed = [m for m in common if vals(pm[m]) != vals(nm[m])]
    gained = [m for m in common if sum(v is not None for v in vals(nm[m]).values()) > sum(v is not None for v in vals(pm[m]).values())]
    lost = [m for m in common if sum(v is not None for v in vals(nm[m]).values()) < sum(v is not None for v in vals(pm[m]).values())]
    print(f"models {len(P['models'])} -> {len(N['models'])}; common {len(common)}; rank changed {len(moved)}; "
          f"an input value changed {len(changed)} (gained an input {len(gained)}, lost an input {len(lost)})")

    def real(m):  # a real input change: AA value moved, Arena moved >= 3 Elo, or an input appeared/disappeared
        o, n = vals(pm[m]), vals(nm[m])
        aa = o["aa_intelligence_index"], n["aa_intelligence_index"]
        el = o["arena_elo"], n["arena_elo"]
        why = []
        if (aa[0] is None) != (aa[1] is None):
            why.append("AA " + ("gained" if aa[1] is not None else "lost"))
        elif aa[0] is not None and aa[0] != aa[1]:
            why.append(f"AA {aa[0]:g}->{aa[1]:g}")
        if (el[0] is None) != (el[1] is None):
            why.append("Arena " + ("gained" if el[1] is not None else "lost"))
        elif el[0] is not None and abs(el[1] - el[0]) >= 3:
            why.append(f"Elo {el[1] - el[0]:+.1f}")
        return why
    gated = {m: real(m) for m in common if real(m)}
    print(f"real input change (AA moved, Elo moved >=3, or input gained/lost): {len(gated)}; "
          f"rank changed with no real input change: {sum(1 for m in moved if m not in gated)}")
    big = sorted(gated, key=lambda m: -abs(pm[m]['rank'] - nm[m]['rank']))
    for m in big[:12]:
        print(f"  gated mover: {m}: {pm[m]['rank']} -> {nm[m]['rank']} ({'; '.join(gated[m])})")
    top_gated = [m for m in gated if nm[m]['rank'] <= 30]
    for m in sorted(top_gated, key=lambda m: nm[m]['rank']):
        print(f"  top-30 with real change: {m}: {pm[m]['rank']} -> {nm[m]['rank']} ({'; '.join(gated[m])})")
    print(f"spearman of ranks over common models: {spearman([pm[m]['rank'] for m in common], [nm[m]['rank'] for m in common]):.4f}")
    tp, tn = {m['model'] for m in P['models'][:100]}, {m['model'] for m in N['models'][:100]}
    print(f"top-100 overlap {len(tp & tn)}; entered {len(tn - tp)}; left {len(tp - tn)}")
    new = [m for m in N["models"][:100] if m["model"] not in pm]
    print(f"top-100 rows absent from {prev}: {[(m['rank'], m['model']) for m in new]}")
    for m in N["models"][:20]:
        old = pm.get(m["model"])
        print(f"  {m['rank']:>3} (was {old['rank'] if old else 'absent'}) {m['model']} | {m['lab']} | {m['composite_score']} | "
              f"elo {vals(m)['arena_elo']} aa {vals(m)['aa_intelligence_index']} | "
              f"{'inputs changed' if old and vals(old) != vals(m) else ('new row' if not old else 'same inputs')}")
    print("  lost an input:", [(m, pm[m]["rank"], nm[m]["rank"]) for m in lost][:15])


def both_set(root, now):
    print(f"\n== E. Two-input comparable set ({now})")
    N = load(root / f"data/rankings/{now}.json")
    both = [m for m in N["models"] if not m["low_coverage"]]
    for i, m in enumerate(both, 1):
        v = vals(m)
        print(f"  {i:>2}. overall #{m['rank']} {m['model']} | elo {v['arena_elo']:.1f} | aa {v['aa_intelligence_index']} | {m['composite_score']}")
    xs = [vals(m)["arena_elo"] for m in both]
    ys = [vals(m)["aa_intelligence_index"] for m in both]
    print(f"  spearman(Arena Elo, AA index) over {len(both)} two-input models: {spearman(xs, ys):.3f}")


def alias_effect(root, before, now):
    print("\n== G. Alias review effect (same 2026-12-20 inputs)")
    for lbl, path in (("before", before), ("after", root / f"data/rankings/{now}.json")):
        m = load(path)["models"]
        print(f"  {lbl}: scored {len(m)}, both {sum(not x['low_coverage'] for x in m)}, low {sum(x['low_coverage'] for x in m)}, "
              f"top100 low {sum(x['low_coverage'] for x in m[:100])}, top20 low {sum(x['low_coverage'] for x in m[:20])}")
    B = {m["model"]: m for m in load(before)["models"]}
    for m in load(root / f"data/rankings/{now}.json")["models"]:
        if not m["low_coverage"] and B.get(m["model"]) and B[m["model"]]["low_coverage"]:
            print(f"  merged: {m['model']} rank {B[m['model']]['rank']} -> {m['rank']}, composite {B[m['model']]['composite_score']} -> {m['composite_score']}")


def prices(root, a, b):
    print(f"\n== F. OpenRouter list prices {a} -> {b}")
    A, B = load(root / f"data/raw/api_prices/{a}/openrouter.json"), load(root / f"data/raw/api_prices/{b}/openrouter.json")
    pa, pb = {r["model_id"]: r for r in A["rows"]}, {r["model_id"]: r for r in B["rows"]}
    add, rem = sorted(pb.keys() - pa.keys()), sorted(pa.keys() - pb.keys())
    ch = [k for k in sorted(pa.keys() & pb.keys())
          if (pa[k]["price_in_usd_per_1m"], pa[k]["price_out_usd_per_1m"]) != (pb[k]["price_in_usd_per_1m"], pb[k]["price_out_usd_per_1m"])]
    print(f"rows {len(pa)} -> {len(pb)}; added {len(add)}; removed {len(rem)}; price changed {len(ch)}")
    print("  added:", [(k, pb[k]["price_in_usd_per_1m"], pb[k]["price_out_usd_per_1m"]) for k in add])
    print("  removed:", rem)
    up = dn = 0
    for k in ch:
        o, n = pa[k], pb[k]
        print(f"  changed: {k}: {o['price_in_usd_per_1m']}/{o['price_out_usd_per_1m']} -> {n['price_in_usd_per_1m']}/{n['price_out_usd_per_1m']}")
        if n["price_out_usd_per_1m"] is not None and o["price_out_usd_per_1m"] is not None:
            up += n["price_out_usd_per_1m"] > o["price_out_usd_per_1m"]
            dn += n["price_out_usd_per_1m"] < o["price_out_usd_per_1m"]
    print(f"  output price up {up}, down {dn}")
    for vend in ("openai", "anthropic", "google", "meta", "deepseek", "mistralai", "qwen", "x-ai", "z-ai", "moonshotai"):
        def med(p):
            v = [r["price_out_usd_per_1m"] for k, r in p.items() if k.split("/")[0].lstrip("~") == vend and r["price_out_usd_per_1m"] is not None]
            return (statistics.median(v), len(v)) if v else (None, 0)
        print(f"  median output price {vend}: {med(pa)} -> {med(pb)} (value, n)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--week-start", required=True)
    ap.add_argument("--week-end", required=True)
    ap.add_argument("--rank-prev", required=True)
    ap.add_argument("--rank-now", required=True)
    ap.add_argument("--rank-before-alias")
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args()
    root = pathlib.Path(a.root)
    timeline(root)
    week_inputs(root, a.week_start, a.week_end)
    coverage(root)
    week_ranks(root, a.rank_prev, a.rank_now)
    both_set(root, a.rank_now)
    prices(root, a.week_start, a.week_end)
    if a.rank_before_alias:
        alias_effect(root, a.rank_before_alias, a.rank_now)


if __name__ == "__main__":
    main()
