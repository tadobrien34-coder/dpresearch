#!/usr/bin/env python3
"""Findings for the WEEKLY AI paper of 2026-12-28, computed only from our own snapshots. Prints text; changes no repo file.

A. Rank decomposition: re-runs scripts/build_rankings.py in a temporary folder on counterfactual inputs, to split a week's
   rank changes into (1) new scores on rows present in both snapshots, (2) rows entering or leaving, (3) new aliases.
B. Effort ladder: Artificial Analysis index at each reasoning-effort setting of the same model.
C. List-price stability: how often each vendor's OpenRouter list price changes between consecutive snapshots.
D. Arena drift: how far Elo moves between Arena publish dates for models already listed.
E. Arena source check: our Arena file against the scores on Arena's public site (data/desk/arena_site_check.json).

  python scripts/weekly_decomposition.py --start 2026-12-20 --end 2026-12-27 --rank-prev 2026-12-21 --rank-now 2026-12-28 \
      --new-alias "Mistral 5 Flash (max)" --new-alias "Mistral 5 Nano (max)" \
      --new-alias "Claude Opus 5.6 (Medium, Default Fallback)" --new-alias "Claude Sonnet 5.6 (Medium, Default Fallback)"
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import random
import re
import shutil
import statistics
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_rankings  # noqa: E402

SRC = {"artificial_analysis": "aa_intelligence_index", "lmarena": "arena_elo"}
EFFORTS = ["Non-reasoning", "Minimal", "Low", "Medium", "High", "Xhigh", "Max"]


def load(p):
    return json.loads(pathlib.Path(p).read_text())


def ranks(snaps, aliases):
    """Rank every model with the real builder, from in-memory snapshots, in a throwaway folder."""
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t)
        shutil.copy(ROOT / "ai_method.json", t)
        (t / "data/raw/leaderboards/2000-01-01").mkdir(parents=True)
        for src, s in snaps.items():
            (t / f"data/raw/leaderboards/2000-01-01/{src}.json").write_text(json.dumps(s))
        (t / "data/model_aliases.json").write_text(json.dumps(aliases))
        out = build_rankings.build(t, "2000-01-01")
    return {m["model"]: m for m in out["models"]}


def decompose(a):
    lb = ROOT / "data/raw/leaderboards"
    old = {s: load(lb / a.start / f"{s}.json") for s in SRC}
    new = {s: load(lb / a.end / f"{s}.json") for s in SRC}
    al_new = load(ROOT / "data/model_aliases.json")
    al_old = {k: v for k, v in al_new.items() if k not in a.new_alias}
    values, entrants = {}, {}
    for s, key in SRC.items():
        ov, nv = {r["model"]: r for r in old[s]["rows"]}, {r["model"]: r for r in new[s]["rows"]}
        values[s] = {**old[s], "rows": [{**r, key: nv[r["model"]][key]} if r["model"] in nv else r for r in old[s]["rows"]]}
        entrants[s] = {**new[s], "rows": [{**r, key: ov[r["model"]][key]} if r["model"] in ov else r for r in new[s]["rows"]]}
    stages = {"start": ranks(old, al_old), "values only": ranks(values, al_old), "entrants only": ranks(entrants, al_old),
              "both": ranks(new, al_old), "both + aliases": ranks(new, al_new)}
    for tag, date, st in (("start", a.rank_prev, "start"), ("end", a.rank_now, "both + aliases")):
        f = {m["model"]: m["rank"] for m in load(ROOT / f"data/rankings/{date}.json")["models"]}
        print(f"check: {tag} stage reproduces data/rankings/{date}.json exactly: {f == {k: m['rank'] for k, m in stages[st].items()}}")
    names = set.intersection(*(set(s) for s in stages.values()))
    print(f"== A. Rank decomposition {a.start} -> {a.end}, over {len(names)} models present at every stage")
    base = stages["start"]
    for st, s in stages.items():
        d = [s[m]["rank"] - base[m]["rank"] for m in names]
        print(f"{st}: scored {len(s)}; rank changed {sum(x != 0 for x in d)}; down {sum(x > 0 for x in d)}, up {sum(x < 0 for x in d)}; "
              f"mean |change| {statistics.mean(map(abs, d)):.2f}; median {statistics.median(d):+g}; largest fall {max(d)}; largest rise {-min(d)}")
    print("model | start | values only | entrants only | both | both + aliases")
    show = sorted(names, key=lambda m: base[m]["rank"])[:20]
    big = sorted(names, key=lambda m: -abs(stages["both + aliases"][m]["rank"] - base[m]["rank"]))[:15]
    for m in show + [None] + big:
        print("  --- largest total changes" if m is None else f"  {m} | " + " | ".join(str(s[m]["rank"]) for s in stages.values()))
    for grp, test in (("two-input", False), ("single-input", True)):
        d = [stages["entrants only"][m]["rank"] - base[m]["rank"] for m in names if base[m]["low_coverage"] is test and base[m]["rank"] <= 100]
        print(f"top-100 at start, {grp}: n {len(d)}, median displacement by entrants {statistics.median(d):+g}")
    b, c = stages["both"], stages["both + aliases"]
    for k in a.new_alias:
        canon = al_new[k]
        parts = {n: b[n]["rank"] for n in b if build_rankings.norm(n) in (build_rankings.norm(k), build_rankings.norm(canon))}
        print(f"alias {k} -> {canon}: before {parts}, after {c[canon]['rank']} (score {c[canon]['composite_score']})")
    for st in ("both", "both + aliases"):
        m = sorted(stages[st].values(), key=lambda x: x["rank"])
        print(f"{st}: two-input {sum(not x['low_coverage'] for x in m)}; single-input in top 20 {sum(x['low_coverage'] for x in m[:20])}, top 100 {sum(x['low_coverage'] for x in m[:100])}")


def ladder(a):
    rows = load(ROOT / f"data/raw/leaderboards/{a.end}/artificial_analysis.json")["rows"]
    fam = collections.defaultdict(dict)
    for r in rows:
        m = re.match(r"(.*?) \(([^,)]+)(?:, Default Fallback)?\)$", r["model"])
        if m and m[2] in EFFORTS:
            fam[m[1]][m[2]] = r["aa_intelligence_index"]
    print(f"\n== B. Effort ladder, AA index, {a.end} snapshot")
    print("model | " + " | ".join(EFFORTS) + " | Low to Max")
    gaps = {}
    for f, v in sorted(fam.items(), key=lambda kv: -max(kv[1].values())):
        if len(v) < 2:
            continue
        g = v["Max"] - v["Low"] if "Max" in v and "Low" in v else None
        if g is not None:
            gaps[f] = g
        print(f"  {f} | " + " | ".join(f"{v[e]:g}" if e in v else "-" for e in EFFORTS) + f" | {'-' if g is None else f'{g:g}'}")
    print(f"Low-to-Max gap known for {len(gaps)} models: median {statistics.median(gaps.values()):g}, min {min(gaps.items(), key=lambda x: x[1])}, max {max(gaps.items(), key=lambda x: x[1])}")
    best = sorted(rows, key=lambda r: -r["aa_intelligence_index"])
    for name in ("Claude Opus 5.6 (Low, Default Fallback)", "Claude Sonnet 5.6 (Low, Default Fallback)"):
        s = next(r["aa_intelligence_index"] for r in rows if r["model"] == name)
        print(f"{name}: {s:g}; rows above it {sum(r['aa_intelligence_index'] > s for r in best)}, level with it "
              f"{[r['model'] for r in best if r['aa_intelligence_index'] == s and r['model'] != name]}")


def price_stability():
    base = ROOT / "data/raw/api_prices"
    days = sorted(p.name for p in base.iterdir() if (p / "openrouter.json").exists())
    snaps = [{r["model_id"]: (r["price_in_usd_per_1m"], r["price_out_usd_per_1m"]) for r in load(base / d / "openrouter.json")["rows"]
              if not r["model_id"].startswith("~") and not re.search(r":(free|batch|tee|extended|thinking|online|nitro|floor)$", r["model_id"])} for d in days]
    print(f"\n== C. List-price stability, {len(days)} OpenRouter snapshots {days[0]} -> {days[-1]} ({len(days) - 1} intervals); aliases and :variants excluded")
    obs, chg, ids, moved = (collections.defaultdict(int), collections.defaultdict(int), collections.defaultdict(set), collections.defaultdict(set))
    per = collections.Counter()
    for x, y in zip(snaps, snaps[1:]):
        for k in x.keys() & y.keys():
            v = k.split("/")[0]
            obs[v] += 1
            ids[v].add(k)
            if x[k] != y[k]:
                chg[v] += 1
                moved[v].add(k)
                per[k] += 1
    print("vendor | models | models repriced at least once | model-intervals | repriced | rate")
    for v in sorted((v for v in obs if len(ids[v]) >= 5), key=lambda v: -chg[v] / obs[v]):
        print(f"  {v} | {len(ids[v])} | {len(moved[v])} | {obs[v]} | {chg[v]} | {100 * chg[v] / obs[v]:.1f}%")
    groups = {
        "US closed labs (openai, anthropic, google, x-ai; without gpt-oss and gemma)":
            lambda k: k.split("/")[0] in ("openai", "anthropic", "google", "x-ai") and "gpt-oss" not in k and "/gemma" not in k,
        "gpt-oss and gemma (open weights from the same labs)": lambda k: "gpt-oss" in k or "/gemma" in k,
        "Chinese labs that mostly release weights (deepseek, z-ai, moonshotai, qwen, minimax)":
            lambda k: k.split("/")[0] in ("deepseek", "z-ai", "moonshotai", "qwen", "minimax")}
    rng = random.Random(20261228)
    for g, test in groups.items():
        cell = collections.defaultdict(lambda: [0, 0])
        for x, y in zip(snaps, snaps[1:]):
            for k in filter(test, x.keys() & y.keys()):
                cell[k][0] += x[k] != y[k]
                cell[k][1] += 1
        v = [cell[k] for k in sorted(cell)]
        rate = lambda q: 100 * sum(a for a, _ in q) / sum(b for _, b in q)
        boot = sorted(rate(rng.choices(v, k=len(v))) for _ in range(1000))
        print(f"group {g}: {len(v)} models, repriced at least once {sum(a > 0 for a, _ in v)}, {sum(a for a, _ in v)} of {sum(b for _, b in v)} "
              f"intervals = {rate(v):.2f}% (95% bootstrap interval over models {boot[24]:.2f} to {boot[974]:.2f})")
    print("most often repriced:", per.most_common(10))
    for k, _ in per.most_common(4) + [("moonshotai/kimi-k3", 0), ("openai/gpt-5.6-sol", 0), ("openai/gpt-6.3-astra", 0)]:
        print(f"  {k}: " + ", ".join(f"{d[5:]} {s[k][0]:g}/{s[k][1]:g}" for d, s in zip(days, snaps) if k in s))
    print("all vendors: intervals", sum(obs.values()), "repriced", sum(chg.values()))


def drift():
    base = ROOT / "data/raw/leaderboards"
    pubs = {}
    for d in sorted(p.name for p in base.iterdir() if p.is_dir()):
        rows = load(base / d / "lmarena.json")["rows"]
        pubs.setdefault(rows[0]["publish_date"], {r["model"]: r["arena_elo"] for r in rows})
    ks = list(pubs)
    print("\n== D. Arena drift between publish dates", ks)
    first = {m: k for k in reversed(ks) for m in pubs[k]}
    for x, y in zip(ks, ks[1:]):
        d = [pubs[y][m] - pubs[x][m] for m in pubs[x].keys() & pubs[y].keys()]
        q = sorted(map(abs, d))
        print(f"  {x} -> {y}: common {len(d)}, median |move| {statistics.median(q):.2f}, 95th pct {q[int(.95 * len(q))]:.2f}, max {q[-1]:.2f}, added {sorted(pubs[y].keys() - pubs[x].keys())}")
    last = pubs[ks[-1]]
    print("  new since first date, first -> latest Elo:", [(m, first[m], round(pubs[first[m]][m], 1), round(last[m], 1)) for m in last if first[m] != ks[0]])
    top = sorted(last.values(), reverse=True)[:30]
    print(f"  median gap between neighbours in the top 30: {statistics.median(a - b for a, b in zip(top, top[1:])):.2f}")


def site_check(a):
    f = ROOT / "data/desk/arena_site_check.json"
    c = load(f)
    rows = sorted(load(ROOT / f"data/raw/leaderboards/{a.end}/lmarena.json")["rows"], key=lambda r: -r["arena_elo"])
    uniq = {}
    for r in rows:
        uniq.setdefault(r["model"], (len(uniq) + 1, r["arena_elo"]))
    print(f"\n== E. Arena file ('text' subset, no style control) against Arena's site, both ranked {c['ranking_updated']}")
    print("model | our rank | our Elo | site rank | site score | site minus ours")
    d = {}
    for r in c["rows"]:
        rk, el = uniq[r["model"]]
        d[r["model"]] = r["site_score"] - el
        print(f"  {r['model']} | {rk} | {el:.1f} | {r['site_rank']} | {r['site_score']} | {d[r['model']]:+.1f}")
    print(f"{len(d)} models; median |difference| {statistics.median(map(abs, d.values())):.1f}; largest {max(d.items(), key=lambda x: x[1])}; smallest {min(d.items(), key=lambda x: x[1])}")
    for lab, test in (("Claude", lambda m: "Claude" in m), ("Gemini", lambda m: "Gemini" in m)):
        v = [x for m, x in d.items() if test(m)]
        print(f"{lab}: n {len(v)}, mean difference {statistics.mean(v):+.1f}")


def main():
    ap = argparse.ArgumentParser()
    for f in ("--start", "--end", "--rank-prev", "--rank-now"):
        ap.add_argument(f, required=True)
    ap.add_argument("--new-alias", action="append", default=[])
    a = ap.parse_args()
    decompose(a)
    ladder(a)
    price_stability()
    drift()
    site_check(a)


if __name__ == "__main__":
    main()
