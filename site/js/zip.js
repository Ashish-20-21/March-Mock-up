// Minimal ZIP reader: enough for data-bundle.zip (stored or deflated entries, no ZIP64).
// Uses the browser's built-in DecompressionStream, so no library is needed.

export function listZip(buffer) {
  const v = new DataView(buffer);
  // The "end of central directory" record sits in the last 64 KB.
  let eocd = -1;
  for (let i = buffer.byteLength - 22; i >= Math.max(0, buffer.byteLength - 65557); i--) {
    if (v.getUint32(i, true) === 0x06054b50) { eocd = i; break; }
  }
  if (eocd < 0) throw new Error('This file is not a ZIP archive.');
  const count = v.getUint16(eocd + 10, true);
  let p = v.getUint32(eocd + 16, true);
  const dec = new TextDecoder();
  const entries = [];
  for (let n = 0; n < count; n++) {
    if (v.getUint32(p, true) !== 0x02014b50) throw new Error('The ZIP file is damaged.');
    const method = v.getUint16(p + 10, true);
    const csize = v.getUint32(p + 20, true);
    const nameLen = v.getUint16(p + 28, true);
    const extraLen = v.getUint16(p + 30, true);
    const commentLen = v.getUint16(p + 32, true);
    const local = v.getUint32(p + 42, true);
    const name = dec.decode(new Uint8Array(buffer, p + 46, nameLen));
    p += 46 + nameLen + extraLen + commentLen;
    if (name.endsWith('/')) continue;
    // The local header has its own name/extra lengths.
    const start = local + 30 + v.getUint16(local + 26, true) + v.getUint16(local + 28, true);
    entries.push({ name, method, data: new Uint8Array(buffer, start, csize) });
  }
  return entries;
}

export async function entryBlob(entry, type = '') {
  if (entry.method === 0) return new Blob([entry.data], { type });
  if (entry.method !== 8) throw new Error(`Unsupported compression in ${entry.name}`);
  const stream = new Blob([entry.data]).stream().pipeThrough(new DecompressionStream('deflate-raw'));
  const buf = await new Response(stream).arrayBuffer();
  return new Blob([buf], { type });
}
