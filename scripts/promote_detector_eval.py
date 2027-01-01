#!/usr/bin/env python3
"""Promote raw detector runs into data/detector_eval.json (MONTHLY runs only, dpresearch rule 3).

Every number is computed from the run's rows by scripts/eval_detector.py, so nothing is typed by hand. The newest run that
scored a modality supplies its displayed metrics; every run stays in `history`. Whether a modality "carries a usable signal"
follows the rule written in data/detector_testset/manifest.json before the run (eval_detector.usable_signal).
Usage: python scripts/promote_detector_eval.py --date YYYY-MM-DD data/raw/detector_eval/<day>/run.json [more runs, oldest first]
       --drop ID=REASON removes an item for a wrong label, licence or a visible real person (never for its score); it is logged."""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

import eval_detector as ed

ROOT = pathlib.Path(__file__).resolve().parents[1]


def sentence(mod: str, m: dict, usable: bool) -> str:
    ci = m["primary_auroc_ci95"]
    base = f"{mod} AUROC {m['primary_auroc']:.2f} (95% interval {ci[0]:.2f} to {ci[1]:.2f}), {m['n_ai']} AI and {m['n_human']} human items"
    return base + ("; usable signal by the written rule." if usable else "; no usable signal by the written rule, so every result is shown as Uncertain.")


def promote(ev: dict, runs: list[tuple[str, dict]], date: str, drops: dict[str, str], reasons: dict[str, str]) -> dict:
    """runs: [(path, run.json content)], oldest first. Returns the updated detector_eval content."""
    done = {h["run"] for h in ev["history"] if h.get("run")}
    for path, run in runs:
        day = pathlib.Path(path).parent.name
        rows = [r for r in run["rows"] if r["id"] not in drops]
        gone = {r["id"]: drops[r["id"]] for r in run["rows"] if r["id"] in drops}
        ref = f"manifest v{run.get('manifest_version', 1)} + items fetched at run time"
        lines = []
        for mod, s in ed.summarize(rows, day, ref).items():
            if s["status"] != "measured" or s["metrics"]["auroc"] is None:
                if ev["modalities"][mod]["status"] != "evaluated":
                    ev["modalities"][mod]["why"] = reasons.get(mod) or s.get("error") or f"No {mod} has been scored yet."
                continue
            entry = {"status": "evaluated", "usable_signal": s["usable_signal"], "metrics": s["metrics"], "secondary": s["secondary"],
                     "calibration": s["calibration"], "test_set": ref, "run": path, "run_url": run["url"]}
            ev["modalities"][mod] = entry
            if path not in done:
                ev["history"].append({"date": day, "modality": mod, "run": path, "run_url": run["url"], "test_set": ref, "usable_signal": s["usable_signal"],
                                      "models": run["models"], **{k: s["metrics"][k] for k in ("accuracy", "false_positive_rate", "true_positive_rate", "primary_auroc",
                                                                       "primary_auroc_ci95", "auroc", "auroc_ci95", "n_ai", "n_human", "n_failed")}})
            lines.append(sentence(mod, s["metrics"], s["usable_signal"]))
        if path not in done:
            major, minor, _ = ev["version"].split(".")
            ev["version"] = f"{major}.{int(minor) + 1}.0"
            dropped = f" Dropped before use: {gone}." if gone else ""
            ev["change_log"].append({"date": date, "change": f"Promoted the {day} run: " + (" ".join(lines) or "nothing could be scored.") + dropped})
    ev["updated"] = date
    return ev


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--date", required=True)
    ap.add_argument("--drop", action="append", default=[], metavar="ID=REASON")
    a = ap.parse_args(argv)
    path = ROOT / "data/detector_eval.json"
    man = json.loads((ROOT / "data/detector_testset/manifest.json").read_text())
    runs = [(r, json.loads((ROOT / r).read_text())) for r in a.runs]
    ids = {x["id"] for _, run in runs for x in run["rows"]}
    drops = dict(d.split("=", 1) for d in a.drop)
    if set(drops) - ids:
        sys.exit(f"--drop names unknown items: {sorted(set(drops) - ids)}")
    ev = promote(json.loads(path.read_text()), runs, a.date, drops, man.get("not_evaluated", {}))
    path.write_text(json.dumps(ev, indent=1, ensure_ascii=False) + "\n")
    print("\n".join(c["change"] for c in ev["change_log"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
