// dpresearch single-page app: hash routing over the 13 tabs. Data is read from data/*.json (same origin only).
import { md, esc } from './md.js';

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

function inputCell(x, d = 0) { return x ? `<a href="${esc(x.source)}" title="${esc(x.date)}" rel="noopener" target="_blank">${num(x.value, d)}</a>` : '—'; }
function costCell(c) { return c && typeof c === 'object' ? `<a href="${esc(c.source)}" rel="noopener" target="_blank">$${num(c.in, 2)} / $${num(c.out, 2)}</a>` : esc(c || 'not published'); }

function sortable(table) {
  table.querySelectorAll('th').forEach((th, i) => th.addEventListener('click', () => {
    const tb = table.tBodies[0], rows = [...tb.rows], dir = th.dataset.dir === 'asc' ? -1 : 1; th.dataset.dir = dir === 1 ? 'asc' : 'desc';
    const val = r => { const t = r.cells[i]?.innerText.replace(/[$,▲▼]/g, '').trim(); const n = parseFloat(t); return isNaN(n) ? t : n; };
    rows.sort((a, b) => { const x = val(a), y = val(b); return (x > y ? 1 : x < y ? -1 : 0) * dir; }).forEach(r => tb.appendChild(r));
  }));
}

const R = {};
R.overview = async () => {
  const { snap } = await latestSnapshot(); const papers = await tryGet('data/papers_index.json'); const news = await tryGet('data/news.json');
  let h = head('overview', snap?.built);
  if (!snap) return h + empty('No ranking snapshot yet. The first DAILY run (3:47 AM Central) builds <code>data/rankings/&lt;date&gt;.json</code> from the Actions\' raw leaderboard data.');
  const movers = [...snap.models].filter(m => m.prev_rank != null && m.prev_rank !== m.rank).sort((a, b) => Math.abs(b.prev_rank - b.rank) - Math.abs(a.prev_rank - a.rank)).slice(0, 8);
  h += `<div class="grid"><section class="card"><h3>Top 10 models</h3><ol>${snap.models.slice(0, 10).map(m => `<li>${esc(m.model)} <span class="note">${esc(m.lab || '')}</span> ${mv(m.movement)}</li>`).join('')}</ol></section>
  <section class="card"><h3>Biggest movers</h3>${movers.length ? `<ul>${movers.map(m => `<li>${esc(m.model)} ${mv(m.movement)} <span class="note">#${m.prev_rank} → #${m.rank}</span></li>`).join('')}</ul>` : '<p class="note">No movement against the previous snapshot.</p>'}</section>
  <section class="card"><h3>Latest paper</h3>${papers?.papers?.length ? `<p><a href="#reports/${esc(papers.papers[0].path)}">${esc(papers.papers[0].title)}</a></p>` : '<p class="note">None yet.</p>'}</section></div>`;
  if (news?.items?.length) h += `<section class="card"><h3>Top news</h3><ol>${news.items.slice(0, 10).map(n => `<li>${esc(n.summary)} ${link('source', n.source)}</li>`).join('')}</ol></section>`;
  return h;
};

R.models = async () => {
  const { snap } = await latestSnapshot();
  let h = head('models', snap?.built);
  if (!snap) return h + empty('No snapshot yet.');
  const top = snap.models.slice(0, snap.display_top || 100);
  h += `<div class="controls"><input type="search" id="mf" placeholder="Filter models or labs" aria-label="Filter models"><span class="note">${snap.n_scored} models scored; showing top ${top.length}. Movement vs ${esc(snap.previous || 'no previous snapshot')}. Click a header to sort.</span></div>
  <div class="tablewrap"><table id="mt"><thead><tr><th>#</th><th>Move</th><th>Model</th><th>Lab</th><th>Modality</th><th>Released</th><th>Score</th><th>Arena Elo</th><th>AA index</th><th>OpenRouter share</th><th>Log ppl</th><th>$ in/out per 1M</th><th>Training FLOP</th><th>Recent</th></tr></thead><tbody>
  ${top.map(m => `<tr><td class="n">${m.rank}</td><td>${mv(m.movement)}</td><td>${esc(m.model)}${m.low_coverage ? ' <span class="pill unc" title="Scored on one input">1 input</span>' : ''}</td><td>${esc(m.lab || '—')}</td><td>${esc(m.modality || '—')}</td><td>${esc(m.release_date || '—')}</td>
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
    return h + (snap ? `<div class="grid">${snap.labs.slice(0, 30).map(l => `<a class="card" style="text-decoration:none;color:inherit" href="#lab/${encodeURIComponent(l.lab)}"><h3>${esc(l.lab)}</h3><p class="note">#${l.rank} · flagship ${esc(l.flagship_model)}</p></a>`).join('')}</div>` : empty('No snapshot yet.'));
  }
  const slug = arg.toLowerCase().replace(/[^a-z0-9]+/g, '-');
  const page = await tryGet(`data/labs/${slug}.json`);
  const l = snap?.labs.find(x => x.lab === arg);
  const models = snap?.models.filter(m => m.lab === arg) || [];
  let h = `<p><a href="#lab">← All labs</a></p><h1>${esc(arg)}</h1><p class="upd">Last updated: ${esc(page?.updated || snap?.built || 'not yet')}</p>`;
  if (l) h += `<p>Rank #${l.rank} ${mv(l.movement)} · flagship <b>${esc(l.flagship_model)}</b> (#${l.flagship_model_rank} of all models)</p>`;
  if (page?.summary) h += `<section class="card md">${md(page.summary)}</section>`;
  if (models.length) h += `<section class="card"><h3>Ranked models</h3><ul>${models.map(m => `<li>#${m.rank} ${esc(m.model)} ${mv(m.movement)}</li>`).join('')}</ul></section>`;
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
function pareto(snap) {
  const pts = snap.models.filter(m => typeof m.cost === 'object' && m.cost.out > 0);
  if (pts.length < 3) return '<p class="note">Fewer than 3 models with a published price: no chart.</p>';
  const W = Math.max(320, Math.min(1100, Math.round((document.querySelector('#main')?.clientWidth || 900) - 40))), H = W < 600 ? 300 : 380, L = 50, T = 20, B = 40, Rr = 20, xs = pts.map(m => Math.log10(m.cost.out));
  const x0 = Math.min(...xs), x1 = Math.max(...xs) || x0 + 1, x = v => L + (Math.log10(v) - x0) / ((x1 - x0) || 1) * (W - L - Rr), y = v => H - B - v * (H - T - B);
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Output price versus composite score" style="width:100%;height:auto"><line x1="${L}" y1="${H - B}" x2="${W - Rr}" y2="${H - B}" stroke="#ccc"/><line x1="${L}" y1="${T}" x2="${L}" y2="${H - B}" stroke="#ccc"/>`;
  s += `<text x="${W / 2}" y="${H - 6}" text-anchor="middle" font-size="12" fill="#5d6470">Output price, USD per 1M tokens (log scale)</text><text x="14" y="${H / 2}" transform="rotate(-90 14 ${H / 2})" text-anchor="middle" font-size="12" fill="#5d6470">Composite score</text>`;
  pts.forEach(m => { s += `<circle cx="${x(m.cost.out)}" cy="${y(m.composite_score)}" r="5" fill="#0f766e" fill-opacity=".7"><title>${esc(m.model)}: $${m.cost.out}/1M out, score ${m.composite_score}</title></circle>`; });
  return s + '</svg>';
}
R.charts = async () => {
  const idx = await tryGet('data/rankings/index.json'); const days = (idx?.snapshots || []).slice(-30);
  let h = head('charts', days[days.length - 1]);
  if (!days.length) return h + empty('Charts appear after the first snapshot; the bump chart needs at least two.');
  const snaps = (await Promise.all(days.map(d => tryGet(`data/rankings/${d}.json`)))).filter(Boolean);
  h += `<section class="card"><h2>Rank bump chart</h2><p class="note">${bumpHeadline(snaps)} Top 12 models in the newest snapshot, rank in each of the last ${snaps.length} snapshots; colour shows the lab.</p>${bump(days, snaps)}</section>`;
  h += `<section class="card"><h2>Price vs capability</h2>${pareto(snaps[snaps.length - 1])}</section>`;
  const bpb = await tryGet('data/bpb/estimates.json');
  h += `<section class="card"><h2>Bits per byte</h2>${bpb ? (bpb.insufficient_data ? `<p>Insufficient data: ${bpb.n_verified} verified points on ${esc(bpb.corpus)} (needs ${bpb.min_verified_points}).</p>` : bpbTable(bpb)) : '<p class="note">No estimate file yet.</p>'}</section>`;
  return h;
};
R.charts.after = bumpInteract;
function bpbTable(b) {
  return `<div class="tablewrap"><table><thead><tr><th>Model</th><th>Status</th><th>BPB</th><th>95% CI</th><th>Method / source</th></tr></thead><tbody>${b.rows.map(r => `<tr><td>${esc(r.model)}</td><td><span class="pill ${({ VERIFIED: 'ver', STALE: 'stale', ESTIMATED: 'est' })[r.status] || 'unc'}">${r.status}${r.status === 'VERIFIED' ? ' ✓' : ''}</span></td>
  <td class="n">${r.status === 'STALE' ? `${num(r.old_value, 3)} <span class="note">(${esc(r.old_date)})</span>` : num(r.point, 3)}</td><td class="n">${r.ci95 ? `${r.ci95[0]}–${r.ci95[1]}` : '—'}</td><td>${r.source ? link('source', r.source) : esc(r.method || '')}</td></tr>`).join('')}</tbody></table></div>`;
}

R['over-time'] = async () => {
  const mods = await Promise.all(['writing', 'images', 'video'].map(m => tryGet(`data/over_time/${m}.json`)));
  let h = head('over-time', mods.map(m => m?.updated).filter(Boolean).sort().pop());
  h += `<div class="grid">${mods.map(m => m && `<a class="card" style="text-decoration:none;color:inherit" href="pages/over-time/${m.modality}/"><h3>${esc(m.modality[0].toUpperCase() + m.modality.slice(1))}</h3><p>${esc(m.question)}</p><p class="note">${m.points.length} milestones · slider + compare mode →</p></a>`).join('')}</div>`;
  return h + '<p class="note">Media are embedded from or linked to their official sources, with credit. We host only text samples we generated ourselves (prompt stated) and small thumbnails we may use.</p>';
};

R.leaders = async () => {
  const d = await tryGet('data/statements.json');
  let h = head('leaders', d?.updated);
  if (!d?.statements?.length) return h + empty('No statements logged yet. Each entry links to the primary video or transcript.');
  const by = {}; d.statements.forEach(s => (by[s.speaker] ||= []).push(s));
  const topics = ['timelines', 'safety', 'openness'];
  h += `<section class="card"><h2>Position shifts</h2><p class="note">Each cell: the speaker's coded position on the topic, oldest → newest, with the date it was said.</p><div class="tablewrap"><table><thead><tr><th>Speaker</th>${topics.map(t => `<th>${t}</th>`).join('')}</tr></thead><tbody>
  ${Object.entries(by).map(([sp, arr]) => `<tr><td>${esc(sp)}<br><span class="note">${esc(arr[0].role)}</span></td>${topics.map(t => `<td>${arr.filter(s => s.position?.[t]).sort((a, b) => a.date.localeCompare(b.date)).map(s => `<a href="${esc(s.link)}" rel="noopener">${esc(s.position[t])}</a> <span class="note">${esc(s.date)}</span>`).join(' → ') || '—'}</td>`).join('')}</tr>`).join('')}</tbody></table></div></section>`;
  h += `<section class="card"><h2>All statements</h2><ul>${[...d.statements].sort((a, b) => b.date.localeCompare(a.date)).map(s => `<li><b>${esc(s.speaker)}</b> <span class="note">${esc(s.date)} · ${esc(s.setting)}</span><br>${s.kind === 'quote' ? `“${esc(s.text)}”` : esc(s.text) + ' <span class="note">(paraphrase)</span>'} ${link(s.link_kind || 'source', s.link)} ${s.topics.map(t => `<span class="pill">${esc(t)}</span>`).join(' ')}</li>`).join('')}</ul></section>`;
  return h;
};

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
  const e = await tryGet('data/detector_eval.json');
  return head('detector', e?.updated) + `<p>The detector runs entirely in your browser: files and text never leave your device.</p><p><a href="pages/detector/"><b>Open the detector →</b></a></p>
  <div class="tablewrap"><table><thead><tr><th>Modality</th><th>Status</th><th>Accuracy</th><th>False-positive rate</th><th>AUROC</th><th>Tested</th></tr></thead><tbody>${Object.entries(e?.modalities || {}).map(([k, v]) => `<tr><td>${k}</td><td>${v.status === 'evaluated' ? 'evaluated' : 'not evaluated yet: every result is UNCERTAIN'}</td><td class="n">${num(v.metrics?.accuracy, 3)}</td><td class="n">${num(v.metrics?.false_positive_rate, 3)}</td><td class="n">${num(v.metrics?.auroc, 3)}</td><td>${esc(v.metrics?.test_date || '—')}</td></tr>`).join('')}</tbody></table></div>`;
};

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
  h += `<section class="card"><h2>Rankings</h2><p>${esc(m.ranking.composite)} ${esc(m.ranking.normalization)}</p><ul>${Object.entries(w).map(([k, v]) => `<li><b>${k}</b>: weight ${v.weight}${v.transform ? ` (${v.transform} transform)` : ''}; source ${m.sources[v.source_key]?.url ? link(v.source_key, m.sources[v.source_key].url) : esc(v.source_key) + ' (not set: ' + esc(m.sources[v.source_key]?.status || '') + ')'}</li>`).join('')}</ul><p class="note">${esc(m.ranking.coverage_flag)}</p></section>`;
  h += `<section class="card"><h2>Bits per byte</h2><p>Corpus: <b>${esc(m.bpb.corpus.name)}</b>. ${esc(m.bpb.corpus.why)}</p><ul>${Object.entries(m.bpb.status_rules).map(([k, v]) => `<li><b>${k}</b>: ${esc(v)}</li>`).join('')}</ul><p>Estimator: ${esc(m.estimator.model)}. ${esc(m.estimator.ci)} ${m.estimator.bootstrap_samples} samples, seed ${m.estimator.seed}, at least ${m.estimator.min_verified_points} verified points. Fallback: ${esc(m.estimator.fallback)}</p></section>`;
  h += `<section class="card"><h2>Detector</h2><p>Models: ${Object.entries(e?.models || {}).map(([k, v]) => `${k} = <a href="https://huggingface.co/${esc(v)}">${esc(v)}</a>`).join(' · ')}. ${esc(e?.uncertain_rule?.weak_calibration || '')}</p></section>`;
  h += `<section class="card"><h2>Change log</h2><ul>${m.change_log.map(c => `<li>${esc(c.date)} · ${esc(c.field)}: ${esc(c.reason)}</li>`).join('')}</ul></section>`;
  return h;
};
R.charts.after = bumpInteract;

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
