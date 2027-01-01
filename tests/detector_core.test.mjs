import test from 'node:test';
import assert from 'node:assert/strict';
import { scanBytes, textStats, calibrate, wilson, verdict, explain, splitSentences, noSignalText, accuracyText, TEXT_CAVEAT } from '../assets/detector-core.js';

function crc32(b) { let c, t = []; for (let n = 0; n < 256; n++) { c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; }
  let crc = ~0; for (const x of b) crc = (crc >>> 8) ^ t[(crc ^ x) & 0xFF]; return (~crc) >>> 0; }
function chunk(type, data) { const d = new TextEncoder().encode(data), out = new Uint8Array(12 + d.length), v = new DataView(out.buffer);
  v.setUint32(0, d.length); out.set(new TextEncoder().encode(type), 4); out.set(d, 8); v.setUint32(8 + d.length, crc32(out.subarray(4, 8 + d.length))); return out; }
function png(...chunks) { const sig = Uint8Array.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]); const parts = [sig, ...chunks, chunk('IEND', '')];
  const out = new Uint8Array(parts.reduce((s, p) => s + p.length, 0)); let o = 0; for (const p of parts) { out.set(p, o); o += p.length; } return out; }

test('PNG generator text chunk is reported as declared AI involvement', () => {
  const ev = scanBytes(png(chunk('tEXt', 'parameters\0a cat, Steps: 20, Sampler: Euler')));
  assert.equal(ev.c2pa.present, false);
  assert.ok(ev.metadata.ai_declared[0].includes('parameters'));
});

test('C2PA JUMBF + IPTC trainedAlgorithmicMedia is detected', () => {
  const ev = scanBytes(new TextEncoder().encode('xxxxjumbxxxxc2pa{"claim_generator":"Example AI/1.0","digitalSourceType":"http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia"}'));
  assert.equal(ev.c2pa.present, true); assert.equal(ev.c2pa.ai_declared, true); assert.equal(ev.c2pa.signature_verified, false);
});

test('XMP DigitalSourceType', () => {
  const ev = scanBytes(new TextEncoder().encode('<x:xmpmeta><Iptc4xmpExt:DigitalSourceType>http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia</Iptc4xmpExt:DigitalSourceType><xmp:CreatorTool>Tool 2</xmp:CreatorTool></x:xmpmeta>'));
  assert.equal(ev.metadata.ai_declared.length, 1); assert.equal(ev.metadata.software, 'Tool 2');
});

test('plain bytes: nothing found, explanation says absence is weak evidence', () => {
  const ev = scanBytes(new Uint8Array(100));
  const lines = explain({ kind: 'image', scan: ev, cal: calibrate(null, null) });
  assert.ok(lines.some(l => l.includes('says little')));
  assert.ok(lines.some(l => l.includes('not evidence of human origin')));
});

test('uncalibrated modality is always uncertain with a [0,1] interval', () => {
  const c = calibrate(0.97, { status: 'not_evaluated', calibration: null });
  assert.equal(c.uncertain, true); assert.deepEqual(c.ci, [0, 1]); assert.equal(verdict(c), 'Uncertain');
});

test('calibrated bins: strong bin gives a verdict, weak bin is uncertain', () => {
  const ev = { status: 'evaluated', usable_signal: true, calibration: { method: 'histogram', bins: [{ lo: 0, hi: 0.5, n: 400, n_ai: 20 }, { lo: 0.5, hi: 0.9, n: 12, n_ai: 9 }, { lo: 0.9, hi: 1, n: 300, n_ai: 291 }] } };
  const hi = calibrate(0.95, ev); assert.equal(hi.uncertain, false); assert.equal(verdict(hi), 'Likely AI-generated'); assert.ok(hi.ci[0] < 0.97 && hi.ci[1] > 0.97);
  const lo = calibrate(0.1, ev); assert.equal(verdict(lo), 'Likely human-made');
  const mid = calibrate(0.7, ev); assert.equal(mid.uncertain, true); assert.match(mid.reason, /weak/);
  assert.equal(calibrate(1, ev).n, 300);
});

test('wilson interval', () => {
  const [a, b] = wilson(50, 100); assert.ok(Math.abs(a - 0.4038) < 1e-3 && Math.abs(b - 0.5962) < 1e-3);
  assert.deepEqual(wilson(0, 0), [0, 1]);
});

test('text statistics: perplexity and burstiness', () => {
  const s = textStats([[Math.log(0.5), Math.log(0.5)], [Math.log(0.25), Math.log(0.25)]]);
  assert.ok(Math.abs(s.perplexity - Math.sqrt(8)) < 1e-9); assert.equal(s.sentences, 2); assert.ok(s.burstiness > 0);
  assert.equal(textStats([]), null);
});

test('sentence split drops fragments', () => {
  assert.deepEqual(splitSentences('This is one full sentence. Short. And here is another full one!'), ['This is one full sentence.', 'And here is another full one!']);
});

test('text caveat mentions false positives and non-native speakers', () => {
  assert.match(TEXT_CAVEAT, /false positives/); assert.match(TEXT_CAVEAT, /non-native/);
});

test('no usable signal: uncertain, no probability, and the explanation says so', () => {
  const ev = { status: 'evaluated', usable_signal: false, calibration: { bins: [{ lo: 0, hi: 1, n: 400, n_ai: 390 }] } };
  const c = calibrate(0.99, ev); assert.equal(c.uncertain, true); assert.equal(c.p, null); assert.equal(verdict(c), 'Uncertain');
  assert.equal(calibrate(0.99, { ...ev, usable_signal: undefined }).noSignal, true);
  assert.ok(explain({ kind: 'text', cal: c, classifier: { model: 'm', score: 0.99 } }).some(l => l.includes('No probability is given')));
  const m = { primary_auroc: 0.21, primary_auroc_ci95: [0.09, 0.37], accuracy: 0.6, accuracy_ci95: [0.45, 0.74], false_positive_rate: 0, true_positive_rate: 0, n_ai: 16, n_human: 24, test_date: 'd' };
  assert.match(noSignalText('text', m), /more AI-like/); assert.match(accuracyText(m), /60% of test items/); assert.match(accuracyText(m), /flagged 0% of AI/);
  assert.match(noSignalText('text', { ...m, primary_auroc_ci95: [0.4, 0.6] }), /coin flip/);
  assert.match(noSignalText('text', { ...m, primary_auroc_ci95: [0.6, 0.9] }), /too few items/);
});
