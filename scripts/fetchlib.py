"""Shared helpers for the GitHub Actions fetchers. Every snapshot is written with its source URL and fetch time;
every failure is recorded in data/raw/_status.json instead of crashing the whole job."""
from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import time

import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
UA = "dpresearch-bot/1.0 (+https://github.com/tadobrien34-coder/dpresearch)"


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_json(url: str, headers: dict | None = None, tries: int = 3, timeout: int = 60):
    h = {"User-Agent": UA, **(headers or {})}
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, headers=h, timeout=timeout)
            if r.status_code == 200:
                return r.json()
            last = f"HTTP {r.status_code}"
        except Exception as e:  # network or JSON error
            last = repr(e)[:200]
        time.sleep(2 * (i + 1))
    raise RuntimeError(last)


def write_snapshot(kind: str, name: str, payload: dict, root: pathlib.Path = ROOT, day: str | None = None) -> pathlib.Path:
    day = day or dt.date.today().isoformat()
    p = root / "data/raw" / kind / day / f"{name}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(payload, indent=1, ensure_ascii=False))
    return p


def record_status(name: str, ok: bool, detail: str, root: pathlib.Path = ROOT) -> None:
    p = root / "data/raw/_status.json"
    s = json.loads(p.read_text()) if p.exists() else {}
    s[name] = {"ok": ok, "detail": detail[:300], "at": now()}
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(s, indent=1, sort_keys=True))


def secret(name: str) -> str | None:
    v = os.environ.get(name)
    return v if v else None
