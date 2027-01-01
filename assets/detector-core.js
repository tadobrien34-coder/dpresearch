// Pure detector logic: byte scans, text statistics, calibration and the plain-language explanation.
// This module never touches the network (tests/test_detector_privacy.py checks that it has no network API at all).

const enc = s => new TextEncoder().encode(s);
function indexOf(hay, needle, from = 0) {
  outer: for (let i = from; i <= hay.length - needle.length; i++) {
    for (let j = 0; j < needle.length; j++) if (hay[i + j] !== needle[j]) continue outer;
    return i;
  }
  return -1;
}
const latin1 = (b, a, z) => { let s = ''; for (let i = a; i < Math.min(z, b.length); i++) s += String.fromCharCode(b[i]); return s; };

// Generator names that tools write into metadata. Finding one is evidence the file passed through that tool, not proof.
export const GENERATOR_STRINGS = ['Midjourney', 'DALL-E', 'DALL·E', 'Stable Diffusion', 'Adobe Firefly', 'Imagen', 'NovelAI', 'ComfyUI',
  'Automatic1111', 'Leonardo.Ai', 'Ideogram', 'Flux', 'Sora', 'Runway', 'Pika', 'Kling', 'Veo', 'Made with Google AI', 'Microsoft Designer', 'Bing Image Creator'];
const AI_SOURCE_TYPES = ['trainedAlgorithmicMedia', 'compositeWithTrainedAlgorithmicMedia', 'algorithmicMedia'];

function pngTextChunks(b) {
  const out = [];
  if (!(b[0] === 0x89 && b[1] === 0x50 && b[2] === 0x4e && b[3] === 0x47)) return { out, caBX: false };
  let p = 8, caBX = false;
  while (p + 12 <= b.length) {
    const len = (b[p] << 24 | b[p + 1] << 16 | b[p + 2] << 8 | b[p + 3]) >>> 0, type = latin1(b, p + 4, p + 8);
    if (type === 'caBX') caBX = true;
    if (type === 'tEXt' || type === 'iTXt') {
      const body = latin1(b, p + 8, p + 8 + Math.min(len, 4000)), k = body.split('\0')[0];
      out.push({ key: k, value: body.slice(k.length + 1).replace(/\0/g, ' ').slice(0, 300) });
    }
    if (type === 'IEND') break;
    p += 12 + len;
  }
  return { out, caBX };
}

export function scanBytes(bytes) {
  const b = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  const head = b.subarray(0, Math.min(b.length, 2_000_000));
  const ev = { c2pa: { present: false, where: null, ai_declared: false, generator: null, signature_verified: false },
    metadata: { ai_declared: [], generator_strings: [], software: null, fields: [] } };
  const jumb = indexOf(head, enc('jumb')), c2 = indexOf(head, enc('c2pa'));
  const png = pngTextChunks(b);
  if ((jumb >= 0 && c2 >= 0) || png.caBX) {
    ev.c2pa.present = true; ev.c2pa.where = png.caBX ? 'PNG caBX chunk' : 'JUMBF box';
    const region = latin1(head, Math.max(0, c2 - 200), c2 + 200_000);
    ev.c2pa.ai_declared = AI_SOURCE_TYPES.some(t => region.includes(t));
    const g = region.match(/claim_generator"?\W{1,6}([\w .\-/()]{3,80})/); if (g) ev.c2pa.generator = g[1].trim();
  }
  const text = latin1(head, 0, head.length);
  const xmpA = text.indexOf('<x:xmpmeta'), xmpZ = text.indexOf('</x:xmpmeta>');
  if (xmpA >= 0 && xmpZ > xmpA) {
    const x = text.slice(xmpA, xmpZ);
    const dst = x.match(/DigitalSourceType[^>]*?(?:>|=")\s*([^<"]+)/);
    if (dst) { ev.metadata.fields.push({ key: 'XMP DigitalSourceType', value: dst[1].trim() }); if (AI_SOURCE_TYPES.some(t => dst[1].includes(t))) ev.metadata.ai_declared.push('XMP DigitalSourceType = ' + dst[1].trim().split('/').pop()); }
    const sw = x.match(/(?:CreatorTool|softwareAgent)[^>]*?(?:>|=")\s*([^<"]+)/); if (sw) ev.metadata.software = sw[1].trim();
  }
  for (const c of png.out) {
    ev.metadata.fields.push({ key: 'PNG ' + c.key, value: c.value.slice(0, 120) });
    if (/^(parameters|prompt|workflow|invokeai_metadata|sd-metadata)$/i.test(c.key)) ev.metadata.ai_declared.push(`PNG text chunk "${c.key}" (written by image generators)`);
    if (/^software$/i.test(c.key)) ev.metadata.software = c.value;
  }
  for (const g of GENERATOR_STRINGS) if (text.includes(g)) ev.metadata.generator_strings.push(g);
  return ev;
}

export function splitSentences(t) {
  return String(t).replace(/\s+/g, ' ').trim().split(/(?<=[.!?])\s+(?=[A-Z0-9"“(])/).map(s => s.trim()).filter(s => s.split(' ').length >= 4);
}

// sentenceLogProbs: array (one per sentence) of arrays of natural-log token probabilities.
export function textStats(sentenceLogProbs) {
  const ppl = sentenceLogProbs.filter(a => a.length).map(a => Math.exp(-a.reduce((s, x) => s + x, 0) / a.length));
  if (!ppl.length) return null;
  const all = sentenceLogProbs.flat(), mean = ppl.reduce((s, x) => s + x, 0) / ppl.length;
  const sd = Math.sqrt(ppl.reduce((s, x) => s + (x - mean) ** 2, 0) / Math.max(1, ppl.length - 1));
  return { sentences: ppl.length, tokens: all.length, perplexity: Math.exp(-all.reduce((s, x) => s + x, 0) / all.length),
    burstiness: ppl.length > 1 ? sd / mean : null };
}

export function wilson(k, n, z = 1.96) {
  if (!n) return [0, 1];
  const p = k / n, d = 1 + z * z / n, c = p + z * z / (2 * n), h = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n));
  return [Math.max(0, (c - h) / d), Math.min(1, (c + h) / d)];
}

// score: raw P(AI) from the classifier (0..1). ev: the modality entry of data/detector_eval.json. rule: uncertain_rule.
export function calibrate(score, ev, rule = { band: [0.35, 0.65] }) {
  const band = rule.band || [0.35, 0.65];
  if (score == null || Number.isNaN(score)) return { p: null, ci: [0, 1], calibrated: false, uncertain: true, reason: 'no classifier score (model unavailable)' };
  if (!ev || ev.status !== 'evaluated' || !ev.calibration?.bins?.length)
    return { p: score, ci: [0, 1], calibrated: false, uncertain: true, reason: 'this modality has not been evaluated yet, so the score is uncalibrated' };
  if (ev.usable_signal !== true)
    return { p: null, ci: [0, 1], calibrated: false, uncertain: true, noSignal: true, reason: 'the score carries no usable signal: in our latest test it did not separate AI from human items' };
  const bin = ev.calibration.bins.find(b => score >= b.lo && (score < b.hi || (b.hi >= 1 && score <= 1)));
  if (!bin || !bin.n) return { p: score, ci: [0, 1], calibrated: false, uncertain: true, reason: 'no test examples scored in this range' };
  const p = bin.n_ai / bin.n, ci = wilson(bin.n_ai, bin.n);
  const weak = bin.n < 30 || ci[1] - ci[0] > 0.4;
  const inBand = p >= band[0] && p <= band[1];
  return { p, ci, calibrated: true, uncertain: weak || inBand, n: bin.n,
    reason: weak ? `calibration is weak here (${bin.n} test examples, interval ${(ci[1] - ci[0]).toFixed(2)} wide)` : inBand ? 'the calibrated probability is in the uncertain band' : null };
}

export function verdict(c) {
  if (c.uncertain || c.p == null) return 'Uncertain';
  return c.p > 0.5 ? 'Likely AI-generated' : 'Likely human-made';
}

// Plain-language explanation, built only from evidence that was actually found.
export function explain({ kind, scan, cal, classifier, stats, frames, statsFailed }) {
  const out = [];
  if (scan) {
    if (scan.c2pa.present) out.push(`A content credential (C2PA manifest) is present in the ${scan.c2pa.where}${scan.c2pa.generator ? `, naming the generator "${scan.c2pa.generator}"` : ''}. Its signature is not verified in this version, so treat it as a claim.`);
    else out.push('No content credential (C2PA manifest) was found. Most files, human or AI, have none, so its absence says little.');
    if (scan.c2pa.ai_declared) out.push('The credential declares the content as made with a trained algorithm (IPTC digital source type).');
    scan.metadata.ai_declared.forEach(x => out.push(`Metadata declares AI involvement: ${x}.`));
    if (scan.metadata.generator_strings.length) out.push(`Generator names appear in the file's metadata: ${scan.metadata.generator_strings.join(', ')}. That shows the file passed through those tools; it is not proof of how it was made.`);
    if (scan.metadata.software) out.push(`Software tag: "${scan.metadata.software}".`);
    if (!scan.c2pa.present && !scan.metadata.ai_declared.length && !scan.metadata.generator_strings.length) out.push('No AI-related metadata was found. Metadata is easy to strip, so this is not evidence of human origin.');
  }
  if (classifier?.error) out.push(`The ${kind} classifier could not run (${classifier.error}).`);
  else if (classifier) out.push(`The open-weight ${kind} classifier (${classifier.model}) gave a raw score of ${classifier.score.toFixed(2)}${frames ? ` averaged over ${frames} sampled frames (range ${classifier.min.toFixed(2)}–${classifier.max.toFixed(2)})` : ''}.`);
  if (stats) out.push(`Text statistics from a small language model: perplexity ${stats.perplexity.toFixed(1)} over ${stats.tokens} tokens${stats.burstiness != null ? `, burstiness ${stats.burstiness.toFixed(2)} across ${stats.sentences} sentences` : ''}. Low perplexity and low burstiness are typical of model text, but also of formulaic or edited human writing.`);
  else if (statsFailed) out.push('The perplexity and burstiness step could not run (the small language model did not load, or the text had too few sentences), so no text statistics are shown.');
  if (cal) out.push(cal.calibrated ? `Calibrated on our test set: ${(cal.p * 100).toFixed(0)}% of test items scored in this range were AI-made (95% interval ${(cal.ci[0] * 100).toFixed(0)}–${(cal.ci[1] * 100).toFixed(0)}%, n = ${cal.n}).` : cal.noSignal ? 'No probability is given, because the raw score above did not separate AI from human items in our test.' : `Not calibrated: ${cal.reason}.`);
  return out;
}

const pc = x => (x * 100).toFixed(0) + '%', range = ci => ci ? ` (95% interval ${pc(ci[0])} to ${pc(ci[1])})` : '';
// Both sentences use only numbers from data/detector_eval.json.
export function accuracyText(m) {
  const a = m.primary_auroc ?? m.auroc, ci = m.primary_auroc_ci95 ?? m.auroc_ci95;
  return `${pc(m.accuracy)} of test items on the right side of the 50% line${range(m.accuracy_ci95)}. It flagged ${m.true_positive_rate == null ? 'an unknown share' : pc(m.true_positive_rate)} of AI items and wrongly flagged ${pc(m.false_positive_rate)} of human items${range(m.false_positive_rate_ci95)}. `
    + `AUROC ${a.toFixed(2)}${ci ? ` (95% interval ${ci[0].toFixed(2)} to ${ci[1].toFixed(2)})` : ''}; 0.50 is a coin flip, 1.00 is perfect. Tested ${m.test_date} on ${m.n_ai} AI and ${m.n_human} human items.`;
}
export function noSignalText(kind, m) {
  const a = m.primary_auroc ?? m.auroc, ci = m.primary_auroc_ci95 ?? m.auroc_ci95;
  const how = !ci || (ci[0] <= 0.5 && ci[1] >= 0.5) ? 'ranked AI and human items no better than a coin flip would, as far as this test can show' : ci[1] < 0.5 ? 'ranked human items as more AI-like than the AI items' : 'did better than a coin flip, but on too few items to rely on';
  return `In our latest test the ${kind} classifier ${how} (AUROC ${a.toFixed(2)}).`;
}

export const TEXT_CAVEAT = 'AI-text detectors produce false positives, including on writing by non-native English speakers. Never treat this result as proof that someone used AI.';
