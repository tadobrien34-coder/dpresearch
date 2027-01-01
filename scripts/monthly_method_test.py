#!/usr/bin/env python3
"""MONTHLY 2027-01-01: test of the two coverage fixes pre-registered in papers/2026-12-21-weekly.md (finding 2). Changes no file.

Registered there, word for word in substance:
  (a) Shrinkage. A missing input is imputed at the pool median, so a single-input row is pulled halfway to 0.5.
  (b) Carry-forward. A source's last value is held for up to 14 days when a row disappears, flagged as carried.
  Tested on the 9 to 21 December snapshots. "A fix is kept only if it lowers the share of single-input rows in the top 20."
Read before running (written down 2027-01-01, before any result was seen):
  * Test days = every raw leaderboard day from 12-09 to 12-21; hold-out = every later December day. Aliases = the current reviewed file.
  * Share = rows with fewer than two inputs MEASURED that day among the 20 best, averaged over the days. Imputed and carried
    values do not count as measured. The count that treats a carried value as an input is printed beside it, for information.
  * Each fix is compared alone with method 1.0.0. If both pass, the second is added only if both together beat the better one alone.
  * (b) is applied as registered: the carried value is not re-scaled for a change of index version.
  * Who ranks first plays no part in the rule; it is printed because the writer's maker, Anthropic, is ranked.
Not registered, labelled exploratory: on rows with two inputs, hide one and see how far each method's score lands from the
two-input score.

  python scripts/monthly_method_test.py
"""
from __future__ import annotations

import copy
import json
import pathlib
import statistics
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_rankings as br  # noqa: E402

TEST, HOLD = ("2026-12-09", "2026-12-21"), ("2026-12-22", "2026-12-31")
LABS = ["Anthropic", "Google", "OpenAI", "Meta", "Alibaba"]


def specs():
    base = json.loads((ROOT / "ai_method.json").read_text())["ranking"]
    base.pop("missing_input_percentile", None)
    base.pop("carry_forward_days", None)
    return {"1.0.0": base, "(a) shrink": {**copy.deepcopy(base), "missing_input_percentile": 0.5},
            "(b) carry": {**copy.deepcopy(base), "carry_forward_days": 14},
            "(a)+(b)": {**copy.deepcopy(base), "missing_input_percentile": 0.5, "carry_forward_days": 14}}


def main():
    sp = specs()
    days = br.days_with(ROOT, "leaderboards", "lmarena")
    share = {v: {} for v in sp}
    for title, (lo, hi) in (("TEST", TEST), ("HOLD-OUT", HOLD)):
        use = [d for d in days if lo <= d <= hi]
        print(f"\n== {title}: {len(use)} snapshots {use[0]} to {use[-1]}")
        for v, s in sp.items():
            strict, loose, first = [], [], {}
            for d in use:
                top, _ = br.score_asof(ROOT, s, {i: d for i in s["inputs"]})
                strict.append(sum(m["low_coverage"] for m in top[:20]) / 20)
                loose.append(sum(len(m["inputs"]) < 2 for m in top[:20]) / 20)
                best = {}
                for i, m in enumerate(top, 1):
                    best.setdefault(m["lab"], i)
                first[d] = (top[0]["model"], [best.get(x) for x in LABS])
            share[v][title] = statistics.mean(strict)
            print(f"{v}: single-input share of top 20 = {share[v][title]:.3f} (carried counted as input: {statistics.mean(loose):.3f}); by day {[round(x, 2) for x in strict]}")
            for d in (use[0], use[-1]):
                print(f"   {d}: #1 {first[d][0]}; best rank " + ", ".join(f"{a} {b}" for a, b in zip(LABS, first[d][1])))
            count = {}
            for d in use:
                count[first[d][0]] = count.get(first[d][0], 0) + 1
            print(f"   days at #1: {count}")
    t = {v: share[v]["TEST"] for v in sp}
    ok = [v for v in ("(a) shrink", "(b) carry") if t[v] < t["1.0.0"]]
    print(f"\nRULE: passes alone {ok}")
    if len(ok) == 2:
        best = min(ok, key=t.get)
        adopt = "(a)+(b)" if t["(a)+(b)"] < t[best] else best
    else:
        adopt = ok[0] if ok else "1.0.0"
    print(f"RULE: adopt {adopt} (test {t[adopt]:.3f} against {t['1.0.0']:.3f}; hold-out {share[adopt]['HOLD-OUT']:.3f} against {share['1.0.0']['HOLD-OUT']:.3f})")

    print("\n== Exploratory (not registered): hide one input of each two-input row, last snapshot of each window")
    for d in (TEST[1], HOLD[1]):
        s0 = sp["1.0.0"]
        rows, _ = br.score_asof(ROOT, s0, {i: d for i in s0["inputs"]})
        two = [m for m in rows if not m["low_coverage"]]
        pct = {i: br.percentile_ranks({m["model"]: (m["inputs"].get(i) or {}).get("value") for m in rows}, None)
               for i in ("arena_elo", "aa_intelligence_index")}
        for grp, sel in (("all", two), ("best 10", two[:10])):
            raw, shr = [], []
            for m in sel:
                for i in pct:
                    p = pct[i][m["model"]]
                    raw.append(p - m["composite_score"])
                    shr.append((p + 0.5) / 2 - m["composite_score"])
            f = lambda e: f"mean abs error {statistics.mean(map(abs, e)):.3f}, mean error {statistics.mean(e):+.3f}"  # noqa: E731
            print(f"{d} {grp} ({len(sel)} rows): 1.0.0 {f(raw)}; (a) {f(shr)}")


if __name__ == "__main__":
    main()
