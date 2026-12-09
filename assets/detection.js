// Detection research tracker: one card per technique, grouped by category, with accuracy, weaknesses and adoption (all sourced).
import { esc } from './md.js';
const ROOT = new URL('..', import.meta.url).href, $ = s => document.querySelector(s);
const CATS = { watermark: 'Watermarks (e.g. SynthID)', content_credentials: 'Content credentials (C2PA)', statistical_text: 'Statistical text detectors',
  image_video_forensics: 'Image & video forensics', captcha_bot_detection: 'CAPTCHA & bot detection', platform_labeling: 'Platform labeling policies' };
const a = (t, u) => `<a href="${esc(u)}" rel="noopener" target="_blank">${esc(t)}</a>`;
const r = await fetch(ROOT + 'data/detection/techniques.json', { cache: 'no-cache' });
const d = r.ok ? await r.json() : { techniques: [] };
$('#upd').textContent = `Last updated: ${d.updated || 'not yet (waiting for the first run)'}`;
$('#filter').innerHTML = `<option value="">All categories</option>` + Object.entries(CATS).map(([k, v]) => `<option value="${k}">${v}</option>`).join('');
function render() {
  const f = $('#filter').value, ts = d.techniques.filter(t => !f || t.category === f);
  $('#app').innerHTML = ts.length ? Object.entries(CATS).filter(([k]) => ts.some(t => t.category === k)).map(([k, v]) => `<h2>${v}</h2><div class="grid">${ts.filter(t => t.category === k).map(t => `
  <section class="card"><h3>${esc(t.name)}</h3><p>${esc(t.how_it_works)}</p>
  <p><b>Published accuracy:</b> ${esc(t.published_accuracy.text)} ${a('source', t.published_accuracy.source)}</p>
  <p><b>Known weaknesses:</b></p><ul>${t.weaknesses.map(w => `<li>${esc(w.text)} ${a('source', w.source)}</li>`).join('')}</ul>
  <p><b>Adoption:</b> ${esc(t.adoption.text)} ${a('source', t.adoption.source)}</p>
  <p class="note">Last change ${esc(t.last_change.date)}: ${esc(t.last_change.text)}</p></section>`).join('')}</div>`).join('')
    : '<div class="empty">No techniques logged yet. The AI Site & Detection desk adds one whenever something new is published.</div>';
}
$('#filter').addEventListener('change', render); render();
