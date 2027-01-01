#!/usr/bin/env python3
"""Monthly detector accuracy run (GitHub Action detector_eval.yml; the cloud sandbox cannot reach the model CDN).

Drives the real in-browser detector (pages/detector/) in headless Chromium on every item of
data/detector_testset/manifest.json plus human samples fetched at run time, reads the raw classifier score the page
exposes (data-score on the result card), and writes data/raw/detector_eval/<date>/run.json with per-item scores and,
per modality, metrics + calibration bins in the shape data/detector_eval.json uses.

It never edits data/detector_eval.json: the MONTHLY research run promotes a result there and logs it in change_log
(dpresearch rule 3). Metrics: accuracy and false-positive rate at a 0.5 threshold on the raw score, AUROC
(Mann-Whitney) with a seeded 1,000-sample bootstrap 95% CI, and 10 equal-width calibration bins. Text is compared within
genre (stratified AUROC), so a genre difference between the AI and human sides cannot pass for detection.
The rule for what counts as a usable signal is written in the manifest (evaluation_rule) before the run.
Usage: python scripts/eval_detector.py [--limit N] [--out DIR] [--no-human] [--max-minutes M]"""
from __future__ import annotations

import argparse
import datetime as dt
import functools
import http.server
import json
import os
import pathlib
import random
import re
import socketserver
import sys
import tempfile
import threading
import time
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]
ARXIV = "https://export.arxiv.org/api/query"
COMMONS = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "detector-eval/2.0 (monthly accuracy check; python-requests)"}
PERSON = re.compile(r"\b(people|person|persons|man|men|woman|women|girls?|boys?|child|children|portraits?|selfie|crowd|tourists?|"
                    r"president|minister|king|queen|actors?|actress|singers?|politicians?|players?|soldiers?|self-portrait|"
                    r"monks?|farmers?|pilgrims?|hikers?|climbers?|cyclists?|fisher(?:man|men))\b", re.I)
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


def strat_auroc(groups):
    """Pooled over strata: wins / pairs, where AI and human items are only ever compared within one stratum."""
    wins = pairs = 0.0
    for pos, neg in groups:
        if pos and neg:
            wins += auroc(pos, neg) * len(pos) * len(neg)
            pairs += len(pos) * len(neg)
    return wins / pairs if pairs else None


def strat_auroc_ci(groups, b=1000, seed=20270101):
    groups = [(p, n) for p, n in groups if p and n]
    if not groups:
        return None
    if len(groups) == 1:  # one genre: the plain interval, so the same number is never shown two ways
        return auroc_ci(*groups[0], b=b)
    rng, vals = random.Random(seed), []
    for _ in range(b):
        vals.append(strat_auroc([([rng.choice(p) for _ in p], [rng.choice(n) for _ in n]) for p, n in groups]))
    vals.sort()
    return [round(vals[int(0.025 * b)], 4), round(vals[int(0.975 * b) - 1], 4)]


def wilson(k, n, z=1.96):
    if not n:
        return None
    p, d = k / n, 1 + z * z / n
    c, h = p + z * z / (2 * n), z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5
    return [round(max(0.0, (c - h) / d), 4), round(min(1.0, (c + h) / d), 4)]


def breakdown(scored):
    """Secondary numbers, never used for the verdict: per genre, per generator, non-native English, perplexity."""
    g_of = lambda r: r.get("genre") or "all"
    pick = lambda key, lab, g=None: [r[key] for r in scored if r["label"] == lab and r.get(key) is not None and (g is None or g_of(r) == g)]
    genres = sorted({g_of(r) for r in scored})
    groups = [(pick("score", "ai", g), pick("score", "human", g)) for g in genres]
    strat = strat_auroc(groups)
    out = {"stratified_auroc": None if strat is None else round(strat, 4), "stratified_auroc_ci95": strat_auroc_ci(groups), "by_genre": {}}
    for g, (pos, neg) in zip(genres, groups):
        a = auroc(pos, neg)
        out["by_genre"][g] = {"n_ai": len(pos), "n_human": len(neg), "auroc": None if a is None else round(a, 4), "auroc_ci95": auroc_ci(pos, neg)}
    out["by_generator"] = {}
    for gen in sorted({r.get("generator") for r in scored if r["label"] == "ai" and r.get("generator")}):
        v = [r["score"] for r in scored if r.get("generator") == gen]
        k = sum(x >= 0.5 for x in v)
        out["by_generator"][gen] = {"n": len(v), "flagged": k, "flagged_ci95": wilson(k, len(v))}
    for tag in ("yes", "proxy"):
        v = [r["score"] for r in scored if r["label"] == "human" and r.get("non_native") == tag]
        if v:
            k = sum(x >= 0.5 for x in v)
            out["non_native_" + tag] = {"n": len(v), "false_positives": k, "false_positive_rate": round(k / len(v), 4), "ci95": wilson(k, len(v))}
    ppl = [([-x for x in pick("perplexity", "ai", g)], [-x for x in pick("perplexity", "human", g)]) for g in genres]
    a = strat_auroc(ppl)
    if a is not None:
        out["low_perplexity_auroc"] = {"stratified_auroc": round(a, 4), "ci95": strat_auroc_ci(ppl), "n_ai": sum(len(p) for p, _ in ppl), "n_human": sum(len(n) for _, n in ppl)}
    return out


def usable_signal(metrics):
    """The manifest's evaluation_rule: at least 30 per side and the interval of the primary AUROC wholly above 0.5."""
    ci = metrics.get("primary_auroc_ci95")
    return bool(metrics["n_ai"] >= 30 and metrics["n_human"] >= 30 and ci and ci[0] > 0.5)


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
        extra = breakdown(scored)
        summary[mod] = {
            "status": "measured",
            "metrics": {"accuracy": round(correct / len(scored), 4),
                        "false_positive_rate": round(fp / len(neg), 4) if neg else None,
                        "auroc": round(a, 4) if a is not None else None, "auroc_ci95": auroc_ci(pos, neg),
                        "threshold": 0.5, "test_date": test_date, "n_ai": len(pos), "n_human": len(neg),
                        "accuracy_ci95": wilson(correct, len(scored)), "false_positive_rate_ci95": wilson(fp, len(neg)),
                        "true_positive_rate": round(sum(x >= 0.5 for x in pos) / len(pos), 4) if pos else None,
                        "true_positive_rate_ci95": wilson(sum(x >= 0.5 for x in pos), len(pos)),
                        "primary": "stratified_auroc", "primary_auroc": extra["stratified_auroc"],
                        "primary_auroc_ci95": extra["stratified_auroc_ci95"], "n_failed": len(mine) - len(scored)},
            "secondary": extra,
            "calibration": {"method": "10 equal-width bins of the raw classifier score; P(AI | bin) = n_ai / n", "bins": bins(scored)},
            "test_set": manifest_ref,
        }
        summary[mod]["usable_signal"] = usable_signal(summary[mod]["metrics"])
    return summary


def arxiv_human(src, fetch=None):
    """Pre-LLM abstracts from the arXiv API (CC0 metadata). Returns items with text; only id/link are stored."""
    import requests
    q = f"({src['query']}) AND submittedDate:[{src['date_from']} TO {src['date_to']}]"
    params = {"search_query": q, "start": random.Random(src["seed"]).randint(0, 2000), "max_results": src["n"] * 2,
              "sortBy": "submittedDate", "sortOrder": "ascending"}
    xml = fetch(params) if fetch else requests.get(ARXIV, params=params, timeout=60, headers=UA).text
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out = []
    for e in ET.fromstring(xml).findall("a:entry", ns):
        text = " ".join((e.findtext("a:summary", "", ns) or "").split())
        if len(text.split()) >= 60:
            link = e.findtext("a:id", "", ns)
            out.append({"id": "human-" + link.rsplit("/", 1)[-1], "modality": "text", "label": "human", "source": src["id"],
                        "link": link, "text": text, "genre": src.get("genre")})
        if len(out) >= src["n"]:
            break
    return out


def trim(text, max_words=150, min_words=60):
    """Whole sentences up to max_words (same cut for AI and human); None if fewer than min_words remain."""
    out, n = [], 0
    for s in re.split(r"(?<=[.!?])\s+", " ".join(str(text).split())):
        k = len(s.split())
        if n + k > max_words:
            break
        out.append(s)
        n += k
    return " ".join(out) if n >= min_words else None


def get_first(urls, get=None):
    import requests
    err = None
    for u in urls:
        try:
            r = (get or requests.get)(u, timeout=120, headers=UA)
            r.raise_for_status()
            return r.content.decode("utf-8"), u
        except Exception as e:
            err = e
    raise RuntimeError(f"no source url worked: {str(err)[:120]}")


def dataset_items(src, get=None):
    """Rows of an openly licensed dataset file: JSON lines with a text field, or a JSON list of {document}."""
    body, used = get_first(src["urls"], get)
    rows = json.loads(body) if src["kind"] == "json_documents" else [json.loads(x) for x in body.splitlines() if x.strip()]
    order = list(range(len(rows)))
    random.Random(src["seed"]).shuffle(order)
    out = []
    for i in order:
        r = rows[i]
        text = trim(r.get("text") or r.get("document") or "")
        genre = r.get(src["genre_field"]) if src.get("genre_field") else src["genre"]
        if text is None or (src.get("genres") and genre not in src["genres"]):
            continue
        if r.get("label") is not None and str(r["label"]).lower() not in ((src["label"],) + (("1",) if src["label"] == "ai" else ("0",))):
            raise ValueError(f"row {i} is labelled {r['label']!r}, expected {src['label']}")
        it = {"id": f"{src['id']}-{r.get('id', i)}", "modality": "text", "label": src["label"], "genre": genre, "source": src["id"],
              "link": src["link"], "text": text}
        if src.get("generator_field"):
            it["generator"] = r.get(src["generator_field"])
        if src.get("non_native"):
            it["non_native"] = src["non_native"]
        out.append(it)
        if len(out) >= src["n"]:
            break
    return out, used


def commons_query(params, get=None):
    import requests
    r = (get or requests.get)(COMMONS, params={"action": "query", "format": "json", "formatversion": 2, **params}, timeout=60, headers=UA)
    r.raise_for_status()
    return r.json()


def commons_check(page, src):
    """(item, None) if the Commons file page passes every gate, else (None, reason). The gates never see a score."""
    info = (page.get("imageinfo") or [None])[0]
    if page.get("missing") or not info:
        return None, "missing"
    meta = {k: re.sub(r"<[^>]+>", " ", str(v.get("value", ""))) for k, v in info.get("extmetadata", {}).items()}
    lic = meta.get("LicenseShortName", "")
    if not any(lic == a or lic.startswith(a + " ") for a in src["license_allow"]) or re.search(r"\bN[CD]\b", lic):
        return None, f"licence {lic or 'not stated'}"
    cats = meta.get("Categories", "") + "|" + "|".join(c["title"] for c in page.get("categories", []))
    title = page["title"].removeprefix("File:")
    hit = PERSON.search(" ".join([title, meta.get("ImageDescription", "")[:600], cats]).replace("_", " "))
    if hit:
        return None, f"possible person ({hit.group(0)})"
    if src.get("require_category") and not re.search(src["require_category"], cats, re.I):
        return None, "no AI-generated category"
    if src["label"] == "human" and re.search(r"AI[- ]generated|generated by|Midjourney|Stable Diffusion|DALL", cats, re.I):
        return None, "AI category on the human side"
    year = re.search(r"\b(18|19|20)\d\d\b", meta.get("DateTimeOriginal", ""))
    if src.get("taken_before") and (not year or int(year.group(0)) >= src["taken_before"]):
        return None, f"capture year {year.group(0) if year else 'not stated'}"
    if not info.get("thumburl"):
        return None, "no thumbnail"
    return {"id": f"{src['id']}-{page['pageid']}", "modality": "image", "label": src["label"], "generator": src.get("generator"), "source": src["id"],
            "link": info.get("descriptionurl"), "title": title, "license": lic, "captured": year.group(0) if year else None, "url": info["thumburl"]}, None


def commons_items(src, get=None):
    titles = ["File:" + t for t in src.get("titles", [])]
    if src["kind"] == "commons_categories":
        per = []
        for c in src["categories"]:
            d = commons_query({"list": "categorymembers", "cmtitle": c, "cmtype": "file", "cmlimit": 500}, get)
            t = [m["title"] for m in d["query"]["categorymembers"]]
            random.Random(src["seed"]).shuffle(t)
            per.append(t)
        titles = list(dict.fromkeys(t for tup in zip(*[p + [None] * (500 - len(p)) for p in per]) for t in tup if t))[:400]
    out, drops = [], []
    for i in range(0, len(titles), 25):
        d = commons_query({"titles": "|".join(titles[i:i + 25]), "prop": "imageinfo|categories", "cllimit": "max", "iiprop": "url|extmetadata",
                           "iiurlwidth": 960}, get)
        pages = {p["title"]: p for p in d["query"]["pages"]}
        for t in sorted(pages):
            it, why = commons_check(pages[t], src)
            if it:
                out.append(it)
            else:
                drops.append(f"{t.removeprefix('File:')}: {why}")
        if len(out) >= src["n"]:
            break
    return out[:src["n"]], drops


def as_jpeg(content):
    """Same format for both sides, so the file type cannot give the answer away."""
    import io
    from PIL import Image
    im = Image.open(io.BytesIO(content)).convert("RGB")
    im.thumbnail((960, 960))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def collect(man):
    """All items of the manifest plus everything its fetch_sources yield; notes say what each source gave and dropped."""
    items, notes, drops = [], [], {}
    for it in man["items"]:
        t = trim(it["text"]) if it["modality"] == "text" else None
        if it["modality"] != "text" or t:
            items.append({**it, **({"text": t} if t else {})})
    for src in man.get("fetch_sources", []):
        try:
            if src["kind"] == "arxiv_api":
                got, used = [{**g, "text": trim(g["text"])} for g in arxiv_human(src)], ARXIV
                got = [g for g in got if g["text"]]
            elif src["kind"].startswith("commons"):
                got, d = commons_items(src)
                drops[src["id"]], used = d, COMMONS
            else:
                got, used = dataset_items(src)
            items += got
            notes.append(f"{src['id']}: {len(got)} items from {used}")
        except Exception as e:
            notes.append(f"{src['id']}: failed ({str(e)[:160]})")
    return items, notes, drops


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/"


def wait_text(page, sel, ok, timeout_ms):
    """Poll from Python: the page's CSP forbids the string eval that wait_for_function uses."""
    end = time.monotonic() + timeout_ms / 1000
    while time.monotonic() < end:
        if ok(page.text_content(sel) or ""):
            return
        page.wait_for_timeout(500)
    raise TimeoutError(f"{sel} not ready after {timeout_ms} ms")


def run_items(items, base, tmp, timeout_ms=300_000, max_minutes=50, reload_every=40):
    import requests
    from playwright.sync_api import sync_playwright
    rows, start = [], time.monotonic()
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page()
        page.on("console", lambda m: CONSOLE.append(f"{m.type}: {m.text}"[:400]) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: CONSOLE.append(f"pageerror: {e}"[:400]))
        for n, it in enumerate(items):
            row = {k: it.get(k) for k in ("id", "modality", "label", "genre", "generator", "source", "link", "title", "license", "captured", "non_native", "url") if it.get(k)}
            if time.monotonic() - start > max_minutes * 60:
                rows.append({**row, "error": "not run: time budget used up"})
                continue
            try:
                if n % reload_every == 0:  # a fresh page frees the WebAssembly memory of earlier items
                    page.goto(base + "pages/detector/")
                    wait_text(page, "#upd", lambda t: len(t) > 0, 60_000)
                page.check(f"input[name=kind][value={it['modality']}]")
                page.evaluate("document.querySelector('#out').innerHTML=''; document.querySelector('#status').textContent=''")
                if it["modality"] == "text":
                    page.fill("#text", it["text"])
                else:
                    f = pathlib.Path(tmp) / f"item-{n}.jpg"
                    time.sleep(0.5)  # be gentle with the image host
                    r = requests.get(it["url"], timeout=120, headers=UA)
                    r.raise_for_status()
                    f.write_bytes(as_jpeg(r.content))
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
                    if card.get_attribute("data-stats-error"):
                        row["stats_error"] = card.get_attribute("data-stats-error")[:200]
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
    ap.add_argument("--no-human", action="store_true", help="score only the items stored in the manifest, fetch nothing")
    ap.add_argument("--max-minutes", type=float, default=50, help="stop scoring after this long; the rest are marked not run")
    a = ap.parse_args(argv)
    man = json.loads((ROOT / "data/detector_testset/manifest.json").read_text())
    items, fetch_notes, drops = collect({**man, "fetch_sources": [] if a.no_human else man.get("fetch_sources", [])})
    random.Random(20270101).shuffle(items)  # if time runs out, the loss falls evenly on every group
    print("\n".join(fetch_notes), flush=True)
    if a.limit:
        items = items[:a.limit]
    srv, base = serve()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            rows = run_items(items, base, tmp, max_minutes=a.max_minutes)
    finally:
        srv.shutdown()
    today = dt.date.today().isoformat()
    run_url = (f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
               if os.environ.get("GITHUB_RUN_ID") else "https://github.com/tadobrien34-coder/dpresearch/blob/main/scripts/eval_detector.py")
    ev = json.loads((ROOT / "data/detector_eval.json").read_text())
    out = {"source": "detector_eval_run", "url": run_url, "fetched": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "models": ev["models"], "manifest": "data/detector_testset/manifest.json", "manifest_version": man["version"], "evaluation_rule": man.get("evaluation_rule"), "fetch": fetch_notes, "dropped_before_scoring": drops,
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
