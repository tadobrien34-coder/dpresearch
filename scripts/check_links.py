#!/usr/bin/env python3
"""Link checker for the static site (shared by dpresearch and news).

Internal links (relative hrefs/srcs in HTML, Markdown links in papers/docs, relative paths in data JSON) must resolve to
a file. With --external, every http(s) URL found in HTML, Markdown and data/ JSON (except data/raw) is requested:
404/410/5xx/DNS failures are broken; 401/403/429 are listed as 'blocked' (the site refuses bots) and do not fail the
run, but are printed so the lead can check them by hand. Exit 1 on any broken link."""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import pathlib
import re
import sys
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", "node_modules", "data/raw", "docs/ui", "tests/fixtures"}
HTML_RX = re.compile(r"""(?:href|src)\s*=\s*["']([^"'#][^"']*)["']""", re.I)
MD_RX = re.compile(r"\]\(([^)\s]+)\)")
URL_RX = re.compile(r"https?://[^\s\"'<>)\]]+")


def skipped(p: pathlib.Path, root: pathlib.Path) -> bool:
    rel = p.relative_to(root).as_posix()
    return any(rel == d or rel.startswith(d + "/") for d in SKIP_DIRS)


def files(root: pathlib.Path):
    for p in root.rglob("*"):
        if p.is_file() and not skipped(p, root) and p.suffix in {".html", ".md", ".json"}:
            yield p


def walk_json(o):
    if isinstance(o, dict):
        for v in o.values():
            yield from walk_json(v)
    elif isinstance(o, list):
        for v in o:
            yield from walk_json(v)
    elif isinstance(o, str):
        yield o


def collect(root: pathlib.Path):
    internal, external = [], {}
    for p in files(root):
        text = p.read_text(errors="replace")
        rel = p.relative_to(root).as_posix()
        if p.suffix == ".html":
            refs = HTML_RX.findall(text)
        elif p.suffix == ".md":
            refs = MD_RX.findall(text)
        else:
            try:
                refs = [s for s in walk_json(json.loads(text)) if s.startswith("http")]
            except json.JSONDecodeError:
                refs = []
        if p.suffix in {".html", ".md"}:
            refs += URL_RX.findall(text)
        for r in refs:
            r = r.strip()
            if r.startswith(("http://", "https://")):
                external.setdefault(r.rstrip(".,;"), set()).add(rel)
            elif r.startswith(("mailto:", "javascript:", "data:", "${", "{{")) or "${" in r:
                continue
            elif p.suffix in {".html", ".md"}:
                internal.append((rel, r))
    return internal, external


def check_internal(root: pathlib.Path, internal):
    bad = []
    for src, ref in internal:
        path = urllib.parse.urlparse(ref).path
        if not path:
            continue
        base = root if path.startswith("/") else (root / src).parent
        target = (base / path.lstrip("/")).resolve()
        if target.is_dir():
            target = target / "index.html"
        if not target.exists():
            bad.append({"from": src, "link": ref})
    return bad


def check_one(url: str):
    import requests
    h = {"User-Agent": "Mozilla/5.0 (link-check; +https://github.com/tadobrien34-coder)"}
    try:
        r = requests.head(url, headers=h, timeout=20, allow_redirects=True)
        if r.status_code in (405, 400) or r.status_code >= 500:
            r = requests.get(url, headers=h, timeout=25, allow_redirects=True, stream=True)
        return url, r.status_code
    except Exception as e:
        return url, f"error: {type(e).__name__}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--external", action="store_true")
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root)
    internal, external = collect(root)
    bad = check_internal(root, internal)
    blocked = []
    if a.external and external:
        with cf.ThreadPoolExecutor(16) as ex:
            for url, code in ex.map(check_one, sorted(external)):
                if isinstance(code, int) and code < 400:
                    continue
                if code in (401, 403, 429):
                    blocked.append({"link": url, "status": code, "from": sorted(external[url])})
                else:
                    bad.append({"link": url, "status": code, "from": sorted(external[url])})
    print(json.dumps({"internal_checked": len(internal), "external_found": len(external),
                      "external_checked": a.external, "broken": bad, "blocked_by_site": blocked}, indent=1))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
