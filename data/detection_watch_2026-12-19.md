# Detection watch, 2026-12-19 (DAILY)

Input for the detection section of the AI paper. Searches run 2026-12-19 ~04:00 CT (WebSearch extended).

## New dated items
Nothing new for the tracker. Searched: "SynthID C2PA content credentials AI watermark detection news December 2026". Results were the Google post already tracked: [SynthID Detector adds C2PA content credentials](https://blog.google/innovation-and-ai/technology/ai/new-updates-to-synthid-detector/) (Google, 2026-12-10). In Google's account, the detector now checks uploaded images, video and audio for C2PA credentials as well as SynthID watermarks, with partner watermarks from OpenAI, NVIDIA, Kakao, Apple and HeyGen, and Google Cloud's Verify AI API for images is generally available. All of these are already in `data/detection/techniques.json` (last updated 2026-12-14, unchanged). Other hits were undated arXiv listings (watermark design, provenance/watermark desynchronization) that were not read, so nothing is claimed from them. No dated statistical text-detector, image/video forensics, CAPTCHA or platform-labeling item turned up in the last 48h.

## Paper text (detection watch, 3-5 sentences)
Google's SynthID Detector now also reads C2PA Content Credentials across images, video and audio, so one upload can be checked for both an invisible watermark and signed provenance metadata ([Google, 2026-12-10](https://blog.google/innovation-and-ai/technology/ai/new-updates-to-synthid-detector/)). Google says partner watermarks from OpenAI, NVIDIA, Kakao, Apple and HeyGen are supported, though what that coverage means in practice is the vendor's claim and has no independent test here. We found no further detection announcement in the 48 hours to 2026-12-19.

## Generators (over-time series)
Checked 2026-12-18 releases via [SiliconANGLE, 2026-12-18](https://siliconangle.com/2026/12/18/google-openai-and-meta-release-new-ai-models): Google Gemini Helium (low-end text model, AutomationBench v1.5 52% per Google), OpenAI GPT-Live-1.2 (voice with video input), Meta Muse Glimmer 1.5 (open 30B multimodal). None adds a writing, image or video milestone: no same-prompt or official sample with a comparable metric was verified, and Helium is a budget tier, not a frontier writing step. No point added. A People's Daily piece on Chinese video-model releases (2026-12-18, en.people.cn) could not be fetched (redirect loop), so nothing was taken from it. Over-time files unchanged (latest: writing GPT-6.3 Astra 2026-12-11, images Nano Banana 3 2026-12-08, video FLUX 3.1 Video 2026-12-09).

## Our detector
- `data/detector_eval.json` v1.0.0, updated 2026-12-09, untouched: text, image, video `not_evaluated`, metrics null. The page (`assets/detector.js`) prints "not measured yet. Until the first monthly evaluation every result is shown as uncertain", which matches the file; the text caveat (`TEXT_CAVEAT`, `assets/detector-core.js`, shown in a caveat paragraph and `#caveat`) is present. Next promotion: MONTHLY, 2027-01-01.
- `tests/test_detector_privacy.py`: 3 passed.
- Full suite: 31 passed, 1 failed. `tests/test_fetchers.py::test_lmarena_parquet_keeps_overall_at_newest_date` fails with ImportError (fastparquet not installed in this environment); not caused by this desk's work. `validate_data.py`: "data OK (44 files)".
