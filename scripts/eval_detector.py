#!/usr/bin/env python3
"""Monthly detector accuracy run (GitHub Action detector_eval.yml; the cloud sandbox cannot reach the model CDN).

Drives the real in-browser detector (pages/detector/) in headless Chromium on every item of
data/detector_testset/manifest.json plus human samples fetched at run time, reads the raw classifier score the page
exposes (data-score on the result card), and writes data/raw/detector_eval/<date>/run.json with per-item scores and,
per modality, metrics + calibration bins in the shape data/detector_eval.json uses.

It never edits data/detector_eval.json: the MONTHLY research run promotes a result there and logs it in change_log
(dpresearch rule 3). Metrics: accuracy and false-positive rate at a 0.5 threshold on the raw score, AUROC
(Mann-Whitney) with a seeded 1,000-sample bootstrap 95% CI, and 10 equal-width calibration bins.
Usage: python scripts/eval_detector.py [--limit N] [--out DIR] [--no-human]"""
from __future__ import annotations

import argparse
import datetime as dt
import functools
import http.server
import json
import os
import pathlib
import random
import socketserver
import sys
import tempfile
import threading
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]
ARXIV = "https://export.arxiv.org/api/query"
CONSOLE: list[str] = []  # browser console errors/warnings, saved in run.json for diagnosis


def auroc(pos: list[float], neg: list[float]) -> float | None:
    if not pos or not neg:
        return None
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def auroc_ci(pos, neg, b=1000, seed=20261214):
    if not pos or not neg:
        return None
    rng, vals = random.Random(seed), []
    for _ in range(b):
        vals.append(auroc([rng.choice(pos) for _ in pos], [rng.choice(neg) for _ in neg]))
    vals.sort()
    return [round(vals[int(0.025 * b)], 4), round(vals[int(0.975 * b) - 1], 4)]


def bins(scored, k=10):
    out = []
    for i in range(k):
        lo, hi = i / k, (i + 1) / k
        inb = [r for r in scored if lo <= r["score"] < hi or (i == k - 1 and r["score"] == 1)]
        out.append({"lo": round(lo, 2), "hi": round(hi, 2), "n": len(inb), "n_ai": sum(r["label"] == "ai" for r in inb)})
    return out


def summarize(rows, test_date, manifest_ref):
    summary = {}
    for mod in ("text", "image", "video"):
        mine = [r for r in rows if r["modality"] == mod]
        scored = [r for r in mine if r.get("score") is not None]
        if not mine:
            summary[mod] = {"status": "no_test_set", "metrics": None, "calibration": None, "test_set": None}
            continue
        if not scored:
            summary[mod] = {"status": "failed", "metrics": None, "calibration": None, "test_set": None,
                            "error": next((r.get("error") for r in mine if r.get("error")), "no scores")}
            continue
        pos = [r["score"] for r in scored if r["label"] == "ai"]
        neg = [r["score"] for r in scored if r["label"] == "human"]
        correct = sum((r["score"] >= 0.5) == (r["label"] == "ai") for r in scored)
        fp = sum(r["score"] >= 0.5 for r in scored if r["label"] == "human")
        a = auroc(pos, neg)
        summary[mod] = {
            "status": "measured",
            "metrics": {"accuracy": round(correct / len(scored), 4),
                        "false_positive_rate": round(fp / len(neg), 4) if neg else None,
                        "auroc": round(a, 4) if a is not None else None, "auroc_ci95": auroc_ci(pos, neg),
                        "threshold": 0.5, "test_date": test_date, "n_ai": len(pos), "n_human": len(neg),
                        "n_failed": len(mine) - len(scored)},
            "calibration": {"method": "10 equal-width bins of the raw classifier score; P(AI | bin) = n_ai / n", "bins": bins(scored)},
            "test_set": manifest_ref,
        }
    return summary


def arxiv_human(src, fetch=None):
    """Pre-LLM abstracts from the arXiv API (CC0 metadata). Returns items with text; only id/link are stored."""
    import requests
    q = f"({src['query']}) AND submittedDate:[{src['date_from']} TO {src['date_to']}]"
    params = {"search_query": q, "start": random.Random(src["seed"]).randint(0, 2000), "max_results": src["n"] * 2,
              "sortBy": "submittedDate", "sortOrder": "ascending"}
    xml = fetch(params) if fetch else requests.get(ARXIV, params=params, timeout=60, headers={"User-Agent": "dpresearch-detector-eval"}).text
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out = []
    for e in ET.fromstring(xml).findall("a:entry", ns):
        text = " ".join((e.findtext("a:summary", "", ns) or "").split())
        if len(text.split()) >= 60:
            link = e.findtext("a:id", "", ns)
            out.append({"id": "human-" + link.rsplit("/", 1)[-1], "modality": "text", "label": "human", "source": src["id"],
                        "link": link, "text": text})
        if len(out) >= src["n"]:
            break
    return out


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/"


def wait_text(page, sel, ok, timeout_ms):
    """Poll from Python: the page's CSP forbids the string eval that wait_for_function uses."""
    import time
    end = time.monotonic() + timeout_ms / 1000
    while time.monotonic() < end:
        if ok(page.text_content(sel) or ""):
            return
        page.wait_for_timeout(500)
    raise TimeoutError(f"{sel} not ready after {timeout_ms} ms")


def run_items(items, base, tmp, timeout_ms=300_000):
    import requests
    from playwright.sync_api import sync_playwright
    rows = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page()
        page.on("console", lambda m: CONSOLE.append(f"{m.type}: {m.text}"[:400]) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: CONSOLE.append(f"pageerror: {e}"[:400]))
        page.goto(base + "pages/detector/")
        wait_text(page, "#upd", lambda t: len(t) > 0, 60_000)
        for it in items:
            row = {k: it.get(k) for k in ("id", "modality", "label", "generator", "source", "link", "url") if it.get(k)}
            try:
                page.check(f"input[name=kind][value={it['modality']}]")
                page.evaluate("document.querySelector('#out').innerHTML=''; document.querySelector('#status').textContent=''")
                if it["modality"] == "text":
                    page.fill("#text", it["text"])
                else:
                    f = pathlib.Path(tmp) / (it["id"] + pathlib.Path(it["url"]).suffix)
                    f.write_bytes(requests.get(it["url"], timeout=120).content)
                    page.set_input_files("#file", str(f))
                page.click("#form button[type=submit], #form input[type=submit]")
                wait_text(page, "#status", lambda t: t.startswith(("Done", "Error")), timeout_ms)
                card = page.query_selector("#out .det-out")
                if card is None:
                    row["error"] = page.text_content("#status")[:160]
                else:
                    s = card.get_attribute("data-score")
                    row["score"] = float(s) if s else None
                    for k, a in (("perplexity", "data-ppl"), ("burstiness", "data-burst")):
                        v = card.get_attribute(a)
                        row[k] = float(v) if v else None
                    if card.get_attribute("data-error"):
                        row["error"] = card.get_attribute("data-error")[:160]
            except Exception as e:  # one bad item must not sink the run
                row["error"] = str(e)[:160]
            rows.append(row)
            print(row.get("id"), row.get("score"), row.get("error", ""), flush=True)
        b.close()
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="score only the first N items (smoke test)")
    ap.add_argument("--out", default=str(ROOT / "data/raw/detector_eval"))
    ap.add_argument("--no-human", action="store_true", help="skip fetching human samples")
    a = ap.parse_args(argv)
    man = json.loads((ROOT / "data/detector_testset/manifest.json").read_text())
    items = list(man["items"])
    fetch_notes = []
    if not a.no_human:
        for src in man.get("human_sources", []):
            try:
                got = arxiv_human(src)
                items += got
                fetch_notes.append(f"{src['id']}: {len(got)} items")
            except Exception as e:
                fetch_notes.append(f"{src['id']}: failed ({str(e)[:100]})")
    if a.limit:
        items = items[:a.limit]
    srv, base = serve()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            rows = run_items(items, base, tmp)
    finally:
        srv.shutdown()
    today = dt.date.today().isoformat()
    run_url = (f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
               if os.environ.get("GITHUB_RUN_ID") else "https://github.com/tadobrien34-coder/dpresearch/blob/main/scripts/eval_detector.py")
    ev = json.loads((ROOT / "data/detector_eval.json").read_text())
    out = {"source": "detector_eval_run", "url": run_url, "fetched": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "models": ev["models"], "manifest": "data/detector_testset/manifest.json", "human_fetch": fetch_notes,
           "limit": a.limit or None,
           "note": "Raw scores from the in-browser detector. Promote to data/detector_eval.json only in a MONTHLY run, with a change_log line.",
           "console": list(dict.fromkeys(CONSOLE))[:40],
           "summary": summarize(rows, today, f"manifest v{man['version']} + fetched human items"),
           "rows": [{k: v for k, v in r.items() if k != "text"} for r in rows]}
    d = pathlib.Path(a.out) / today
    d.mkdir(parents=True, exist_ok=True)
    (d / "run.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out["summary"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
