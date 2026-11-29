// One question on screen. Shared by practice, test, results review and search.

import { blocks, image, inline } from './render.js';
import { esc } from './ui.js';
import { REASON_TEXT, EXAM_NAMES } from './config.js';
import * as progress from './progress.js';

const LETTERS = ['a', 'b', 'c', 'd'];
const closedPassages = new Set();   // passages the learner collapsed stay collapsed while moving between questions

export function yearLabel(q) {
  const ex = q.exam === 'gs1' ? 'GS' : q.exam.toUpperCase();
  return q.year ? `${ex} ${q.year}` : `${ex} · year ?`;
}

function notices(q) {
  const items = q.review_reasons.map((r) => REASON_TEXT[r]).filter(Boolean);
  return items.length ? `<ul class="notices">${items.map((t) => `<li>${esc(t)}</li>`).join('')}</ul>` : '';
}

function passageHTML(p) {
  if (!p) return '';
  const open = closedPassages.has(p.id) ? '' : ' open';
  const n = p.question_ids.length;
  return `<details class="passage" data-passage="${esc(p.id)}"${open}>
    <summary>${p.blocks.length ? 'Passage' : 'Directions'} <span class="muted">· used by ${n} question${n === 1 ? '' : 's'}</span></summary>
    ${p.directions ? `<p class="directions">${inline(p.directions)}</p>` : ''}
    ${blocks(p.blocks)}
  </details>`;
}

function optionClass(q, letter, o) {
  const cls = ['opt'];
  const showKey = o.mode === 'review' || (o.mode === 'practice' && o.revealed);
  if (o.chosen === letter) cls.push('sel');
  if (showKey && q._scorable) {
    if (q.correct === letter) cls.push('ok');
    else if (o.chosen === letter) cls.push('bad');
  }
  return cls.join(' ');
}

function verdict(q, o) {
  if (!q._scorable) {
    return `<p class="verdict neutral">Not scored. ${q.answer_raw ? `The book prints: <q>${esc(q.answer_raw)}</q>` : ''}</p>`;
  }
  if (!o.chosen) return `<p class="verdict neutral">${o.mode === 'review' ? 'Not answered. ' : ''}Answer: (${q.correct})</p>`;
  return o.chosen === q.correct
    ? `<p class="verdict good">Correct: (${q.correct})</p>`
    : `<p class="verdict bad">Wrong. You chose (${o.chosen}); the answer is (${q.correct}).</p>`;
}

export function explanationHTML(q) {
  const text = blocks(q.explanation_blocks);
  if (q.explanation_image) {
    return image(q.explanation_image, 'Solution as printed in the book') +
      (text ? `<details class="alt"><summary>Text version (symbols may be garbled)</summary>${text}</details>` : '');
  }
  return text || '<p class="muted">The book gives no explanation for this question.</p>';
}

// o: { mode: 'practice'|'test'|'review', chosen, revealed, marked, position: "3 / 80" }
export function questionHTML(q, ex, o) {
  const st = progress.qstate(q.id);
  const passage = q.passage_id ? ex.passById.get(q.passage_id) : null;
  const showExpl = o.mode === 'review' || (o.mode === 'practice' && o.revealed);
  const opts = LETTERS.map((l) => {
    const t = q.options[l];
    return `<li><button type="button" class="${optionClass(q, l, o)}" data-opt="${l}" aria-pressed="${o.chosen === l}"
      ${o.mode === 'review' || (o.mode === 'practice' && o.revealed) ? 'disabled' : ''}>
      <span class="L">${l}</span><span class="T">${t ? inline(t) : '<span class="muted">see figure</span>'}</span></button></li>`;
  }).join('');
  const markBtn = o.mode === 'test'
    ? `<button type="button" class="chip-btn" data-act="mark" aria-pressed="${!!o.marked}">⚑ Mark for review</button>`
    : `<button type="button" class="chip-btn" data-act="qmark" aria-pressed="${!!st.mark}" title="Mark for review (m)">⚑ Review later</button>`;
  return `<div class="qwrap${passage ? ' has-passage' : ''}">
    ${passageHTML(passage)}
    <article class="q" data-qid="${esc(q.id)}">
      <header class="qhead">
        <span class="chip">Q${q.local_no}</span>
        <span class="chip year">${esc(yearLabel(q))}</span>
        <span class="muted small">${esc(ex.topicName[q.topic] || q.topic)}</span>
        <span class="grow"></span>
        <button type="button" class="chip-btn" data-act="bm" aria-pressed="${!!st.bm}" title="Bookmark (b)">★ Bookmark</button>
        ${markBtn}
      </header>
      ${notices(q)}
      <div class="stem">${blocks(q.stem_blocks)}</div>
      ${q.question_image ? `<details class="alt"><summary>View the question as printed</summary>${image(q.question_image, 'Question as printed in the book')}</details>` : ''}
      <ol class="opts" aria-label="Options">${opts}</ol>
      ${o.mode === 'practice' && !o.revealed ? `<p class="row"><button type="button" class="btn ghost small" data-act="reveal">Show answer (e)</button></p>` : ''}
      ${showExpl ? `<section class="expl" aria-live="polite">${verdict(q, o)}<h2 class="eh">Explanation</h2>${explanationHTML(q)}</section>` : ''}
      <details class="note"${st.note ? ' open' : ''}><summary>My note${st.note ? ' ✎' : ''}</summary>
        <textarea data-note rows="3" placeholder="Write a note for this question">${esc(st.note || '')}</textarea></details>
      <p class="src muted small">${esc(EXAM_NAMES[q.exam])} book p.${q.source.q_page}${q.source.e_page ? `, solution p.${q.source.e_page}` : ''} · ${esc(q.id)}</p>
    </article>
  </div>`;
}

// Bookmark / review-later / notes / passage collapse. Works for any container showing questions.
export function bindQuestionTools(root) {
  root.addEventListener('click', (e) => {
    const b = e.target.closest('[data-act="bm"],[data-act="qmark"]');
    if (!b) return;
    const qid = b.closest('[data-qid]').dataset.qid;
    const key = b.dataset.act === 'bm' ? 'bm' : 'mark';
    const s = progress.setQ(qid, { [key]: !progress.qstate(qid)[key] });
    b.setAttribute('aria-pressed', String(!!s[key]));
  });
  root.addEventListener('input', (e) => {
    if (!e.target.matches('[data-note]')) return;
    progress.setQ(e.target.closest('[data-qid]').dataset.qid, { note: e.target.value.trim() ? e.target.value : '' });
  });
  root.addEventListener('toggle', (e) => {
    const p = e.target.closest?.('[data-passage]');
    if (p && e.target === p) (p.open ? closedPassages.delete(p.dataset.passage) : closedPassages.add(p.dataset.passage));
  }, true);
}

export function toggleBookmark(root) { root.querySelector('[data-act="bm"]')?.click(); }
export function toggleLater(root) { root.querySelector('[data-act="qmark"]')?.click(); }
