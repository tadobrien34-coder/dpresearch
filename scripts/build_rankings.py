#!/usr/bin/env python3
"""Build data/rankings/<date>.json from the newest raw snapshots + the desk's sourced extras (ai_method.json -> ranking).

Raw inputs (written by Actions):  data/raw/leaderboards/<day>/<source>.json, data/raw/api_prices/<day>/openrouter.json
Desk inputs (written by the AI desk, every field sourced):
  data/desk/models_extra.json {"models": {"<model>": {lab, modality, release_date, training_compute:{flop,source}|null,
                               log_perplexity, recent:{text,link}}}}
  data/desk/labs_extra.json   {"labs": {"<lab>": {reported_users:{value,source,date}|null, specialty, recent:{text,link}}}}
  data/model_aliases.json     {"<alias>": "<canonical model name>"}
  data/lab_aliases.json       {"<lab name in a source>": "<display name>"}
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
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


def movement(rank, prev):
    if prev is None:
        return "NEW"
    d = prev - rank
    return f"▲{d}" if d > 0 else (f"▼{-d}" if d < 0 else "–")


def days_with(root: pathlib.Path, kind: str, source: str) -> list[str]:
    base = root / "data/raw" / kind
    return sorted(d.name for d in base.iterdir() if (d / f"{source}.json").exists()) if base.exists() else []


def aliases_of(root: pathlib.Path) -> tuple[dict, dict]:
    """(model aliases, lab aliases), keyed by normalized name / case-folded lab."""
    return ({norm(k): v for k, v in load(root / "data/model_aliases.json", {}).items()},
            {k.strip().casefold(): v for k, v in load(root / "data/lab_aliases.json", {}).items()})


def alias_digest(root: pathlib.Path) -> str:
    return hashlib.sha256(json.dumps(aliases_of(root), sort_keys=True).encode()).hexdigest()[:12]


def read_inputs(root: pathlib.Path, spec: dict, asof: dict) -> dict:
    """{input: newest snapshot dated on or before asof[input]}; an input with no snapshot is left out."""
    out = {}
    for inp, cfg in spec["inputs"].items():
        snap = newest(root, "leaderboards", cfg["source_key"], asof[inp]) if asof.get(inp) else None
        if snap:
            out[inp] = snap
    return out


def carried_rows(root: pathlib.Path, spec: dict, snaps: dict, canon) -> dict:
    """Last value of each model that left a source in the past `carry_forward_days` days: {input: {model: (row, date, url)}}."""
    span = spec.get("carry_forward_days") or 0
    out = {inp: {} for inp in snaps}
    if not span:
        return out
    for inp, snap in snaps.items():
        now = dt.date.fromisoformat(snap["fetched"][:10])
        here = {canon(r["model"]) for r in snap["rows"] if r.get(inp) is not None}
        key = spec["inputs"][inp]["source_key"]
        for d in reversed(days_with(root, "leaderboards", key)):
            if not 0 < (now - dt.date.fromisoformat(d)).days <= span:
                continue
            old = json.loads((root / "data/raw/leaderboards" / d / f"{key}.json").read_text())
            for r in old["rows"]:
                m = canon(r["model"])
                if r.get(inp) is not None and m not in here and m not in out[inp]:
                    out[inp][m] = (r, d, old["url"])
    return out


def score(spec: dict, snaps: dict, aliases: tuple[dict, dict], carried: dict | None = None) -> list[dict]:
    """Rank every model from in-memory snapshots. Returns rows sorted best first, with composite_score and low_coverage."""
    model_al, lab_al = aliases
    models: dict[str, dict] = {}

    def canon(name):
        return model_al.get(norm(name), name)

    # Lab names differ between sources ("Anthropic"/"anthropic", "zai"/"Z.ai"): reviewed aliases first, then one display
    # name per case-folded key, preferring a variant that is not all lower-case, then the most frequent.
    variants: dict = {}
    for snap in snaps.values():
        for r in snap["rows"]:
            if r.get("lab"):
                x = str(r["lab"]).strip()
                x = lab_al.get(x.casefold(), x)
                variants.setdefault(x.casefold(), {}).setdefault(x, 0)
                variants[x.casefold()][x] += 1
    lab_display = {k: sorted(v, key=lambda s: (s == s.lower(), -v[s], s))[0] for k, v in variants.items()}

    def canon_lab(x):
        if not x:
            return x
        x = lab_al.get(str(x).strip().casefold(), x)
        return lab_display.get(str(x).strip().casefold(), x)

    def put(inp, r, url, date, **flag):
        m = models.setdefault(canon(r["model"]), {"model": canon(r["model"]), "lab": canon_lab(r.get("lab")), "inputs": {}})
        m["lab"] = m["lab"] or canon_lab(r.get("lab"))
        m["inputs"][inp] = {"value": r[inp], "source": url, "date": date, **flag}

    for inp, snap in snaps.items():
        for r in snap["rows"]:
            if r.get(inp) is not None:
                put(inp, r, snap["url"], snap["fetched"][:10])
    for inp, rows in (carried or {}).items():
        for r, date, url in rows.values():
            put(inp, r, url, date, carried=True)

    pct = {inp: percentile_ranks({k: m["inputs"].get(inp, {}).get("value") for k, m in models.items()}, cfg.get("transform"))
           for inp, cfg in spec["inputs"].items()}
    live = [i for i in spec["inputs"] if pct[i]]  # a source with no data at all is dropped, not imputed
    fill = spec.get("missing_input_percentile")  # None: average only what a model has (method 1.0.0)
    scored = []
    for k, m in models.items():
        have = [i for i in live if k in pct[i]]
        if len(have) < spec["min_inputs_to_score"]:
            continue
        use = have if fill is None else live
        w = sum(spec["inputs"][i]["weight"] for i in use)
        m["composite_score"] = round(sum(spec["inputs"][i]["weight"] * pct[i].get(k, fill) for i in use) / w, 4)
        m["low_coverage"] = sum(not m["inputs"][i].get("carried") for i in have) < 2  # measured today, not carried or imputed
        scored.append(m)
    scored.sort(key=lambda m: (-m["composite_score"], m["model"]))
    return scored


def score_asof(root: pathlib.Path, spec: dict, asof: dict, aliases=None) -> tuple[list[dict], dict]:
    al = aliases or aliases_of(root)
    snaps = read_inputs(root, spec, asof)
    return score(spec, snaps, al, carried_rows(root, spec, snaps, lambda n: al[0].get(norm(n), n))), snaps


def scores_only(spec: dict, old: dict, new: dict, aliases: tuple[dict, dict], carried: dict) -> dict:
    """Ranks if yesterday's rows (carried ones included) took today's values but no row entered, left or expired: {model: rank}."""
    canon = lambda n: aliases[0].get(norm(n), n)  # noqa: E731
    mix = {}
    for inp, snap in old.items():
        now = {canon(r["model"]): r[inp] for r in new.get(inp, {"rows": []})["rows"] if r.get(inp) is not None}
        mix[inp] = {**snap, "rows": [{**r, inp: now.get(canon(r["model"]), r.get(inp))} for r in snap["rows"]]}
    return {m["model"]: i for i, m in enumerate(score(spec, mix, aliases, carried), 1)}


def build(root: pathlib.Path, day: str) -> dict:
    method = json.loads((root / "ai_method.json").read_text())
    spec = method["ranking"]
    extra_m = load(root / "data/desk/models_extra.json", {"models": {}})["models"]
    extra_l = load(root / "data/desk/labs_extra.json", {"labs": {}})["labs"]
    aliases, digest = aliases_of(root), alias_digest(root)

    def canon(name):
        return aliases[0].get(norm(name), name)

    scored, snaps = score_asof(root, spec, {i: day for i in spec["inputs"]}, aliases)
    inputs_meta = {i: {"source": s["url"], "date": s["fetched"][:10], "rows": len(s["rows"]),
                       **{k: s[k] for k in ("index_version", "row_drop_flag") if s.get(k) is not None}} for i, s in snaps.items()}

    prices = newest(root, "api_prices", "openrouter", day)
    price_by = {}
    if prices:
        for r in prices["rows"]:
            price_by[norm(canon(r["model"]))] = r
            price_by.setdefault(norm(r["model_id"].split("/")[-1]), r)

    prev_path = None
    idx = load(root / "data/rankings/index.json", {"snapshots": []})
    earlier = [s for s in idx["snapshots"] if s < day]
    if earlier:
        prev_path = root / "data/rankings" / f"{max(earlier)}.json"
    prev = load(prev_path, {"models": [], "labs": []}) if prev_path else {"models": [], "labs": []}
    prev_m = {m["model"]: m["rank"] for m in prev["models"]}
    prev_l = {x["lab"]: x["rank"] for x in prev["labs"]}

    # Movement compares like with like. If the method or the reviewed aliases changed since the previous file, its ranks are
    # recomputed from the same raw snapshots under today's method (the old file is never rewritten). Every rank change is
    # split into `scores` (rows in both snapshots took new values) and `entries` (rows entered or left); the two sum to it.
    basis, parts, values_then = None, {}, {}
    if prev["models"]:
        why = [w for w, hit in ((f"method {prev.get('method_version')} -> {method['version']}", prev.get("method_version") != method["version"]),
                                ("aliases", prev.get("alias_digest") not in (None, digest))) if hit]
        then, old_snaps = score_asof(root, spec, {i: v["date"] for i, v in prev.get("inputs_used", {}).items()}, aliases)
        base = {m["model"]: i for i, m in enumerate(then, 1)}
        basis = "published file"
        if why and base:
            basis = "recomputed: " + ", ".join(why)
            prev_m, prev_l = base, {}
            for m in then:
                lab = extra_m.get(m["model"], {}).get("lab") or m.get("lab")
                if lab:
                    prev_l.setdefault(lab, len(prev_l) + 1)
        if base:
            same = scores_only(spec, old_snaps, snaps, aliases, carried_rows(root, spec, old_snaps, canon))
            values_then = {m["model"]: {i: v["value"] for i, v in m["inputs"].items()} for m in then}
            parts = {m: (prev_m[m] - same[m], same[m]) for m in same if m in prev_m}

    out_models = []
    for i, m in enumerate(scored, 1):
        ex = extra_m.get(m["model"], {})
        pr = price_by.get(norm(m["model"]))
        cost = ({"in": pr["price_in_usd_per_1m"], "out": pr["price_out_usd_per_1m"], "unit": "USD per 1M tokens",
                 "source": prices["url"], "date": prices["fetched"][:10]} if pr and pr["price_in_usd_per_1m"] is not None
                else "not published")
        out_models.append({
            "rank": i, "prev_rank": prev_m.get(m["model"]), "movement": movement(i, prev_m.get(m["model"])),
            "movement_parts": {"scores": parts[m["model"]][0], "entries": parts[m["model"]][1] - i} if m["model"] in parts else None,
            "input_changed": ({x: v["value"] for x, v in m["inputs"].items()} != values_then[m["model"]]) if m["model"] in values_then else None,
            "model": m["model"], "lab": ex.get("lab") or m.get("lab"), "modality": ex.get("modality"),
            "release_date": ex.get("release_date"), "composite_score": m["composite_score"], "low_coverage": m["low_coverage"],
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
            "method_version": method["version"], "alias_digest": digest, "movement_basis": basis,
            "inputs_used": inputs_meta, "n_scored": len(out_models), "previous": prev_path.stem if prev_path else None,
            "display_top": spec["display_top"], "models": out_models, "labs": out_labs}
    (root / "data/rankings").mkdir(parents=True, exist_ok=True)
    (root / "data/rankings" / f"{day}.json").write_text(json.dumps(snap, indent=1, ensure_ascii=False))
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
