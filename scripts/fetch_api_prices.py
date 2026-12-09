#!/usr/bin/env python3
"""GitHub Action: API prices per model from OpenRouter's public model list -> data/raw/api_prices/<date>/openrouter.json.

OpenRouter quotes USD per token as strings; we store USD per 1M tokens. A price of "0" is kept as 0 (free tier) and a
missing field stays null ("not published")."""
from __future__ import annotations

import json
import sys

from fetchlib import ROOT, get_json, now, record_status, write_snapshot


def per_million(v):
    if v in (None, "", "-1"):
        return None
    try:
        return round(float(v) * 1_000_000, 6)
    except (TypeError, ValueError):
        return None


def parse(raw) -> list[dict]:
    rows = []
    for m in raw.get("data", []):
        mid = m.get("id")
        if not mid:
            continue
        pr = m.get("pricing") or {}
        rows.append({"model_id": mid, "model": m.get("name") or mid, "lab": mid.split("/")[0],
                     "price_in_usd_per_1m": per_million(pr.get("prompt")),
                     "price_out_usd_per_1m": per_million(pr.get("completion")),
                     "context_length": m.get("context_length"), "created": m.get("created")})
    return rows


def main() -> int:
    spec = json.loads((ROOT / "ai_method.json").read_text())["sources"]["openrouter_models"]
    try:
        rows = parse(get_json(spec["url"]))
        if not rows:
            raise RuntimeError("0 models parsed")
        write_snapshot("api_prices", "openrouter", {"source": "openrouter_models", "url": spec["url"], "fetched": now(), "rows": rows})
        record_status("api_prices/openrouter", True, f"{len(rows)} models")
        print(f"{len(rows)} models")
    except Exception as e:
        record_status("api_prices/openrouter", False, str(e))
        print("failed:", e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
