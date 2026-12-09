#!/usr/bin/env python3
"""GitHub Action: pull AI leaderboards named in ai_method.json -> data/raw/leaderboards/<date>/<source>.json.

Normalized shape: {source, url, fetched, rows: [{model, lab, <metric>: value}]}. A source with url null is skipped
and recorded as such; nothing is ever typed in by hand."""
from __future__ import annotations

import json
import sys

from fetchlib import ROOT, get_json, now, record_status, secret, write_snapshot


def _first(d: dict, *keys):
    for k in keys:
        cur = d
        for part in k.split("."):
            cur = cur.get(part) if isinstance(cur, dict) else None
        if cur is not None:
            return cur
    return None


def parse_artificial_analysis(raw) -> list[dict]:
    items = raw.get("data", raw) if isinstance(raw, dict) else raw
    rows = []
    for m in items or []:
        if not isinstance(m, dict):
            continue
        idx = _first(m, "evaluations.artificial_analysis_intelligence_index", "artificial_analysis_intelligence_index",
                     "intelligence_index")
        name = _first(m, "name", "model_name", "slug")
        if name is None or idx is None:
            continue
        rows.append({"model": str(name), "lab": _first(m, "model_creator.name", "creator", "organization"),
                     "aa_intelligence_index": float(idx), "release_date": _first(m, "release_date")})
    return rows


def parse_generic(raw, metric: str) -> list[dict]:
    """For sources set later by a WEEKLY run: expects a list of {model, lab, value} or {name, organization, score}."""
    items = raw.get("data", raw) if isinstance(raw, dict) else raw
    rows = []
    for m in items or []:
        name = _first(m, "model", "name")
        val = _first(m, "value", "score", "rating", "elo", "share")
        if name is not None and val is not None:
            rows.append({"model": str(name), "lab": _first(m, "lab", "organization", "provider"), metric: float(val)})
    return rows


PARSERS = {
    "artificial_analysis": parse_artificial_analysis,
    "lmarena": lambda raw: parse_generic(raw, "arena_elo"),
    "openrouter_rankings": lambda raw: parse_generic(raw, "openrouter_token_share"),
}


def main() -> int:
    spec = json.loads((ROOT / "ai_method.json").read_text())
    ok_any = False
    for name, parse in PARSERS.items():
        src = spec["sources"].get(name, {})
        if not src.get("url"):
            record_status(f"leaderboards/{name}", False, "skipped: no URL in ai_method.json (not published / not confirmed)")
            continue
        headers = {}
        if src.get("auth"):
            key = secret(src["auth"]["secret"])
            if not key:
                record_status(f"leaderboards/{name}", False, f"missing secret {src['auth']['secret']}")
                continue
            headers[src["auth"]["header"]] = key
        try:
            raw = get_json(src["url"], headers)
            rows = parse(raw)
            if not rows:
                raise RuntimeError("parsed 0 rows (schema changed?)")
            write_snapshot("leaderboards", name, {"source": name, "url": src["url"], "fetched": now(), "rows": rows})
            record_status(f"leaderboards/{name}", True, f"{len(rows)} rows")
            ok_any = True
        except Exception as e:
            record_status(f"leaderboards/{name}", False, str(e))
    print(json.dumps(json.loads((ROOT / "data/raw/_status.json").read_text()), indent=1))
    # Never fail the job on a source miss: misses are recorded in _status.json and read by the lead's quality gate.
    print("at least one source ok" if ok_any else "no source returned data")
    return 0


if __name__ == "__main__":
    sys.exit(main())
