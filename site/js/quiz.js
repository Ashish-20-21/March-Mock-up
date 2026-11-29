// Practice mode, test setup, test mode and results. GS and CSAT share all of it.

import * as data from './data.js';
import * as progress from './progress.js';
import { questionHTML, bindQuestionTools, toggleBookmark, toggleLater, yearLabel } from './question.js';
import { hydrate } from './render.js';
import { $, $$, esc, shuffle, pct, fmtDuration, fmtDate, confirmBox, toast } from './ui.js';
import { MARKING, TEST_DEFAULTS, PRELIMS } from './config.js';

const SHORT = { gs1: 'GS', csat: 'CSAT' };

async function loadExams(list) {
  const out = {};
  for (const e of list) { const ex = await data.exam(e); if (ex) out[e] = ex; }
  return out;
}

function onKeys(handler) {
  const fn = (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey || e.target.closest('input,textarea,select,[contenteditable]')) return;
    if (document.querySelector('dialog[open]')) return;
    handler(e);
  };
  addEventListener('keydown', fn);
  return () => removeEventListener('keydown', fn);
}

function paletteDialog(items, current, onPick) {
  const d = document.createElement('dialog');
  d.className = 'box palette';
  d.innerHTML = `<div class="row"><strong>Questions</strong><span class="grow"></span><button class="btn small" value="close">Close</button></div>
    <div class="legend small muted">${items.legend}</div>
    <div class="pgrid">${items.cells.map((c, i) =>
      `<button class="pcell ${c.cls}${i === current ? ' cur' : ''}" data-i="${i}" aria-label="Question ${i + 1}${c.label ? ', ' + c.label : ''}">${i + 1}</button>`).join('')}</div>`;
  d.addEventListener('click', (e) => {
    const c = e.target.closest('[data-i]');
    if (c) { d.close(); onPick(+c.dataset.i); }
    if (e.target.closest('[value="close"]')) d.close();
  });
  d.addEventListener('close', () => d.remove());
  document.body.append(d);
  d.showModal();
  d.querySelector('.cur')?.focus();
}

// ---------------------------------------------------------------- practice

async function buildPracticeSet(p) {
  if (p.test) {
    const t = progress.test(p.test);
    if (!t) return { qids: [], title: 'Test not found' };
    const want = p.only || 'wrong';
    const ids = t.qids.filter((id) => want === 'all' || t.results[id] === want);
    return { qids: ids, title: `${want === 'wrong' ? 'Wrong answers' : want === 'skip' ? 'Skipped questions' : 'All questions'} from test of ${fmtDate(t.at)}`, back: `#/result?id=${t.id}` };
  }
  const list = p.exam ? [p.exam] : PRELIMS.filter(data.has);
  const exams = await loadExams(list);
  let qs = Object.values(exams).flatMap((ex) => ex.questions);
  const parts = [];
  if (p.topic) { qs = qs.filter((q) => q.topic === p.topic); parts.push(exams[p.exam]?.topicName[p.topic] || p.topic); }
  if (p.chapter) {
    qs = qs.filter((q) => q.chapter === +p.chapter);
    const ch = exams[p.exam]?.topics.find((t) => t.slug === p.topic)?.chapters.find((c) => c.no === +p.chapter);
    parts.splice(parts.length - 1, 1, ch ? ch.name : `Chapter ${p.chapter}`);
  }
  if (p.year) { qs = qs.filter((q) => q.year === +p.year); parts.push(`Year ${p.year}`); }
  const st = (q) => progress.status(q.id);
  const sets = {
    new: ['Not attempted yet', (q) => st(q) === 'new'],
    wrong: ['Mistakes', (q) => st(q) === 'wrong'],
    bm: ['Bookmarks', (q) => progress.qstate(q.id).bm],
    mark: ['Marked for review', (q) => progress.qstate(q.id).mark],
  };
  if (sets[p.set]) { parts.push(sets[p.set][0]); qs = qs.filter(sets[p.set][1]); }
  const examTitle = p.exam ? SHORT[p.exam] : 'Prelims';
  return {
    qids: qs.map((q) => q.id),
    title: parts.length ? parts.join(' · ') : `All ${examTitle} questions`,
    sub: examTitle,
    back: p.exam ? `#/exam/${p.exam}` : '#/',
  };
}

export async function practiceView(el, p) {
  const set = await buildPracticeSet(p);
  const back = set.back || '#/';
  if (!set.qids.length) {
    el.innerHTML = `<div class="bar"><a class="back" href="${back}">← Back</a><h1>${esc(set.title)}</h1></div>
      <p class="empty">No questions here yet.</p>`;
    return;
  }
  const qs = [];
  for (const id of set.qids) qs.push(await data.question(id));
  const exOf = (q) => data.exam(q.exam);
  const exCache = {};
  for (const q of qs) exCache[q.exam] ||= await exOf(q);

  const resumeKey = 'practice?' + new URLSearchParams(Object.entries(p).filter(([k]) => k !== 'start')).toString();
  let idx = p.start ? qs.findIndex((q) => q.id === p.start) : qs.findIndex((q) => q.id === progress.resumeAt(resumeKey));
  if (idx < 0) idx = 0;
  const chosen = new Map(), revealed = new Set();
  let shownAt = Date.now();

  el.innerHTML = `<div class="bar sticky">
      <a class="back" href="${back}" aria-label="Back">←</a>
      <div class="grow"><h1 class="h-sm">${esc(set.title)}</h1><div class="small muted" id="pos"></div></div>
      <button class="btn small" data-act="palette">Questions</button>
    </div>
    <div id="qbox"></div>
    <nav class="qnav"><button class="btn" data-act="prev">← Previous</button><button class="btn primary" data-act="next">Next →</button></nav>
    <p class="small muted center keys">Keys: a–d answer · e show answer · n / p next / previous · b bookmark · m review later</p>`;
  const box = $('#qbox', el);
  bindQuestionTools(box);

  function show(scroll = true) {
    const q = qs[idx];
    box.innerHTML = questionHTML(q, exCache[q.exam], { mode: 'practice', chosen: chosen.get(q.id), revealed: revealed.has(q.id) });
    hydrate(box);
    const lastA = progress.last(q.id);
    $('#pos', el).textContent = `${idx + 1} of ${qs.length}` +
      (lastA && !revealed.has(q.id) ? ` · last time: ${lastA.ok ? 'right' : 'wrong'}` : '');
    $('[data-act="prev"]', el).disabled = idx === 0;
    $('[data-act="next"]', el).textContent = idx === qs.length - 1 ? 'Finish' : 'Next →';
    progress.setResume(resumeKey, q.id);
    shownAt = Date.now();
    if (scroll) scrollTo({ top: 0 });
  }

  function choose(letter) {
    const q = qs[idx];
    if (revealed.has(q.id)) return;
    chosen.set(q.id, letter);
    revealed.add(q.id);
    if (q._scorable) {
      progress.record({ qid: q.id, choice: letter, correct: letter === q.correct, mode: 'practice', ms: Date.now() - shownAt });
    }
    show(false);
    $('.expl', box)?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }

  function go(i) {
    if (i >= qs.length) { location.hash = back; return; }
    idx = Math.max(0, i);
    show();
  }

  el.addEventListener('click', (e) => {
    const o = e.target.closest('[data-opt]');
    if (o && !o.disabled) return choose(o.dataset.opt);
    const a = e.target.closest('[data-act]')?.dataset.act;
    if (a === 'next') go(idx + 1);
    else if (a === 'prev') go(idx - 1);
    else if (a === 'reveal') { revealed.add(qs[idx].id); show(false); }
    else if (a === 'palette') {
      paletteDialog({
        legend: '<span class="pcell right"></span> right <span class="pcell wrong"></span> wrong <span class="pcell"></span> not attempted',
        cells: qs.map((q) => { const s = progress.status(q.id); return { cls: s === 'new' ? '' : s, label: s === 'new' ? '' : s }; }),
      }, idx, go);
    }
  });

  show();
  return onKeys((e) => {
    const k = e.key.toLowerCase();
    if ('abcd'.includes(k) && k.length === 1) choose(k);
    else if (k === 'n' || k === 'arrowright') go(Math.min(idx + 1, qs.length - 1));
    else if (k === 'p' || k === 'arrowleft') go(idx - 1);
    else if (k === 'e') { revealed.add(qs[idx].id); show(false); }
    else if (k === 'b') toggleBookmark(box);
    else if (k === 'm') toggleLater(box);
  });
}

// ---------------------------------------------------------------- test setup

export async function testSetupView(el, p) {
  const avail = PRELIMS.filter(data.has);
  if (!avail.length) { el.innerHTML = `<p class="empty">Import the data first. <a href="#/data">Import data</a></p>`; return; }
  const exams = await loadExams(avail);
  const custom = p.type === 'custom';
  const defPool = p.exam && avail.includes(p.exam) ? p.exam : avail.includes(TEST_DEFAULTS.pool) ? TEST_DEFAULTS.pool : avail[0];
  const allYears = [...new Set(Object.values(exams).flatMap((ex) => ex.questions.map((q) => q.year)).filter(Boolean))].sort();
  const poolOpt = (v, label, ok) => `<label class="radio${ok ? '' : ' disabled'}"><input type="radio" name="pool" value="${v}" ${v === defPool ? 'checked' : ''} ${ok ? '' : 'disabled'}> ${label}${ok ? '' : ' <span class="muted small">(not imported yet)</span>'}</label>`;
  const yearOpts = (sel) => allYears.map((y) => `<option ${y === sel ? 'selected' : ''}>${y}</option>`).join('');

  el.innerHTML = `<div class="bar"><a class="back" href="#/" aria-label="Back">←</a><h1>${custom ? 'Custom test' : 'Mixed Test'}</h1></div>
  <form class="card form" id="setup">
    <p class="muted">${custom ? 'Choose topics and years.' : 'Random questions from any section, no repeats within the test.'} Only questions with a single answer key are used.</p>
    <fieldset><legend>Pool</legend>
      ${poolOpt('gs1', 'GS Paper I only', avail.includes('gs1'))}
      ${poolOpt('csat', 'CSAT only', avail.includes('csat'))}
      ${poolOpt('both', 'Both', avail.length > 1)}
    </fieldset>
    <label>Number of questions <input type="number" name="count" min="1" max="1000" value="${TEST_DEFAULTS.count}" inputmode="numeric"></label>
    <details ${custom ? 'open' : ''}><summary>Topics and years</summary>
      <div id="topics"></div>
      <div class="row"><label>From <select name="y0">${yearOpts(allYears[0])}</select></label>
      <label>to <select name="y1">${yearOpts(allYears[allYears.length - 1])}</select></label></div>
    </details>
    <label class="check"><input type="checkbox" name="prefer" ${TEST_DEFAULTS.preferUnattempted ? 'checked' : ''}> Prefer questions I haven't attempted</label>
    <label class="check"><input type="checkbox" name="mistakes" ${p.type === 'mistakes' ? 'checked' : ''}> Only questions I got wrong last time</label>
    <label class="check"><input type="checkbox" name="timer" ${TEST_DEFAULTS.timer ? 'checked' : ''}> Timer</label>
    <label class="indent">Minutes per question <input type="number" name="mpq" step="0.1" min="0.1" value="${TEST_DEFAULTS.minutesPerQuestion}"> <span class="muted small" id="total"></span></label>
    <label class="check"><input type="checkbox" name="marks" ${TEST_DEFAULTS.upscMarks ? 'checked' : ''}> Show UPSC-style marks <span class="muted small">(reference values, not confirmed)</span></label>
    <p class="small muted" id="avail"></p>
    <button class="btn primary big" type="submit">Start test</button>
  </form>`;

  const f = $('#setup', el);
  const poolExams = () => (f.pool.value === 'both' ? avail : [f.pool.value]);
  function renderTopics() {
    $('#topics', el).innerHTML = poolExams().map((e) => `<fieldset><legend>${esc(SHORT[e])} topics <span class="muted small">(none ticked = all)</span></legend>
      ${exams[e].topics.map((t) => `<label class="check"><input type="checkbox" name="topic" value="${e}:${t.slug}"> ${esc(t.name)}</label>`).join('')}</fieldset>`).join('');
  }
  function candidates() {
    const topics = $$('input[name="topic"]:checked', f).map((i) => i.value);
    const y0 = +f.y0.value, y1 = +f.y1.value;
    // duplicate_of: the book prints some questions in two chapters; a test uses only the first copy (no repeats)
    return poolExams().flatMap((e) => exams[e].questions).filter((q) => q._scorable && !q.duplicate_of &&
      (!topics.length || topics.includes(`${q.exam}:${q.topic}`)) &&
      (!q.year || (q.year >= Math.min(y0, y1) && q.year <= Math.max(y0, y1))) &&
      (!f.mistakes.checked || progress.status(q.id) === 'wrong'));
  }
  function refresh() {
    const c = candidates();
    const n = Math.min(+f.count.value || 0, c.length);
    $('#avail', el).textContent = `${c.length} questions match. The test will have ${n}.`;
    $('#total', el).textContent = f.timer.checked ? `= ${fmtDuration(n * (+f.mpq.value || 0) * 60000)} in total` : '';
    f.mpq.disabled = !f.timer.checked;
  }
  renderTopics();
  refresh();
  f.addEventListener('change', (e) => { if (e.target.name === 'pool') renderTopics(); refresh(); });
  f.addEventListener('input', refresh);
  f.addEventListener('submit', async (e) => {
    e.preventDefault();
    const c = candidates();
    const n = Math.min(+f.count.value || 0, c.length);
    if (!n) { toast('No questions match these settings.'); return; }
    let chosen;
    if (f.prefer.checked) {
      const fresh = shuffle(c.filter((q) => progress.status(q.id) === 'new'));
      const seen = shuffle(c.filter((q) => progress.status(q.id) !== 'new'));
      chosen = shuffle(fresh.concat(seen).slice(0, n));
    } else chosen = shuffle(c).slice(0, n);
    const t = {
      id: 't' + Date.now().toString(36), type: f.mistakes.checked ? 'mistakes' : custom ? 'custom' : 'mixed',
      at: new Date().toISOString(), pool: poolExams(),
      config: { timer: f.timer.checked, minutesPerQuestion: +f.mpq.value, upscMarks: f.marks.checked, preferUnattempted: f.prefer.checked },
      qids: chosen.map((q) => q.id), answers: {}, marked: {}, timeMs: {}, idx: 0, elapsedMs: 0,
      limitMs: f.timer.checked ? Math.round(n * +f.mpq.value * 60000) : null,
    };
    const existing = await progress.getActive();
    if (existing && !(await confirmBox('You have an unfinished test. Starting a new one discards it. Continue?', 'Discard and start'))) return;
    await progress.setActive(t);
    location.hash = '#/test';
  });
}

// ---------------------------------------------------------------- test mode

export async function testRunView(el) {
  const t = await progress.getActive();
  if (!t) {
    el.innerHTML = `<div class="bar"><a class="back" href="#/">←</a><h1>No test running</h1></div>
      <p class="empty"><a class="btn primary" href="#/test-setup?type=mixed">Set up a Mixed Test</a></p>`;
    return;
  }
  const qs = [];
  for (const id of t.qids) { const q = await data.question(id); if (q) qs.push(q); }
  if (qs.length !== t.qids.length) t.qids = qs.map((q) => q.id);   // data was re-imported without some ids
  const exCache = await loadExams(t.pool);
  const persist = () => progress.setActive(t);

  el.innerHTML = `<div class="bar sticky testbar">
      <div class="grow"><h1 class="h-sm">${t.type === 'custom' ? 'Custom test' : t.type === 'mistakes' ? 'Mistakes test' : 'Mixed Test'}</h1>
      <div class="small muted" id="pos"></div></div>
      <span class="timer" id="timer" aria-live="off"></span>
      <button class="btn small" data-act="palette">Questions</button>
      <button class="btn small primary" data-act="submit">Submit</button>
    </div>
    <div id="qbox"></div>
    <nav class="qnav"><button class="btn" data-act="prev">← Previous</button>
      <button class="btn ghost" data-act="clear">Clear answer</button>
      <button class="btn primary" data-act="next">Save &amp; next →</button></nav>
    <p class="small muted center keys">Keys: a–d answer · n / p next / previous · m mark for review</p>`;
  const box = $('#qbox', el);
  bindQuestionTools(box);

  function show(scroll = true) {
    const q = qs[t.idx];
    box.innerHTML = questionHTML(q, exCache[q.exam], { mode: 'test', chosen: t.answers[q.id], marked: t.marked[q.id] });
    hydrate(box);
    const answered = Object.keys(t.answers).length;
    $('#pos', el).textContent = `Q ${t.idx + 1} / ${qs.length} · ${answered} done`;
    $('[data-act="prev"]', el).disabled = t.idx === 0;
    if (scroll) scrollTo({ top: 0 });
  }
  function tickLabel() {
    $('#timer', el).textContent = t.limitMs ? `⏱ ${fmtDuration(t.limitMs - t.elapsedMs)} left` : `⏱ ${fmtDuration(t.elapsedMs)}`;
    $('#timer', el).classList.toggle('low', !!t.limitMs && t.limitMs - t.elapsedMs < 5 * 60000);
  }
  function go(i) { t.idx = Math.max(0, Math.min(qs.length - 1, i)); persist(); show(); }
  function choose(l) {
    const q = qs[t.idx];
    t.answers[q.id] = l;
    persist();
    show(false);
  }

  let finished = false;
  async function submit(auto = false) {
    if (finished) return;
    if (!auto) {
      const a = Object.keys(t.answers).length, m = Object.values(t.marked).filter(Boolean).length;
      const ok = await confirmBox(`Submit the test? You answered ${a} of ${qs.length}${m ? `; ${m} marked for review` : ''}.`, 'Submit');
      if (!ok) return;
    }
    finished = true;
    clearInterval(timer);
    const id = finishTest(t, qs);
    await progress.setActive(null);
    await progress.flush();
    location.hash = `#/result?id=${id}`;
  }

  el.addEventListener('click', (e) => {
    const o = e.target.closest('[data-opt]');
    if (o) return choose(o.dataset.opt);
    const a = e.target.closest('[data-act]')?.dataset.act;
    if (a === 'next') go(t.idx + 1);
    else if (a === 'prev') go(t.idx - 1);
    else if (a === 'clear') { delete t.answers[qs[t.idx].id]; persist(); show(false); }
    else if (a === 'mark') { const id = qs[t.idx].id; t.marked[id] = !t.marked[id]; persist(); show(false); }
    else if (a === 'submit') submit();
    else if (a === 'palette') {
      paletteDialog({
        legend: '<span class="pcell ans"></span> answered <span class="pcell mk"></span> marked <span class="pcell"></span> not answered',
        cells: qs.map((q) => {
          const ans = !!t.answers[q.id], mk = !!t.marked[q.id];
          return { cls: [ans ? 'ans' : '', mk ? 'mk' : ''].join(' '), label: [ans ? 'answered' : 'not answered', mk ? 'marked' : ''].filter(Boolean).join(', ') };
        }),
      }, t.idx, go);
    }
  });

  let ticks = 0;
  const timer = setInterval(() => {
    if (document.hidden || finished) return;
    t.elapsedMs += 1000;
    const id = qs[t.idx].id;
    t.timeMs[id] = (t.timeMs[id] || 0) + 1000;
    tickLabel();
    if (++ticks % 5 === 0) persist();
    if (t.limitMs && t.elapsedMs >= t.limitMs) { toast('Time is up. The test was submitted.'); submit(true); }
  }, 1000);

  show();
  tickLabel();
  const offKeys = onKeys((e) => {
    const k = e.key.toLowerCase();
    if ('abcd'.includes(k) && k.length === 1) choose(k);
    else if (k === 'n' || k === 'arrowright') go(t.idx + 1);
    else if (k === 'p' || k === 'arrowleft') go(t.idx - 1);
    else if (k === 'm') $('[data-act="mark"]', box)?.click();
    else if (k === 'b') toggleBookmark(box);
  });
  return () => { clearInterval(timer); offKeys(); if (!finished) persist(); };
}

function finishTest(t, qs) {
  const res = {
    id: t.id, type: t.type, at: t.at, finished_at: new Date().toISOString(), pool: t.pool, config: t.config,
    n: qs.length, attempted: 0, right: 0, wrong: 0, marks: 0, maxMarks: 0, elapsedMs: t.elapsedMs,
    qids: qs.map((q) => q.id), answers: t.answers, marked: t.marked, timeMs: t.timeMs, results: {}, topics: {},
  };
  for (const q of qs) {
    const m = MARKING[q.exam] || { perCorrect: 1, negativeFraction: 0 };
    const key = `${q.exam}:${q.topic}`;
    const tp = (res.topics[key] ||= { n: 0, attempted: 0, right: 0, wrong: 0 });
    tp.n++;
    res.maxMarks += m.perCorrect;
    const a = t.answers[q.id];
    if (!a) { res.results[q.id] = 'skip'; continue; }
    const ok = a === q.correct;
    res.attempted++; tp.attempted++;
    if (ok) { res.right++; tp.right++; res.marks += m.perCorrect; } else { res.wrong++; tp.wrong++; res.marks -= m.perCorrect * m.negativeFraction; }
    res.results[q.id] = ok ? 'right' : 'wrong';
    progress.record({ qid: q.id, choice: a, correct: ok, mode: 'test', ms: t.timeMs[q.id] || 0, test: t.id });
  }
  progress.addTest(res);
  return res.id;
}

// ---------------------------------------------------------------- results

export async function resultView(el, p) {
  const t = progress.test(p.id);
  if (!t) { el.innerHTML = `<p class="empty">That test was not found. <a href="#/progress">Your progress</a></p>`; return; }
  const exCache = await loadExams(t.pool);
  const qs = [];
  for (const id of t.qids) qs.push(await data.question(id));
  const topicRows = Object.entries(t.topics).map(([k, s]) => {
    const [e, slug] = k.split(':');
    return { name: `${SHORT[e]} · ${exCache[e]?.topicName[slug] || slug}`, ...s, acc: s.attempted ? s.right / s.attempted : -1 };
  }).sort((a, b) => a.acc - b.acc);
  const timed = qs.filter((q) => q && t.timeMs[q.id]);
  const avg = timed.length ? t.elapsedMs / t.n : 0;

  el.innerHTML = `<div class="bar"><a class="back" href="#/" aria-label="Home">←</a>
      <div class="grow"><h1 class="h-sm">Result</h1><div class="small muted">${esc(fmtDate(t.at))} · ${esc(t.pool.map((e) => SHORT[e]).join(' + '))} · ${t.type}</div></div></div>
    <section class="stats">
      <div class="stat"><b>${t.right} / ${t.n}</b><span>correct</span></div>
      <div class="stat"><b>${t.attempted}</b><span>attempted (${t.n - t.attempted} skipped)</span></div>
      <div class="stat"><b>${pct(t.right, t.attempted)}%</b><span>accuracy</span></div>
      <div class="stat"><b>${fmtDuration(t.elapsedMs)}</b><span>time · ${fmtDuration(avg)} per question</span></div>
      <div class="stat marks" ${t.config.upscMarks ? '' : 'hidden'}><b>${t.marks.toFixed(2)} / ${t.maxMarks.toFixed(1)}</b><span>UPSC-style marks*</span></div>
    </section>
    <p class="small muted">${t.config.upscMarks ? '' : '<button class="linkish" data-act="marks">Show UPSC-style marks</button> · '}*Marks use reference values (GS 2, CSAT 2.5 per question, ⅓ negative) that are not confirmed. They are set in <code>js/config.js</code>.</p>
    <div class="row wrap">
      ${t.wrong ? `<a class="btn primary" href="#/practice?test=${t.id}&only=wrong">Practise the ${t.wrong} wrong ones</a>` : ''}
      <a class="btn" href="#/test-setup?type=mixed">New test</a>
      <button class="btn" data-act="dl-json">Download my scores (JSON)</button>
      <button class="btn" data-act="dl-csv">Download CSV summary</button>
    </div>
    <h2>By topic <span class="muted small">(weakest first)</span></h2>
    <div class="tablewrap" tabindex="0" role="region" aria-label="Topic breakdown"><table class="data"><thead><tr><th>Topic</th><th>Qs</th><th>Right</th><th>Wrong</th><th>Skipped</th><th>Accuracy</th></tr></thead>
    <tbody>${topicRows.map((r) => `<tr><td>${esc(r.name)}</td><td>${r.n}</td><td>${r.right}</td><td>${r.wrong}</td><td>${r.n - r.attempted}</td>
      <td><span class="bar-mini"><i style="width:${r.acc < 0 ? 0 : Math.round(r.acc * 100)}%"></i></span> ${r.acc < 0 ? '–' : Math.round(r.acc * 100) + '%'}</td></tr>`).join('')}</tbody></table></div>
    <h2>Review every question</h2>
    <div class="tabs" role="tablist">${['all', 'wrong', 'skip', 'right', 'marked'].map((f, i) =>
      `<button class="tab" role="tab" data-filter="${f}" aria-selected="${i === 0}">${{ all: 'All', wrong: 'Wrong', skip: 'Skipped', right: 'Right', marked: 'Marked' }[f]}</button>`).join('')}</div>
    <div id="review"></div>`;

  const rv = $('#review', el);
  function list(filter) {
    rv.innerHTML = qs.map((q, i) => {
      if (!q) return '';
      const r = t.results[q.id];
      if (filter === 'marked' ? !t.marked[q.id] : filter !== 'all' && r !== filter) return '';
      const a = t.answers[q.id];
      return `<details class="rv ${r}" data-qid="${esc(q.id)}"><summary><span class="badge ${r}">${{ right: '✓', wrong: '✗', skip: '–' }[r]}</span>
        <span class="grow">${i + 1}. ${esc(SHORT[q.exam])} · ${esc(exCache[q.exam].topicName[q.topic])} · ${esc(yearLabel(q))}</span>
        <span class="small muted">${a ? `you (${a}) · ` : ''}answer (${q.correct}) · ${fmtDuration(t.timeMs[q.id] || 0)}</span></summary><div class="rvbody"></div></details>`;
    }).join('') || '<p class="empty">Nothing in this group.</p>';
  }
  rv.addEventListener('toggle', (e) => {
    const d = e.target;
    if (!d.matches?.('details.rv') || !d.open) return;
    const body = d.querySelector('.rvbody');
    if (body.childElementCount) return;
    const q = qs.find((x) => x?.id === d.dataset.qid);
    body.innerHTML = questionHTML(q, exCache[q.exam], { mode: 'review', chosen: t.answers[q.id] });
    hydrate(body);
  }, true);
  bindQuestionTools(rv);
  el.addEventListener('click', (e) => {
    const f = e.target.closest('[data-filter]');
    if (f) { $$('[data-filter]', el).forEach((b) => b.setAttribute('aria-selected', String(b === f))); list(f.dataset.filter); }
    const a = e.target.closest('[data-act]')?.dataset.act;
    if (a === 'marks') { $('.stat.marks', el).hidden = false; e.target.remove(); }
  });
  list('all');
}

