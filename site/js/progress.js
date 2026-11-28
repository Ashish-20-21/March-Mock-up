// The learner's own data: attempts, bookmarks, marks, notes, finished tests, resume points.
// Kept in IndexedDB (kv store, key "progress"), separate from the imported study data,
// so deleting or re-importing the data never touches progress.

import * as db from './db.js';

const KEY = 'progress';
let P = null;
let latest = new Map();   // question id -> last attempt
let saveTimer = null;

function blank() {
  return { v: 1, created: new Date().toISOString(), attempts: [], q: {}, tests: [], resume: {}, days: [] };
}

function reindex() {
  latest = new Map();
  for (const a of P.attempts) latest.set(a.qid, a);
}

export async function load() {
  P = (await db.get('kv', KEY)) || blank();
  for (const k of ['attempts', 'tests', 'days']) P[k] ||= [];
  P.q ||= {}; P.resume ||= {};
  reindex();
}

function save() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(flush, 250);
}
export function flush() {
  clearTimeout(saveTimer);
  return db.put('kv', KEY, P);
}
addEventListener('pagehide', flush);
document.addEventListener('visibilitychange', () => { if (document.hidden) flush(); });

function touchDay() {
  const d = new Date().toLocaleDateString('en-CA');   // YYYY-MM-DD, local time
  if (P.days[P.days.length - 1] !== d) P.days.push(d);
  P.last_activity = new Date().toISOString();
}

// ---- attempts ----
export function record({ qid, choice, correct, mode, ms = 0, test = null }) {
  const a = { qid, choice, ok: !!correct, mode, at: new Date().toISOString(), ms: Math.round(ms) };
  if (test) a.test = test;
  P.attempts.push(a);
  latest.set(qid, a);
  touchDay();
  save();
}
export const last = (qid) => latest.get(qid) || null;
export const status = (qid) => { const a = latest.get(qid); return a ? (a.ok ? 'right' : 'wrong') : 'new'; };

// Summary over a list of question ids, using each question's latest attempt.
export function summary(qids) {
  let attempted = 0, right = 0;
  for (const id of qids) {
    const a = latest.get(id);
    if (a) { attempted++; if (a.ok) right++; }
  }
  return { total: qids.length, attempted, right, wrong: attempted - right };
}

export const mistakes = (qids) => qids.filter((id) => latest.get(id)?.ok === false);

// ---- per-question state ----
export const qstate = (qid) => P.q[qid] || {};
export function setQ(qid, patch) {
  const s = { ...(P.q[qid] || {}), ...patch };
  for (const k of Object.keys(s)) if (!s[k]) delete s[k];
  if (Object.keys(s).length) P.q[qid] = s; else delete P.q[qid];
  save();
  return s;
}
export const flagged = (key) => Object.keys(P.q).filter((id) => P.q[id][key]);

// ---- resume points for practice sets ----
export const resumeAt = (key) => P.resume[key];
export function setResume(key, qid) { P.resume[key] = qid; save(); }

// ---- tests ----
export function addTest(t) { P.tests.push(t); touchDay(); save(); }
export const tests = () => P.tests.slice().reverse();
export const test = (id) => P.tests.find((t) => t.id === id) || null;

export async function getActive() { return db.get('kv', 'activeTest'); }
export async function setActive(t) { return t ? db.put('kv', 'activeTest', t) : db.del('kv', 'activeTest'); }

// ---- overview ----
export function streak() {
  const days = new Set(P.days);
  let n = 0;
  const d = new Date();
  if (!days.has(d.toLocaleDateString('en-CA'))) d.setDate(d.getDate() - 1);   // today not done yet: count up to yesterday
  while (days.has(d.toLocaleDateString('en-CA'))) { n++; d.setDate(d.getDate() - 1); }
  return n;
}
export const lastActivity = () => P.last_activity || null;
export const attemptCount = () => latest.size;

// ---- export / import ----
export function exportJSON() {
  return JSON.stringify({ kind: 'upsc-practice-progress', exported_at: new Date().toISOString(), ...P }, null, 1);
}

function csvCell(v) {
  const s = String(v ?? '');
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

export function exportCSV() {
  const rows = [['date', 'test_type', 'pool', 'questions', 'attempted', 'correct', 'wrong', 'skipped',
    'accuracy_pct', 'upsc_marks', 'max_marks', 'time_min', 'topic_breakdown']];
  for (const t of P.tests) {
    const topics = Object.entries(t.topics || {})
      .map(([k, s]) => `${k} ${s.right}/${s.n}`).join('; ');
    rows.push([t.at, t.type, (t.pool || []).join('+'), t.n, t.attempted, t.right, t.wrong, t.n - t.attempted,
      t.attempted ? Math.round((100 * t.right) / t.attempted) : 0, t.marks?.toFixed(2), t.maxMarks?.toFixed(2),
      (t.elapsedMs / 60000).toFixed(1), topics]);
  }
  return rows.map((r) => r.map(csvCell).join(',')).join('\n');
}

// Merges a progress file into what is here. Nothing local is thrown away.
export function importJSON(text) {
  const d = JSON.parse(text);
  if (d.kind !== 'upsc-practice-progress' || !Array.isArray(d.attempts)) {
    throw new Error('This is not a progress file from this site.');
  }
  const key = (a) => `${a.qid}|${a.at}`;
  const have = new Set(P.attempts.map(key));
  const added = d.attempts.filter((a) => !have.has(key(a)));
  P.attempts = P.attempts.concat(added).sort((a, b) => (a.at < b.at ? -1 : 1));
  const testIds = new Set(P.tests.map((t) => t.id));
  const newTests = (d.tests || []).filter((t) => !testIds.has(t.id));
  P.tests = P.tests.concat(newTests).sort((a, b) => (a.at < b.at ? -1 : 1));
  for (const [id, s] of Object.entries(d.q || {})) {
    const mine = P.q[id] || {};
    P.q[id] = { bm: mine.bm || s.bm, mark: mine.mark || s.mark, note: mine.note || s.note };
    for (const k of Object.keys(P.q[id])) if (!P.q[id][k]) delete P.q[id][k];
  }
  P.days = [...new Set([...P.days, ...(d.days || [])])].sort();
  if (!P.last_activity || (d.last_activity && d.last_activity > P.last_activity)) P.last_activity = d.last_activity;
  reindex();
  save();
  return { attempts: added.length, tests: newTests.length };
}
