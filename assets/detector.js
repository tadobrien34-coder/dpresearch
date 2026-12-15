// Detector UI. Everything runs in this tab: files are read with FileReader/object URLs, models run with transformers.js
// (ONNX Runtime Web). The only network requests are GETs for this site's own JSON and the model/library files from the CDN,
// none of which carry user input (tests/test_detector_privacy.py checks this in a real browser).
import { scanBytes, splitSentences, textStats, calibrate, verdict, explain, TEXT_CAVEAT } from './detector-core.js';
import { esc } from './md.js';

const ROOT = new URL('..', import.meta.url).href;
const TJS = 'https://cdn.jsdelivr.net/npm/@huggingface/transformers@4.3.2';
const $ = s => document.querySelector(s);
const FAKE = /fake|ai|chatgpt|generated|synthetic|deepfake/i;
let EVAL = null, lib = null;
const cache = {};

async function tjs() {
  if (!lib) { lib = await import(TJS); lib.env.allowLocalModels = false; }
  return lib;
}
async function pipe(task, model) {
  const key = task + model;
  if (!cache[key]) { const { pipeline } = await tjs(); cache[key] = pipeline(task, model); }
  return cache[key];
}
function aiScore(res) {
  const arr = Array.isArray(res[0]) ? res[0] : res;
  const ai = arr.find(r => FAKE.test(r.label)), hu = arr.find(r => !FAKE.test(r.label));
  return ai ? ai.score : hu ? 1 - hu.score : null;
}
const status = t => { $('#status').textContent = t; };

async function classifyImage(url) {
  const clf = await pipe('image-classification', EVAL.models.image);
  return aiScore(await clf(url, { top_k: 2 }));
}

async function sampleFrames(file, n = 8) {
  const url = URL.createObjectURL(file), v = document.createElement('video');
  v.muted = true; v.preload = 'auto'; v.src = url;
  await new Promise((ok, no) => { v.onloadeddata = ok; v.onerror = () => no(new Error('video could not be decoded')); });
  const c = document.createElement('canvas'), w = Math.min(640, v.videoWidth), h = Math.round(w * v.videoHeight / v.videoWidth);
  c.width = w; c.height = h; const out = [];
  for (let i = 0; i < n; i++) {
    v.currentTime = (v.duration || 1) * (i + 0.5) / n;
    await new Promise(ok => { v.onseeked = ok; });
    c.getContext('2d').drawImage(v, 0, 0, w, h); out.push(c.toDataURL('image/jpeg', 0.9));
  }
  URL.revokeObjectURL(url);
  return out;
}

async function lmStats(text) {
  const { AutoTokenizer, AutoModelForCausalLM } = await tjs();
  const tok = await AutoTokenizer.from_pretrained(EVAL.models.text_lm), lm = await AutoModelForCausalLM.from_pretrained(EVAL.models.text_lm);
  const lps = [];
  for (const s of splitSentences(text).slice(0, 40)) {
    const enc = tok(s, { truncation: true, max_length: 128 });
    const ids = Array.from(enc.input_ids.data, Number); if (ids.length < 3) continue;
    const { logits } = await lm(enc); const V = logits.dims[2], L = logits.data, row = [];
    for (let t = 1; t < ids.length; t++) {
      let mx = -Infinity; const o = (t - 1) * V; for (let k = 0; k < V; k++) if (L[o + k] > mx) mx = L[o + k];
      let z = 0; for (let k = 0; k < V; k++) z += Math.exp(L[o + k] - mx);
      row.push(L[o + ids[t]] - mx - Math.log(z));
    }
    lps.push(row);
  }
  return textStats(lps);
}

function render(kind, ev) {
  const cal = calibrate(ev.classifier?.score ?? null, EVAL.modalities[kind], EVAL.uncertain_rule);
  const m = EVAL.modalities[kind].metrics;
  const lines = explain({ kind, scan: ev.scan, cal, classifier: ev.classifier, stats: ev.stats, frames: ev.frames, statsFailed: kind === 'text' && !ev.stats });
  const pct = x => (x * 100).toFixed(0) + '%';
  const raw = ev.classifier?.score, st = ev.stats || {};
  // data-* attributes carry the raw numbers for scripts/eval_detector.py (the monthly accuracy run); nothing is sent anywhere.
  $('#out').innerHTML = `<section class="card det-out" aria-live="polite" data-score="${raw == null ? '' : raw}" data-ppl="${st.perplexity ?? ''}" data-burst="${st.burstiness ?? ''}" data-error="${esc(ev.classifier?.error || '')}">
    <div class="verdict">${verdict(cal)}</div>
    <p>P(AI) ${cal.p == null ? 'not available' : (cal.calibrated ? pct(cal.p) : `${pct(cal.p)} <span class="pill unc">uncalibrated</span>`)} · 95% interval ${pct(cal.ci[0])}–${pct(cal.ci[1])}${cal.uncertain ? ` · <span class="pill unc">uncertain: ${esc(cal.reason || 'inside the uncertain band')}</span>` : ''}</p>
    <div class="meter" role="img" aria-label="Probability scale with the 95% interval"><div class="ci" style="left:${cal.ci[0] * 100}%;width:${(cal.ci[1] - cal.ci[0]) * 100}%"></div>${cal.p != null ? `<div class="pt" style="left:calc(${cal.p * 100}% - 1px)"></div>` : ''}</div>
    <p class="note">Green = likely human, grey = uncertain band, red = likely AI.</p>
    <p><b>Measured accuracy for ${kind}:</b> ${m ? `accuracy ${pct(m.accuracy)}, false-positive rate ${pct(m.false_positive_rate)}, AUROC ${m.auroc.toFixed(2)} (tested ${esc(m.test_date)}, ${m.n_ai} AI + ${m.n_human} human items)` : 'not measured yet. Until the first monthly evaluation every result is shown as uncertain.'}</p>
    <h3>Why</h3><ul>${lines.map(l => `<li>${esc(l)}</li>`).join('')}</ul>
    ${kind === 'text' ? `<p class="caveat">${esc(TEXT_CAVEAT)}</p>` : ''}</section>`;
}

async function run(e) {
  e.preventDefault();
  const kind = document.querySelector('input[name=kind]:checked').value;
  $('#out').innerHTML = ''; status('Working… (models download once, then run on this device)');
  const ev = {};
  try {
    if (kind === 'text') {
      const text = $('#text').value.trim(); if (!text) return status('Paste some text first.');
      try { const clf = await pipe('text-classification', EVAL.models.text_classifier); ev.classifier = { model: EVAL.models.text_classifier, score: aiScore(await clf(text.slice(0, 2000), { top_k: 2 })) }; }
      catch (err) { ev.classifier = { error: 'model unavailable: ' + String(err.message || err).slice(0, 80) }; }
      try { ev.stats = await lmStats(text); } catch { ev.stats = null; }
    } else {
      const f = $('#file').files[0]; if (!f) return status('Choose a file first.');
      ev.scan = scanBytes(new Uint8Array(await f.arrayBuffer()));
      try {
        if (kind === 'image') { const url = URL.createObjectURL(f); ev.classifier = { model: EVAL.models.image, score: await classifyImage(url) }; URL.revokeObjectURL(url); }
        else { const frames = await sampleFrames(f); const s = []; for (const fr of frames) s.push(await classifyImage(fr));
          ev.frames = s.length; ev.classifier = { model: EVAL.models.image, score: s.reduce((a, b) => a + b, 0) / s.length, min: Math.min(...s), max: Math.max(...s) }; }
      } catch (err) { ev.classifier = { error: 'model unavailable: ' + String(err.message || err).slice(0, 80) }; }
    }
    if (ev.classifier && ev.classifier.score == null && !ev.classifier.error) ev.classifier = { error: 'model returned no usable label' };
    if (ev.classifier?.error) { ev.classifier_error = ev.classifier.error; }
    render(kind, { ...ev, classifier: ev.classifier?.error ? { error: ev.classifier.error } : ev.classifier });
    status('Done. Nothing was uploaded.');
  } catch (err) { status('Error: ' + (err.message || err)); }
}

function setKind() {
  const k = document.querySelector('input[name=kind]:checked').value;
  $('#textwrap').hidden = k !== 'text'; $('#filewrap').hidden = k === 'text';
  $('#file').accept = k === 'image' ? 'image/*' : 'video/*';
  $('#caveat').hidden = k !== 'text';
}

EVAL = await (await fetch(ROOT + 'data/detector_eval.json', { cache: 'no-cache' })).json();
$('#upd').textContent = `Accuracy figures from data/detector_eval.json, updated ${EVAL.updated}.`;
$('#caveat').textContent = TEXT_CAVEAT;
document.querySelectorAll('input[name=kind]').forEach(r => r.addEventListener('change', setKind));
$('#form').addEventListener('submit', run);
setKind();
