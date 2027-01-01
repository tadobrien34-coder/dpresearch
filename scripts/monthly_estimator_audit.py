#!/usr/bin/env python3
"""Why the bits-per-byte estimator has no points, and what its fit would do with the best public data (MONTHLY 2027-01-01).

Uses data/bpb/candidates.json and the estimator's own fit and bootstrap. Changes no file. The fits below are in nats per token,
not bits per byte, on 2023 models: an illustration of the method's reach, never an estimate for a current model.

  python scripts/monthly_estimator_audit.py --today 2027-01-01
"""
import argparse
import datetime as dt
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import estimate_bpb as eb  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--today", required=True)
    today = dt.date.fromisoformat(ap.parse_args().today)
    spec = json.loads((ROOT / "ai_method.json").read_text())
    c = json.loads((ROOT / "data/bpb/candidates.json").read_text())
    days, need = spec["bpb"]["stale_after_days"], spec["estimator"]["min_verified_points"]
    for p in c["bits_per_byte"]:
        print(f"{p['model']}: {p['bpb']} bits per byte, {(today - dt.date.fromisoformat(p['published'])).days} days old -> {eb.classify(p, today, days)}")
    n = c["nats_per_token"]
    total = sum(map(len, n["families"].values()))
    print(f"nats per token: {total} models, {(today - dt.date.fromisoformat(n['published'])).days} days old -> {eb.classify(n, today, days)}")
    print(f"VERIFIED points: 0 of the {need} needed. Oldest date that would still count today: {today - dt.timedelta(days=days - 1)}")
    for fam, rows in n["families"].items():
        x, y = (np.array([r[i] for r in rows], float) for i in (0, 1))
        pt = eb.fit_scaling(x, y)
        draws = eb.bootstrap(eb.fit_scaling, [x, y], spec["estimator"]["bootstrap_samples"], spec["estimator"]["seed"])
        print(f"{fam}: {len(rows)} models, {x.min():.1e} to {x.max():.1e} FLOP; E {pt[0]:.2f}, alpha {pt[2]:.3f}; {len(draws)} usable resamples")
        for f in (1e22, 1e24, 1e26):
            s = np.array([eb._scaling(d, f / eb.C_SCALE) for d in draws])
            lo, hi = np.percentile(s, [2.5, 97.5])
            print(f"   at {f:.0e} FLOP: {eb._scaling(pt, f / eb.C_SCALE):.2f} nats per token (95% interval {lo:.2f} to {hi:.2f})")


if __name__ == "__main__":
    main()
