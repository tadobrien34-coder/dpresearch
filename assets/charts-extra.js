// Two charts kept out of app.js: who said what when (Leaders tab) and every detector test score (Detector tab).
// Both: the finding is computed from the data, one tab stop with arrow keys between points, a table view, an info panel.
import { esc } from './md.js';
const DIM = '#5d6470', INK = '#16181d', GRID = '#eeebe4', ACC = '#0f766e', FADE = '#c9c6bd';
const KIND = { ai: { c: '#eb6834', t: 'AI-made' }, human: { c: '#2a78d6', t: 'Human-made' } };
const width = (max = 1100) => Math.max(300, Math.min(max, Math.round((document.querySelector('#main')?.clientWidth || 900) - 40)));
const day = s => Date.parse(s + 'T00:00:00Z');
const fmt = s => new Date(day(s)).toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' });
const list = a => a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1];
const count = n => ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten'][n] || String(n);

// ---------- statement timeline ----------
const TOPIC = { timelines: 'AI timelines', safety: 'safety', openness: 'openness', regulation: 'regulation', compute: 'chips and compute', jobs: 'jobs' };
let ST = null;
export function statementTopics(statements) {
  return Object.keys(TOPIC).map(t => {
    const by = {}; statements.filter(s => s.position?.[t]).forEach(s => (by[s.speaker] ||= new Set()).add(s.date));
    return { t, n: statements.filter(s => s.position?.[t]).length, people: Object.keys(by).length, repeat: Object.keys(by).filter(k => by[k].size > 1) };
  }).filter(x => x.n).sort((a, b) => b.repeat.length - a.repeat.length || b.n - a.n);
}
export function timelineSection(statements) {
  const topics = statementTopics(statements); if (!topics.length) return '';
  ST = { all: statements, topics, t: topics[0].t };
  return `<section class="card" id="stmt-timeline"><h2 class="st-title" id="stl-h"></h2>
  <p class="note st-sub">One row per speaker, one dot per logged statement. Filled dots are positions on the chosen topic; a line joins one person's positions, so you can follow them in order.</p>
  <div class="controls" role="group" aria-label="Topic">${topics.map(x => `<button type="button" class="ghost st-opt" data-t="${x.t}" aria-pressed="${x.t === ST.t}">${esc(x.t[0].toUpperCase() + x.t.slice(1))} (${x.n})</button>`).join('')}</div>
  <div class="bump-wrap" id="stl-plot"></div><div id="stl-read" class="x-read" aria-live="polite"></div>
  <details class="tview"><summary>Table view</summary><div class="tablewrap" id="stl-table"></div></details>
  <details class="tview"><summary>ⓘ How to read this and what it leaves out</summary><p class="note">The wording of each position is our short paraphrase, coded by the AI desk from the linked source (<a href="data/statements.json">statements.json</a>). The chart does not judge whether a position changed: open the dots in order and compare. Two statements by one person on one day are drawn one above the other.</p>
  <p class="note"><b>Limits.</b> Logging began on 9 December 2026, and earlier statements were added only when a later source pointed to them, so an empty stretch means nothing was logged, not that nothing was said. A speaker with more dots was covered more, not necessarily more talkative.</p></details></section>`;
}
function drawTimeline() {
  const { all, topics, t } = ST, info = topics.find(x => x.t === t), W = width(), narrow = W < 640;
  const names = [...new Set(all.map(s => s.speaker))], on = s => !!s.position?.[t];
  const c = n => new Set(all.filter(s => s.speaker === n && on(s)).map(s => s.date)).size;
  const lanes = names.filter(c).sort((a, b) => c(b) - c(a) || a.localeCompare(b));
  const L = narrow ? 8 : 168, R = 14, T = 24, row = narrow ? 46 : 32, H = T + lanes.length * row + 8;
  const ds = all.map(s => day(s.date)), d0 = Math.min(...ds) - 864e5, d1 = Math.max(...ds) + 864e5, x = d => L + 8 + (d - d0) / (d1 - d0) * (W - L - R - 8);
  const rep = info.repeat;
  document.querySelector('#stl-h').textContent = rep.length ? `On ${TOPIC[t]}, ${list(rep.slice(0, 3))}${rep.length > 3 ? ` and ${count(rep.length - 3)} other${rep.length > 4 ? 's' : ''}` : ''} went on record on more than one day.`
    : `On ${TOPIC[t]}, ${info.people === 1 ? 'one speaker has' : count(info.people) + ' speakers have'} gone on record, each on one day only.`;
  const pts = [];
  let s = `<svg class="x-svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="group" aria-label="Timeline of ${info.n} statements on ${esc(TOPIC[t])} by ${info.people} speakers. Use the arrow keys to move between statements. A table view follows.">`;
  const span = (d1 - d0) / 864e5, step = narrow ? 14 : 7;
  for (let k = 0; k * step < span; k++) { const d = d0 + (k * step + 1) * 864e5; if (d > d1) break;
    s += `<line x1="${x(d)}" x2="${x(d)}" y1="${T - 6}" y2="${H - 6}" stroke="${GRID}"/><text x="${x(d)}" y="12" font-size="11" text-anchor="${k ? 'middle' : 'start'}" fill="${DIM}">${fmt(new Date(d).toISOString().slice(0, 10))}</text>`; }
  lanes.forEach((n, i) => {
    const y = T + i * row + (narrow ? 32 : row / 2), mine = all.filter(q => q.speaker === n).sort((a, b) => a.date.localeCompare(b.date)), used = {};
    s += `<line x1="${L}" x2="${W - R}" y1="${y}" y2="${y}" stroke="${GRID}"/>` + `<text x="${narrow ? L : L - 10}" y="${narrow ? y - 15 : y + 4}" font-size="12.5" text-anchor="${narrow ? 'start' : 'end'}" fill="${INK}">${esc(n)}</text>`;
    const hit = mine.filter(on); if (hit.length > 1) s += `<line x1="${x(day(hit[0].date))}" x2="${x(day(hit[hit.length - 1].date))}" y1="${y}" y2="${y}" stroke="${ACC}" stroke-width="2"/>`;
    mine.forEach(q => { const k = used[q.date] = (used[q.date] ?? -1) + 1, cy = y - k * 10, cx = x(day(q.date));
      if (on(q)) pts.push({ q, cx, cy, y }); else s += `<circle cx="${cx}" cy="${cy}" r="3.5" fill="#fff" stroke="${FADE}" stroke-width="1.5"/>`; });
  });
  s += pts.map((p, i) => `<circle class="x-pt" data-i="${i}" tabindex="${i ? -1 : 0}" role="img" aria-label="${esc(`${p.q.speaker}, ${fmt(p.q.date)}: ${p.q.position[t]}`)}" cx="${p.cx.toFixed(1)}" cy="${p.cy.toFixed(1)}" r="6" fill="${ACC}" stroke="#fff" stroke-width="2"/>`).join('') + '</svg>';
  document.querySelector('#stl-plot').innerHTML = s;
  const read = p => { const own = pts.filter(o => o.q.speaker === p.q.speaker), k = own.indexOf(p);
    return `<b>${esc(p.q.speaker)}</b> <span class="note">${esc(p.q.role || '')} · position ${k + 1} of ${own.length} on ${esc(TOPIC[t])}</span>${own.slice(0, k + 1).slice(-2).map(o => `<p${o === p ? '' : ' class="note"'}><b>${fmt(o.q.date)}:</b> ${esc(o.q.position[t])} <a href="${esc(o.q.link)}" rel="noopener" target="_blank">source</a></p>`).join('')}`; };
  const first = pts.filter(p => rep.includes(p.q.speaker));
  interact(document.querySelector('#stl-plot svg'), pts, document.querySelector('#stl-read'), read, pts.indexOf(first.filter(p => p.q.speaker === first[0]?.q.speaker).pop()));
  document.querySelector('#stl-table').innerHTML = `<table><thead><tr><th>Date</th><th>Speaker</th><th>Position on ${esc(TOPIC[t])}</th></tr></thead><tbody>${pts.map(p => `<tr><td>${esc(p.q.date)}</td><td>${esc(p.q.speaker)}</td><td><a href="${esc(p.q.link)}" rel="noopener" target="_blank">${esc(p.q.position[t])}</a></td></tr>`).join('')}</tbody></table>`;
}
export function timelineAfter() {
  const root = document.querySelector('#stmt-timeline'); if (!root || !ST) return;
  root.querySelectorAll('[data-t]').forEach(b => b.addEventListener('click', () => { ST.t = b.dataset.t; root.querySelectorAll('[data-t]').forEach(o => o.setAttribute('aria-pressed', o === b)); drawTimeline(); }));
  drawTimeline(); onResize(drawTimeline, '#stmt-timeline');
}

// Shared pointer, tap and keyboard layer: nearest point within 26px; arrows move in drawing order; the last choice stays.
function interact(svg, pts, out, read, start = 0) {
  const show = i => { if (!pts[i]) return; svg.querySelectorAll('.on').forEach(e => e.classList.remove('on')); svg.querySelector(`[data-i="${i}"]`).classList.add('on'); out.innerHTML = read(pts[i]); };
  const near = e => { const r = svg.getBoundingClientRect(), k = svg.viewBox.baseVal.width / r.width, px = (e.clientX - r.left) * k, py = (e.clientY - r.top) * k; let b = -1, bd = 26;
    pts.forEach((p, i) => { const d = Math.hypot(p.cx - px, p.cy - py); if (d < bd) { bd = d; b = i; } }); return b; };
  svg.addEventListener('pointermove', e => { if (e.pointerType === 'mouse') show(near(e)); }); svg.addEventListener('click', e => show(near(e)));
  svg.addEventListener('focusin', e => show(+e.target.dataset.i));
  svg.addEventListener('keydown', e => { const i = +e.target.dataset.i, n = { ArrowRight: i + 1, ArrowDown: i + 1, ArrowLeft: i - 1, ArrowUp: i - 1, Home: 0, End: pts.length - 1 }[e.key]; if (n == null || !pts[n]) return;
    e.preventDefault(); e.target.tabIndex = -1; const el = svg.querySelector(`[data-i="${n}"]`); el.tabIndex = 0; el.focus(); });
  show(Math.max(0, start));
}
let resizer = null;
function onResize(draw, sel) {
  if (resizer) removeEventListener('resize', resizer);
  let w = innerWidth, id; resizer = () => { if (innerWidth === w) return; w = innerWidth; clearTimeout(id); id = setTimeout(() => { if (document.querySelector(sel)) draw(); }, 150); };
  addEventListener('resize', resizer);
}

// ---------- detector scores ----------
const GENRE = { ml_abstract: 'Research abstracts', encyclopedic: 'Encyclopedia entries', academic: 'Biomedical papers', essay: 'Essays (human side: non-native writers)', all: 'Research abstracts', image: 'Images' };
const logit = p => { const q = Math.min(1 - 1e-5, Math.max(1e-5, p)); return Math.log10(q / (1 - q)); };
const pctx = p => p < 0.001 || p > 0.999 ? (p * 100).toFixed(2) + '%' : p < 0.1 ? (p * 100).toFixed(1) + '%' : (p * 100).toFixed(0) + '%';
let DS = null;
export function scoreRows(run, mod, secondary) {
  const rows = run.rows.filter(r => r.modality === mod && r.score != null), gs = Object.keys(secondary?.by_genre || {});
  return gs.map(g => ({ g, ...secondary.by_genre[g], ai: rows.filter(r => r.label === 'ai' && (r.genre || 'all') === g), human: rows.filter(r => r.label === 'human' && (r.genre || 'all') === g) }));
}
export async function scoresSection(ev, load) {
  const mods = Object.entries(ev?.modalities || {}).filter(([, v]) => v.status === 'evaluated' && v.run);
  DS = []; for (const [mod, v] of mods) { const run = await load(v.run); if (run) DS.push({ mod, v, groups: scoreRows(run, mod, v.secondary) }); }
  return DS.map((d, i) => { const m = d.v.metrics, ci = m.primary_auroc_ci95;
    const title = d.v.usable_signal ? `The ${d.mod} score ${m.primary_auroc < 0.95 ? 'does separate AI from human items, but not cleanly' : 'separates AI from human items well on this test set'}.` : ci[1] < 0.5 ? `The ${d.mod} score points the wrong way: human items score higher than AI items.` : ci[0] > 0.5 ? `The ${d.mod} score is not usable yet: it ranks AI items higher, but the test is too small and the 50% line is wrong.`: `The ${d.mod} score cannot tell AI from human items.`;
    return `<section class="card x-scores" id="scores-${d.mod}"><h2 class="st-title">${title}</h2>
  <p class="note st-sub">Each dot is one test item, placed by how sure the classifier was that it is AI-made. A working detector would put orange on the right of the 50% line and blue on the left. It flagged ${Math.round(m.true_positive_rate * m.n_ai)} of ${m.n_ai} AI items and ${Math.round(m.false_positive_rate * m.n_human)} of ${m.n_human} human items.</p>
  <div class="legend" aria-hidden="true">${Object.values(KIND).map(k => `<span><i style="background:${k.c};border-radius:50%"></i>${k.t}</span>`).join('')}</div>
  <div class="bump-wrap" data-plot="${i}"></div><div class="x-read" data-read="${i}" aria-live="polite"></div>
  <details class="tview"><summary>Table view</summary><div class="tablewrap"><table><thead><tr><th>Group</th><th>AI items</th><th>AI flagged</th><th>Human items</th><th>Human flagged</th><th>AUROC (95% interval)</th></tr></thead><tbody>${d.groups.map(g => `<tr><td>${esc(GENRE[g.g === 'all' ? (d.mod === 'image' ? 'image' : 'all') : g.g] || g.g)}</td><td class="n">${g.ai.length}</td><td class="n">${g.ai.filter(r => r.score >= 0.5).length}</td><td class="n">${g.human.length}</td><td class="n">${g.human.filter(r => r.score >= 0.5).length}</td><td class="n">${g.auroc == null ? 'not measurable' : `${g.auroc.toFixed(2)} (${g.auroc_ci95[0].toFixed(2)}–${g.auroc_ci95[1].toFixed(2)})`}</td></tr>`).join('')}</tbody></table></div></details>
  <details class="tview"><summary>ⓘ What the numbers mean and how the test was done</summary><p class="note"><b>AUROC</b> is the chance that a randomly picked AI item scores higher than a randomly picked human one: 0.50 is a coin flip, 1.00 is perfect, below 0.50 means the order is backwards. Here it is ${m.primary_auroc.toFixed(2)} (95% interval ${ci[0].toFixed(2)} to ${ci[1].toFixed(2)})${d.groups.length > 1 ? ', comparing items only within the same kind of text' : ''}. We do not turn a backwards score around, because that would be tuning the detector on its own test.</p>
  <p class="note">The scale is stretched at both ends, because most scores sit very close to 0% or 100%; dots are spread up and down only so they do not hide each other. Classifier: <a href="https://huggingface.co/${esc(ev.models[d.mod === 'text' ? 'text_classifier' : 'image'])}" rel="noopener" target="_blank">${esc(ev.models[d.mod === 'text' ? 'text_classifier' : 'image'])}</a>. Test of ${esc(m.test_date)}: ${esc(d.v.test_set)}; <a href="${esc(d.v.run)}">every score</a>, <a href="data/detector_testset/manifest.json">test set and its rules</a>.</p></details></section>`; }).join('');
}
function drawScores() {
  DS.forEach((d, n) => {
    const box = document.querySelector(`[data-plot="${n}"]`); if (!box) return;
    const W = width(), narrow = W < 640, L = narrow ? 8 : 190, R = narrow ? 10 : 110, T = 24, B = 40, band = 44, head = narrow ? 20 : 8, gh = band * 2 + head + 10, H = T + d.groups.length * gh + B;
    const lo = -5, hi = 5, x = p => L + 6 + (logit(p) - lo) / (hi - lo) * (W - L - R - 12), pts = [];
    let s = `<svg class="x-svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="group" aria-label="Strip chart of ${d.v.metrics.n_ai + d.v.metrics.n_human} ${d.mod} detector scores, AI-made against human-made. Use the arrow keys to move between items. A table view follows.">`;
    (narrow ? [0.0001, 0.01, 0.5, 0.99, 0.9999] : [0.0001, 0.001, 0.01, 0.1, 0.5, 0.9, 0.99, 0.999, 0.9999]).forEach(p => { const half = p === 0.5;
      s += `<line x1="${x(p)}" x2="${x(p)}" y1="${T - 4}" y2="${H - B}" stroke="${half ? INK : GRID}" stroke-width="${half ? 1.5 : 1}"/><text x="${x(p)}" y="${H - B + 16}" font-size="11" text-anchor="middle" fill="${half ? INK : DIM}">${+(p * 100).toFixed(2)}%</text>`; });
    s += `<text x="${x(0.5) - 8}" y="12" font-size="11" text-anchor="end" fill="${DIM}">← called human</text><text x="${x(0.5) + 8}" y="12" font-size="11" fill="${DIM}">called AI →</text><text x="${L + 6}" y="${H - 6}" font-size="11" fill="${DIM}">Classifier's raw score for “AI-made”</text>`;
    d.groups.forEach((g, gi) => {
      const y0 = T + gi * gh + head, name = GENRE[g.g === 'all' ? (d.mod === 'image' ? 'image' : 'all') : g.g] || g.g, [n1, n2] = name.split(' (');
      if (gi) s += `<line x1="0" x2="${W}" y1="${y0 - head - 2}" y2="${y0 - head - 2}" stroke="${GRID}"/>`;
      s += narrow ? `<text x="${L}" y="${y0 - 5}" font-size="12.5" font-weight="700" fill="${INK}">${esc(n1)}</text>` : `<text x="0" y="${y0 + band - 2}" font-size="12.5" font-weight="700" fill="${INK}">${esc(n1)}</text>${n2 ? `<text x="0" y="${y0 + band + 14}" font-size="11" fill="${DIM}">${esc(n2.replace(')', ''))}</text>` : ''}`;
      ['ai', 'human'].forEach((k, ki) => { const cy0 = y0 + band * (ki + 0.5), taken = [];
        [...g[k]].sort((a, b) => a.score - b.score).forEach(r => { const cx = x(r.score); let off = 0;
          for (let t = 0; t < 9; t++) { off = (t % 2 ? 1 : -1) * Math.ceil(t / 2) * 4.6; if (!taken.some(o => Math.hypot(o[0] - cx, o[1] - off) < 6.5)) break; }
          taken.push([cx, off]); pts.push({ r, k, cx, cy: cy0 + off, g: n1 }); });
        const f = g[k].filter(r => r.score >= 0.5).length; if (!narrow) s += `<text x="${W}" y="${cy0 + 4}" text-anchor="end" font-size="11.5" fill="${INK}">${f} of ${g[k].length} flagged</text>`; });
    });
    s += pts.map((p, i) => `<circle class="x-pt" data-i="${i}" tabindex="${i ? -1 : 0}" role="img" aria-label="${KIND[p.k].t}, ${esc(p.g)}: ${pctx(p.r.score)}" cx="${p.cx.toFixed(1)}" cy="${p.cy.toFixed(1)}" r="4" fill="${KIND[p.k].c}" fill-opacity=".85" stroke="#fff"/>`).join('') + '</svg>';
    box.innerHTML = s;
    const src = r => r.link || r.url;
    interact(box.querySelector('svg'), pts, document.querySelector(`[data-read="${n}"]`), p => `<i style="background:${KIND[p.k].c}"></i><b>${pctx(p.r.score)}</b> · ${KIND[p.k].t}, ${esc(p.g.toLowerCase())} · ${esc(p.r.generator || p.r.title || p.r.id)}${src(p.r) ? ` <a href="${esc(src(p.r))}" rel="noopener" target="_blank">source</a>` : ''}${p.r.perplexity ? ` <span class="note">perplexity ${p.r.perplexity.toFixed(0)}</span>` : ''}`,
      pts.findIndex(p => p.k === 'human' && p.r.score === Math.max(...pts.filter(q => q.k === 'human').map(q => q.r.score))));
  });
}
export function scoresAfter() { if (!DS?.length) return; drawScores(); onResize(drawScores, '.x-scores'); }
