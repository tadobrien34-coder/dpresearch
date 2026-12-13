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
  ['models', 'Models', 'Which AI models do people prefer in blind head-to-head votes (LMArena), and how do they score on an independent benchmark index?'],
  ['labs', 'Labs', 'Which labs lead, judged by their best model in blind human-preference votes (LMArena), and what is each one known for?'],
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
  const t = TABS.find(x => x[0] === id); if (!t) return '';
  return `<h1>${esc(t[1])}</h1><p class="q">${esc(t[2])}</p><p class="upd">Last updated: ${updated ? esc(updated) : 'not yet (waiting for the first run)'}</p>`;
}

async function latestSnapshot() {
  const idx = await tryGet('data/rankings/index.json');
  const days = idx?.snapshots || [];
  if (!days.length) return { snap: null, days };
  return { snap: await tryGet(`data/rankings/${days[days.length - 1]}.json`), days };
}

function inputCell(x, d = 0) { return x ? `<a href="${esc(x.source)}" title="${esc(x.date)}" rel="noopener" target="_blank">${num(x.value, d)}</a>` : '—'; }
// Column header with an info button (plain-words explanation). Click toggles; Esc or a click elsewhere closes.
const th = (label, tip) => `<th scope="col">${label}<button type="button" class="info" aria-label="About ${esc(label)}" aria-expanded="false">i</button><span class="tip" role="tooltip">${tip}</span></th>`;
document.addEventListener('click', e => {
  const b = e.target.closest('button.info');
  document.querySelectorAll('button.info[aria-expanded="true"]').forEach(x => { if (x !== b) x.setAttribute('aria-expanded', 'false'); });
  if (b) { e.stopPropagation(); b.setAttribute('aria-expanded', b.getAttribute('aria-expanded') === 'true' ? 'false' : 'true'); }
}, true);
addEventListener('keydown', e => { if (e.key === 'Escape') document.querySelectorAll('button.info[aria-expanded="true"]').forEach(x => x.setAttribute('aria-expanded', 'false')); });
const arenaSorted = snap => snap.models.filter(m => m.arena_rank != null).sort((a, b) => a.arena_rank - b.arena_rank || b.inputs.arena_elo.value - a.inputs.arena_elo.value);
// Labs in Arena order: each lab's flagship = its best Arena-ranked model; ties in flagship rank share a lab rank.
function arenaLabs(snap) {
  const seen = new Map(); arenaSorted(snap).forEach(m => { if (m.lab && !seen.has(m.lab)) seen.set(m.lab, m); });
  const extra = Object.fromEntries(snap.labs.map(l => [l.lab, l])); const fl = [...seen.values()];
  return fl.map(m => ({ ...(extra[m.lab] || {}), lab: m.lab, flag: m, arenaLabRank: 1 + fl.filter(o => o.arena_rank < m.arena_rank).length }));
}
function ciCell(a) {
  return a && a.rating_lower != null && a.rating_upper != null ? `<a href="${esc(a.source)}" title="${esc(a.date)}" rel="noopener" target="_blank">${num(a.rating_lower)}–${num(a.rating_upper)}</a>` : '<span class="note">not in snapshot</span>';
}
const modelHref = m => `#model/${encodeURIComponent(m.model)}`;
// Chart dots: an SVG link per model (click = model page) with a visible tooltip on hover or keyboard focus.
function dotTip(m, extra) {
  const a = m.inputs.arena_elo, aa = m.inputs.aa_intelligence_index;
  return [m.model + (m.lab ? ` · ${m.lab}` : ''), extra, a ? `Arena #${m.arena_rank ?? '—'} · rating ${Math.round(a.value)}` : null, aa ? `AA index ${aa.value}` : null,
    typeof m.cost === 'object' ? `$${num(m.cost.in, 2)} in / $${num(m.cost.out, 2)} out per 1M tokens` : null, 'Click for details'].filter(Boolean).join('\n');
}
const dot = (m, cx, cy, r, fill, extra = '', label = '') => { const t = dotTip(m, extra);
  return `<a class="dot" href="${modelHref(m)}" data-tip="${esc(t)}" aria-label="${esc(t.replace(/\n/g, '. '))}"><circle cx="${cx}" cy="${cy}" r="${r + 2}" fill="transparent"/><circle class="v" cx="${cx}" cy="${cy}" r="${r}" fill="${fill}" fill-opacity=".8"/>${label}</a>`; };
function placeTip(e) {
  const a = e.target.closest?.('a.dot'); if (!a) return;
  const box = a.closest('.chartbox'), tip = box?.querySelector('.ctip'); if (!tip) return;
  tip.textContent = a.dataset.tip; tip.hidden = false;
  const r = a.querySelector('.v').getBoundingClientRect(), b = box.getBoundingClientRect();
  let x = r.right - b.left + 8; if (x + tip.offsetWidth > b.width) x = r.left - b.left - tip.offsetWidth - 8;
  tip.style.left = Math.max(0, x) + 'px'; tip.style.top = Math.max(0, r.top - b.top + r.height / 2 - tip.offsetHeight / 2) + 'px';
}
function hideTip(e) { const a = e.target.closest?.('a.dot'); if (a && !a.contains(e.relatedTarget)) { const t = a.closest('.chartbox')?.querySelector('.ctip'); if (t) t.hidden = true; } }
document.addEventListener('pointerover', placeTip); document.addEventListener('focusin', placeTip);
document.addEventListener('pointerout', hideTip); document.addEventListener('focusout', hideTip);
const chartbox = svg => `<div class="chartbox">${svg}<div class="ctip" role="tooltip" hidden></div></div>`;
function modelCell(m) {
  const v = Object.values(m.inputs).filter(x => x?.variant).map(x => x.variant);
  return `<a href="${modelHref(m)}">${esc(m.model)}</a>` + (m.variants > 1 ? ` <span class="note" title="Best setting used: ${esc([...new Set(v)].join('; ') || m.model)}">${m.variants} settings</span>` : '');
}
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
  const ranked = arenaSorted(snap); const step = m => parseInt((m.arena_movement || '').slice(1)) || 0;
  const movers = ranked.filter(m => /^[▲▼]/.test(m.arena_movement || '')).sort((a, b) => step(b) - step(a)).slice(0, 8);
  const a0 = ranked[0]?.inputs.arena_elo;
  h += `<div class="grid"><section class="card"><h3>Top 10 models by human preference</h3><ol>${ranked.slice(0, 10).map(m => `<li value="${m.arena_rank}">${esc(m.model)} <span class="note">${esc(m.lab || '')}</span> ${inputCell(m.inputs.arena_elo)}</li>`).join('')}</ol><p class="note">LMArena rating from blind votes, ${a0 ? `${link('source', a0.source)} (${esc(a0.date)})` : ''}. <a href="#models">Full table with intervals and the AA index →</a></p></section>
  <section class="card"><h3>Biggest movers</h3>${movers.length ? `<ul>${movers.map(m => `<li>${esc(m.model)} ${mv(m.arena_movement)}</li>`).join('')}</ul>` : `<p class="note">${ranked.some(m => m.arena_movement) ? 'No Arena rank changes against the previous snapshot.' : 'Movement resumes with the next snapshot: this one is the first ranked by Arena rating with effort settings folded into one row.'}</p>`}</section>
  <section class="card"><h3>Latest paper</h3>${papers?.papers?.length ? `<p><a href="#reports/${esc(papers.papers[0].path)}">${esc(papers.papers[0].title)}</a></p>` : '<p class="note">None yet.</p>'}</section></div>`;
  if (news?.items?.length) h += `<section class="card"><h3>Top news</h3><ol>${news.items.slice(0, 10).map(n => `<li>${esc(n.summary)} ${link('source', n.source)}</li>`).join('')}</ol></section>`;
  return h;
};

R.models = async () => {
  const { snap } = await latestSnapshot();
  let h = head('models', snap?.built);
  if (!snap) return h + empty('No snapshot yet.');
  const ranked = arenaSorted(snap).slice(0, snap.display_top || 100);
  const unranked = snap.models.filter(m => m.arena_rank == null);
  const any = f => ranked.some(m => { const v = f(m); return v != null && v !== '' && v !== 'not published' && v !== 'not disclosed'; });
  const basis = snap.arena_rank_basis === 'ci' ? 'models whose 95% intervals overlap share a rank' : 'ranked by rating; intervals appear after the next data fetch';
  const cols = [
    ['#', 'Rank on LMArena’s text leaderboard. ' + (snap.arena_rank_basis === 'ci' ? 'Rank = 1 + the number of models whose 95% interval sits entirely above this one, so statistical ties share a rank.' : 'This snapshot has no published intervals, so rank = 1 + the number of models with a higher rating.'), m => `<td class="n">${m.arena_rank}</td>`],
    any(m => m.arena_movement) && ['Move', 'Change in Arena rank since the previous snapshot.', m => `<td>${m.arena_movement ? mv(m.arena_movement) : '—'}</td>`],
    ['Model', 'One row per model. Effort settings (Low, High, Max…) are folded in using data/model_aliases.json; the best-scoring setting counts, named on hover.', m => `<td>${modelCell(m)}</td>`],
    ['Lab', 'The developer, as the leaderboards name it.', m => `<td>${esc(m.lab || '—')}</td>`],
    ['Arena rating', 'LMArena rating from blind head-to-head human votes: higher means people preferred the model’s answers more often. Links to the dataset.', m => `<td class="n">${inputCell(m.inputs.arena_elo)}</td>`],
    ['95% interval', 'LMArena’s published 95% interval for the rating. Two models whose intervals overlap are not clearly different.', m => `<td class="n">${ciCell(m.inputs.arena_elo)}</td>`],
    any(m => m.inputs.arena_elo?.vote_count) && ['Votes', 'Number of head-to-head votes behind the rating. More votes, narrower interval.', m => `<td class="n">${num(m.inputs.arena_elo?.vote_count)}</td>`],
    ['AA index', 'Artificial Analysis Intelligence Index (0–100), a separate benchmark score. Shown beside the Arena rank, never mixed into it. Blank: AA has no score for this model.', m => `<td class="n">${inputCell(m.inputs.aa_intelligence_index, 1)}</td>`],
    ['Composite', 'The weighted percentile score defined in the Method tab (method v' + esc(snap.method_version) + '). Kept for comparison while the official rank basis is reviewed.', m => `<td class="n">${num(m.composite_score, 3)}</td>`],
    any(m => m.cost) && ['$ in / out per 1M', 'API list price in US dollars per million input / output tokens, from OpenRouter.', m => `<td class="n">${costCell(m.cost)}</td>`],
    any(m => m.release_date) && ['Released', 'Release date from the desk’s sourced extras.', m => `<td>${esc(m.release_date || '—')}</td>`],
    any(m => m.recent) && ['Recent', 'Latest sourced news item about the model.', m => `<td>${m.recent ? link(m.recent.text, m.recent.link) : '—'}</td>`],
  ].filter(Boolean);
  h += `<p class="note">Order: LMArena rating (${basis}). The AA index is a separate column so two different kinds of evidence are not blended. ${snap.aliases_applied ?? 0} rows fold several effort settings. Sources: ${Object.entries(snap.inputs_used || {}).map(([k, v]) => `${link(k.replace(/_/g, ' '), v.source)} (${esc(v.date)})`).join(', ')}.</p>
  <div class="controls"><input type="search" id="mf" placeholder="Filter models or labs" aria-label="Filter models"><span class="note">${ranked.length} of ${snap.models.length - unranked.length} Arena-rated models shown. Click a header to sort.</span></div>
  <div class="tablewrap"><table id="mt"><thead><tr>${cols.map(c => th(c[0], c[1])).join('')}</tr></thead><tbody>
  ${ranked.map(m => `<tr>${cols.map(c => c[2](m)).join('')}</tr>`).join('')}</tbody></table></div>`;
  if (unranked.length) h += `<details class="card"><summary>${unranked.length} models with an AA index but no Arena rating</summary><div class="tablewrap"><table id="mu"><thead><tr>${th('Model', 'Effort settings folded into one row, as above.')}${th('Lab', 'The developer, as the leaderboard names it.')}${th('AA index', 'Artificial Analysis Intelligence Index (0–100). Not ranked here: these models have no LMArena rating.')}</tr></thead><tbody>${unranked.sort((a, b) => (b.inputs.aa_intelligence_index?.value ?? 0) - (a.inputs.aa_intelligence_index?.value ?? 0)).map(m => `<tr><td>${modelCell(m)}</td><td>${esc(m.lab || '—')}</td><td class="n">${inputCell(m.inputs.aa_intelligence_index, 1)}</td></tr>`).join('')}</tbody></table></div></details>`;
  return h;
};
R.models.after = () => { const t = $('#mt'); if (!t) return; sortable(t); if ($('#mu')) sortable($('#mu')); $('#mf').addEventListener('input', e => { const q = e.target.value.toLowerCase(); [...t.tBodies[0].rows].forEach(r => r.hidden = q && !r.innerText.toLowerCase().includes(q)); }); };

R.labs = async () => {
  const { snap } = await latestSnapshot();
  let h = head('labs', snap?.built);
  if (!snap) return h + empty('No snapshot yet.');
  const labs = arenaLabs(snap), named = new Set(labs.map(l => l.lab)), rest = snap.labs.filter(l => !named.has(l.lab));
  const has = f => labs.some(l => { const v = f(l); return v != null && v !== '' && v !== 'not published'; });
  const cols = [
    ['#', 'Lab rank by its best model’s Arena rank. Labs whose flagships share an Arena rank share a lab rank.', l => `<td class="n">${l.arenaLabRank}</td>`],
    ['Lab', 'The developer, as the leaderboards name it. Opens the lab page.', l => `<td><a href="#lab/${encodeURIComponent(l.lab)}">${esc(l.lab)}</a></td>`],
    ['Flagship', 'The lab’s highest-ranked model on LMArena, effort settings folded into one row.', l => `<td>${modelCell(l.flag)}</td>`],
    ['Flagship Arena rank', 'That model’s rank in the Models tab.', l => `<td class="n">${l.flag.arena_rank}</td>`],
    ['Arena rating', 'LMArena rating of the flagship from blind head-to-head votes. Links to the dataset.', l => `<td class="n">${inputCell(l.flag.inputs.arena_elo)}</td>`],
    ['AA index', 'Artificial Analysis Intelligence Index of the same flagship, a separate benchmark score (0–100). Blank: no AA score.', l => `<td class="n">${inputCell(l.flag.inputs.aa_intelligence_index, 1)}</td>`],
    has(l => l.reported_users) && ['Reported users', 'User count the lab itself has published, with its source.', l => `<td class="n">${typeof l.reported_users === 'object' ? `<a href="${esc(l.reported_users.source)}" title="${esc(l.reported_users.date)}">${num(l.reported_users.value)}</a>` : esc(l.reported_users || 'not published')}</td>`],
    has(l => l.specialty) && ['Specialty', 'What the lab is known for, from the desk’s sourced notes.', l => `<td>${esc(l.specialty || '—')}</td>`],
    has(l => l.recent) && ['Recent', 'Latest sourced news item about the lab.', l => `<td>${l.recent ? link(l.recent.text, l.recent.link) : '—'}</td>`],
  ].filter(Boolean);
  const a0 = labs[0]?.flag.inputs.arena_elo;
  h += `<p class="note">Order: each lab’s best LMArena-rated model${a0 ? ` (${link('source', a0.source)}, ${esc(a0.date)})` : ''}. ${labs.length} labs have an Arena-rated model.</p>
  <div class="tablewrap"><table id="lt"><thead><tr>${cols.map(c => th(c[0], c[1])).join('')}</tr></thead><tbody>
  ${labs.slice(0, 100).map(l => `<tr>${cols.map(c => c[2](l)).join('')}</tr>`).join('')}</tbody></table></div>`;
  if (rest.length) h += `<details class="card"><summary>${rest.length} labs with an AA-scored model but no Arena rating</summary><ul>${rest.map(l => `<li><a href="#lab/${encodeURIComponent(l.lab)}">${esc(l.lab)}</a> <span class="note">flagship by AA-only data: ${esc(l.flagship_model)}</span></li>`).join('')}</ul></details>`;
  return h;
};
R.labs.after = () => { const t = $('#lt'); if (t) sortable(t); };

R.lab = async (arg) => {
  const { snap } = await latestSnapshot();
  if (!arg) {
    let h = head('lab', snap?.built);
    return h + (snap ? `<div class="grid">${arenaLabs(snap).slice(0, 30).map(l => `<a class="card" style="text-decoration:none;color:inherit" href="#lab/${encodeURIComponent(l.lab)}"><h3>${esc(l.lab)}</h3><p class="note">#${l.arenaLabRank} · flagship ${esc(l.flag.model)} (Arena #${l.flag.arena_rank})</p></a>`).join('')}</div>` : empty('No snapshot yet.'));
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

function bump(days, snaps) {  // Arena rank; only snapshots that carry it (older ones used the composite + unfolded names)
  const latest = snaps[snaps.length - 1]; const names = arenaSorted(latest).slice(0, 12).map(m => m.model);
  const W = 860, H = 380, L = 40, Rr = 200, T = 20, B = 30, maxR = 25;
  const x = i => L + (days.length === 1 ? 0 : i * (W - L - Rr) / (days.length - 1)), y = r => T + (r - 1) * (H - T - B) / (maxR - 1);
  const col = i => `hsl(${(i * 47) % 360} 55% 40%)`;
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Rank bump chart for the top 12 models across snapshots" style="width:100%;height:auto">`;
  for (let r = 1; r <= maxR; r += 4) s += `<text x="${L - 8}" y="${y(r) + 4}" text-anchor="end" font-size="11" fill="#5d6470">#${r}</text>`;
  names.forEach((n, k) => {
    const ms = snaps.map(sn => sn.models.find(z => z.model === n));
    const pts = ms.map((m, i) => m?.arena_rank != null && m.arena_rank <= maxR ? [x(i), y(m.arena_rank)] : null);
    let d = ''; pts.forEach((p, i) => { if (p) d += (d && pts[i - 1] ? 'L' : 'M') + p.join(','); });
    s += `<path d="${d}" fill="none" stroke="${col(k)}" stroke-width="2.5"/>`;
    pts.forEach((p, i) => { if (!p) return; const last = i === pts.length - 1;
      s += dot(ms[i], p[0], p[1], last ? 4 : 3, col(k), `${days[i]}: Arena #${ms[i].arena_rank}`, last ? `<text x="${p[0] + 8}" y="${p[1] + 4}" font-size="12" fill="${col(k)}">${esc(n)}</text>` : ''); });
  });
  days.forEach((d, i) => { if (i % Math.ceil(days.length / 8) === 0 || i === days.length - 1) s += `<text x="${x(i)}" y="${H - 8}" font-size="11" text-anchor="middle" fill="#5d6470">${d.slice(5)}</text>`; });
  return chartbox(s + '</svg>');
}
function pareto(snap) {  // price vs Arena rating (human preference), same rank basis as the Models tab
  const pts = snap.models.filter(m => typeof m.cost === 'object' && m.cost.out > 0 && m.inputs.arena_elo);
  if (pts.length < 3) return '<p class="note">Fewer than 3 Arena-rated models with a published price: no chart.</p>';
  const W = 860, H = 380, L = 56, T = 20, B = 40, Rr = 20, xs = pts.map(m => Math.log10(m.cost.out)), rs = pts.map(m => m.inputs.arena_elo.value);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), r0 = Math.min(...rs), r1 = Math.max(...rs);
  const x = v => L + (Math.log10(v) - x0) / ((x1 - x0) || 1) * (W - L - Rr), y = v => H - B - (v - r0) / ((r1 - r0) || 1) * (H - T - B);
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Output price versus Arena rating" style="width:100%;height:auto"><line x1="${L}" y1="${H - B}" x2="${W - Rr}" y2="${H - B}" stroke="#ccc"/><line x1="${L}" y1="${T}" x2="${L}" y2="${H - B}" stroke="#ccc"/>`;
  s += `<text x="${W / 2}" y="${H - 6}" text-anchor="middle" font-size="12" fill="#5d6470">Output price, USD per 1M tokens (log scale): $${num(10 ** x0, 2)} to $${num(10 ** x1, 2)}</text><text x="14" y="${H / 2}" transform="rotate(-90 14 ${H / 2})" text-anchor="middle" font-size="12" fill="#5d6470">Arena rating</text>`;
  [r0, r1].forEach(v => { s += `<text x="${L - 6}" y="${y(v) + 4}" text-anchor="end" font-size="11" fill="#5d6470">${Math.round(v)}</text>`; });
  // lowest rating drawn first, so where dots overlap the better-rated model stays on top and hoverable
  [...pts].sort((p, q) => p.inputs.arena_elo.value - q.inputs.arena_elo.value).forEach(m => { s += dot(m, x(m.cost.out), y(m.inputs.arena_elo.value), 5, '#0f766e'); });
  const a = pts[0].inputs.arena_elo, c = pts[0].cost;
  return chartbox(s + '</svg>') + `<p class="note">Hover or tab to a dot to see the model; click it for its page. ${pts.length} models with both a price and an Arena rating. Sources: ${link('LMArena', a.source)} (${esc(a.date)}), ${link('OpenRouter prices', c.source)} (${esc(c.date || '')}).</p>`;
}
// Model info page (#model/<name>): not a tab; reached from chart dots and model names.
R.model = async (arg) => {
  const { snap } = await latestSnapshot();
  const m = snap?.models.find(x => x.model === arg);
  let h = `<p><a href="#models">← All models</a></p><h1>${esc(arg || 'Model')}</h1><p class="upd">Last updated: ${esc(snap?.built || 'not yet')}</p>`;
  if (!m) return h + empty('This model is not in the newest snapshot.');
  const a = m.inputs.arena_elo, aa = m.inputs.aa_intelligence_index, n = snap.models.filter(x => x.arena_rank != null).length;
  const v = [...new Set(Object.values(m.inputs).filter(x => x?.variant).map(x => x.variant))];
  const rows = [
    ['Lab', m.lab ? `<a href="#lab/${encodeURIComponent(m.lab)}">${esc(m.lab)}</a>` : '—', 'The developer, as the leaderboards name it.'],
    ['Arena rank', m.arena_rank != null ? `#${m.arena_rank} of ${n}` : 'not rated on LMArena', 'Position by LMArena rating; models with overlapping 95% intervals share a rank once intervals are published.'],
    ['Arena rating', inputCell(a), 'Rating from blind head-to-head human votes. Higher = preferred more often.'],
    ['95% interval', a ? ciCell(a) : '—', 'Range the true rating likely lies in. Overlapping ranges mean no clear difference.'],
    a?.vote_count != null && ['Votes', num(a.vote_count), 'Head-to-head votes behind the rating.'],
    ['AA index', inputCell(aa, 1), 'Artificial Analysis Intelligence Index (0–100), an independent benchmark score.'],
    ['Composite', num(m.composite_score, 3), `Weighted percentile score from the Method tab (v${esc(snap.method_version)}), shown for comparison.`],
    ['Price', costCell(m.cost), 'API list price per million input / output tokens.'],
    ['Settings merged', m.variants > 1 ? `${m.variants} effort settings; best used: ${esc(v.join('; ') || m.model)}` : 'one listing', 'Leaderboards list each effort setting separately; this page folds them and uses the best score.'],
    m.release_date && ['Released', esc(m.release_date), 'Release date from sourced desk notes.'],
    m.recent && ['Recent', link(m.recent.text, m.recent.link), 'Latest sourced news item.'],
  ].filter(Boolean);
  h += `<div class="tablewrap"><table id="mp"><thead><tr>${th('Measure', 'What is measured.')}${th('Value', 'The number, linked to its source; hover a link for its date.')}${th('What it means', 'A plain-words explanation of the measure.')}</tr></thead><tbody>${rows.map(r => `<tr><td>${r[0]}</td><td class="n">${r[1]}</td><td>${r[2]}</td></tr>`).join('')}</tbody></table></div>`;
  return h;
};
R.model.page = 'models';
R.charts = async () => {
  const idx = await tryGet('data/rankings/index.json'); const days = (idx?.snapshots || []).slice(-30);
  let h = head('charts', days[days.length - 1]);
  if (!days.length) return h + empty('Charts appear after the first snapshot; the bump chart needs at least two.');
  const snaps = (await Promise.all(days.map(d => tryGet(`data/rankings/${d}.json`)))).filter(Boolean);
  const ar = snaps.filter(sn => sn.arena_rank_basis), arDays = ar.map(sn => sn.date);
  if (ar.length >= 2) h += `<section class="card"><h2>Rank bump chart</h2><p class="note">Top 12 models by Arena rank in the newest snapshot, across the ${ar.length} snapshots ranked that way (from ${esc(arDays[0])}; earlier snapshots used the composite and listed effort settings separately, so they are not mixed in).</p>${bump(arDays, ar)}</section>`;
  else h += `<p class="note">Rank bump chart hidden until two snapshots are ranked by Arena rating (${ar.length} so far${ar.length ? `, from ${esc(arDays[0])}` : ''}).</p>`;
  h += `<section class="card"><h2>Price vs capability</h2>${pareto(snaps[snaps.length - 1])}</section>`;
  const bpb = await tryGet('data/bpb/estimates.json');
  // Shown only once estimates exist; until then a one-line status instead of an empty section.
  if (bpb && !bpb.insufficient_data && bpb.rows?.length) h += `<section class="card"><h2>Bits per byte</h2>${bpbTable(bpb)}</section>`;
  else h += `<p class="note">Bits-per-byte chart hidden until data exists: ${bpb ? `${bpb.n_verified} of ${bpb.min_verified_points} verified points on ${esc(bpb.corpus)}` : 'no estimate file yet'}. <a href="#method">How it will be built →</a></p>`;
  return h;
};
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

async function route() {
  const [id, ...rest] = (location.hash.slice(1) || 'overview').split('/');
  const tab = TABS.find(t => t[0] === id) || R[id]?.page ? id : 'overview';
  const arg = decodeURIComponent(rest.join('/'));
  document.querySelectorAll('nav.tabs a').forEach(a => {
    if (a.dataset.id === (R[tab].page || tab)) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
  });
  const main = $('#main'); main.innerHTML = '<p class="note">Loading…</p>';
  try { main.innerHTML = await R[tab](arg); R[tab].after?.(); }
  catch (e) { main.innerHTML = head(tab) + `<div class="banner">Could not load data: ${esc(e.message)}</div>`; }
  document.title = `${TABS.find(t => t[0] === tab)?.[1] || arg} · dpresearch`;
  main.focus({ preventScroll: true });
}

$('#tabs').innerHTML = TABS.map(([id, label]) => `<a href="#${id}" data-id="${id}">${label}</a>`).join('');
addEventListener('hashchange', route);
route();
