#!/usr/bin/env python3
"""Quality-gate source counter for a paper (shared by dpresearch and news).

Counts distinct source URLs in a Markdown paper and the share that are primary. A domain is primary if it is in
PRIMARY_DOMAINS (or a subdomain), ends in .gov/.int/.mil/.edu, or is arxiv/doi; everything else is secondary.
Usage: python scripts/count_sources.py papers/2026-12-10.md --tier DAILY|WEEKLY|MONTHLY --desk ai|world
Exit 1 when the tier's minimum count (or the 60% primary rule for WEEKLY/MONTHLY) is not met."""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse

MIN = {("ai", "DAILY"): 12, ("ai", "WEEKLY"): 40, ("ai", "MONTHLY"): 100,
       ("world", "DAILY"): 15, ("world", "WEEKLY"): 50, ("world", "MONTHLY"): 120}
PRIMARY_DOMAINS = {
    "arxiv.org", "doi.org", "openreview.net", "github.com", "huggingface.co", "openai.com", "anthropic.com", "deepmind.google",
    "blog.google", "ai.google", "ai.meta.com", "about.fb.com", "mistral.ai", "x.ai", "deepseek.com", "qwenlm.github.io",
    "alibabacloud.com", "microsoft.com", "nvidia.com", "amazon.science", "aboutamazon.com", "sec.gov", "federalreserve.gov",
    "fred.stlouisfed.org", "stlouisfed.org", "worldbank.org", "imf.org", "oecd.org", "ecb.europa.eu", "europa.eu", "un.org",
    "ucdp.uu.se", "acleddata.com", "gdeltproject.org", "radar.cloudflare.com", "tranco-list.eu", "wikimedia.org",
    "bls.gov", "bea.gov", "census.gov", "treasury.gov", "congress.gov", "legislation.gov.uk", "boj.or.jp", "pbc.gov.cn",
    "rbi.org.in", "bankofcanada.ca", "bankofengland.co.uk", "c2pa.org", "contentauthenticity.org", "artificialanalysis.ai",
    "lmarena.ai", "openrouter.ai", "epoch.ai", "nist.gov", "whitehouse.gov", "gov.uk", "investor.gov",
}


def domain(url: str) -> str:
    return urllib.parse.urlparse(url).netloc.lower().removeprefix("www.")


def is_primary(url: str) -> bool:
    d = domain(url)
    if d.endswith((".gov", ".int", ".mil", ".edu")) or ".gov." in d:
        return True
    return any(d == p or d.endswith("." + p) for p in PRIMARY_DOMAINS)


def count(text: str) -> dict:
    urls = sorted(set(u.rstrip(".,;") for u in re.findall(r"https?://[^\s)\]>\"']+", text)))
    prim = [u for u in urls if is_primary(u)]
    return {"sources": len(urls), "primary": len(prim), "primary_share": round(len(prim) / len(urls), 3) if urls else 0.0,
            "secondary_domains": sorted({domain(u) for u in urls if not is_primary(u)})}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("paper")
    ap.add_argument("--tier", required=True, choices=["DAILY", "WEEKLY", "MONTHLY"])
    ap.add_argument("--desk", required=True, choices=["ai", "world"])
    a = ap.parse_args(argv)
    c = count(open(a.paper, encoding="utf-8").read())
    need = MIN[(a.desk, a.tier)]
    fails = []
    if c["sources"] < need:
        fails.append(f"{c['sources']} sources < minimum {need}")
    if a.tier != "DAILY" and c["primary_share"] < 0.6:
        fails.append(f"primary share {c['primary_share']:.0%} < 60%")
    c.update(tier=a.tier, desk=a.desk, minimum=need, passed=not fails, failures=fails)
    print(json.dumps(c, indent=1))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
