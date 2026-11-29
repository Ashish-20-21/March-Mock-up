// Mains reader (brief §6.2): question + model answer, hidden until "Show answer". No scoring, no timer.

import * as data from './data.js';
import * as progress from './progress.js';
import { blocks, hydrate } from './render.js';
import { $, esc } from './ui.js';

const ROMAN = { GS1: 'I', GS2: 'II', GS3: 'III', GS4: 'IV' };
const PAGE = 100;

const label = (it) => `${it.year} · GS ${ROMAN[it.paper]} · Q${it.q_no}${it.part ? `(${it.part})` : ''}`;
const marksText = (it) => `${it.marks} marks · ${it.word_limit} words`;

// The current filter, carried in the URL so prev/next and "back to list" keep it.
function filterParams(p) {
  const out = {};
  for (const k of ['year', 'paper', 'marks', 'tag', 'q', 'state']) if (p[k]) out[k] = p[k];
  return out;
}
const qs = (o) => new URLSearchParams(o).toString();

function applyFilter(items, f) {
  const terms = (f.q || '').toLowerCase().split(/\s+/).filter((w) => w.length > 1);
  return items.filter((it) => {
    if (f.year && it.year !== +f.year) return false;
    if (f.paper && it.paper !== f.paper) return false;
    if (f.marks && `${it.marks}/${it.word_limit}` !== f.marks) return false;
    if (f.tag && !it.topic_tags.includes(f.tag)) return false;
    const st = progress.qstate(it.id);
    if (f.state === 'bm' && !st.bm) return false;
    if (f.state === 'revised' && !st.revised) return false;
    if (f.state === 'todo' && st.revised) return false;
    if (terms.length) {
      const hay = (it.question + ' ' + it.topic_tags.join(' ')).toLowerCase();
      if (!terms.every((t) => hay.includes(t))) return false;
    }
    return true;
  });
}

function empty(el) {
  el.innerHTML = `<div class="bar"><a class="back" href="#/" aria-label="Back">←</a><h1>Mains</h1></div>
    <p class="empty">Mains is not in your data yet. <a href="#/data">Import a bundle that includes it</a>.</p>`;
}

// ---------------------------------------------------------------- list

export async function mainsListView(el, p) {
  const m = await data.exam('mains');
  if (!m) return empty(el);
  const f = filterParams(p);
  const years = [...new Set(m.items.map((i) => i.year))].sort((a, b) => b - a);
  const combos = [...new Set(m.items.map((i) => `${i.marks}/${i.word_limit}`))]
    .sort((a, b) => parseFloat(a) - parseFloat(b) || parseInt(a.split('/')[1]) - parseInt(b.split('/')[1]));
  const tagCount = {};
  for (const it of m.items) for (const t of it.topic_tags) tagCount[t] = (tagCount[t] || 0) + 1;
  const tags = Object.keys(tagCount).sort((a, b) => a.localeCompare(b));
  const revised = m.items.filter((i) => progress.qstate(i.id).revised).length;
  const opt = (v, text, cur) => `<option value="${esc(v)}" ${String(cur ?? '') === String(v) ? 'selected' : ''}>${esc(text)}</option>`;

  el.innerHTML = `<div class="bar"><a class="back" href="#/" aria-label="Back">←</a>
      <div class="grow"><h1>Mains</h1><div class="small muted">${m.items.length} questions in ${m.papers.length} papers · ${revised} revised</div></div></div>
    <form class="filters" id="mf">
      <input type="search" name="q" class="search" placeholder="Search questions and topic tags" value="${esc(f.q || '')}" aria-label="Search Mains questions">
      <div class="frow">
        <select name="year" aria-label="Year">${opt('', 'All years', f.year)}${years.map((y) => opt(y, y, f.year)).join('')}</select>
        <select name="paper" aria-label="Paper">${opt('', 'All papers', f.paper)}${Object.keys(ROMAN).map((k) => opt(k, `GS ${ROMAN[k]}`, f.paper)).join('')}</select>
        <select name="marks" aria-label="Marks and word limit">${opt('', 'Any marks', f.marks)}${combos.map((c) => opt(c, `${c.split('/')[0]} marks · ${c.split('/')[1]} words`, f.marks)).join('')}</select>
        <select name="state" aria-label="My status">${opt('', 'All', f.state)}${opt('todo', 'Not revised', f.state)}${opt('revised', 'Revised', f.state)}${opt('bm', 'Bookmarked', f.state)}</select>
      </div>
      <select name="tag" aria-label="Topic tag" class="tagsel">${opt('', `Any topic tag (${tags.length})`, f.tag)}${tags.map((t) => opt(t, `${t} (${tagCount[t]})`, f.tag)).join('')}</select>
    </form>
    <p class="small muted" id="count"></p>
    <div id="mlist" class="mlist"></div>
    <p class="center"><button class="btn" id="more" hidden>Show more</button></p>`;

  const form = $('#mf', el);
  let shown = PAGE, list = [];
  function render() {
    const cur = Object.fromEntries([...new FormData(form)].filter(([, v]) => v));
    history.replaceState(null, '', '#/mains' + (Object.keys(cur).length ? '?' + qs(cur) : ''));
    list = applyFilter(m.items, cur);
    $('#count', el).textContent = `${list.length} question${list.length === 1 ? '' : 's'}`;
    $('#mlist', el).innerHTML = list.slice(0, shown).map((it) => {
      const st = progress.qstate(it.id);
      return `<a class="mrow" href="#/mains-q?${qs({ id: it.id, ...cur })}">
        <span class="small muted">${esc(label(it))} · ${esc(marksText(it))}${st.bm ? ' · ★' : ''}${st.revised ? ' · <span class="ok">✓ revised</span>' : ''}</span>
        <span class="mq">${esc(it.question)}</span></a>`;
    }).join('') || '<p class="empty">No questions match.</p>';
    $('#more', el).hidden = list.length <= shown;
  }
  let t;
  form.addEventListener('input', (e) => { shown = PAGE; clearTimeout(t); t = setTimeout(render, e.target.name === 'q' ? 200 : 0); });
  form.addEventListener('submit', (e) => e.preventDefault());
  $('#more', el).addEventListener('click', () => { shown += PAGE; render(); });
  render();
}

// ---------------------------------------------------------------- one question

export async function mainsItemView(el, p) {
  const m = await data.exam('mains');
  if (!m) return empty(el);
  const f = filterParams(p);
  const list = applyFilter(m.items, f);
  let idx = list.findIndex((i) => i.id === p.id);
  if (idx < 0) {                               // opened directly (e.g. from search): browse the whole paper
    const it = m.byId.get(p.id);
    if (!it) { el.innerHTML = '<p class="empty">Question not found.</p>'; return; }
    Object.assign(f, { year: String(it.year), paper: it.paper });
    list.splice(0, list.length, ...applyFilter(m.items, f));
    idx = list.findIndex((i) => i.id === p.id);
  }
  const back = '#/mains' + (Object.keys(f).length ? '?' + qs(f) : '');

  function show(open = false) {
    const it = list[idx];
    const st = progress.qstate(it.id);
    history.replaceState(null, '', `#/mains-q?${qs({ id: it.id, ...f })}`);
    el.innerHTML = `<div class="bar sticky noprint">
        <a class="back" href="${back}" aria-label="Back to list">←</a>
        <div class="grow"><h1 class="h-sm">${esc(label(it))}</h1><div class="small muted">${idx + 1} of ${list.length}</div></div>
      </div>
      <article class="q mains" data-qid="${esc(it.id)}">
        <header class="qhead">
          <span class="chip year">${esc(it.year)} GS ${ROMAN[it.paper]}</span>
          <span class="chip">${esc(marksText(it))}</span>
          ${it.review_reasons.includes('marks_inferred') ? '<span class="small muted" title="The book prints no marks for this question; taken from the paper’s pattern">marks inferred</span>' : ''}
          <span class="grow"></span>
          <button type="button" class="chip-btn" data-act="bm" aria-pressed="${!!st.bm}" title="Bookmark (b)">★ Bookmark</button>
          <button type="button" class="chip-btn ok" data-act="revised" aria-pressed="${!!st.revised}" title="Mark as revised (r)">✓ Revised</button>
        </header>
        <div class="stem mq-full">${esc(it.question)}</div>
        ${it.topic_tags.length ? `<p class="tags">${it.topic_tags.map((t) => `<a class="tag" href="#/mains?${qs({ tag: t })}">${esc(t)}</a>`).join('')}</p>` : ''}
        <p class="noprint"><button type="button" class="btn primary" data-act="toggle" aria-expanded="${open}" aria-controls="ans">${open ? 'Hide answer' : 'Show answer'} (s)</button></p>
        <section id="ans" class="answer${open ? '' : ' closed'}" aria-label="Model answer">
          <h2 class="eh">Model answer</h2>${blocks(it.answer_blocks)}
        </section>
        <details class="note noprint"${st.note ? ' open' : ''}><summary>My note${st.note ? ' ✎' : ''}</summary>
          <textarea data-note rows="3" placeholder="Write a note for this question">${esc(st.note || '')}</textarea></details>
        <p class="src muted small">Mains book pp.${it.source.page_start}–${it.source.page_end} · ${esc(it.id)}</p>
      </article>
      <nav class="qnav noprint"><button class="btn" data-act="prev" ${idx === 0 ? 'disabled' : ''}>← Previous</button>
        <button class="btn" data-act="print">Print</button>
        <button class="btn primary" data-act="next" ${idx === list.length - 1 ? 'disabled' : ''}>Next →</button></nav>
      <p class="small muted center keys">Keys: s show / hide answer · n / p next / previous · b bookmark · r revised</p>`;
    if (open) hydrate($('#ans', el));
    scrollTo({ top: 0 });
  }
  function toggleAnswer() {
    const a = $('#ans', el), b = $('[data-act="toggle"]', el);
    const open = a.classList.toggle('closed') === false;
    b.setAttribute('aria-expanded', String(open));
    b.textContent = `${open ? 'Hide answer' : 'Show answer'} (s)`;
    if (open) hydrate(a);
  }
  function flag(key) {
    const it = list[idx];
    const s = progress.setQ(it.id, { [key]: !progress.qstate(it.id)[key] });
    $(`[data-act="${key}"]`, el)?.setAttribute('aria-pressed', String(!!s[key]));
  }
  el.addEventListener('click', (e) => {
    const a = e.target.closest('[data-act]')?.dataset.act;
    if (a === 'toggle') toggleAnswer();
    else if (a === 'bm' || a === 'revised') flag(a);
    else if (a === 'next' && idx < list.length - 1) { idx++; show(); }
    else if (a === 'prev' && idx > 0) { idx--; show(); }
    else if (a === 'print') { hydrate($('#ans', el)).then(() => print()); }
  });
  el.addEventListener('input', (e) => {
    if (e.target.matches('[data-note]')) progress.setQ(list[idx].id, { note: e.target.value.trim() ? e.target.value : '' });
  });
  const keys = (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey || e.target.closest('input,textarea,select')) return;
    const k = e.key.toLowerCase();
    if (k === 's') toggleAnswer();
    else if ((k === 'n' || k === 'arrowright') && idx < list.length - 1) { idx++; show(); }
    else if ((k === 'p' || k === 'arrowleft') && idx > 0) { idx--; show(); }
    else if (k === 'b') flag('bm');
    else if (k === 'r') flag('revised');
  };
  addEventListener('keydown', keys);
  show();
  return () => removeEventListener('keydown', keys);
}
