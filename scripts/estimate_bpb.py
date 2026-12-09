#!/usr/bin/env python3
"""Bits-per-byte estimator (spec: ai_method.json -> bpb, estimator).

Inputs
  data/bpb/verified.json   {"points": [{model, lab, version, bpb, corpus, compute_flop|null,
                             aa_intelligence_index|null, published, source, model_updated|null}]}
  data/bpb/targets.json    {"models": [{model, lab, compute_flop|null, aa_intelligence_index|null}]}  (models to estimate)
Outputs
  data/bpb/fit.json        stored fit + bootstrap parameter draws (written only in WEEKLY/MONTHLY)
  data/bpb/estimates.json  one row per model: status VERIFIED / STALE / ESTIMATED / INSUFFICIENT, point, ci95, method

Usage: python scripts/estimate_bpb.py --mode DAILY|WEEKLY|MONTHLY [--today YYYY-MM-DD] [--root .]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import pathlib
import sys

import numpy as np
from scipy.optimize import least_squares

C_SCALE = 1e21


def load(p: pathlib.Path, default):
    return json.loads(p.read_text()) if p.exists() else default


def nats_per_token_to_bpb(loss_nats: float, n_tokens: float, n_bytes: float) -> float:
    return loss_nats * n_tokens / (n_bytes * math.log(2))


def bits_per_token_to_bpb(loss_bits: float, n_tokens: float, n_bytes: float) -> float:
    return loss_bits * n_tokens / n_bytes


def classify(point: dict, today: dt.date, stale_days: int) -> str:
    """VERIFIED or STALE for a published point."""
    pub = dt.date.fromisoformat(point["published"])
    if (today - pub).days >= stale_days:
        return "STALE"
    upd = point.get("model_updated")
    if upd and dt.date.fromisoformat(upd) > pub:
        return "STALE"
    return "VERIFIED"


def _scaling(params, x):
    E, logA, alpha = params
    return E + np.exp(logA) * np.power(x, -alpha)


def fit_scaling(c: np.ndarray, y: np.ndarray):
    x = c / C_SCALE
    E0 = max(float(y.min()) * 0.8, 1e-3)
    p0 = [E0, math.log(max(float(y.max()) - E0, 1e-3)), 0.1]
    r = least_squares(lambda p: _scaling(p, x) - y, p0,
                      bounds=([0.0, -50.0, 1e-4], [float(y.min()), 50.0, 3.0]))
    return r.x


def fit_linear(b: np.ndarray, y: np.ndarray):
    slope, icpt = np.polyfit(b, y, 1)
    return np.array([icpt, slope])


def bootstrap(fn, cols, n: int, seed: int):
    rng = np.random.default_rng(seed)
    m = len(cols[0])
    draws = []
    for _ in range(n):
        idx = rng.integers(0, m, m)
        if len(set(idx.tolist())) < 3:
            continue
        try:
            draws.append(fn(*[c[idx] for c in cols]))
        except Exception:  # a degenerate resample: skip, counted below
            continue
    return np.array(draws)


def refit(verified: list, spec: dict) -> dict:
    est = spec["estimator"]
    sc = [p for p in verified if p.get("compute_flop")]
    bm = [p for p in verified if p.get("aa_intelligence_index") is not None]
    out = {"n_verified": len(verified), "seed": est["seed"], "samples": est["bootstrap_samples"], "scaling": None, "benchmark_map": None}
    if len(sc) >= est["min_verified_points"]:
        c = np.array([p["compute_flop"] for p in sc], float)
        y = np.array([p["bpb"] for p in sc], float)
        point = fit_scaling(c, y)
        draws = bootstrap(fit_scaling, [c, y], est["bootstrap_samples"], est["seed"])
        out["scaling"] = {"n": len(sc), "params": point.tolist(), "param_names": ["E", "logA", "alpha"], "x_scale": C_SCALE,
                          "draws": draws.tolist(), "n_draws": len(draws)}
    if len(bm) >= est["min_verified_points"]:
        b = np.array([p["aa_intelligence_index"] for p in bm], float)
        y = np.array([p["bpb"] for p in bm], float)
        point = fit_linear(b, y)
        draws = bootstrap(fit_linear, [b, y], est["bootstrap_samples"], est["seed"] + 1)
        out["benchmark_map"] = {"n": len(bm), "params": point.tolist(), "param_names": ["intercept", "slope"],
                                "draws": draws.tolist(), "n_draws": len(draws)}
    return out


def predict(fit: dict, model: dict):
    if model.get("compute_flop") and fit.get("scaling"):
        s = fit["scaling"]
        x = model["compute_flop"] / s["x_scale"]
        pt = float(_scaling(np.array(s["params"]), x))
        sims = np.array([_scaling(d, x) for d in np.array(s["draws"])])
        method = "scaling_fit"
    elif model.get("aa_intelligence_index") is not None and fit.get("benchmark_map"):
        bmap = fit["benchmark_map"]
        b = model["aa_intelligence_index"]
        pt = float(bmap["params"][0] + bmap["params"][1] * b)
        d = np.array(bmap["draws"])
        sims = d[:, 0] + d[:, 1] * b
        method = "benchmark_map"
    else:
        return None
    lo, hi = np.percentile(sims, [2.5, 97.5])
    return {"point": round(pt, 4), "ci95": [round(float(lo), 4), round(float(hi), 4)], "method": method}


def run(root: pathlib.Path, mode: str, today: dt.date) -> dict:
    spec = json.loads((root / "ai_method.json").read_text())
    corpus = spec["bpb"]["corpus"]["id"]
    stale_days = spec["bpb"]["stale_after_days"]
    pts = [p for p in load(root / "data/bpb/verified.json", {"points": []})["points"] if p.get("corpus") == corpus]
    for p in pts:
        p["status"] = classify(p, today, stale_days)
    verified = [p for p in pts if p["status"] == "VERIFIED"]
    fit_path = root / "data/bpb/fit.json"
    if mode in spec["estimator"]["refit_modes"]:
        fit = refit(verified, spec)
        fit["fitted"] = today.isoformat()
        fit_path.write_text(json.dumps(fit))
    else:
        fit = load(fit_path, {"scaling": None, "benchmark_map": None, "fitted": None})
    rows = []
    by_model = {p["model"]: p for p in pts}
    targets = load(root / "data/bpb/targets.json", {"models": []})["models"]
    names = list(dict.fromkeys([p["model"] for p in pts] + [t["model"] for t in targets]))
    tmap = {t["model"]: t for t in targets}
    enough = len(verified) >= spec["estimator"]["min_verified_points"]
    for name in names:
        p = by_model.get(name)
        t = tmap.get(name, p or {"model": name})
        row = {"model": name, "lab": (p or t).get("lab")}
        if p and p["status"] == "VERIFIED":
            row.update(status="VERIFIED", point=p["bpb"], ci95=None, source=p["source"], published=p["published"])
        else:
            est = predict(fit, t) if enough else None
            if p:  # STALE
                row.update(status="STALE", old_value=p["bpb"], old_date=p["published"], source=p["source"],
                           point=est["point"] if est else None, ci95=est["ci95"] if est else None,
                           method=est["method"] if est else "insufficient data")
            elif est:
                row.update(status="ESTIMATED", **est)
            else:
                row.update(status="INSUFFICIENT", point=None, ci95=None,
                           method="insufficient data" if not enough else "no compute or benchmark input")
        rows.append(row)
    out = {"updated": today.isoformat(), "mode": mode, "corpus": corpus, "n_verified": len(verified),
           "min_verified_points": spec["estimator"]["min_verified_points"], "fit_date": fit.get("fitted"),
           "insufficient_data": not enough, "rows": rows}
    (root / "data/bpb/estimates.json").write_text(json.dumps(out, indent=1))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", required=True, choices=["DAILY", "WEEKLY", "MONTHLY"])
    ap.add_argument("--today", default=dt.date.today().isoformat())
    ap.add_argument("--root", default=str(pathlib.Path(__file__).resolve().parents[1]))
    a = ap.parse_args(argv)
    out = run(pathlib.Path(a.root), a.mode, dt.date.fromisoformat(a.today))
    print(f"bpb: {out['n_verified']} verified on {out['corpus']}; insufficient_data={out['insufficient_data']}; rows={len(out['rows'])}")


if __name__ == "__main__":
    sys.exit(main())
