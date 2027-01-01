// dpresearch single-page app: hash routing over the 13 tabs. Data is read from data/*.json (same origin only).
import { md, esc } from './md.js';
import { timelineSection, timelineAfter, scoresSection, scoresAfter } from './charts-extra.js';
import { accuracyText } from './detector-core.js';

const BASE = new URL('..', import.meta.url).href;            // site root, works on GitHub Pages project paths
const get = async p => { const r = await fetch(BASE + p, { cache: 'no-cache' }); if (!r.ok) throw new Error(`${p}: ${r.status}`); return r.headers.get('content-type')?.includes('json') || p.endsWith('.json') ? r.json() : r.text(); };
const tryGet = p => get(p).catch(() => null);
const $ = s => document.querySelector(s);
const link = (txt, url) => url ? `<a href="${esc(url)}" rel="noopener" target="_blank">${esc(txt)}</a>` : esc(txt);
const num = (v, d = 0) => v == null || v === '' ? '—' : (typeof v === 'number' ? v.toLocaleString('en-US', { maximumFractionDigits: d }) : esc(v));
const mvClass = m => m === 'NEW' ? 'new' : m?.startsWith('▲') ? 'up' : m?.startsWith('▼') ? 'down' : 'same';
const mv = m => `<span class="mv ${mvClass(m)}">${esc(m || '–')}</span>`;
const empty = t => `<div class="empty">${t}</div>`;

const TABS = [
  ['overview', 'Overview', 'Which AI models and labs lead right now, what moved since the last snapshot, and why?'],
  ['models', 'Models', 'How do scorable AI models rank on a sourced composite of public leaderboards, and how did that change?'],
  ['labs', 'Labs', 'Which labs lead, judged by their best model, and what is each one known for?'],
  ['lab', 'Lab pages', 'What does each leading lab ship, claim and change over time?'],
  ['charts', 'Charts', 'What do our snapshots show when laid side by side over time?'],
  ['over-time', 'AI over time', 'How far has AI writing, image and video generation moved since the first notable release?'],
  ['leaders', 'Leaders & statements', 'What do lab CEOs and research leaders say in public, and how have their positions shifted?'],
  ['safety', 'Safety', 'What risks, incidents, lab frameworks and laws shape AI safety now?'],
  ['detection', 'Detection', 'Which techniques detect AI-generated content, how well do they work, and how widely are they used?'],
  ['detector', 'Detector', 'Can this file or text be told apart from human work, and how sure can we be?'],
  ['reports', 'Research reports', 'What did each daily, weekly and monthly paper find?'],
  ['predictions', 'Predictions', 'What did we predict, with what confidence, and how often were we right?'],
  ['method', 'Method', 'How is every number on this site produced, and what are its limits?'],
];

function head(id, updated) {
  const t = TABS.find(x => x[0] === id);
  return `<h1>${esc(t[1])}</h1><p class="q">${esc(t[2])}</p><p class="upd">Last updated: ${updated ? esc(updated) : 'not yet (waiting for the first run)'}</p>`;
}

async function latestSnapshot() {
  const idx = await tryGet('data/rankings/index.json');
  const days = idx?.snapshots || [];
  if (!days.length) return { snap: null, days };
  return { snap: await tryGet(`data/rankings/${days[days.length - 1]}.json`), days };
}

function inputCell(x, d = 0) { return x ? `<a href="${esc(x.source)}" title="${esc(x.date)}${x.carried ? ', carried forward: the model has since left this list' : ''}" rel="noopener" target="_blank">${num(x.value, d)}</a>${x.carried ? ` <span class="note">(${esc(x.date.slice(5))})</span>` : ''}` : '—'; }
function costCell(c) { return c && typeof c === 'object' ? `<a href="${esc(c.source)}" rel="noopener" target="_blank">$${num(c.in, 2)} / $${num(c.out, 2)}</a>` : esc(c || 'not published'); }

function sortable(table) {
  table.querySelectorAll('th').forEach((th, i) => th.addEventListener('click', () => {
    const tb = table.tBodies[0], rows = [...tb.rows], dir = th.dataset.dir === 'asc' ? -1 : 1; th.dataset.dir = dir === 1 ? 'asc' : 'desc';
    const val = r => { const t = r.cells[i]?.innerText.replace(/[$,▲▼]/g, '').trim(); const n = parseFloat(t); return isNaN(n) ? t : n; };
    rows.sort((a, b) => { const x = val(a), y = val(b); return (x > y ? 1 : x < y ? -1 : 0) * dir; }).forEach(r => tb.appendChild(r));
  }));
}

const R = {};
// The Overview reads data/latest_top.json (about 4 KB, written by scripts/build_index.py) and loads the full 0.4 MB snapshot
// only when that file is missing or older than the newest snapshot in index.json.
async function overviewTop() {
  const [top, idx] = await Promise.all([tryGet('data/latest_top.json'), tryGet('data/rankings/index.json')]);
  const last = idx?.snapshots?.at(-1);
  if (top && (!last || top.snapshot === last)) return { ...top, movers: top.movers };
  const { snap } = await latestSnapshot(); if (!snap) return null;
  return { ...snap, movers: snap.models.filter(m => m.prev_rank != null && m.prev_rank !== m.rank).sort((a, b) => Math.abs(b.prev_rank - b.rank) - Math.abs(a.prev_rank - a.rank)).slice(0, 8) };
}
// Since method 1.1.0 each move is split: this model's own new scores against rows entering or leaving the list around it.
const signed = n => n > 0 ? `+${n}` : n < 0 ? `−${-n}` : '0';
const moveWhy = m => m.movement_parts && m.prev_rank !== m.rank ? `new scores ${signed(m.movement_parts.scores)}, models entering or leaving ${signed(m.movement_parts.entries)}` : '';
const basisNote = s => s?.movement_basis?.startsWith('recomputed') ? `The ranking method or name list changed since the last snapshot, so the earlier ranks were recalculated the new way before comparing (${esc(s.movement_basis.replace('recomputed: ', ''))}).` : '';
R.overview = async () => {
  const [snap, papers, news] = await Promise.all([overviewTop(), tryGet('data/papers_index.json'), tryGet('data/news.json')]);
  let h = head('overview', snap?.built);
  if (!snap) return h + empty('No ranking snapshot yet. The first DAILY run (3:47 AM Central) builds <code>data/rankings/&lt;date&gt;.json</code> from the Actions\' raw leaderboard data.');
  const movers = snap.movers;
  h += `<div class="grid"><section class="card"><h2 class="h3">Top 10 models</h2><ol>${snap.models.slice(0, 10).map(m => `<li>${esc(m.model)} <span class="note">${esc(m.lab || '')}</span> ${mv(m.movement)}</li>`).join('')}</ol></section>
  <section class="card"><h2 class="h3">Biggest movers</h2>${movers.length ? `<ul>${movers.map(m => `<li>${esc(m.model)} ${mv(m.movement)} <span class="note">#${m.prev_rank} → #${m.rank}${moveWhy(m) ? ` (${moveWhy(m)})` : ''}</span></li>`).join('')}</ul>${basisNote(snap) ? `<p class="note">${basisNote(snap)}</p>` : ''}` : '<p class="note">No movement against the previous snapshot.</p>'}</section>
  <section class="card"><h2 class="h3">Latest paper</h2>${papers?.papers?.length ? `<p><a href="#reports/${esc(papers.papers[0].path)}">${esc(papers.papers[0].title)}</a></p>` : '<p class="note">None yet.</p>'}</section></div>`;
  if (news?.items?.length) h += `<section class="card"><h2 class="h3">Top news</h2><ol>${news.items.slice(0, 10).map(n => `<li>${esc(n.summary)} ${link('source', n.source)}</li>`).join('')}</ol></section>`;
  return h;
};

R.models = async () => {
  const { snap } = await latestSnapshot();
  let h = head('models', snap?.built);
  if (!snap) return h + empty('No snapshot yet.');
  const top = snap.models.slice(0, snap.display_top || 100);
  h += `<div class="controls"><input type="search" id="mf" placeholder="Filter models or labs" aria-label="Filter models"><span class="note">${snap.n_scored} models scored; showing top ${top.length}. Movement vs ${esc(snap.previous || 'no previous snapshot')}. Click a header to sort. ${basisNote(snap)}</span></div>
  <div class="tablewrap"><table id="mt"><thead><tr><th>#</th><th>Move</th><th>Model</th><th>Lab</th><th>Modality</th><th>Released</th><th>Score</th><th>Arena Elo</th><th>AA index</th><th>OpenRouter share</th><th>Log ppl</th><th>$ in/out per 1M</th><th>Training FLOP</th><th>Recent</th></tr></thead><tbody>
  ${top.map(m => `<tr><td class="n">${m.rank}</td><td${moveWhy(m) ? ` title="${moveWhy(m)}"` : ''}>${mv(m.movement)}</td><td>${esc(m.model)}${m.low_coverage ? ' <span class="pill unc" title="Scored on one input">1 input</span>' : ''}</td><td>${esc(m.lab || '—')}</td><td>${esc(m.modality || '—')}</td><td>${esc(m.release_date || '—')}</td>
  <td class="n">${num(m.composite_score, 3)}</td><td class="n">${inputCell(m.inputs.arena_elo)}</td><td class="n">${inputCell(m.inputs.aa_intelligence_index, 1)}</td><td class="n">${inputCell(m.inputs.openrouter_token_share, 4)}</td>
  <td class="n">${m.log_perplexity && typeof m.log_perplexity === 'object' ? inputCell(m.log_perplexity, 3) : esc(m.log_perplexity ?? '—')}</td><td class="n">${costCell(m.cost)}</td>
  <td class="n">${typeof m.training_compute === 'object' ? `<a href="${esc(m.training_compute.source)}">${Number(m.training_compute.flop).toExponential(1)}</a>` : esc(m.training_compute)}</td>
  <td>${m.recent ? link(m.recent.text, m.recent.link) : '—'}</td></tr>`).join('')}</tbody></table></div>`;
  return h;
};
R.models.after = () => { const t = $('#mt'); if (!t) return; sortable(t); $('#mf').addEventListener('input', e => { const q = e.target.value.toLowerCase(); [...t.tBodies[0].rows].forEach(r => r.hidden = q && !r.innerText.toLowerCase().includes(q)); }); };

R.labs = async () => {
  const { snap } = await latestSnapshot();
  let h = head('labs', snap?.built);
  if (!snap) return h + empty('No snapshot yet.');
  h += `<div class="tablewrap"><table id="lt"><thead><tr><th>#</th><th>Move</th><th>Lab</th><th>Flagship</th><th>Flagship rank</th><th>Reported users</th><th>Specialty</th><th>Flagship log ppl</th><th>Recent</th></tr></thead><tbody>
  ${snap.labs.slice(0, 100).map(l => `<tr><td class="n">${l.rank}</td><td>${mv(l.movement)}</td><td><a href="#lab/${encodeURIComponent(l.lab)}">${esc(l.lab)}</a></td><td>${esc(l.flagship_model)}</td><td class="n">${l.flagship_model_rank}</td>
  <td class="n">${typeof l.reported_users === 'object' ? `<a href="${esc(l.reported_users.source)}" title="${esc(l.reported_users.date)}">${num(l.reported_users.value)}</a>` : esc(l.reported_users)}</td><td>${esc(l.specialty || '—')}</td><td class="n">${esc(l.flagship_log_perplexity ?? '—')}</td><td>${l.recent ? link(l.recent.text, l.recent.link) : '—'}</td></tr>`).join('')}</tbody></table></div>`;
  return h;
};
R.labs.after = () => { const t = $('#lt'); if (t) sortable(t); };

R.lab = async (arg) => {
  const { snap } = await latestSnapshot();
  if (!arg) {
    let h = head('lab', snap?.built);
    return h + (snap ? `<div class="grid">${snap.labs.slice(0, 30).map(l => `<a class="card" style="text-decoration:none;color:inherit" href="#lab/${encodeURIComponent(l.lab)}"><h2 class="h3">${esc(l.lab)}</h2><p class="note">#${l.rank} · flagship ${esc(l.flagship_model)}</p></a>`).join('')}</div>` : empty('No snapshot yet.'));
  }
  const slug = arg.toLowerCase().replace(/[^a-z0-9]+/g, '-');
  const page = await tryGet(`data/labs/${slug}.json`);
  const l = snap?.labs.find(x => x.lab === arg);
  const models = snap?.models.filter(m => m.lab === arg) || [];
  let h = `<p><a href="#lab">← All labs</a></p><h1>${esc(arg)}</h1><p class="upd">Last updated: ${esc(page?.updated || snap?.built || 'not yet')}</p>`;
  if (l) h += `<p>Rank #${l.rank} ${mv(l.movement)} · flagship <b>${esc(l.flagship_model)}</b> (#${l.flagship_model_rank} of all models)</p>`;
  if (page?.summary) h += `<section class="card md">${md(page.summary)}</section>`;
  if (models.length) h += `<section class="card"><h2 class="h3">Ranked models</h2><ul>${models.map(m => `<li>#${m.rank} ${esc(m.model)} ${mv(m.movement)}</li>`).join('')}</ul></section>`;
  if (!page) h += empty('No lab profile yet. WEEKLY runs write deep dives for the top 3 labs and MONTHLY runs for the top 10 to <code>data/labs/&lt;slug&gt;.json</code>.');
  return h;
};

// Rank bump chart (UI_BACKLOG #1): colour = lab (3 validated slots + grey "other"), direct labels in ink with
// collision avoidance and leader lines, hover/focus highlights one model, tooltip lists its rank per snapshot,
// and a table view carries every value (relief for the two light slots under 3:1 contrast).
const LAB_COL = { OpenAI: '#257de0', Anthropic: '#f47230', Google: '#00b894' }, OTHER_COL = '#8a8f98';
const labCol = l => LAB_COL[l] || OTHER_COL;
function bump(days, snaps) {
  const latest = snaps[snaps.length - 1], top = latest.models.slice(0, 12);
  const avail = Math.round((document.querySelector('#main')?.clientWidth || 900) - 40);
  const W = Math.max(320, Math.min(1100, avail)), narrow = W < 600, fs = narrow ? 11 : 12;
  const L = 34, Rr = narrow ? 128 : 250, T = 14, B = 28, gap = fs + 4;
  const series = top.map((m, k) => ({ k, name: m.model, lab: m.lab, ranks: snaps.map(sn => sn.models.find(z => z.model === m.model)?.rank ?? null) }));
  const maxR = Math.min(25, Math.max(12, ...series.flatMap(z => z.ranks.filter(r => r != null && r <= 25))));
  const H = Math.max(260, T + B + (maxR - 1) * (narrow ? 15 : 17));
  const x = i => L + (snaps.length === 1 ? 0 : i * (W - L - Rr - 8) / (snaps.length - 1)), y = r => T + (r - 1) * (H - T - B) / (maxR - 1);
  // Label placement: start at each line's end, then push apart top-down and pull back up if the stack overflows.
  const labs = series.map(z => ({ z, y0: y(z.ranks[z.ranks.length - 1] ?? maxR) })).sort((a, b) => a.y0 - b.y0);
  labs.forEach((l, i) => { l.y = Math.max(l.y0, i ? labs[i - 1].y + gap : T); });
  for (let i = labs.length - 1; i >= 0; i--) { const lim = i === labs.length - 1 ? H - B : labs[i + 1].y - gap; if (labs[i].y > lim) labs[i].y = lim; }
  const maxCh = Math.floor((Rr - 26) / (fs * 0.56)), short = n0 => { const n = n0.replace(', Default Fallback', ''); return n.length > maxCh ? n.slice(0, maxCh - 1) + '…' : n; };
  const lx = x(snaps.length - 1);
  let s = `<svg class="bump" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="Rank bump chart: top 12 models in the ${esc(days[days.length - 1])} snapshot and their rank in each of the last ${snaps.length} snapshots. A table view follows.">`;
  for (let r = 1; r <= maxR; r++) if (r === 1 || r % 5 === 0) s += `<line x1="${L}" x2="${lx}" y1="${y(r)}" y2="${y(r)}" stroke="#eeebe4"/><text x="${L - 6}" y="${y(r) + 4}" text-anchor="end" font-size="11" fill="#5d6470">#${r}</text>`;
  days.forEach((d, i) => { const n = days.length - 1, st = Math.ceil(days.length / (narrow ? 4 : 8)); if ((i % st === 0 && (i === n || x(n) - x(i) >= 44)) || i === n) s += `<text x="${x(i)}" y="${H - 8}" font-size="11" text-anchor="middle" fill="#5d6470">${esc(d.slice(5))}</text>`; });
  labs.forEach(({ z, y: ly }) => {
    const c = labCol(z.lab), pts = z.ranks.map((r, i) => r != null && r <= maxR ? [x(i), y(r)] : null);
    let d = ''; pts.forEach((p, i) => { if (p) d += (d && pts[i - 1] ? 'L' : 'M') + p.map(v => v.toFixed(1)).join(','); });
    const last = pts[pts.length - 1];
    s += `<g class="bump-s" tabindex="0" data-k="${z.k}" aria-label="${esc(z.name)} (${esc(z.lab)}): ranks ${z.ranks.map(r => r ?? 'unranked').join(', ')}">`
      + `<path class="hit" d="${d}" fill="none" stroke="transparent" stroke-width="14"/>`
      + `<path class="ln" d="${d}" fill="none" stroke="${c}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`
      + pts.map(p => p ? `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="3.5" fill="${c}" stroke="#fff" stroke-width="2"/>` : '').join('')
      + (last ? `<path d="M${last[0] + 5},${last[1]}L${lx + 14},${ly}" stroke="#c9c6bd" fill="none"/>` : '')
      + `<circle cx="${lx + 19}" cy="${ly}" r="4" fill="${c}"/><text x="${lx + 27}" y="${ly + 4}" font-size="${fs}" fill="#16181d">${esc(short(z.name))}</text>`
      + `<rect x="${lx + 12}" y="${ly - gap / 2}" width="${Rr - 4}" height="${gap}" fill="transparent"/></g>`;
  });
  s += '</svg>';
  const used = [...new Set(series.map(z => LAB_COL[z.lab] ? z.lab : 'Other'))];
  const legend = `<div class="legend" aria-hidden="true">${used.map(l => `<span><i style="background:${LAB_COL[l] || OTHER_COL}"></i>${esc(l)}</span>`).join('')}</div>`;
  const table = `<details class="tview"><summary>Table view</summary><div class="tablewrap"><table><thead><tr><th>Model</th><th>Lab</th>${days.map(d => `<th>${esc(d.slice(5))}</th>`).join('')}</tr></thead><tbody>${series.map(z => `<tr><td>${esc(z.name)}</td><td>${esc(z.lab)}</td>${z.ranks.map(r => `<td>${r ?? '—'}</td>`).join('')}</tr>`).join('')}</tbody></table></div></details>`;
  window.__bump = { days, series };
  return `${legend}<p class="bump-tip" aria-live="polite"><span class="note">Hover, tap or tab to a line to see its rank in every snapshot.</span></p><div class="bump-wrap">${s}</div>${table}`;
}
function bumpHeadline(snaps) {
  const m = snaps[snaps.length - 1]?.models?.[0]; if (!m) return '';
  return `<b>${esc(m.model)} (${esc(m.lab)}) is #1${m.prev_rank && m.prev_rank !== 1 ? `, up from #${m.prev_rank}` : m.prev_rank === 1 ? ', unchanged' : ''}.</b>`;
}
function bumpInteract() {
  const wrap = document.querySelector('.bump-wrap'); if (!wrap || !window.__bump) return;
  const tip = document.querySelector('.bump-tip'), idle = tip.innerHTML, svg = wrap.querySelector('svg'), { days, series } = window.__bump;
  const show = g => {
    svg.classList.add('has-focus'); svg.querySelectorAll('.bump-s').forEach(e => e.classList.toggle('on', e === g));
    const z = series[+g.dataset.k];
    tip.innerHTML = `<i style="background:${labCol(z.lab)}"></i><b>${esc(z.name)}</b> <span class="note">${esc(z.lab)}</span><br>${z.ranks.map((r, i) => `${esc(days[i].slice(5))}: <b>${r == null ? '—' : '#' + r}</b>`).join(' · ')}`;
  };
  const hide = () => { svg.classList.remove('has-focus'); svg.querySelectorAll('.bump-s.on').forEach(e => e.classList.remove('on')); tip.innerHTML = idle; };
  svg.querySelectorAll('.bump-s').forEach(g => {
    g.addEventListener('pointerenter', () => show(g)); g.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') hide(); });
    g.addEventListener('focus', () => show(g)); g.addEventListener('blur', hide);
  });
  svg.addEventListener('keydown', e => { if (e.key === 'Escape') { document.activeElement?.blur(); hide(); } });
}
// Price vs capability Pareto (UI_BACKLOG #2, 2026-12-28): AA Intelligence Index against the OpenRouter list price for output
// tokens, one dot per model (its best-scoring effort setting, since the price per token is the same at every setting).
// Rows are joined only when the two feeds use the same model name once the vendor prefix, brackets and punctuation go.
const priceKey = s => s.replace(/^[^:]+: /, '').replace(/\([^)]*\)/g, '').toLowerCase().replace(/[^a-z0-9.+]+/g, '');
const bare = s => s.replace(/ \([^)]*\)$/, '');
const usd = v => '$' + (v < 1 ? (Math.abs(v * 100 - Math.round(v * 100)) < 1e-9 ? v.toFixed(2) : String(+v.toPrecision(3))) : v.toLocaleString('en-US', { minimumFractionDigits: v % 1 ? 2 : 0, maximumFractionDigits: 2 }));
function paretoData(aaRows, priceRows) {
  const price = new Map(), best = new Map();
  priceRows.filter(r => !r.model_id.includes(':') && r.price_out_usd_per_1m > 0).forEach(r => { const k = priceKey(r.model); if (!price.has(k)) price.set(k, r); });   // ":batch", ":free", ":tee" listings are other products
  aaRows.filter(r => typeof r.aa_intelligence_index === 'number').forEach(r => { const k = priceKey(r.model), b = best.get(k); if (!b || r.aa_intelligence_index > b.aa_intelligence_index) best.set(k, r); });
  const pts = [], missing = [];
  best.forEach((r, k) => { const p = price.get(k); if (p) pts.push({ name: r.model.replace(', Default Fallback', ''), lab: r.lab, v: r.aa_intelligence_index, p: p.price_out_usd_per_1m, pin: p.price_in_usd_per_1m }); else missing.push(bare(r.model)); });
  pts.sort((a, b) => a.p - b.p || b.v - a.v);
  let top = -Infinity; pts.forEach(q => { q.front = q.v > top; if (q.front) top = q.v; });
  return { pts, front: pts.filter(q => q.front), missing };
}
function paretoFinding({ pts, front }) {
  const lead = front[front.length - 1], pmax = pts[pts.length - 1].p, dear = pts.filter(q => q.p === pmax);
  const list = a => a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1];
  if (lead.p < pmax) return `Of ${pts.length} models, the most expensive ${dear.length > 1 ? 'do' : 'one does'} not score highest: ${esc(bare(lead.name))} scores ${lead.v} at ${usd(lead.p)} per million output tokens, ahead of ${list(dear.map(q => `${esc(bare(q.name))} (${q.v})`))} at ${usd(pmax)}.`;
  return `Of ${pts.length} models, the best scorer also costs the most: ${esc(bare(lead.name))} scores ${lead.v} at ${usd(lead.p)} per million output tokens.`;
}
function pareto(aa, pr) {
  const D = paretoData(aa.feed.rows, pr.feed.rows), { pts, front, missing } = D;
  if (pts.length < 3) return '<h2>Price vs capability</h2><p class="note">Fewer than 3 models with both a score and a list price: no chart.</p>';
  const W = Math.max(320, Math.min(1100, Math.round((document.querySelector('#main')?.clientWidth || 900) - 40))), narrow = W < 600;
  const H = narrow ? 380 : 440, L = 34, Rr = narrow ? 14 : 150, T = 26, B = 44, fs = narrow ? 11 : 12;
  const lead = front[front.length - 1], pmax = pts[pts.length - 1].p, vmax = Math.ceil((lead.v + 3) / 10) * 10;
  const l0 = Math.log10(pts[0].p * 0.8), l1 = Math.log10(pmax * 1.15);
  const x = v => L + (Math.log10(v) - l0) / (l1 - l0) * (W - L - Rr), y = v => H - B - v / vmax * (H - T - B);
  pts.forEach(q => { q.x = x(q.p); q.y = y(q.v); });
  let s = `<svg class="pareto" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="group" aria-label="Scatter chart of ${pts.length} models: output price per million tokens on a log scale against Artificial Analysis Intelligence Index, with a line through the ${front.length} models that no cheaper or equally priced model matches. A table view follows.">`;
  for (let v = 0; v <= vmax; v += 10) s += `<line x1="${L}" x2="${W - Rr}" y1="${y(v)}" y2="${y(v)}" stroke="${v ? '#eeebe4' : '#c9c6bd'}"/><text x="${L - 6}" y="${y(v) + 4}" text-anchor="end" font-size="11" fill="#5d6470">${v}</text>`;
  for (let e = -4; e <= 4; e++) (narrow ? [1] : [1, 3]).forEach(m => { const v = m * 10 ** e; if (Math.log10(v) < l0 || Math.log10(v) > l1) return;
    s += `<line x1="${x(v)}" x2="${x(v)}" y1="${H - B}" y2="${H - B + 4}" stroke="#c9c6bd"/><text x="${x(v)}" y="${H - B + 17}" font-size="11" text-anchor="middle" fill="#5d6470">${usd(v)}</text>`; });
  s += `<text x="${L - 26}" y="12" font-size="11" fill="#5d6470">Intelligence Index</text><text x="${W - Rr}" y="${H - 6}" text-anchor="end" font-size="11" fill="#5d6470">List price per million output tokens (log scale)</text>`;
  let d = `M${front[0].x.toFixed(1)},${front[0].y.toFixed(1)}`;
  front.forEach((q, i) => { if (i) d += `H${q.x.toFixed(1)}V${q.y.toFixed(1)}`; }); d += `H${x(pmax).toFixed(1)}`;
  s += `<path d="${d}" fill="none" stroke="#16181d" stroke-width="2" stroke-linejoin="round"/>`;
  const dot = (q, i) => `<circle data-i="${i}" ${q.front ? 'tabindex="0" role="img"' : ''} ${q.front ? `aria-label="${esc(q.name)} (${esc(q.lab)}): index ${q.v} at ${usd(q.p)}"` : ''} cx="${q.x.toFixed(1)}" cy="${q.y.toFixed(1)}" r="${q.front ? 5 : 4}" fill="${labCol(q.lab)}" fill-opacity="${q.front ? 1 : .5}" stroke="#fff" stroke-width="${q.front ? 2 : 1}"/>`;
  s += pts.map((q, i) => q.front ? '' : dot(q, i)).join('') + pts.map((q, i) => q.front ? dot(q, i) : '').join('');
  // Selective labels: the frontier from the top down; a label is drawn
  // only where it touches no other label, dot or stretch of the frontier line. Every value is in the readout and the table.
  const boxes = [], hits = (b, own) => b.x0 < L + 2 || b.x1 > W - 2 || b.y0 < 14 || boxes.some(o => b.x0 < o.x1 && b.x1 > o.x0 && b.y0 < o.y1 && b.y1 > o.y0)
    || pts.some(q => q !== own && q.x + 5 > b.x0 && q.x - 5 < b.x1 && q.y + 5 > b.y0 && q.y - 5 < b.y1)
    || front.some((q, i) => { const n = front[i + 1], x2 = n ? n.x : x(pmax); return (q.y > b.y0 && q.y < b.y1 && q.x < b.x1 && x2 > b.x0) || (n && n.x > b.x0 && n.x < b.x1 && n.y < b.y1 && q.y > b.y0); });
  const text = (q, tx, ty, an) => `<text x="${tx.toFixed(1)}" y="${ty.toFixed(1)}" font-size="${fs}" fill="#16181d" text-anchor="${an}"><tspan font-weight="700">${q.v}</tspan> ${esc(bare(q.name))}</text>`;
  if (!narrow) { let ly = -Infinity; pts.filter(q => q.p === pmax && q !== lead).forEach(q => { ly = Math.max(q.y + 4, ly + fs + 3); s += text(q, q.x + 10, ly, 'start'); }); }   // the dearest models sit at the right edge: labels go in the margin (phones: title and readout name them)
  const order = [lead, ...front.slice(0, -1).reverse()];
  order.forEach(q => {
    const txt = `${q.v} ${bare(q.name)}`, w = txt.length * fs * 0.56 + 4;
    const spots = [[q.x - 6, q.y - 7, 'end'], [q.x + 6, q.y - 7, 'start'], [q.x - 8, q.y + 4, 'end'], [q.x + 8, q.y + 4, 'start'], [q.x + 6, q.y + fs + 5, 'start'], [q.x + 5, q.y + fs + 5, 'end'], [q.x + 5, q.y + 2 * fs + 5, 'end'], [q.x + 5, q.y - 8, 'end']];
    for (const [tx, ty, an] of spots) {
      const b = { x0: an === 'end' ? tx - w : tx, x1: an === 'end' ? tx : tx + w, y0: ty - fs + 1, y1: ty + 3 };
      if (hits(b, q)) continue;
      boxes.push(b); s += text(q, tx, ty, an); break;
    }
  });
  s += '</svg>';
  const has = new Set(pts.map(q => LAB_COL[q.lab] ? q.lab : 'Other'));
  const legend = `<div class="legend" aria-hidden="true">${[...Object.keys(LAB_COL), 'Other'].filter(l => has.has(l)).map(l => `<span><i style="background:${LAB_COL[l] || OTHER_COL};border-radius:50%"></i>${esc(l)}</span>`).join('')}<span><i style="background:#16181d;height:2px;vertical-align:middle"></i>Best score available at or below each price</span></div>`;
  const cheap = pts.find(q => q.v >= lead.v * 2 / 3);
  window.__pareto = pts;
  return `<h2 class="st-title">${paretoFinding(D)}</h2>
  <p class="note st-sub">Every model with both an Artificial Analysis score and an OpenRouter list price (${esc(pr.rd)}). ${cheap && cheap !== lead ? `The cheapest one with at least two-thirds of the top score is ${esc(bare(cheap.name))}: ${cheap.v} at ${usd(cheap.p)}. ` : ''}Colour shows the lab.</p>
  ${legend}<p class="bump-tip pareto-tip" aria-live="polite"><span class="note">Point at, tap or tab to a dot to see its score and price.</span></p><div class="bump-wrap">${s}</div>
  <details class="tview"><summary>Table view (${pts.length} models)</summary><div class="tablewrap"><table><thead><tr><th>Model (best setting)</th><th>Lab</th><th>AA index</th><th>$ in per 1M</th><th>$ out per 1M</th><th>On the line?</th></tr></thead><tbody>${[...pts].sort((a, b) => b.v - a.v || a.p - b.p).map(q => `<tr><td>${esc(q.name)}</td><td>${esc(q.lab)}</td><td class="n">${q.v}</td><td class="n">${usd(q.pin)}</td><td class="n">${usd(q.p)}</td><td>${q.front ? 'yes' : 'no'}</td></tr>`).join('')}</tbody></table></div></details>
  <details class="tview"><summary>ⓘ What the axes mean and what is left out</summary><p class="note"><b>Up:</b> the Artificial Analysis Intelligence Index, a combined score on several language-model tests (<a href="https://artificialanalysis.ai/" rel="noopener" target="_blank">artificialanalysis.ai</a>, feed of ${esc(aa.rd)}). <b>Across:</b> the standard list price for one million output tokens, the text a model writes (<a href="https://openrouter.ai/api/v1/models" rel="noopener" target="_blank">OpenRouter</a>, ${esc(pr.rd)}); the scale is logarithmic, so equal distances are equal price ratios. <b>The line</b> passes through every model that beats all models at the same price or less. A dot below it means something cheaper, or equally priced, scores at least as well.</p>
  <p class="note"><b>Limits.</b> The price is per token, not per task: a high-effort setting writes more tokens, so a real job can cost more than this suggests. Each model appears once, at its best-scoring setting. Batch, free and private-hosting listings are left out. Models are matched by exact name; ${missing.length} scored model${missing.length === 1 ? ' has' : 's have'} no matching price and ${missing.length === 1 ? 'is' : 'are'} not shown${missing.length ? `: ${missing.map(esc).join(', ')}` : ''}. Small score gaps may be noise: the feed gives no error bars.</p></details>`;
}
function paretoInteract() {
  const svg = document.querySelector('svg.pareto'), pts = window.__pareto; if (!svg || !pts) return;
  const tip = document.querySelector('.pareto-tip'), idle = tip.innerHTML; let on = null;
  const show = q => {
    if (on === q) return; on = q; svg.querySelectorAll('circle.on').forEach(c => c.classList.remove('on'));
    if (!q) { tip.innerHTML = idle; return; }
    svg.querySelector(`circle[data-i="${pts.indexOf(q)}"]`).classList.add('on');
    tip.innerHTML = pts.filter(o => o.p === q.p && o.v === q.v).map(o => `<i style="background:${labCol(o.lab)};border-radius:50%"></i><b>${o.v} · ${usd(o.p)} out</b> (${usd(o.pin)} in) · ${esc(o.name)} <span class="note">${esc(o.lab)}${o.front ? ', on the line' : ''}</span>`).join('<br>');   // models can share one spot
  };
  const near = e => { const r = svg.getBoundingClientRect(), k = svg.viewBox.baseVal.width / r.width, px = (e.clientX - r.left) * k, py = (e.clientY - r.top) * k;
    const q = pts.reduce((a, b) => Math.hypot(b.x - px, b.y - py) < Math.hypot(a.x - px, a.y - py) ? b : a); show(Math.hypot(q.x - px, q.y - py) <= 28 ? q : null); };
  svg.addEventListener('pointermove', near); svg.addEventListener('pointerdown', near);
  svg.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') show(null); });
  svg.addEventListener('focusin', e => { const i = e.target.dataset?.i; if (i != null) show(pts[+i]); }); svg.addEventListener('focusout', () => show(null));
  svg.addEventListener('keydown', e => { if (e.key === 'Escape') { document.activeElement?.blur(); show(null); } });
}
async function paretoSection() {
  const aa = window.__stair?.[0], st = await tryGet('data/raw/_status.json');
  const day = st?.['api_prices/openrouter']?.at?.slice(0, 10);
  let pr = null; for (const rd of new Set([aa?.rd, day])) { if (rd && !pr) { const feed = await tryGet(`data/raw/api_prices/${rd}/openrouter.json`); if (feed?.rows) pr = { rd, feed }; } }
  return `<section class="card" id="pareto">${aa && pr ? pareto(aa, pr) : '<h2>Price vs capability</h2><p class="note">The score feed or the price feed could not be loaded.</p>'}</section>`;
}
// Frontier staircase (UI_BACKLOG #1, 2026-12-21): running best Artificial Analysis Intelligence Index by release date,
// read from ONE raw AA snapshot at a time (AA re-scales its index between feeds, so snapshots are never mixed).
// Every model in the feed is a faint dot (colour = lab); the step line is the upper envelope; each step is labelled.
const isoDay = s => Date.parse(s + 'T00:00:00Z');
function frontierSteps(rows) {
  const ok = rows.filter(r => typeof r.aa_intelligence_index === 'number' && /^\d{4}-\d\d-\d\d$/.test(r.release_date || ''))
    .sort((a, b) => a.release_date.localeCompare(b.release_date) || b.aa_intelligence_index - a.aa_intelligence_index);
  const steps = []; let best = -Infinity;
  ok.forEach(r => { if (r.aa_intelligence_index > best) { best = r.aa_intelligence_index; steps.push(r); } });
  return { ok, steps };
}
function stairFinding(ok, steps) {
  const lead = steps[steps.length - 1]; if (!lead) return '';
  const later = ok.filter(r => r.release_date > lead.release_date).sort((a, b) => b.aa_intelligence_index - a.aa_intelligence_index)[0];
  const nm = m => esc(m.model.replace(', Default Fallback', ''));
  return `${nm(lead)}, from ${esc(lead.lab)} (released ${esc(lead.release_date)}), still sets the frontier at ${lead.aa_intelligence_index}` +
    (later ? `: nothing released since scores higher; the closest is ${nm(later)} (${esc(later.release_date)}) at ${later.aa_intelligence_index}.` : '.');
}
function staircase(feed, day) {
  const { ok, steps } = frontierSteps(feed.rows || []);
  if (steps.length < 2) return { svg: '<p class="note">Fewer than 2 frontier steps in this feed: no chart.</p>', title: '', table: '' };
  const W = Math.max(320, Math.min(1100, Math.round((document.querySelector('#main')?.clientWidth || 900) - 40))), narrow = W < 600;
  const H = narrow ? 300 : 380, L = 34, Rr = narrow ? 10 : 16, T = 16, B = 30, fs = narrow ? 11 : 12;
  const t0 = isoDay(ok[0].release_date), t1 = Math.max(isoDay(day), isoDay(ok[ok.length - 1].release_date));
  const vmax = Math.ceil((steps[steps.length - 1].aa_intelligence_index + 5) / 10) * 10;
  const x = d => L + (isoDay(d) - t0) / ((t1 - t0) || 1) * (W - L - Rr), y = v => H - B - v / vmax * (H - T - B);
  let s = `<svg class="stair" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="Step chart of the best Artificial Analysis Intelligence Index among models released by each date, feed of ${esc(day)}; ${steps.length} steps. A table view follows.">`;
  for (let v = 0; v <= vmax; v += 10) s += `<line x1="${L}" x2="${W - Rr}" y1="${y(v)}" y2="${y(v)}" stroke="#eeebe4"/><text x="${L - 6}" y="${y(v) + 4}" text-anchor="end" font-size="11" fill="#5d6470">${v}</text>`;
  // month ticks: every month if the span is short, else quarters
  const span = (t1 - t0) / 864e5, stepM = span > 400 ? (narrow ? 6 : 3) : span > 150 ? (narrow ? 2 : 1) : 1;
  const d0 = new Date(t0); let m = new Date(Date.UTC(d0.getUTCFullYear(), d0.getUTCMonth() + 1, 1));
  while (m.getTime() <= t1) {
    if (m.getUTCMonth() % stepM === 0) { const lab = m.getUTCMonth() === 0 || !narrow ? m.toLocaleString('en-US', { month: 'short', timeZone: 'UTC' }) + (m.getUTCMonth() === 0 ? ' ' + m.getUTCFullYear() : '') : m.toLocaleString('en-US', { month: 'short', timeZone: 'UTC' });
      const xm = x(m.toISOString().slice(0, 10)); s += `<line x1="${xm}" x2="${xm}" y1="${H - B}" y2="${H - B + 4}" stroke="#c9c6bd"/><text x="${xm}" y="${H - 10}" font-size="11" text-anchor="middle" fill="#5d6470">${lab}</text>`; }
    m = new Date(Date.UTC(m.getUTCFullYear(), m.getUTCMonth() + 1, 1));
  }
  s += `<line x1="${L}" x2="${W - Rr}" y1="${H - B}" y2="${H - B}" stroke="#c9c6bd"/>`;
  ok.forEach(r => { s += `<circle class="st-dot" cx="${x(r.release_date).toFixed(1)}" cy="${y(r.aa_intelligence_index).toFixed(1)}" r="3" fill="${labCol(r.lab)}" fill-opacity=".35"><title>${esc(r.model)} (${esc(r.lab)}), released ${esc(r.release_date)}: ${r.aa_intelligence_index}</title></circle>`; });
  let d = '';
  steps.forEach((r, i) => { const px = x(r.release_date), py = y(r.aa_intelligence_index); d += i ? `V${py.toFixed(1)}` : `M${px.toFixed(1)},${py.toFixed(1)}`; const nx = i < steps.length - 1 ? x(steps[i + 1].release_date) : x(day); d += `H${nx.toFixed(1)}`; });
  s += `<path d="${d}" fill="none" stroke="#16181d" stroke-width="2" stroke-linejoin="round"/>`;
  // labels: upper-left of each step point (empty, since earlier steps are lower); flip right when they would cross the y-axis
  const maxCh = narrow ? 16 : 30, nm = r => { let n = r.model.replace(', Default Fallback', ''); if (narrow) n = n.replace(/ \([^)]*\)$/, ''); return n.length > maxCh ? n.slice(0, maxCh - 1) + '…' : n; };
  let prevY = Infinity;
  steps.forEach((r, i) => {
    const px = x(r.release_date), py = y(r.aa_intelligence_index), w = nm(r).length * fs * 0.56;
    let ly = py - 7; if (prevY - ly < fs + 2 && i) ly = prevY - (fs + 2); prevY = ly;
    const left = px - 6 - w >= L + 2, tx = left ? px - 6 : px + 6;
    s += `<g class="st-step" tabindex="0" aria-label="${esc(r.model)} (${esc(r.lab)}), released ${esc(r.release_date)}, index ${r.aa_intelligence_index}"><circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="4.5" fill="${labCol(r.lab)}" stroke="#fff" stroke-width="2"/><title>${esc(r.model)} (${esc(r.lab)}), released ${esc(r.release_date)}: ${r.aa_intelligence_index}</title>`
      + `<text x="${tx.toFixed(1)}" y="${(left ? ly : py + fs + 4).toFixed(1)}" font-size="${fs}" fill="#16181d" text-anchor="${left ? 'end' : 'start'}"><tspan font-weight="700">${r.aa_intelligence_index}</tspan> ${esc(nm(r))}</text></g>`;
  });
  s += '</svg>';
  const has = new Set(ok.map(r => LAB_COL[r.lab] ? r.lab : 'Other')), used = [...Object.keys(LAB_COL), 'Other'].filter(l => has.has(l));
  const legend = `<div class="legend" aria-hidden="true">${used.map(l => `<span><i style="background:${LAB_COL[l] || OTHER_COL}"></i>${esc(l)}</span>`).join('')}<span><i style="background:#16181d;height:2px;vertical-align:middle"></i>Frontier (running best)</span></div>`;
  const table = `<details class="tview"><summary>Table view (${steps.length} steps)</summary><div class="tablewrap"><table><thead><tr><th>Frontier since</th><th>Model</th><th>Lab</th><th>AA index</th><th>Gain</th></tr></thead><tbody>${steps.map((r, i) => `<tr><td>${esc(r.release_date)}</td><td>${esc(r.model)}</td><td>${esc(r.lab)}</td><td class="n">${r.aa_intelligence_index}</td><td class="n">${i ? '+' + (r.aa_intelligence_index - steps[i - 1].aa_intelligence_index) : '—'}</td></tr>`).join('')}</tbody></table></div></details>`;
  return { svg: `${legend}<div class="bump-wrap">${s}</div>`, title: stairFinding(ok, steps), table, n: ok.length, first: ok[0].release_date };
}
async function stairSection(days) {
  // Feed dates without loading the 360 KB ranking snapshots: latest AA fetch from data/raw/_status.json, oldest = first snapshot day.
  const st = await tryGet('data/raw/_status.json'), aa = st?.['leaderboards/artificial_analysis'];
  const cand = [aa?.ok && aa.at ? aa.at.slice(0, 10) : days[days.length - 1], days[0]];
  const opts = [...new Map((await Promise.all(cand.map(async rd => ({ rd, feed: await tryGet(`data/raw/leaderboards/${rd}/artificial_analysis.json`) })))).filter(o => o.feed?.rows).map(o => [o.rd, o])).values()];
  if (!opts.length) return '';
  window.__stair = opts;
  const btns = opts.length > 1 ? `<div class="controls" role="group" aria-label="AA feed">${opts.map((o, i) => `<button type="button" class="ghost st-opt" data-i="${i}" aria-pressed="${!i}">Feed ${esc(o.rd)}${i ? ' (oldest)' : ' (latest)'}</button>`).join('')}</div>` : '';
  const r0 = stairInner(0);
  return `<section class="card" id="stair"><h2 class="st-title">${r0.title}</h2><p class="note st-sub">${r0.sub}</p>${btns}<div class="st-body">${r0.body}</div>
  <details class="tview"><summary>ⓘ How this chart is built</summary><p class="note">Source: the Artificial Analysis free API feed (<a href="https://artificialanalysis.ai/api/v2/language/models/free" rel="noopener" target="_blank">artificialanalysis.ai</a>) as saved by our Actions in <code>data/raw/leaderboards/&lt;date&gt;/artificial_analysis.json</code>; release dates and index values are AA's. Models are sorted by release date and a step is drawn wherever a model beats every earlier release. Each view uses one feed only: AA re-scales its index between feeds (the 12-19 feed shrank from 189 to 88 rows and moved most scores down 1-5 points), so values from different feeds are not comparable. Limits: the feed lists only some older models, so early steps show the best model <i>still listed</i>, not the frontier at the time; models without an AA row (Arena-only rows, e.g. Gemini 4 Argon) are absent; effort variants count as separate models. This is not our composite score, which is a percentile within each snapshot and cannot show progress over time.</p></details></section>`;
}
function stairInner(i) {
  const o = window.__stair[i], r = staircase(o.feed, o.rd);
  return { title: r.title || 'Frontier staircase', sub: r.n ? `Best Artificial Analysis Intelligence Index among models released by each date, AA feed of ${esc(o.rd)} (${r.n} models with a release date, earliest ${esc(r.first)}). Dots are all models in the feed; colour shows the lab.` : '', body: r.svg + r.table };
}
function stairRender(i = 0) {
  const sec = document.querySelector('#stair'); if (!window.__stair?.[i] || !sec) return;
  const r = stairInner(i);
  sec.querySelector('.st-title').innerHTML = r.title; sec.querySelector('.st-sub').innerHTML = r.sub; sec.querySelector('.st-body').innerHTML = r.body;
  sec.querySelectorAll('.st-opt').forEach(b => b.setAttribute('aria-pressed', String(+b.dataset.i === i)));
}
async function chartsAfter() {
  document.querySelectorAll('.st-opt').forEach(b => b.addEventListener('click', () => stairRender(+b.dataset.i)));
  // The bump chart needs every ranking snapshot (~0.36 MB each), so it loads after the first paint instead of blocking it.
  const rest = document.querySelector('#charts-rest'), days = window.__chartDays || []; if (!rest) return;
  await new Promise(r => requestAnimationFrame(() => setTimeout(r, 50)));   // let the staircase paint first
  const snaps = (await Promise.all(days.map(d => tryGet(`data/rankings/${d}.json`)))).filter(Boolean);
  const bpb = await tryGet('data/bpb/estimates.json');
  const par = await paretoSection();
  if (!document.body.contains(rest)) return;
  let h = snaps.length ? `<section class="card"><h2>Rank bump chart</h2><p class="note">${bumpHeadline(snaps)} Top 12 models in the newest snapshot, rank in each of the last ${snaps.length} snapshots; colour shows the lab.</p>${bump(days, snaps)}</section>` : '<div class="banner">Could not load the ranking snapshots.</div>';
  h = par + h;
  h += `<section class="card"><h2>Bits per byte</h2>${bpb ? (bpb.insufficient_data ? `<p>Insufficient data: ${bpb.n_verified} verified points on ${esc(bpb.corpus)} (needs ${bpb.min_verified_points}).</p>` : bpbTable(bpb)) : '<p class="note">No estimate file yet.</p>'}</section>`;
  rest.innerHTML = h; rest.removeAttribute('aria-busy'); rest.style.minHeight = '';
  bumpInteract(); paretoInteract();
}
R.charts = async () => {
  const idx = await tryGet('data/rankings/index.json'); const days = (idx?.snapshots || []).slice(-30);
  let h = head('charts', days[days.length - 1]);
  if (!days.length) return h + empty('Charts appear after the first snapshot; the bump chart needs at least two.');
  window.__chartDays = days;
  h += await stairSection(days);
  h += `<div id="charts-rest" aria-busy="true" style="min-height:1200px"><p class="note">Loading ${days.length} ranking snapshots for the bump chart…</p></div>`;
  return h;
};
R.charts.after = chartsAfter;
function bpbTable(b) {
  return `<div class="tablewrap"><table><thead><tr><th>Model</th><th>Status</th><th>BPB</th><th>95% CI</th><th>Method / source</th></tr></thead><tbody>${b.rows.map(r => `<tr><td>${esc(r.model)}</td><td><span class="pill ${({ VERIFIED: 'ver', STALE: 'stale', ESTIMATED: 'est' })[r.status] || 'unc'}">${r.status}${r.status === 'VERIFIED' ? ' ✓' : ''}</span></td>
  <td class="n">${r.status === 'STALE' ? `${num(r.old_value, 3)} <span class="note">(${esc(r.old_date)})</span>` : num(r.point, 3)}</td><td class="n">${r.ci95 ? `${r.ci95[0]}–${r.ci95[1]}` : '—'}</td><td>${r.source ? link('source', r.source) : esc(r.method || '')}</td></tr>`).join('')}</tbody></table></div>`;
}

R['over-time'] = async () => {
  const mods = await Promise.all(['writing', 'images', 'video'].map(m => tryGet(`data/over_time/${m}.json`)));
  let h = head('over-time', mods.map(m => m?.updated).filter(Boolean).sort().pop());
  h += `<div class="grid">${mods.map(m => m && `<a class="card" style="text-decoration:none;color:inherit" href="pages/over-time/${m.modality}/"><h2 class="h3">${esc(m.modality[0].toUpperCase() + m.modality.slice(1))}</h2><p>${esc(m.question)}</p><p class="note">${m.points.length} milestones · slider + compare mode →</p></a>`).join('')}</div>`;
  return h + '<p class="note">Media are embedded from or linked to their official sources, with credit. We host only text samples we generated ourselves (prompt stated) and small thumbnails we may use.</p>';
};

R.leaders = async () => {
  const d = await tryGet('data/statements.json');
  let h = head('leaders', d?.updated);
  if (!d?.statements?.length) return h + empty('No statements logged yet. Each entry links to the primary video or transcript.');
  const by = {}; d.statements.forEach(s => (by[s.speaker] ||= []).push(s));
  const topics = ['timelines', 'safety', 'openness'];
  h += timelineSection(d.statements);
  h += `<section class="card"><h2>Every coded position</h2><p class="note">Each cell: the speaker's coded position on the topic, oldest → newest, with the date it was said.</p><div class="tablewrap"><table><thead><tr><th>Speaker</th>${topics.map(t => `<th>${t}</th>`).join('')}</tr></thead><tbody>
  ${Object.entries(by).map(([sp, arr]) => `<tr><td>${esc(sp)}<br><span class="note">${esc(arr[0].role)}</span></td>${topics.map(t => `<td>${arr.filter(s => s.position?.[t]).sort((a, b) => a.date.localeCompare(b.date)).map(s => `<a href="${esc(s.link)}" rel="noopener">${esc(s.position[t])}</a> <span class="note">${esc(s.date)}</span>`).join(' → ') || '—'}</td>`).join('')}</tr>`).join('')}</tbody></table></div></section>`;
  h += `<section class="card"><h2>All statements</h2><ul>${[...d.statements].sort((a, b) => b.date.localeCompare(a.date)).map(s => `<li><b>${esc(s.speaker)}</b> <span class="note">${esc(s.date)} · ${esc(s.setting)}</span><br>${s.kind === 'quote' ? (/["“]/.test(s.text) ? esc(s.text) : `“${esc(s.text)}”`) : esc(s.text) + ' <span class="note">(paraphrase)</span>'} ${link(s.link_kind || 'source', s.link)} ${s.topics.map(t => `<span class="pill">${esc(t)}</span>`).join(' ')}</li>`).join('')}</ul></section>`;
  return h;
};

R.leaders.after = timelineAfter;

R.safety = async () => {
  const d = await tryGet('data/safety.json');
  let h = head('safety', d?.updated);
  if (!d) return h + empty('No safety file.');
  const sec = (t, arr, f) => `<section class="card"><h2>${t}</h2>${arr.length ? `<ul>${arr.map(f).join('')}</ul>` : '<p class="note">Nothing logged yet.</p>'}</section>`;
  h += sec('Legislation', d.legislation, x => `<li><b>${esc(x.name)}</b> (${esc(x.jurisdiction)}): ${esc(x.status)} as of ${esc(x.status_date)} · ${link('official text', x.official_link)}</li>`);
  h += sec('Lab frameworks', d.frameworks, x => `<li>${esc(x.lab)}: ${link(`${x.name} v${x.version}`, x.link)} <span class="note">${esc(x.date)}</span></li>`);
  h += sec('Incidents', d.incidents, x => `<li><span class="note">${esc(x.date)}</span> ${esc(x.summary)} ${link('source', x.source)}</li>`);
  return h;
};

R.detection = async () => {
  const d = await tryGet('data/detection/techniques.json');
  return head('detection', d?.updated) + `<p><a href="pages/detection/">Open the full technique tracker →</a></p>` + (d?.techniques?.length ? `<ul>${d.techniques.map(t => `<li><b>${esc(t.name)}</b> <span class="pill">${esc(t.category.replace(/_/g, ' '))}</span> ${esc(t.last_change.text)}</li>`).join('')}</ul>` : empty('No techniques logged yet.'));
};
R.detector = async () => {
  const e = await tryGet('data/detector_eval.json'), mods = Object.entries(e?.modalities || {}), ci = v => v ? ` <span class="note">(${v.map(x => x.toFixed(2)).join('–')})</span>` : '';
  const state = v => v.status !== 'evaluated' ? `not evaluated: every result is Uncertain${v.why ? `. ${esc(v.why)}` : ''}` : v.usable_signal ? 'evaluated' : '<b>no usable signal</b>: every result is Uncertain';
  let h = head('detector', e?.updated) + `<p>The detector runs entirely in your browser: files and text never leave your device.</p><p><a href="pages/detector/"><b>Open the detector →</b></a></p>`;
  h += await scoresSection(e, tryGet);
  h += `<section class="card"><h2>Measured accuracy</h2>${mods.filter(([, v]) => v.metrics).map(([k, v]) => `<p><b>${k[0].toUpperCase() + k.slice(1)}:</b> ${esc(accuracyText(v.metrics))}</p>`).join('')}
  <div class="tablewrap"><table><thead><tr><th>Input</th><th>Accuracy</th><th>False-positive rate</th><th>AUROC</th><th>Tested</th><th>Status</th></tr></thead><tbody>${mods.map(([k, v]) => `<tr><td>${k}</td><td class="n">${num(v.metrics?.accuracy, 3)}</td><td class="n">${num(v.metrics?.false_positive_rate, 3)}</td><td class="n">${num(v.metrics?.primary_auroc ?? v.metrics?.auroc, 2)}${ci(v.metrics?.primary_auroc_ci95)}</td><td>${esc(v.metrics?.test_date || '—')}</td><td>${state(v)}</td></tr>`).join('')}</tbody></table></div></section>`;
  if (e?.history?.length) h += `<section class="card"><h2>Every test so far</h2><div class="tablewrap"><table><thead><tr><th>Test</th><th>Input</th><th>AI items</th><th>Human items</th><th>AUROC (95% interval)</th><th>Test set</th></tr></thead><tbody>${[...e.history].reverse().map(x => `<tr><td><a href="${esc(x.run)}">${esc(x.date)}</a></td><td>${esc(x.modality)}</td><td class="n">${x.n_ai}</td><td class="n">${x.n_human}</td><td class="n">${x.primary_auroc.toFixed(2)}${ci(x.primary_auroc_ci95)}</td><td>${esc(x.test_set)}</td></tr>`).join('')}</tbody></table></div><p class="note">Test sets change between tests, so a change in AUROC is not by itself a change in the detector.</p></section>`;
  return h;
};
R.detector.after = scoresAfter;

R.reports = async (arg) => {
  const idx = await tryGet('data/papers_index.json');
  if (arg) {
    const txt = await tryGet(arg);
    return `<p><a href="#reports">← All reports</a> · <a href="${esc(arg)}">Markdown</a></p><article class="md">${txt ? md(txt) : 'Not found.'}</article>`;
  }
  let h = head('reports', idx?.updated);
  if (!idx?.papers?.length) return h + empty('No papers yet. The first DAILY paper is due by 9:00 AM Central after the first run.');
  for (const tier of ['DAILY', 'WEEKLY', 'MONTHLY']) {
    const ps = idx.papers.filter(p => p.tier === tier);
    if (ps.length) h += `<section class="card"><h2>${tier[0] + tier.slice(1).toLowerCase()}</h2><ul>${ps.map(p => `<li><a href="#reports/${esc(p.path)}">${esc(p.date)}: ${esc(p.title)}</a> <span class="note">${p.words.toLocaleString()} words${p.incomplete ? ' · incomplete' : ''}</span></li>`).join('')}</ul></section>`;
  }
  return h;
};

R.predictions = async () => {
  const d = await tryGet('data/predictions.json');
  let h = head('predictions', d?.updated);
  const ps = d?.predictions || [];
  if (!ps.length) return h + empty('No predictions logged yet. Predictions are logged before the event and never edited.');
  const done = ps.filter(p => p.status === 'right' || p.status === 'wrong');
  const brier = done.length ? done.reduce((s, p) => s + (p.probability - (p.status === 'right' ? 1 : 0)) ** 2, 0) / done.length : null;
  h += `<p>${done.length} resolved · hit rate ${done.length ? (done.filter(p => p.status === 'right').length / done.length * 100).toFixed(0) + '%' : '—'} · Brier ${brier == null ? '—' : brier.toFixed(3)} (lower is better; 0.25 = always saying 50%)</p>`;
  h += `<div class="tablewrap"><table><thead><tr><th>Made</th><th>Prediction</th><th>P</th><th>Resolve by</th><th>Status</th></tr></thead><tbody>${ps.map(p => `<tr><td>${esc(p.made)}</td><td>${esc(p.statement)}</td><td class="n">${Math.round(p.probability * 100)}%</td><td>${esc(p.resolve_by)}</td><td>${esc(p.status)}${p.resolution ? ' ' + link('why', p.resolution) : ''}</td></tr>`).join('')}</tbody></table></div>`;
  return h;
};

R.method = async () => {
  const [m, e] = await Promise.all([tryGet('ai_method.json'), tryGet('data/detector_eval.json')]);
  let h = head('method', m?.updated);
  if (!m) return h;
  const w = m.ranking.inputs;
  h += `<section class="card"><h2>Rankings</h2><p>${esc(m.ranking.composite)} ${esc(m.ranking.normalization)}</p><ul>${Object.entries(w).map(([k, v]) => `<li><b>${k}</b>: weight ${v.weight}${v.transform ? ` (${v.transform} transform)` : ''}; source ${m.sources[v.source_key]?.url ? link(v.source_key, m.sources[v.source_key].url) : esc(v.source_key) + ' (not set: ' + esc(m.sources[v.source_key]?.status || '') + ')'}</li>`).join('')}</ul><p class="note">${esc(m.ranking.coverage_flag)}</p>${m.ranking.carry_forward ? `<p class="note">${esc(m.ranking.carry_forward)}</p>` : ''}
  ${m.ranking.movement?.parts ? `<p>Each change in rank is split in two: the model's own new scores, and models entering or leaving the list around it. When the method or the name list changes, the earlier ranks are recalculated the new way first, so the arrows compare like with like. Method version ${esc(m.version)}.</p>` : ''}</section>`;
  h += `<section class="card"><h2>Bits per byte</h2><p>Corpus: <b>${esc(m.bpb.corpus.name)}</b>. ${esc(m.bpb.corpus.why)}</p><ul>${Object.entries(m.bpb.status_rules).map(([k, v]) => `<li><b>${k}</b>: ${esc(v)}</li>`).join('')}</ul><p>Estimator: ${esc(m.estimator.model)}. ${esc(m.estimator.ci)} ${m.estimator.bootstrap_samples} samples, seed ${m.estimator.seed}, at least ${m.estimator.min_verified_points} verified points. Fallback: ${esc(m.estimator.fallback)}</p></section>`;
  h += `<section class="card"><h2>Detector</h2><p>Models: ${Object.entries(e?.models || {}).map(([k, v]) => `${k} = <a href="https://huggingface.co/${esc(v)}">${esc(v)}</a>`).join(' · ')}. ${esc(e?.uncertain_rule?.weak_calibration || '')} ${esc(e?.uncertain_rule?.no_signal || '')}</p></section>`;
  h += `<section class="card"><h2>Change log</h2><ul>${m.change_log.map(c => `<li>${esc(c.date)} · ${esc(c.field)}: ${esc(c.reason)}</li>`).join('')}</ul></section>`;
  return h;
};
R.charts.after = chartsAfter;

async function route() {
  const [id, ...rest] = (location.hash.slice(1) || 'overview').split('/');
  const tab = TABS.find(t => t[0] === id) ? id : 'overview';
  const arg = decodeURIComponent(rest.join('/'));
  document.querySelectorAll('nav.tabs a').forEach(a => {
    if (a.dataset.id === tab) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
  });
  const main = $('#main'); main.innerHTML = '<p class="note">Loading…</p>';
  try { main.innerHTML = await R[tab](arg); R[tab].after?.(); }
  catch (e) { main.innerHTML = head(tab) + `<div class="banner">Could not load data: ${esc(e.message)}</div>`; }
  document.title = `${TABS.find(t => t[0] === tab)[1]} · dpresearch`;
  main.focus({ preventScroll: true });
}

$('#tabs').innerHTML = TABS.map(([id, label]) => `<a href="#${id}" data-id="${id}">${label}</a>`).join('');
addEventListener('hashchange', route);
route();
