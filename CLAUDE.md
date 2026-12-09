# Rules for every Claude session on dpresearch

1. Read `README.md`, `docs/UI_BACKLOG.md` and Factory `plants/research/{LESSONS,NOTES}.md` first.
2. Every number is sourced, estimated with a 95% CI from a documented model, or "not published". Never type a price, rank or statistic by hand; numbers come from `data/raw/` (Actions) or the desk's sourced JSON.
3. `ai_method.json` and `data/detector_eval.json` change only in MONTHLY runs, each change appended to `change_log`.
4. Summarize in your own words; at most one short quote per source; always link. No downloaded photos of real people. Never host copyrighted video.
5. The detector must stay in-browser: no request may carry user input. `tests/test_detector_privacy.py` must pass.
6. Before pushing: `python scripts/validate_data.py && python -m pytest -q tests && python scripts/check_links.py`.
