// App shell: router, home, data import, exam overview, search, progress, Mains placeholder.

import * as data from './data.js';
import * as progress from './progress.js';
import { practiceView, testSetupView, testRunView, resultView } from './quiz.js';
import { mainsListView, mainsItemView } from './mains.js';
import { $, $$, esc, pct, fmtDate, fmtDuration, download, toast, confirmBox } from './ui.js';
import { EXAM_NAMES, PRELIMS, EXAM_DATE } from './config.js';

const main = $('#main');
let cleanup = null;

const SHORT = { gs1: 'GS', csat: 'CSAT' };

// ---------------------------------------------------------------- shared bits

function progressButtons() {
  return `<div class="row wrap">
    <button class="btn" data-act="dl-json">Download my scores</button>
    <button class="btn" data-act="dl-csv">CSV summary</button>
    <label class="btn">Import progress<input type="file" accept=".json,application/json" data-act="import-progress" hidden></label>
  </div>`;
}

document.addEventListener('click', (e) => {
  const a = e.target.closest('[data-act]')?.dataset.act;
  const day = new Date().toLocaleDateString('en-CA');
  if (a === 'dl-json') download(`upsc-progress-${day}.json`, progress.exportJSON());
  if (a === 'dl-csv') download(`upsc-tests-${day}.csv`, progress.exportCSV(), 'text/csv');
});

document.addEventListener('change', async (e) => {
  if (e.target.dataset.act !== 'import-progress') return;
  const file = e.target.files[0];
  e.target.value = '';
  if (!file) return;
  try {
    const r = progress.importJSON(await file.text());
    await progress.flush();
    toast(`Progress imported: ${r.attempts} new attempts, ${r.tests} new tests.`);
    route();
  } catch (err) { toast(err.message); }
});

// Tap-to-zoom for every figure on the site.
document.addEventListener('click', (e) => {
  const f = e.target.closest('[data-zoom]');
  if (!f) return;
  const img = f.querySelector('img');
  if (!img?.src) return;
  const d = document.createElement('dialog');
  d.className = 'zoom';
  d.innerHTML = `<button class="btn small close" aria-label="Close">✕ Close</button><img src="${img.src}" alt="${esc(img.alt)}">`;
  d.addEventListener('click', (ev) => { if (ev.target === d || ev.target.closest('.close')) d.close(); });
  d.addEventListener('close', () => d.remove());
  document.body.append(d);
  d.showModal();
});

function needData() {
  return `<section class="card hero">
    <h2>Import your data to start</h2>
    <p>This site holds no study material. Choose <b>data-bundle.zip</b> (made by the pipeline on your computer) and it is stored in this browser, so it works offline.</p>
    <a class="btn primary big" href="#/data">Import data</a></section>`;
}

// ---------------------------------------------------------------- home

// Countdown to the exam start. Uses the absolute exam time, so it is right in any time zone.
let countdownTimer = null;
function countdownText() {
  const ms = new Date(EXAM_DATE.at) - Date.now();
  if (ms <= 0) return 'Exam time has begun';
  const mins = Math.floor(ms / 60000);
  const d = Math.floor(mins / 1440), h = Math.floor((mins % 1440) / 60), m = mins % 60;
  return `${d} day${d === 1 ? '' : 's'} ${h} hr ${m} min to go`;
}
function countdownCard() {
  const when = new Date(EXAM_DATE.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'long', year: 'numeric', hour: 'numeric', minute: '2-digit' });
  return `<section class="card countdown" aria-label="Exam countdown"><b id="cd-text">${countdownText()}</b><span class="small muted">${esc(EXAM_DATE.label)}: ${esc(when)} IST</span></section>`;
}
function startCountdown() {
  clearInterval(countdownTimer);
  countdownTimer = setInterval(() => {
    const el = document.getElementById('cd-text');
    if (!el) return clearInterval(countdownTimer);   // left the home screen
    el.textContent = countdownText();
  }, 30000);
}

async function homeView(el) {
  const { manifest } = data.status();
  const active = await progress.getActive();
  let html = `<h1 class="title">UPSC Practice</h1>${countdownCard()}`;
  if (!manifest) { el.innerHTML = html + needData(); startCountdown(); return; }
  if (active) {
    html += `<a class="card banner" href="#/test">Unfinished test: ${Object.keys(active.answers).length} of ${active.qids.length} answered. <b>Resume →</b></a>`;
  }
  const examCard = async (e) => {
    if (!data.has(e)) return `<div class="card exam off"><h3>${EXAM_NAMES[e]}</h3><p class="muted">Not imported yet.</p></div>`;
    const ex = await data.exam(e);
    const s = progress.summary(ex.questions.filter((q) => q._scorable).map((q) => q.id));
    return `<a class="card exam" href="#/exam/${e}"><h3>${EXAM_NAMES[e]}</h3>
      <p>${ex.questions.length} questions · ${ex.topics.length} ${ex.topics.some((t) => t.chapters?.length) ? 'subjects' : 'topics'}</p>
      <div class="meter" role="img" aria-label="${pct(s.attempted, s.total)}% attempted"><i style="width:${pct(s.attempted, s.total)}%"></i></div>
      <p class="small muted">${s.attempted} attempted · ${s.attempted ? pct(s.right, s.attempted) + '% accuracy' : 'not started'}</p></a>`;
  };
  const allIds = [];
  for (const e of PRELIMS.filter(data.has)) allIds.push(...(await data.exam(e)).questions.filter((q) => q._scorable).map((q) => q.id));
  const s = progress.summary(allIds);
  const nWrong = progress.mistakes(allIds).length;
  const nBm = progress.flagged('bm').length, nMark = progress.flagged('mark').length;
  html += `<h2>Prelims</h2><div class="grid2">${await examCard('gs1')}${await examCard('csat')}</div>
    <div class="row wrap actions">
      <a class="btn primary" href="#/test-setup?type=mixed">Mixed Test</a>
      <a class="btn" href="#/test-setup?type=custom">Custom test</a>
      <a class="btn" href="#/practice?set=wrong" ${nWrong ? '' : 'aria-disabled="true"'}>Retry mistakes (${nWrong})</a>
      <a class="btn" href="#/practice?set=bm">Bookmarks (${nBm})</a>
      <a class="btn" href="#/practice?set=mark">Review later (${nMark})</a>
    </div>
    <h2>Mains</h2>
    ${await mainsCard()}
    <h2>Your progress</h2>
    <section class="stats">
      <div class="stat"><b>${s.attempted}</b><span>questions attempted</span></div>
      <div class="stat"><b>${s.attempted ? pct(s.right, s.attempted) + '%' : '–'}</b><span>accuracy (latest try)</span></div>
      <div class="stat"><b>${progress.streak()}</b><span>day streak</span></div>
      <div class="stat"><b>${progress.tests().length}</b><span>tests taken</span></div>
    </section>
    <p class="small muted">Last activity: ${progress.lastActivity() ? esc(fmtDate(progress.lastActivity())) : 'none yet'} · <a href="#/progress">Full dashboard</a></p>
    ${progressButtons()}
    ${dataStatus()}`;
  el.innerHTML = html;
  startCountdown();
}

async function mainsCard() {
  if (!data.has('mains')) return `<div class="card exam off"><h3>Mains GS I–IV</h3><p class="muted">Not imported yet.</p></div>`;
  const m = await data.exam('mains');
  const rev = m.items.filter((i) => progress.qstate(i.id).revised).length;
  return `<a class="card exam" href="#/mains"><h3>Mains GS I–IV</h3>
    <p>${m.items.length} questions with model answers · ${m.papers.length} papers</p>
    <div class="meter" role="img" aria-label="${pct(rev, m.items.length)}% revised"><i style="width:${pct(rev, m.items.length)}%"></i></div>
    <p class="small muted">${rev} revised</p></a>`;
}

function dataStatus() {
  const { source, manifest, bundleInfo } = data.status();
  const counts = Object.entries(manifest.exams).map(([k, v]) => `${SHORT[k] || k}: ${v.questions ?? v.items}`).join(' · ');
  return `<p class="small muted datastatus">Data: ${source === 'local' ? 'local <code>site/data/</code> (developer mode)' :
    `bundle ${esc(manifest.bundle_version)}, imported ${esc(fmtDate(bundleInfo.imported_at))}`} · ${esc(counts)} · <a href="#/data">Manage data</a></p>`;
}

// ---------------------------------------------------------------- data import

async function dataView(el) {
  const { source, manifest, bundleInfo } = data.status();
  el.innerHTML = `<div class="bar"><a class="back" href="#/" aria-label="Back">←</a><h1>Your data</h1></div>
  <section class="card">
    ${manifest ? `<p><b>Loaded:</b> ${source === 'local' ? 'local <code>site/data/</code> folder (developer mode). An imported bundle takes priority over it.' :
      `bundle <b>${esc(manifest.bundle_version)}</b> from <i>${esc(bundleInfo.file_name)}</i>, imported ${esc(fmtDate(bundleInfo.imported_at))}.`}</p>
      <ul>${Object.entries(manifest.exams).map(([k, v]) => `<li>${esc(v.title || k)}: ${v.questions ?? v.items} ${v.questions != null ? 'questions' : 'items'}${v.scorable != null ? ` (${v.scorable} usable in tests)` : ''}</li>`).join('')}
      ${PRELIMS.concat('mains').filter((e) => !manifest.exams[e]).map((e) => `<li class="muted">${EXAM_NAMES[e]}: not in this bundle</li>`).join('')}</ul>`
      : '<p>No data yet.</p>'}
    <label class="btn primary big" id="pick">${source === 'imported' ? 'Re-import data-bundle.zip' : 'Import data-bundle.zip'}
      <input type="file" id="bundle" accept=".zip,application/zip" hidden></label>
    <div id="importing" hidden><progress id="bar" max="1" value="0"></progress> <span id="ptext"></span></div>
    ${source === 'imported' ? '<p><button class="btn danger" data-act="delete">Delete imported data</button> <span class="small muted">Your progress is kept.</span></p>' : ''}
  </section>
  <section class="card warn">
    <h2>Keep your files safe</h2>
    <p>The browser can clear this storage (low space, clearing site data, private mode). Keep <b>data-bundle.zip</b> in your own cloud drive so you can re-import it, and use <b>Download my scores</b> now and then to back up your progress.</p>
    <p class="small">The study material is the publisher's. Don't upload the bundle anywhere public.</p>
  </section>
  <h2>Progress backup</h2>${progressButtons()}`;
  $('#bundle', el).addEventListener('change', async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    $('#importing', el).hidden = false;
    $('#pick', el).classList.add('disabled');
    try {
      await data.importBundle(file, (d, t) => {
        $('#bar', el).value = d / t;
        $('#ptext', el).textContent = `${d} / ${t} files`;
      });
      toast('Data imported.');
      location.hash = '#/';
    } catch (err) {
      $('#ptext', el).textContent = 'Import failed: ' + err.message;
      $('#pick', el).classList.remove('disabled');
    }
  });
  el.addEventListener('click', async (e) => {
    if (e.target.closest('[data-act="delete"]') && await confirmBox('Delete the imported study data from this browser? Your progress stays.', 'Delete')) {
      await data.deleteData();
      toast('Imported data deleted.');
      route();
    }
  });
}

// ---------------------------------------------------------------- exam overview

async function examView(el, p) {
  const e = p.exam;
  const ex = await data.exam(e);
  if (!ex) { el.innerHTML = `<div class="bar"><a class="back" href="#/">←</a><h1>${EXAM_NAMES[e] || e}</h1></div><p class="empty">Not imported yet. <a href="#/data">Import data</a></p>`; return; }
  const years = [...new Set(ex.questions.map((q) => q.year).filter(Boolean))].sort((a, b) => b - a);
  const ids = (f) => ex.questions.filter((q) => q._scorable && f(q)).map((q) => q.id);
  const row = (href, name, f, total) => {
    const s = progress.summary(ids(f));
    return `<a class="trow" href="${href}"><span class="grow">${esc(name)}</span>
      <span class="small muted">${total} Qs · ${s.attempted ? `${pct(s.right, s.attempted)}% of ${s.attempted}` : 'new'}</span>
      <span class="meter sm"><i style="width:${pct(s.attempted, s.total)}%"></i></span></a>`;
  };
  const all = ids(() => true);
  const sAll = progress.summary(all);
  el.innerHTML = `<div class="bar"><a class="back" href="#/" aria-label="Back">←</a><h1>${EXAM_NAMES[e]}</h1></div>
    <p class="muted">${ex.questions.length} questions (${all.length} with a single answer key) · ${sAll.attempted} attempted · ${sAll.attempted ? pct(sAll.right, sAll.attempted) + '% accuracy' : 'not started'}</p>
    <div class="row wrap actions">
      <a class="btn primary" href="#/test-setup?type=mixed&exam=${e}">Mixed Test</a>
      <a class="btn" href="#/practice?exam=${e}&set=new">Unattempted</a>
      <a class="btn" href="#/practice?exam=${e}&set=wrong">Mistakes (${progress.mistakes(all).length})</a>
      <a class="btn" href="#/practice?exam=${e}&set=bm">Bookmarks</a>
    </div>
    <div class="tabs" role="tablist"><button class="tab" role="tab" data-v="topics" aria-selected="true">By topic</button><button class="tab" role="tab" data-v="years" aria-selected="false">By year</button></div>
    <div class="tlist" data-pane="topics">${ex.topics.map((t) => {
      const n = ex.questions.filter((q) => q.topic === t.slug).length;
      if (!t.chapters?.length) return row(`#/practice?exam=${e}&topic=${t.slug}`, t.name, (q) => q.topic === t.slug, n);
      // GS: a subject opens to its chapters
      return `<details class="tgroup"${p.open === t.slug ? ' open' : ''}><summary>${row('', t.name, (q) => q.topic === t.slug, n).replace(/^<a class="trow" href="">|<\/a>$/g, '')}</summary>
        ${row(`#/practice?exam=${e}&topic=${t.slug}`, `All ${t.name} questions`, (q) => q.topic === t.slug, n).replace('class="trow"', 'class="trow sub all"')}
        ${t.chapters.map((c) => row(`#/practice?exam=${e}&topic=${t.slug}&chapter=${c.no}`, `${c.no}. ${c.name}`,
          (q) => q.topic === t.slug && q.chapter === c.no, ex.questions.filter((q) => q.topic === t.slug && q.chapter === c.no).length)
          .replace('class="trow"', 'class="trow sub"')).join('')}</details>`;
    }).join('')}</div>
    <div class="tlist" data-pane="years" hidden>${years.map((y) =>
      row(`#/practice?exam=${e}&year=${y}`, String(y), (q) => q.year === y, ex.questions.filter((q) => q.year === y).length)).join('')}</div>`;
  el.addEventListener('click', (ev) => {
    const t = ev.target.closest('[data-v]');
    if (!t) return;
    $$('[data-v]', el).forEach((b) => b.setAttribute('aria-selected', String(b === t)));
    $$('[data-pane]', el).forEach((pn) => { pn.hidden = pn.dataset.pane !== t.dataset.v; });
  });
}

// ---------------------------------------------------------------- search

async function searchView(el, p) {
  el.innerHTML = `<div class="bar"><a class="back" href="#/" aria-label="Back">←</a><h1>Search</h1></div>
    <input type="search" id="q" class="search" placeholder="Words from a question or its options" value="${esc(p.q || '')}" autocomplete="off" aria-label="Search questions">
    <p class="small muted" id="info"></p><div id="results"></div>`;
  const docs = await data.search();
  const input = $('#q', el);
  let timer;
  async function run() {
    const terms = input.value.toLowerCase().split(/\s+/).filter((w) => w.length > 1);
    history.replaceState(null, '', '#/search' + (input.value ? '?q=' + encodeURIComponent(input.value) : ''));
    if (!terms.length) { $('#results', el).innerHTML = ''; $('#info', el).textContent = `${docs.length} questions searchable.`; return; }
    const hits = docs.filter((d) => terms.every((t) => d[2].includes(t)));
    $('#info', el).textContent = `${hits.length} match${hits.length === 1 ? '' : 'es'}${hits.length > 60 ? ' (showing 60)' : ''}`;
    const out = [];
    for (const [id, exam, text] of hits.slice(0, 60)) {
      const q = await data.question(id);
      if (!q) continue;
      const ex = await data.exam(exam);
      if (exam === 'mains') {
        let snipM = esc(text.slice(0, 200) + (text.length > 200 ? '…' : ''));
        for (const t of terms) snipM = snipM.replace(new RegExp(t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'g'), (mm) => `<mark>${mm}</mark>`);
        out.push(`<a class="hit" href="#/mains-q?id=${encodeURIComponent(id)}">
          <span class="small muted">Mains · ${q.year} · ${esc(q.paper.replace('GS', 'GS '))} · Q${q.q_no}${q.part ? `(${q.part})` : ''} · ${q.marks} marks</span><span>${snipM}</span></a>`);
        continue;
      }
      const i = Math.max(0, text.indexOf(terms[0]) - 60);
      let snip = esc((i ? '…' : '') + text.slice(i, i + 200) + '…');
      for (const t of terms) snip = snip.replace(new RegExp(t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'g'), (m) => `<mark>${m}</mark>`);
      out.push(`<a class="hit" href="#/practice?exam=${exam}&topic=${q.topic}&start=${id}">
        <span class="small muted">${esc(SHORT[exam])} · ${esc(ex.topicName[q.topic])} · Q${q.local_no} · ${q.year || 'year ?'}</span><span>${snip}</span></a>`);
    }
    $('#results', el).innerHTML = out.join('');
  }
  input.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(run, 200); });
  input.focus();
  run();
}

// ---------------------------------------------------------------- progress dashboard

async function progressView(el) {
  let html = `<div class="bar"><a class="back" href="#/" aria-label="Back">←</a><h1>Progress</h1></div>`;
  if (!data.status().manifest) { el.innerHTML = html + needData(); return; }
  for (const e of PRELIMS.filter(data.has)) {
    const ex = await data.exam(e);
    html += `<h2>${EXAM_NAMES[e]}</h2><div class="tablewrap" tabindex="0" role="region" aria-label="${EXAM_NAMES[e]} accuracy by topic"><table class="data"><thead><tr><th>Topic</th><th>Attempted</th><th>Right</th><th>Wrong</th><th>Accuracy</th></tr></thead><tbody>`;
    for (const t of ex.topics) {
      const s = progress.summary(ex.questions.filter((q) => q._scorable && q.topic === t.slug).map((q) => q.id));
      html += `<tr><td><a href="#/practice?exam=${e}&topic=${t.slug}">${esc(t.name)}</a></td><td>${s.attempted} / ${s.total}</td><td>${s.right}</td>
        <td>${s.wrong ? `<a href="#/practice?exam=${e}&topic=${t.slug}&set=wrong">${s.wrong}</a>` : 0}</td>
        <td><span class="bar-mini"><i style="width:${pct(s.right, s.attempted)}%"></i></span> ${s.attempted ? pct(s.right, s.attempted) + '%' : '–'}</td></tr>`;
    }
    html += '</tbody></table></div>';
  }
  if (data.has('mains')) {
    const m = await data.exam('mains');
    html += `<h2>Mains</h2><div class="tablewrap" tabindex="0" role="region" aria-label="Mains revision by paper"><table class="data"><thead><tr><th>Paper</th><th>Questions</th><th>Revised</th><th>Bookmarked</th></tr></thead><tbody>
      ${['GS1', 'GS2', 'GS3', 'GS4'].map((pp) => {
        const its = m.items.filter((i) => i.paper === pp);
        const rv = its.filter((i) => progress.qstate(i.id).revised).length;
        const bm = its.filter((i) => progress.qstate(i.id).bm).length;
        return `<tr><td><a href="#/mains?paper=${pp}">${pp.replace('GS', 'GS ')}</a></td><td>${its.length}</td><td>${rv}</td><td>${bm ? `<a href="#/mains?paper=${pp}&state=bm">${bm}</a>` : 0}</td></tr>`;
      }).join('')}</tbody></table></div>`;
  }
  const ts = progress.tests();
  html += `<h2>Tests</h2>${ts.length ? `<div class="tablewrap" tabindex="0" role="region" aria-label="Test history"><table class="data"><thead><tr><th>Date</th><th>Type</th><th>Score</th><th>Accuracy</th><th>Time</th></tr></thead><tbody>
    ${ts.map((t) => `<tr><td><a href="#/result?id=${t.id}">${esc(fmtDate(t.at))}</a></td><td>${esc(t.type)} · ${esc(t.pool.map((x) => SHORT[x]).join('+'))}</td>
      <td>${t.right} / ${t.n}</td><td>${pct(t.right, t.attempted)}%</td><td>${fmtDuration(t.elapsedMs)}</td></tr>`).join('')}</tbody></table></div>` : '<p class="muted">No tests yet.</p>'}
    <p class="small muted">Day streak: ${progress.streak()} · last activity ${progress.lastActivity() ? esc(fmtDate(progress.lastActivity())) : 'none'}</p>
    ${progressButtons()}`;
  el.innerHTML = html;
}

// ---------------------------------------------------------------- router

const ROUTES = {
  '': homeView, data: dataView, exam: examView, practice: practiceView, 'test-setup': testSetupView,
  test: testRunView, result: resultView, search: searchView, progress: progressView,
  mains: mainsListView, 'mains-q': mainsItemView,
};

async function route() {
  if (cleanup) { cleanup(); cleanup = null; }
  const [path, qs] = location.hash.replace(/^#\/?/, '').split('?');
  const [name, arg] = path.split('/');
  const params = Object.fromEntries(new URLSearchParams(qs || ''));
  if (name === 'exam') params.exam = arg;
  const view = ROUTES[name] || homeView;
  const el = document.createElement('div');
  el.className = 'view';
  main.replaceChildren(el);
  $$('.nav a').forEach((a) => a.toggleAttribute('aria-current', a.getAttribute('href') === '#/' + (name || '')));
  try {
    cleanup = (await view(el, params)) || null;
  } catch (err) {
    console.error(err);
    el.innerHTML = `<p class="empty">Something went wrong: ${esc(err.message)}</p>`;
  }
  if (!['practice', 'test', 'mains-q'].includes(name)) scrollTo({ top: 0 });
}

// ---------------------------------------------------------------- theme + start

function applyTheme(t) {
  document.documentElement.dataset.theme = t;
  $('#theme').textContent = { auto: 'Auto', light: 'Light', dark: 'Dark' }[t];
  $('#theme').setAttribute('aria-label', `Theme: ${t}. Click to change.`);
}
$('#theme').addEventListener('click', () => {
  const order = ['auto', 'light', 'dark'];
  const t = order[(order.indexOf(localStorage.getItem('theme') || 'auto') + 1) % 3];
  try { localStorage.setItem('theme', t); } catch { /* storage blocked */ }
  applyTheme(t);
});
let savedTheme = 'auto';
try { savedTheme = localStorage.getItem('theme') || 'auto'; } catch { /* storage blocked */ }
applyTheme(savedTheme);

async function start() {
  await Promise.all([data.init(), progress.load()]);
  addEventListener('hashchange', route);
  await route();
  if ('serviceWorker' in navigator && location.protocol !== 'file:') {
    navigator.serviceWorker.register('sw.js').catch((e) => console.warn('service worker', e));
  }
}
start();
