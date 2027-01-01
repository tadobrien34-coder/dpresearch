# dpresearch — AI, measured

The in-depth AI site of the Research sector in Tad's Claude Factory. Static site on GitHub Pages
(<https://tadobrien34-coder.github.io/dpresearch/>), built from JSON in `data/` and Markdown papers in `papers/`.

**Rule for every number:** sourced (link + date), estimated from a documented model with a 95% interval, or "not published".
Nothing is typed in by hand: GitHub Actions write every numeric series to `data/raw/`.

## Tabs
Overview · Models · Labs · Lab pages · Charts · AI over time · Leaders & statements · Safety · Detection · Detector ·
Research reports · Predictions · Method. Each opens with its research question and last-updated time.

## Layout
| Path | What | Written by |
|---|---|---|
| `ai_method.json` | ranking weights, sources, BPB corpus + estimator spec (MONTHLY-only changes, logged) | AI desk (MONTHLY) |
| `data/raw/<kind>/<date>/<source>.json` | leaderboards, API prices | Actions (`data.yml`) |
| `data/rankings/<date>.json` | models top 100 + labs top 100 with movement | `scripts/build_rankings.py` |
| `data/desk/*.json` | sourced extras: modality, release date, compute, users, "recent" | AI desk |
| `data/bpb/` | verified BPB points, fit (bootstrap draws), estimates | AI desk + `scripts/estimate_bpb.py` |
| `data/statements.json` | CEO & leader statements with primary links and coded positions | AI desk |
| `data/safety.json`, `data/news.json`, `data/predictions.json` | safety tracker, top news, logged predictions | AI desk |
| `data/over_time/{writing,images,video}.json` | AI-over-time milestones | AI Site & Detection desk |
| `data/detection/techniques.json` | detection technique tracker | AI Site & Detection desk |
| `data/detector_eval.json` | detector accuracy + calibration (MONTHLY rebuild) | AI Site & Detection desk |
| `data/latest_top.json` | top 10 and biggest movers of the newest snapshot, for a fast Overview; run after the rankings (a test fails if it is stale) | `scripts/build_index.py` |
| `data/detector_testset/manifest.json` + `data/raw/detector_eval/<date>/run.json` | detector test set; raw monthly accuracy run by the `detector eval (monthly)` Action (`scripts/eval_detector.py`), promoted into `detector_eval.json` only by the MONTHLY run with `scripts/promote_detector_eval.py` | AI Site & Detection desk / Action |
| `papers/<date>.md`, `papers/<date>-weekly.md`, `papers/<date>-monthly.md` | the AI paper (mirrored to `news/papers/ai/`) | AI desk |
| `data/schemas/` | JSON Schemas for every file above | — |

## Commands
```
pip install -r requirements.txt && python -m playwright install chromium
python scripts/build_rankings.py --date YYYY-MM-DD
python scripts/estimate_bpb.py --mode DAILY|WEEKLY|MONTHLY
python scripts/build_index.py              # papers -> data/papers_index.json, newest ranking -> data/latest_top.json
python scripts/promote_detector_eval.py --date YYYY-MM-DD data/raw/detector_eval/<day>/run.json   # MONTHLY only
python scripts/validate_data.py            # every data file against its schema
python scripts/count_sources.py papers/X.md --tier DAILY --desk ai   # quality gate: source minimums, primary share
python scripts/check_links.py [--external] # zero broken links
python -m pytest -q tests                  # includes the detector no-network test in Chromium
python -m http.server                      # preview at http://localhost:8000
```

## Detector
Runs entirely in the browser (`pages/detector/`): C2PA/metadata byte scan, an open-weight image classifier
(`onnx-community/ai-image-detection-ONNX`), a text classifier (`onnx-community/roberta-base-openai-detector-ONNX`) and
perplexity/burstiness from `Xenova/distilgpt2`, via transformers.js 4.3.2 from jsDelivr. Calibrated against
`data/detector_eval.json`; a modality that has not been tested, or whose score carried no usable signal in the latest test (rule in the
test-set manifest), always shows **Uncertain** and no probability. A strict CSP limits network
access to this site and the model CDN, and `tests/test_detector_privacy.py` proves in Chromium that no request carries user input.

Known limits: C2PA signatures are detected but not cryptographically verified yet (UI_BACKLOG); the text classifier
was trained on GPT-2-era output and scored below chance in its first test (`data/detector_eval.json`).

## Secrets
`AA_API_KEY` (Artificial Analysis, optional). LMArena and OpenRouter rankings have no confirmed public API: their
`url` is `null` in `ai_method.json` and the fetcher records "skipped" until a WEEKLY run sets one.
