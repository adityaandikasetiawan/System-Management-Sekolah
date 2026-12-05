/**
 * unit-live.js — Public unit portal page
 * Renders unit info, announcements, calendar, official pages, and articles
 * Pattern: IIFE, async/await, DOM-first rendering
 */

'use strict';

(function initUnitLive() {

  const params = new URLSearchParams(location.search);
  const slug = params.get('unit') ?? '';
  const SLUG_PATTERN = /^[a-z0-9-]{2,60}$/;

  function getEl(id) {
    return document.getElementById(id);
  }

  async function fetchJson(path) {
    const res = await fetch(path);
    if (!res.ok) throw new Error(`Konten tidak tersedia (${res.status})`);
    return res.json();
  }

  /** Render a list of content items into a container */
  function renderList(containerId, items) {
    const root = getEl(containerId);
    if (!root) return;
    root.replaceChildren();

    if (!items.length) {
      const p = document.createElement('p');
      p.textContent = 'Belum ada konten yang dipublikasikan.';
      root.append(p);
      return;
    }

    for (const item of items) {
      const article = document.createElement('article');
      article.className = 'card';

      const h = document.createElement('h3');
      h.textContent = item.title;

      const p = document.createElement('p');
      p.textContent = item.detail;

      article.append(h, p);
      root.append(article);
    }
  }

  /** Render official CMS pages as card links */
  function renderOfficialPages(pages) {
    const root = getEl('officialPages');
    if (!root) return;
    root.replaceChildren();
    for (const page of pages) {
      const link = document.createElement('a');
      link.className = 'card';
      link.href = `unit-page?unit=${encodeURIComponent(slug)}&page=${encodeURIComponent(page.slug)}`;
      link.textContent = page.title;
      root.append(link);
    }
  }

  async function start() {
    if (!SLUG_PATTERN.test(slug)) {
      throw new Error('Pilih unit yang valid dari halaman utama.');
    }

    const base = `/public/units/${encodeURIComponent(slug)}`;

    // Load unit info first to get name/description
    const unit = await fetchJson(base);
    const unitEl = getEl('unit');
    const descEl = getEl('desc');
    if (unitEl) unitEl.textContent = unit.name;
    if (descEl) descEl.textContent = unit.description;

    // Load content in parallel
    const [announcements, calendar, pages] = await Promise.all([
      fetchJson(`${base}/content?module=announcements`),
      fetchJson(`${base}/content?module=calendar`),
      fetchJson(`${base}/pages`),
    ]);

    renderList('news', announcements);
    renderList('agenda', calendar);
    renderOfficialPages(pages);
  }

  start().catch(err => {
    const unitEl = getEl('unit');
    const errorEl = getEl('error');
    if (unitEl) unitEl.textContent = 'Unit tidak tersedia';
    if (errorEl) errorEl.textContent = err.message;
  });

})();
