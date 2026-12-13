#!/usr/bin/env python3
"""Propose data/model_aliases.json entries that fold reasoning-effort variants into one model row.

Leaderboards list one row per effort setting ("Claude Opus 5.5 (High, Default Fallback)", "GPT-6 Luna (Xhigh)") and the
two sources spell them differently, so the same model filled several rank slots and rarely matched across sources.
A qualifier inside the trailing parentheses is dropped only if it is an effort/mode token listed in EFFORT below; any
other qualifier (dates, sizes, "Persistent", "Preview") is kept, so different versions are never merged.

    python scripts/build_aliases.py [--date YYYY-MM-DD] [--write]

Without --write it prints the proposal. Existing entries in data/model_aliases.json are kept (hand review wins).
build_rankings.py then keeps, per input, the best-scoring variant and records which variant that was.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCES = ("lmarena", "artificial_analysis")
EFFORT = re.compile(r"^(minimal|low|medium|high|x-?high|max|non-reasoning|reasoning|non-thinking|default fallback|adaptive"
                    r"|thinking(\s+\d+k)?|\d+k(\s+thinking)?)$", re.I)
PAREN = re.compile(r"^(?P<base>.*\S)\s*\((?P<q>[^()]*)\)\s*$")


def base_name(name: str) -> str:
    """'Claude Opus 4 (Thinking 16K, 20250514)' -> 'Claude Opus 4 (20250514)'; 'GPT-6 Luna (High)' -> 'GPT-6 Luna'."""
    m = PAREN.match(name.strip())
    if not m:
        return name.strip()
    parts = [p.strip() for p in m["q"].split(",") if p.strip()]
    keep = [p for p in parts if not EFFORT.match(p)]
    if len(keep) == len(parts):
        return name.strip()
    return f"{m['base']} ({', '.join(keep)})" if keep else m["base"]


def propose(root: pathlib.Path, day: str) -> dict:
    out = {}
    base = root / "data/raw/leaderboards"
    for src in SOURCES:
        days = sorted(d.name for d in base.iterdir() if d.is_dir() and d.name <= day and (d / f"{src}.json").exists()) if base.exists() else []
        if not days:
            continue
        for r in json.loads((base / days[-1] / f"{src}.json").read_text())["rows"]:
            b = base_name(r["model"])
            if b != r["model"]:
                out[r["model"]] = b
    return dict(sorted(out.items()))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root)
    path = root / "data/model_aliases.json"
    current = json.loads(path.read_text()) if path.exists() else {}
    merged = {**propose(root, a.date), **current}
    new = len(merged) - len(current)
    if a.write:
        path.write_text(json.dumps(dict(sorted(merged.items())), indent=1, ensure_ascii=False) + "\n")
    print(f"aliases: {len(current)} existing, {new} proposed, {len(set(merged.values()))} canonical names"
          + ("" if a.write else " (dry run; --write to save)"))


if __name__ == "__main__":
    sys.exit(main())
