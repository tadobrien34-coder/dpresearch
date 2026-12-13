#!/usr/bin/env python3
"""Build data/rankings/<date>.json from the newest raw snapshots + the desk's sourced extras (ai_method.json -> ranking).

Raw inputs (written by Actions):  data/raw/leaderboards/<day>/<source>.json, data/raw/api_prices/<day>/openrouter.json
Desk inputs (written by the AI desk, every field sourced):
  data/desk/models_extra.json {"models": {"<model>": {lab, modality, release_date, training_compute:{flop,source}|null,
                               log_perplexity, recent:{text,link}}}}
  data/desk/labs_extra.json   {"labs": {"<lab>": {reported_users:{value,source,date}|null, specialty, recent:{text,link}}}}
  data/model_aliases.json     {"<alias>": "<canonical model name>"}
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(p, default):
    return json.loads(p.read_text()) if p.exists() else default


def norm(name: str) -> str:
    return re.sub(r"[^a-z0-9.]+", "-", str(name).lower()).strip("-")


def newest(root: pathlib.Path, kind: str, source: str, on_or_before: str):
    base = root / "data/raw" / kind
    if not base.exists():
        return None
    for day in sorted((d.name for d in base.iterdir() if d.is_dir()), reverse=True):
        if day <= on_or_before and (base / day / f"{source}.json").exists():
            return json.loads((base / day / f"{source}.json").read_text())
    return None


def percentile_ranks(vals: dict, transform: str | None) -> dict:
    items = [(k, (math.log(v) if transform == "log" and v > 0 else v)) for k, v in vals.items() if v is not None]
    if not items:
        return {}
    items.sort(key=lambda kv: kv[1])
    n = len(items)
    out, i = {}, 0
    while i < n:  # average rank for ties
        j = i
        while j + 1 < n and items[j + 1][1] == items[i][1]:
            j += 1
        r = ((i + j) / 2) / (n - 1) if n > 1 else 1.0
        for k in range(i, j + 1):
            out[items[k][0]] = r
        i = j + 1
    return out


def arena_basis(cells: dict) -> str | None:
    have = [c for c in cells.values() if c]
    if not have:
        return None
    return "ci" if all(c.get("rating_lower") is not None and c.get("rating_upper") is not None for c in have) else "rating"


def arena_ranks(cells: dict) -> dict:
    """Arena rank as LMArena reports it when the 95% CI is published: 1 + number of models whose lower bound is above this
    model's upper bound (statistical ties share a rank). Without CIs: 1 + number of models with a higher rating."""
    have = {k: c for k, c in cells.items() if c}
    basis = arena_basis(have)
    out = {}
    for k, c in have.items():
        if basis == "ci":
            out[k] = 1 + sum(1 for o in have.values() if o["rating_lower"] > c["rating_upper"])
        else:
            out[k] = 1 + sum(1 for o in have.values() if o["value"] > c["value"])
    return out


def movement(rank, prev):
    if prev is None:
        return "NEW"
    d = prev - rank
    return f"▲{d}" if d > 0 else (f"▼{-d}" if d < 0 else "–")


def build(root: pathlib.Path, day: str) -> dict:
    spec = json.loads((root / "ai_method.json").read_text())["ranking"]
    aliases = {norm(k): v for k, v in load(root / "data/model_aliases.json", {}).items()}
    extra_m = load(root / "data/desk/models_extra.json", {"models": {}})["models"]
    extra_l = load(root / "data/desk/labs_extra.json", {"labs": {}})["labs"]

    models: dict[str, dict] = {}

    def canon(name):
        return aliases.get(norm(name), name)

    # Lab names differ in case between sources ("Anthropic" vs "anthropic"): one display name per case-folded key,
    # preferring a variant that is not all lower-case, then the most frequent.
    _variants: dict = {}
    for _inp, _cfg in spec["inputs"].items():
        _snap = newest(root, "leaderboards", _cfg["source_key"], day)
        for _r in (_snap or {}).get("rows", []):
            if _r.get("lab"):
                _variants.setdefault(str(_r["lab"]).strip().casefold(), {}).setdefault(str(_r["lab"]).strip(), 0)
                _variants[str(_r["lab"]).strip().casefold()][str(_r["lab"]).strip()] += 1
    lab_display = {k: sorted(v, key=lambda s: (s == s.lower(), -v[s], s))[0] for k, v in _variants.items()}

    def canon_lab(x):
        return lab_display.get(str(x).strip().casefold(), x) if x else x

    inputs_meta = {}
    for inp, cfg in spec["inputs"].items():
        snap = newest(root, "leaderboards", cfg["source_key"], day)
        if not snap:
            continue
        inputs_meta[inp] = {"source": snap["url"], "date": snap["fetched"][:10]}
        for r in snap["rows"]:
            if r.get(inp) is None:
                continue
            m = models.setdefault(canon(r["model"]), {"model": canon(r["model"]), "lab": canon_lab(r.get("lab")), "inputs": {},
                                                      "variants": set()})
            m["lab"] = m["lab"] or canon_lab(r.get("lab"))
            m["variants"].add(r["model"])
            old = m["inputs"].get(inp)
            # Effort variants folded by data/model_aliases.json: keep the best-scoring variant and say which one it was.
            sign = 1 if cfg.get("direction", "higher_better") == "higher_better" else -1
            if old is not None and sign * r[inp] <= sign * old["value"]:
                continue
            cell = {"value": r[inp], "source": snap["url"], "date": snap["fetched"][:10]}
            if r["model"] != m["model"]:
                cell["variant"] = r["model"]
            if inp == "arena_elo":
                cell.update({k: r.get(k) for k in ("rating_lower", "rating_upper", "vote_count")})
            m["inputs"][inp] = cell

    prices = newest(root, "api_prices", "openrouter", day)
    price_by = {}
    if prices:
        for r in prices["rows"]:
            price_by[norm(canon(r["model"]))] = r
            price_by.setdefault(norm(r["model_id"].split("/")[-1]), r)

    pct = {inp: percentile_ranks({k: m["inputs"].get(inp, {}).get("value") for k, m in models.items()}, cfg.get("transform"))
           for inp, cfg in spec["inputs"].items()}
    scored = []
    for k, m in models.items():
        have = [inp for inp in spec["inputs"] if k in pct[inp]]
        if len(have) < spec["min_inputs_to_score"]:
            continue
        w = sum(spec["inputs"][i]["weight"] for i in have)
        m["composite_score"] = round(sum(spec["inputs"][i]["weight"] * pct[i][k] for i in have) / w, 4)
        m["low_coverage"] = len(have) < 2
        scored.append(m)
    scored.sort(key=lambda m: (-m["composite_score"], m["model"]))

    prev_path = None
    idx = load(root / "data/rankings/index.json", {"snapshots": []})
    earlier = [s for s in idx["snapshots"] if s < day]
    if earlier:
        prev_path = root / "data/rankings" / f"{max(earlier)}.json"
    prev = load(prev_path, {"models": [], "labs": []}) if prev_path else {"models": [], "labs": []}
    prev_m = {m["model"]: m["rank"] for m in prev["models"]}
    prev_a = {m["model"]: m["arena_rank"] for m in prev["models"] if m.get("arena_rank") is not None}
    arena = arena_ranks({m["model"]: m["inputs"].get("arena_elo") for m in scored})
    prev_l = {x["lab"]: x["rank"] for x in prev["labs"]}

    out_models = []
    for i, m in enumerate(scored, 1):
        ex = extra_m.get(m["model"], {})
        pr = price_by.get(norm(m["model"]))
        cost = ({"in": pr["price_in_usd_per_1m"], "out": pr["price_out_usd_per_1m"], "unit": "USD per 1M tokens",
                 "source": prices["url"], "date": prices["fetched"][:10]} if pr and pr["price_in_usd_per_1m"] is not None
                else "not published")
        out_models.append({
            "rank": i, "prev_rank": prev_m.get(m["model"]), "movement": movement(i, prev_m.get(m["model"])),
            "model": m["model"], "lab": ex.get("lab") or m.get("lab"), "modality": ex.get("modality"),
            "release_date": ex.get("release_date"), "composite_score": m["composite_score"], "low_coverage": m["low_coverage"],
            "arena_rank": arena.get(m["model"]),
            "arena_movement": (None if m["model"] not in arena else movement(arena[m["model"]], prev_a.get(m["model"]))
                               if prev_a else None),
            "variants": len(m["variants"]),
            "inputs": {inp: m["inputs"].get(inp) for inp in spec["inputs"]},
            "log_perplexity": ex.get("log_perplexity"), "cost": cost,
            "training_compute": ex.get("training_compute") or "not disclosed", "recent": ex.get("recent")})

    labs = {}
    for m in out_models:
        if m["lab"] and m["lab"] not in labs:
            labs[m["lab"]] = m  # first = best-ranked = flagship
    out_labs = []
    for i, (lab, fm) in enumerate(sorted(labs.items(), key=lambda kv: kv[1]["rank"]), 1):
        ex = extra_l.get(lab, {})
        out_labs.append({"rank": i, "prev_rank": prev_l.get(lab), "movement": movement(i, prev_l.get(lab)), "lab": lab,
                         "flagship_model": fm["model"], "flagship_model_rank": fm["rank"],
                         "reported_users": ex.get("reported_users") or "not published", "specialty": ex.get("specialty"),
                         "recent": ex.get("recent"), "flagship_log_perplexity": fm.get("log_perplexity")})

    snap = {"date": day, "built": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "method_version": json.loads((root / "ai_method.json").read_text())["version"],
            "inputs_used": inputs_meta, "n_scored": len(out_models), "previous": prev_path.stem if prev_path else None,
            "display_top": spec["display_top"],
            "arena_rank_basis": arena_basis({m["model"]: m["inputs"].get("arena_elo") for m in scored}),
            "aliases_applied": sum(1 for m in out_models if m["variants"] > 1), "models": out_models, "labs": out_labs}
    (root / "data/rankings").mkdir(parents=True, exist_ok=True)
    # Compact JSON: every tab loads this file, so bytes matter more than line diffs (each day is a new file anyway).
    (root / "data/rankings" / f"{day}.json").write_text(json.dumps(snap, ensure_ascii=False, separators=(",", ":")))
    idx["snapshots"] = sorted(set(idx["snapshots"]) | {day})
    (root / "data/rankings/index.json").write_text(json.dumps(idx, indent=1))
    return snap


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args(argv)
    s = build(pathlib.Path(a.root), a.date)
    print(f"rankings {s['date']}: {s['n_scored']} models, {len(s['labs'])} labs, inputs {sorted(s['inputs_used'])}")


if __name__ == "__main__":
    sys.exit(main())
