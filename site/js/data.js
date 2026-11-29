// One loader, two sources (brief §8):
//   "imported": data-bundle.zip unpacked into IndexedDB (the normal case, works offline)
//   "local":    site/data/ sitting next to the site on a dev machine
// The rest of the app only calls the functions exported here.

import * as db from './db.js';
import { listZip, entryBlob } from './zip.js';
import { SCHEMA_VERSION, UNSCORABLE_REASONS } from './config.js';

let source = null;     // 'imported' | 'local' | null
let manifest = null;
let bundleInfo = null; // { bundle_version, imported_at, file_name, size }
const exams = {};      // exam -> enriched exam object (cached)
const imgUrls = new Map();
let searchDocs = null;

export async function init() {
  source = null; manifest = null; bundleInfo = null;
  for (const k of Object.keys(exams)) delete exams[k];
  searchDocs = null;
  bundleInfo = await db.get('kv', 'bundle');
  if (bundleInfo) {
    const blob = await db.get('files', 'manifest.json');
    if (blob) { manifest = JSON.parse(await blob.text()); source = 'imported'; return; }
  }
  if (location.hostname.endsWith('github.io')) return;   // the published site never has a data/ folder
  try {
    const r = await fetch('data/manifest.json', { cache: 'no-cache' });
    if (r.ok) { manifest = await r.json(); source = 'local'; }
  } catch { /* offline or not present */ }
}

export const status = () => ({ source, manifest, bundleInfo });
export const has = (exam) => !!manifest?.exams?.[exam];

async function readText(path) {
  if (source === 'imported') {
    const blob = await db.get('files', path);
    if (!blob) throw new Error(`Missing ${path} in the imported data.`);
    return blob.text();
  }
  const r = await fetch('data/' + path);
  if (!r.ok) throw new Error(`Could not load ${path}`);
  return r.text();
}

export function scorable(q) {
  return q.answer_kind === 'single' && !q.review_reasons.some((r) => UNSCORABLE_REASONS.includes(r));
}

// Loads one exam file and adds lookup tables.
export async function exam(name) {
  if (exams[name]) return exams[name];
  if (!has(name)) return null;
  const d = JSON.parse(await readText(manifest.exams[name].file));
  d.byId = new Map();
  d.passById = new Map((d.passages || []).map((p) => [p.id, p]));
  d.topicName = Object.fromEntries((d.topics || []).map((t) => [t.slug, t.name]));
  for (const q of d.questions || []) { q._scorable = scorable(q); d.byId.set(q.id, q); }
  for (const it of d.items || []) d.byId.set(it.id, it);     // Mains
  exams[name] = d;
  return d;
}

export async function question(id) {
  const ex = await exam(id.split('-')[0]);
  return ex?.byId.get(id) || null;
}

export async function search() {
  if (!searchDocs) searchDocs = JSON.parse(await readText(manifest.search || 'search.json')).docs;
  return searchDocs;
}

// Image paths in the JSON are relative to the bundle root ("img/csat/x.webp").
export async function imgURL(src) {
  if (!src || src.startsWith('data:')) return src;
  if (source !== 'imported') return 'data/' + src;
  if (imgUrls.has(src)) return imgUrls.get(src);
  const blob = await db.get('files', src);
  const url = blob ? URL.createObjectURL(blob) : '';
  imgUrls.set(src, url);
  return url;
}

const TYPES = { json: 'application/json', webp: 'image/webp', png: 'image/png', jpg: 'image/jpeg', svg: 'image/svg+xml' };

// Unpacks data-bundle.zip into IndexedDB. onProgress(done, total) is called as it goes.
export async function importBundle(file, onProgress = () => {}) {
  const entries = listZip(await file.arrayBuffer());
  const man = entries.find((e) => e.name === 'manifest.json');
  if (!man) throw new Error('This ZIP has no manifest.json, so it is not a data bundle.');
  const m = JSON.parse(await (await entryBlob(man)).text());
  if (m.schema_version !== SCHEMA_VERSION) {
    throw new Error(`This bundle uses data format ${m.schema_version}; this site reads format ${SCHEMA_VERSION}.`);
  }
  await db.clear('files');
  await db.del('kv', 'bundle');
  const batch = [];
  for (let i = 0; i < entries.length; i++) {
    const e = entries[i];
    batch.push([e.name, await entryBlob(e, TYPES[e.name.split('.').pop()] || '')]);
    if (batch.length === 200 || i === entries.length - 1) {
      await db.putMany('files', batch.splice(0));
      onProgress(i + 1, entries.length);
    }
  }
  await db.put('kv', 'bundle', {
    bundle_version: m.bundle_version, imported_at: new Date().toISOString(),
    file_name: file.name, size: file.size, files: entries.length,
  });
  for (const url of imgUrls.values()) URL.revokeObjectURL(url);
  imgUrls.clear();
  await init();
}

export async function deleteData() {
  await db.clear('files');
  await db.del('kv', 'bundle');
  for (const url of imgUrls.values()) URL.revokeObjectURL(url);
  imgUrls.clear();
  await init();
}
