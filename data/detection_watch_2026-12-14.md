# Detection watch, 2026-12-14 (WEEKLY, week 2026-12-07 .. 2026-12-13)

Input for the detection section of the weekly AI paper. Every figure below is from the linked page, with the page's date.
"Relay" marks a secondary report used only where the primary page could not be read or to give the reported date.

## New or changed this week

### 1. OpenAI textGrain text watermark: technical paper and first independent read (statistical text watermark)
- **What is new:** OpenAI published a December 2026 paper on textGrain, the watermark it has put on eligible ChatGPT and Codex text for EU users since October; The Decoder reported it on 2026-12-09 under the headline that the watermark is too unreliable for everyday use. OpenAI's EU provenance page carries updates dated 12-02 and 12-08.
- **How it works:** during generation, a secret key splits the vocabulary into blocks and nudges which block the next token is drawn from, within a budget set as a fraction of the model's own uncertainty (entropy). A detector holding the key rebuilds the partition and adds up a score over the tokens; a high total means watermarked.
- **Published accuracy (OpenAI's own figures, 1% nominal false-positive rate):** 92.80% detection power at the default setting (first 300 tokens, entropy budget 0.36); about 80% for 200-token and about 95% for 400-token psychology passages, lower for math (EU page). Robustness on GPT-5.4 answers to 1,000 ELI5 questions: after deleting 20% of words, 47.26% (SynthID-Text 43.45%, TextSeal 38.78%); after synonym substitution at probability 0.2, 80.37%. Swapping 10% of words with synonyms cut 400-token detection from about 92% to 66%, and 25% to 17% (EU page).
- **Known weaknesses:** ordinary editing removes much of the signal (above); short or low-entropy answers carry little evidence; some EU languages stay below 60% power; the paper says its results are specific to the models, settings and edits it tested. OpenAI states that not finding a watermark does not prove a human wrote the text. The detector is not public: access is case by case for approved researchers.
- **Adoption:** on by default for eligible ChatGPT and Codex output for EU users on all plans; off by default in the API, opt-in worldwide for select models (also via Azure, Bedrock, Vertex AI). No usage figure published.
- **Sources:** [OpenAI paper, Dec 2026](https://cdn.openai.com/pdf/5355b4b4-9738-4fb1-9027-5c1cbbc4200c/textgrain-entropy-calibrated-watermarking-for-language-model-text-dec-2026.pdf) · [OpenAI, "Our approach to EU text provenance rules", 2026-10-05, updated 12-08](https://openai.com/index/eu-text-provenance/) · [The Decoder, 2026-12-09 (relay)](https://the-decoder.com/openais-chatgpt-text-watermark-is-too-unreliable-for-everyday-use/). Note: The Decoder describes the synonym test as "about 6% of words"; the paper's figure caption gives a substitution probability of 0.2. We use the paper's wording.

### 2. YouTube likeness detection opens to all adult account holders on mobile (face-match deepfake alerts)
- **What is new:** announced 2026-12-07 (per TechRepublic, 2026-12-10): enrolment moved into the Android and iPhone apps and no longer needs a channel or YouTube Studio.
- **How it works:** the user verifies with a government ID and a short face video; YouTube builds a likeness template, scans new uploads for possible AI-generated or altered versions of that face and alerts the user, who can request privacy removal, file a copyright claim or archive the match.
- **Published accuracy:** not published.
- **Known weaknesses:** a match is not a finding that a video is fake (real footage can be flagged); only new YouTube uploads are scanned, not older videos or other sites; removals are judged case by case with parody/satire exceptions; YouTube may keep the selfie video and template up to three years after last sign-in.
- **Adoption:** launched for Partner Program creators in Oct 2025, widened to politicians, officials and journalists on 2026-03-10; now any eligible adult account. No enrolment numbers published.
- **Sources:** [TechRepublic, 2026-12-10 (relay)](https://www.techrepublic.com/article/news-youtube-likeness-detection-mobile-deepfakes/) · [YouTube blog, 2026-03-10](https://blog.youtube/news-and-events/expanding-likeness-detection-civic-leaders-journalists/). The YouTube help page had not been updated at TechRepublic's publication time.

### 3. Already in the tracker, dated inside the week (unchanged since the daily runs)
- **Google SynthID Detector adds C2PA checks; Verify AI API for images generally available** (Google, 2026-12-10). No accuracy figure published; absence of a credential or watermark is not evidence of human origin. [blog.google](https://blog.google/innovation-and-ai/technology/ai/new-updates-to-synthid-detector)
- **Nano Banana 3 ships with SynthID + C2PA on every image** (Google, 2026-12-08). No detection accuracy published. [blog.google](https://blog.google/innovation-and-ai/models-and-research/gemini-models/nano-banana-3/)
- **Synthesia free video provenance checker** (reported 2026-12-09). Finds only Synthesia's own credentials/watermark; no accuracy published. [synthesia.io](https://www.synthesia.io/features/ai-video-detector)

### 4. New generators this week and their provenance (what a detector can rely on)
| Generator | Lab | Date | Provenance stated by the vendor |
|---|---|---|---|
| Nano Banana 3 (image) | Google DeepMind | 2026-12-08 | SynthID + C2PA on all outputs ([blog.google](https://blog.google/innovation-and-ai/models-and-research/gemini-models/nano-banana-3/)) |
| Midjourney V9 (image) | Midjourney | 2026-12-09 | not stated in launch coverage ([AlphaSignal, 2026-12-09, relay](https://alphasignal.ai/news/midjourney-v9-ships-4k-upscaling-live-previews-and-thinking-mode)) |
| FLUX 3.1 Video (video + audio) | Black Forest Labs | benchmark note dated 2026-12-09 | not stated on the launch page ([bfl.ai](https://bfl.ai/blog/flux-3-1-video)) |
| GPT-6.3 Astra (text, also audio/video understanding) | OpenAI | 2026-12-11 | text output covered by textGrain only for eligible EU ChatGPT/Codex use; API opt-in ([OpenAI community post, 2026-12-11](https://community.openai.com/t/introducing-gpt-6-3-astra-with-stronger-coding-native-audio-and-video-understanding-and-persistent-mode/1429732), [OpenAI EU page](https://openai.com/index/eu-text-provenance/)) |

Two of four new generators state no watermark or content credential, so for their output only classifier-style detection is available, and its accuracy on these models is unmeasured.

## Searched, nothing new dated in the window
C2PA / Content Credentials (no new C2PA or CAI announcement dated 12-07..12-13 found), platform labelling (Instagram's reach limit for unlabelled realistic AI posts is dated 2026-12-02, outside the window: [TechCrunch](https://techcrunch.com/2026/12/02/instagram-cracks-down-on-undisclosed-realistic-ai-generated-content/)), CAPTCHA/bot detection (latest dated items are Cloudflare Precursor, July 2026, and an agent-bypass report from November), commercial text detectors (GPTZero/Turnitin/Pangram: only undated comparison pages), deepfake-detection vendors (TikTok likeness tool 2026-11-20; Resemble AI 2026-04-01; both outside the window). A paper finding that watermarks such as SynthID degrade LLM uncertainty scores is dated 2026-12-03 ([arXiv 2612.06243](https://arxiv.org/html/2612.06243v1)), just before the window.

## Our detector
- Measured accuracy, exactly as in `data/detector_eval.json` (version 1.0.0, updated 2026-12-09): text **not_evaluated**, image **not_evaluated**, video **not_evaluated**; metrics null, calibration null, history empty. Every result is therefore shown as **Uncertain**. Nothing in this file changed this week (WEEKLY run; it changes only in MONTHLY runs).
- Text caveat still shown: `TEXT_CAVEAT` in `assets/detector-core.js`.
- WEEKLY spot-check: see below and `data/detection/spotcheck_2026-12-14.json`.

## Spot-check (WEEKLY)
- **Result: no scores, models could not load in the sandbox.** We ran the unchanged detector page headlessly (Playwright, Chromium) on 5 texts: 3 written by Claude Opus 5.5 in this session with the prompts recorded, 2 public-domain human texts (Gettysburg Address, Declaration of Independence). jsDelivr is blocked here, so the identical npm packages were served under the CDN URL; Hugging Face model weights redirect to a CDN host the sandbox proxy rejects (HTTP 403), so neither the text classifier nor distilgpt2 loaded.
- All 5 returned **Uncertain**, "P(AI) not available", with the text caveat shown and "not measured yet" for accuracy. The page degraded cleanly. No request carried the pasted text.
- None of this week's generators (Nano Banana 3, Midjourney V9, FLUX 3.1 Video, GPT-6.3 Astra) could be sampled legitimately: no API access in the session and no official text samples.
- This is **not an accuracy measurement** (n = 5, no scores). Full record: `data/detection/spotcheck_2026-12-14.json`. Next step: rerun where Hugging Face's weight CDN is reachable.
