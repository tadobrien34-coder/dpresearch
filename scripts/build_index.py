#!/usr/bin/env python3
"""Index papers/ into data/papers_index.json for the Research reports tab.
Naming: papers/<date>.md (DAILY), papers/<date>-weekly.md, papers/<date>-monthly.md."""
import datetime as dt, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]


def build(root=ROOT, subdir="papers", out="data/papers_index.json"):
    rows = []
    for p in sorted((root / subdir).rglob("*.md"), reverse=True):
        m = re.match(r"(\d{4}-\d{2}-\d{2})(?:-(weekly|monthly))?$", p.stem)
        if not m:
            continue
        text = p.read_text(encoding="utf-8")
        title = next((l[2:].strip() for l in text.splitlines() if l.startswith("# ")), p.stem)
        rows.append({"date": m.group(1), "tier": (m.group(2) or "daily").upper(), "title": title,
                     "path": p.relative_to(root).as_posix(), "words": len(re.findall(r"\w+", text)),
                     "incomplete": "INCOMPLETE" in text[:600].upper()})
    (root / out).write_text(json.dumps({"updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "papers": rows}, indent=1))
    return rows


if __name__ == "__main__":
    print(f"{len(build())} papers indexed")
    sys.exit(0)
