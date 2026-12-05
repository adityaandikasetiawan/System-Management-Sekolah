/**
 * unit-site.js — Applies unit branding (logo, favicon, theme colour, nav, articles)
 * Loaded on unit-live.html and unit-page.html after the page's own scripts
 * Pattern: async IIFE, graceful degradation (never crashes visible page)
 */

'use strict';

(async function initUnitSite() {

  const params = new URLSearchParams(location.search);
  const slug = params.get('unit');
  if (!slug || !/^[a-z0-9-]+$/.test(slug)) return;

  const base = `/public/units/${encodeURIComponent(slug)}`;

  async function getJson(url) {
    const res = await fetch(url);
    if (!res.ok) throw new Error('Konten tidak tersedia');
    return res.json();
  }

  function mediaUrl(unitId, mediaId) {
    return `/public/cms-media/${unitId}/${mediaId}`;
  }

  function applyBranding(settings, unit) {
    const header = document.querySelector('header');
    if (!header) return;

    // Logo image
    if (settings.logo_id) {
      const img = document.createElement('img');
      img.src = mediaUrl(unit.id, settings.logo_id);
      img.alt = settings.name || unit.name;
      img.width = 48;
      img.height = 48;
      header.prepend(img);
    }

    // Unit display name
    if (settings.name) {
      const name = document.createElement('strong');
      name.textContent = settings.name;
      header.prepend(name);
    }

    // Favicon
    if (settings.favicon_id) {
      const link = document.createElement('link');
      link.rel = 'icon';
      link.href = mediaUrl(unit.id, settings.favicon_id);
      document.head.append(link);
    }

    // Theme colour
    if (/^#[a-f0-9]{6}$/i.test(settings.primary)) {
      document.documentElement.style.setProperty('--theme', settings.primary);
    }
    if (/^#[a-f0-9]{6}$/i.test(settings.secondary)) {
      document.body.style.backgroundColor = settings.secondary;
    }
  }

  function applyNav(settings) {
    const nav = document.getElementById('unitMenu') ?? (() => {
      const n = document.createElement('nav');
      document.querySelector('header')?.append(n);
      return n;
    })();
    nav.replaceChildren();
    for (const [i, item] of settings.menu.entries()) {
      if (i > 0) nav.append(document.createTextNode(' · '));
      const a = document.createElement('a');
      a.textContent = item.label;
      a.href = `unit-page?${new URLSearchParams({ unit: slug, page: item.page_slug })}`;
      nav.append(a);
    }
  }

  function applyContact(settings) {
    const el = document.getElementById('unitContact');
    if (el) el.textContent = settings.contact ?? '';
  }

  async function loadArticles(unit) {
    const articlesEl = document.getElementById('unitArticles');
    const searchInput = document.getElementById('articleSearch');
    const searchBtn = document.getElementById('articleSearchButton');
    if (!articlesEl) return;

    async function fetchArticles(query = '') {
      const url = `${base}/articles?${new URLSearchParams({ q: query })}`;
      const res = await fetch(url);
      if (!res.ok) throw new Error('Konten tidak tersedia');
      return res.json();
    }

    function renderArticles(rows) {
      articlesEl.replaceChildren();
      if (!rows.length) { articlesEl.textContent = 'Tidak ada artikel.'; return; }
      for (const r of rows) {
        const link = document.createElement('a');
        link.className = 'card';
        link.href = `${base}/articles/${encodeURIComponent(r.slug)}`;

        if (r.thumbnail_id) {
          const img = document.createElement('img');
          img.src = mediaUrl(unit.id, r.thumbnail_id);
          img.alt = r.title;
          img.width = 160;
          link.append(img);
        }

        const h = document.createElement('h3');
        h.textContent = r.title;
        const p = document.createElement('p');
        p.textContent = r.description;
        link.append(h, p);
        articlesEl.append(link);
      }
    }

    try {
      const articles = await fetchArticles();
      renderArticles(articles);
    } catch (err) {
      articlesEl.textContent = err.message;
    }

    if (searchBtn) {
      searchBtn.addEventListener('click', async () => {
        try {
          const articles = await fetchArticles(searchInput?.value ?? '');
          renderArticles(articles);
        } catch (err) {
          articlesEl.textContent = err.message;
        }
      });
    }
  }

  try {
    const [settings, unit] = await Promise.all([getJson(`${base}/site-settings`), getJson(base)]);
    applyBranding(settings, unit);
    applyNav(settings);
    applyContact(settings);
    await loadArticles(unit);
  } catch {
    // Branding is optional — page works without it
  }

})();
