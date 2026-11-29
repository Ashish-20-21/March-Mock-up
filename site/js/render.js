// Renders content blocks (schema §2) to HTML. Text is always escaped; only <b>, <sup>, <sub> survive.

import { imgURL } from './data.js';
import { esc } from './ui.js';

export function inline(text) {
  return esc(text).replace(/&lt;(\/?)(b|sup|sub)&gt;/g, '<$1$2>');
}

function figure(src, w, h, alt = 'Figure') {
  const size = w && h ? ` width="${w}" height="${h}"` : '';
  return `<button type="button" class="fig" data-zoom title="Tap to zoom">` +
    `<img data-src="${esc(src)}" alt="${esc(alt)}"${size} loading="lazy"></button>`;
}

export function image(img, alt) {
  return img ? figure(img.src, img.w, img.h, alt) : '';
}

export function blocks(list = []) {
  return list.map((b) => {
    switch (b.type) {
      case 'p': return `<p>${inline(b.text)}</p>`;
      case 'h': return `<h${b.level === 2 ? 3 : 4} class="bh">${inline(b.text)}</h${b.level === 2 ? 3 : 4}>`;
      case 'ul': return `<ul>${b.items.map((t) => `<li>${inline(t)}</li>`).join('')}</ul>`;
      case 'ol': return `<ol class="labelled">${b.items.map((it) =>
        `<li><span class="lbl">${esc(it.label)}.</span> <span>${inline(it.text)}</span></li>`).join('')}</ol>`;
      case 'table': return `<div class="tablewrap" tabindex="0" role="region" aria-label="Table"><table>` +
        (b.header ? `<thead><tr>${b.header.map((c) => `<th>${inline(c)}</th>`).join('')}</tr></thead>` : '') +
        `<tbody>${b.rows.map((r) => `<tr>${r.map((c) => `<td>${inline(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
      case 'figure': return figure(b.src, b.w, b.h, b.alt || 'Figure');
      case 'callout': return `<aside class="callout"><strong>${inline(b.title || '')}</strong>${blocks(b.blocks)}</aside>`;
      default: return '';
    }
  }).join('');
}

// Fills in <img data-src> once the HTML is on the page (images may live in IndexedDB).
export async function hydrate(root) {
  for (const img of root.querySelectorAll('img[data-src]')) {
    const src = img.getAttribute('data-src');
    img.removeAttribute('data-src');
    img.src = await imgURL(src);
  }
}
