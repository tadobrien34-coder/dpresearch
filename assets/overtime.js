// AI over time: a slider that snaps between milestones, plus a side-by-side compare mode (any 2 points).
// Media are embedded from official sources (sandboxed iframe) or linked; we only show text we generated or allowed thumbnails.
import { esc } from './md.js';

const ROOT = new URL('..', import.meta.url).href;
const modality = document.body.dataset.modality;
const qs = new URLSearchParams(location.search);
// ?src= lets tests load a fixture; only same-origin relative .json paths, no traversal.
const asked = qs.get('src'), srcOk = asked == null || /^[\w/-]+\.json$/.test(asked);
const src = asked != null && srcOk ? asked : `data/over_time/${modality}.json`;
const $ = s => document.querySelector(s);
const EMBED_HOSTS = ['www.youtube-nocookie.com', 'player.vimeo.com', 'www.youtube.com'];

function sample(p) {
  const s = p.sample, credit = `<p class="note">${esc(s.label)} · Credit: ${esc(s.credit)}${s.url ? ` · <a href="${esc(s.url)}" rel="noopener" target="_blank">official source</a>` : ''}</p>`;
  if (s.type === 'embed' && s.embed_url && EMBED_HOSTS.includes(new URL(s.embed_url).host))
    return `<iframe class="ot-sample" src="${esc(s.embed_url)}" title="${esc(p.model)} sample" loading="lazy" sandbox="allow-scripts allow-same-origin allow-presentation" allow="fullscreen" referrerpolicy="no-referrer"></iframe>${credit}`;
  if (s.type === 'text') return `${s.prompt ? `<p class="note"><b>Prompt:</b> ${esc(s.prompt)}</p>` : ''}<div class="ot-text">${esc(s.text)}</div>${credit}`;
  if (s.type === 'thumbnail' && s.thumbnail && !/^https?:/.test(s.thumbnail))
    return `<img src="${ROOT}${esc(s.thumbnail)}" alt="${esc(p.model)} sample thumbnail" style="max-width:100%;border-radius:6px"><p class="note">Thumbnail licence: ${esc(s.thumbnail_license || '')}</p>${credit}`;
  return `<p><a href="${esc(s.url)}" rel="noopener" target="_blank">See the sample at the official source →</a></p>${credit}`;
}

function card(p) {
  const m = p.metric;
  return `<section class="card" data-point="${esc(p.id)}"><h2 class="ot-h">${esc(p.model)} <span class="note">· ${esc(p.lab)} · ${esc(p.date)}</span></h2>
  <p class="pill">${esc(p.kind.replace(/_/g, ' '))}</p>${sample(p)}
  <p><b>${esc(m.name)}:</b> <a href="${esc(m.source)}" rel="noopener" target="_blank">${esc(m.value)}${m.unit ? ' ' + esc(m.unit) : ''}</a> <span class="note">(as of ${esc(m.date)})</span></p>
  <p><b>What improved and why:</b> ${esc(p.what_changed.text)} <a href="${esc(p.what_changed.source)}" rel="noopener" target="_blank">source</a></p></section>`;
}

async function main() {
  if (!srcOk) { $('#app').innerHTML = '<div class="empty">That data source is not allowed: only same-site .json paths without "..".</div>'; $('#upd').textContent = ''; return; }
  const r = await fetch(ROOT + src, { cache: 'no-cache' });
  const d = r.ok ? await r.json() : null;
  $('#q').textContent = d?.question || '';
  $('#upd').textContent = `Last updated: ${d?.updated || 'not yet (waiting for the first run)'}`;
  const pts = (d?.points || []).slice().sort((a, b) => a.date.localeCompare(b.date));
  if (!pts.length) { $('#app').innerHTML = '<div class="empty">No milestones yet. The AI Site & Detection desk adds them (each with a sourced metric and a sourced "what changed" note).</div>'; return; }
  const opts = pts.map((p, i) => `<option value="${i}">${esc(p.date)} · ${esc(p.model)}</option>`).join('');
  $('#app').innerHTML = `<div class="controls"><button class="ghost" id="mode" aria-pressed="false">Compare two points</button>
    <label id="cmpwrap" hidden>A <select id="a">${opts}</select> B <select id="b">${opts}</select></label></div>
    <div id="single"><div class="ot-rail"><input type="range" id="sl" min="0" max="${pts.length - 1}" step="1" value="${pts.length - 1}" aria-label="Milestone (use arrow keys to step)" aria-valuetext="">
    <div class="ot-marks" aria-hidden="true">${pts.map((p, i) => { const yr = p.date.slice(0, 4), show = !i || pts[i - 1].date.slice(0, 4) !== yr;
      return `<button type="button" tabindex="-1" class="ot-mark" data-i="${i}" style="left:calc(9px + (100% - 18px) * ${pts.length > 1 ? i / (pts.length - 1) : 0})" title="${esc(p.date)} · ${esc(p.model)}"><span>${show ? yr : ''}</span></button>`; }).join('')}</div></div>
    <div class="ot-nav"><button class="ghost" id="prev" aria-label="Earlier milestone">←</button><span id="cur" aria-live="polite"></span><button class="ghost" id="next" aria-label="Later milestone">→</button></div><div id="one" class="ot-pane"></div></div>
    <div id="two" class="ot-pane two" hidden></div>`;
  const sl = $('#sl'), last = pts.length - 1;
  const show = () => { const i = +sl.value, p = pts[i]; $('#cur').innerHTML = `<b>${esc(p.model)}</b> · ${esc(p.lab)} · ${esc(p.date)} <span class="note">(${i + 1} of ${pts.length})</span>`;
    sl.setAttribute('aria-valuetext', `${p.date}: ${p.model}`); $('#one').innerHTML = card(p);
    $('#prev').disabled = i === 0; $('#next').disabled = i === last;
    document.querySelectorAll('.ot-mark').forEach(m => m.classList.toggle('on', +m.dataset.i === i)); };
  const go = i => { sl.value = Math.max(0, Math.min(last, i)); show(); };
  sl.addEventListener('input', show); show();
  $('#prev').addEventListener('click', () => go(+sl.value - 1)); $('#next').addEventListener('click', () => go(+sl.value + 1));
  document.querySelectorAll('.ot-mark').forEach(m => m.addEventListener('click', () => go(+m.dataset.i)));
  // Swipe on the milestone card: left = later, right = earlier (horizontal swipes only, so vertical scrolling still works).
  let sx = null, sy = null; const one = $('#one');
  one.addEventListener('touchstart', e => { sx = e.touches[0].clientX; sy = e.touches[0].clientY; }, { passive: true });
  one.addEventListener('touchend', e => { if (sx == null) return; const dx = e.changedTouches[0].clientX - sx, dy = e.changedTouches[0].clientY - sy; sx = null;
    if (Math.abs(dx) > 60 && Math.abs(dx) > 2 * Math.abs(dy)) go(+sl.value + (dx < 0 ? 1 : -1)); }, { passive: true });
  const a = $('#a'), b = $('#b'); a.value = 0; b.value = pts.length - 1;
  const cmp = () => { $('#two').innerHTML = card(pts[+a.value]) + card(pts[+b.value]); };
  a.addEventListener('change', cmp); b.addEventListener('change', cmp);
  $('#mode').addEventListener('click', e => {
    const on = e.currentTarget.getAttribute('aria-pressed') !== 'true';
    e.currentTarget.setAttribute('aria-pressed', on); e.currentTarget.textContent = on ? 'Back to the slider' : 'Compare two points';
    $('#single').hidden = on; $('#two').hidden = !on; $('#cmpwrap').hidden = !on; if (on) cmp();
  });
}
main();
