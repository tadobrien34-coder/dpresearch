# Detection watch, WEEKLY 2026-12-21 (week 12-14 → 12-20)

Source: AI Site & Detection desk; tracker `dpresearch/data/detection/techniques.json` (4 entries added, now 9).

- **OpenAI** says ChatGPT images and audio now carry Google DeepMind's SynthID watermark alongside C2PA metadata, and eligible EU ChatGPT/Codex text carries an invisible mark. It gives no accuracy or robustness figure, and does not say which text is eligible ([OpenAI, 17 Dec](https://openai.com/index/global-post-election-report/), primary).
- **Meta** puts an invisible "Content Seal" watermark on every Muse / Meta AI image and video, including the new Muse Video 2 and Muse Image 2 (16 Dec). No accuracy figure was published ([Trending Topics, 17 Dec](https://www.trendingtopics.eu/meta-muse-video-2-image-2-en/), relay; Meta's own page could not be read).
- **Cloudflare** retired its legacy Anomaly Detection engine for Enterprise Bot Management on 18 Dec ([changelog](https://developers.cloudflare.com/changelog/product/bots/), primary). Its year review says bots made 60% of HTML requests in 2026 ([Cloudflare, 16 Dec](https://blog.cloudflare.com/radar-2026-year-in-review/), primary). For context: a competitor's October benchmark found Bot Management flagged 9.1% of AI-agent sessions ([Proof of Human](https://research.poh.org/bot-benchmarking-2026/), vendor study).
- **Catch-up:** since 2 Dec, Meta stops recommending unlabeled realistic AI content on Facebook and Instagram ([Meta](https://about.fb.com/news/2024/04/metas-approach-to-labeling-ai-generated-content-and-manipulated-media/), primary).
- **EU Article 50 code:** nothing new dated this week.
- **Our detector:** `detector_eval.json` is unchanged (not_evaluated). On 21 Dec the spot-check could not load model weights again (the HF weight CDN and jsDelivr both returned proxy 403s), so no accuracy was measured. Next attempt: the MONTHLY eval Action.
