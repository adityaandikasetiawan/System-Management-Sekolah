/**
 * page-view.js — Render a published CMS page or a live preview from sessionStorage
 * Pattern: IIFE, DOM-first, no string HTML injection
 */

'use strict';

(function initPageView() {

  const $ = id => document.getElementById(id);

  /** Sanitise a URL — only allow same-origin http/https */
  function isSafeUrl(url) {
    if (!url) return false;
    try {
      const u = new URL(url, location.origin);
      return u.protocol === 'https:' || (u.origin === location.origin && u.protocol === 'http:');
    } catch {
      return false;
    }
  }

  /** Resolve a preview image URL (CMS draft uses private /cms/units/ path) */
  function resolveImageUrl(url) {
    const isPreview = location.pathname.endsWith('/page-preview');
    if (isPreview && /^\/public\/cms-media\/\d+\/\d+$/.test(url)) {
      return url.replace('/public/cms-media/', '/cms/units/').replace(/(\d+)\/(\d+)$/, '$1/media/$2');
    }
    return url;
  }

  /** Build a single block section element */
  function buildBlock(block) {
    const section = document.createElement('section');

    const heading = document.createElement(block.type === 'hero' ? 'h1' : 'h2');
    heading.textContent = block.heading ?? '';

    const body = document.createElement('p');
    // Preserve line breaks
    for (const [i, line] of (block.body ?? '').split('\n').entries()) {
      if (i > 0) body.append(document.createElement('br'));
      body.append(document.createTextNode(line));
    }

    section.append(heading, body);

    if (isSafeUrl(block.image_url)) {
      const img = document.createElement('img');
      img.src = resolveImageUrl(block.image_url);
      img.alt = block.heading ?? '';
      img.loading = 'lazy';
      section.append(img);
    }

    if (Array.isArray(block.items) && block.items.length) {
      const items = document.createElement('div');
      items.className = 'cards';
      for (const item of block.items) {
        const card = document.createElement('div');
        card.className = 'card';
        card.textContent = item;
        items.append(card);
      }
      section.append(items);
    }

    if (isSafeUrl(block.button_url)) {
      const link = document.createElement('a');
      link.className = 'btn';
      link.href = block.button_url;
      link.rel = 'noopener noreferrer';
      link.textContent = block.button_label || 'Selengkapnya';
      section.append(link);
    }

    if (block.type === 'faq' && Array.isArray(block.items)) {
      // Rebuild for FAQ layout
      section.replaceChildren(heading);
      for (const item of block.items) {
        const faqItem = document.createElement('div');
        faqItem.className = 'faqitem';
        faqItem.textContent = item;
        section.append(faqItem);
      }
    }

    // Apply layout class
    if (['compact', 'wide'].includes(block.layout)) {
      section.classList.add(`layout-${block.layout}`);
    }

    return section;
  }

  /** Set page-level meta tags */
  function setMeta(page) {
    document.title = `${page.title} | Baituljannah`;
    for (const [name, content] of [
      ['description', page.description],
      ['og:title', page.title],
      ['og:description', page.description],
    ]) {
      const meta = document.createElement('meta');
      meta.setAttribute(name.startsWith('og:') ? 'property' : 'name', name);
      meta.content = content ?? '';
      document.head.append(meta);
    }
  }

  /** Apply theme colour token */
  function applyTheme(color) {
    if (/^#[a-fA-F0-9]{6}$/.test(color)) {
      document.documentElement.style.setProperty('--theme', color);
    }
  }

  /** Render a full page object into #content */
  function render(page) {
    setMeta(page);
    applyTheme(page.theme_color ?? '');

    const content = $('content');
    if (!content) return;
    content.replaceChildren();

    const blocks = page.blocks ?? [];
    if (!blocks.length) {
      const fallback = document.createElement('section');
      fallback.append(Object.assign(document.createElement('h1'), { textContent: 'Halaman belum memiliki konten' }));
      content.append(fallback);
      return;
    }

    for (const block of blocks) {
      content.append(buildBlock(block));
    }
  }

  /** Show an error state in #content */
  function renderError(message) {
    const content = $('content');
    if (!content) return;
    const wrapper = document.createElement('div');
    wrapper.className = 'error';
    const h = document.createElement('h1');
    h.textContent = 'Halaman tidak tersedia';
    const p = document.createElement('p');
    p.textContent = message;
    const link = document.createElement('a');
    link.href = 'portal';
    link.textContent = 'Kembali ke beranda';
    wrapper.append(h, p, link);
    content.replaceChildren(wrapper);
  }

  async function main() {
    try {
      // Preview mode: data from sessionStorage
      if (location.pathname.endsWith('/page-preview')) {
        const raw = sessionStorage.getItem('bj_preview');
        if (!raw) throw new Error('Pratinjau belum tersedia. Buka kembali dari CMS.');
        const previewLabel = $('previewLabel');
        if (previewLabel) previewLabel.textContent = 'Pratinjau · belum dipublikasikan';
        render(JSON.parse(raw));
        return;
      }

      // Published page mode
      const params = new URLSearchParams(location.search);
      const unit = params.get('unit');
      const page = params.get('page');

      if (!unit || !page || !/^[a-z0-9-]+$/.test(unit + page)) {
        throw new Error('Alamat halaman tidak valid');
      }

      const res = await fetch(`/public/units/${encodeURIComponent(unit)}/pages/${encodeURIComponent(page)}`);
      if (!res.ok) throw new Error('Halaman tidak ditemukan atau belum dipublikasikan');
      render(await res.json());

    } catch (err) {
      renderError(err.message);
    }
  }

  main();

})();
