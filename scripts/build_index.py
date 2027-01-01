#!/usr/bin/env python3
"""Index papers/ into data/papers_index.json for the Research reports tab, and the newest ranking's top rows into
data/latest_top.json (a few KB, so the Overview need not load the full 0.4 MB snapshot). Run after build_rankings.py.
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


def latest_top(root=ROOT, out="data/latest_top.json"):
    """Top 10 and the 8 biggest movers of the newest snapshot, copied field for field."""
    idx = root / "data/rankings/index.json"
    days = json.loads(idx.read_text())["snapshots"] if idx.exists() else []
    if not days:
        return None
    snap = json.loads((root / f"data/rankings/{days[-1]}.json").read_text(encoding="utf-8"))
    keep = lambda m: {k: m.get(k) for k in ("rank", "prev_rank", "movement", "model", "lab", "low_coverage", "movement_parts")}
    moved = sorted((m for m in snap["models"] if m["prev_rank"] is not None and m["prev_rank"] != m["rank"]), key=lambda m: -abs(m["prev_rank"] - m["rank"]))
    top = {"snapshot": days[-1], **{k: snap.get(k) for k in ("date", "built", "method_version", "movement_basis", "previous", "n_scored")},
           "models": [keep(m) for m in snap["models"][:10]], "movers": [keep(m) for m in moved[:8]]}
    (root / out).write_text(json.dumps(top, indent=1, ensure_ascii=False))
    return top


if __name__ == "__main__":
    print(f"{len(build())} papers indexed")
    top = latest_top()
    print(f"latest_top.json: snapshot {top['snapshot']}" if top else "no ranking snapshot yet")
    sys.exit(0)
