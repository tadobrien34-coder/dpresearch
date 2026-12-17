# Detection watch, 2026-12-17 (DAILY)

Input for the detection section of the AI paper. Searches run 2026-12-17 ~04:00 CT.

## New dated items
None found dated 2026-12-15 to 2026-12-17. The searches ("SynthID / C2PA / AI watermark detection, December 2026") returned only items already in the tracker: Google SynthID Detector adding C2PA checks and the Verify AI API (Google, 2026-12-10; [Dataconomy relay, 2026-12-11](https://dataconomy.com/2026/12/11/google-adds-c2pa-checks-to-synthid-detector-launches/)). Tracker (`data/detection/techniques.json`) not changed; last updated 2026-12-14.

## Generators
No new image, video or text generator with a dated, sourced metric was verified in the last 24-48h for the over-time series. A search surfaced a Google "Gemini Titanium" cybersecurity model report ([King of Computer Media](https://en.kocpc.com.tw/archives/29443)); it is a security-specialised model, not a writing/image/video milestone, and the report was not read for date or provenance. Over-time files unchanged (latest points: writing GPT-6.3 Astra 2026-12-11, images Nano Banana 3 2026-12-08, video FLUX 3.1 Video 2026-12-09).

## Our detector
- `data/detector_eval.json` version 1.0.0, updated 2026-12-09: text, image, video all `not_evaluated`, metrics null, history empty; frozen (MONTHLY only). Page shows "not measured yet" and every result Uncertain; the text caveat (`TEXT_CAVEAT`, assets/detector-core.js) is present.
- Raw eval output exists from 2026-12-14 only (`data/raw/detector_eval/2026-12-14/run.json`, Actions run, no newer folder). It reports text accuracy 0.60 and AUROC 0.21 (95% CI 0.09 to 0.37; 16 AI + 24 human), i.e. below chance, with the classifier scoring nearly all items under 0.1. Not promoted: promotion only in a MONTHLY run.
