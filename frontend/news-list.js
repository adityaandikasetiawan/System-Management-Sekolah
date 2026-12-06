/**
 * news-list.js — News page: announcements + agenda from all units, filterable
 */

'use strict';

(function newsPage() {

  async function getJson(path) {
    const r = await fetch(path);
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  }

  const COLORS = ['#f59e0b', '#0d7a4f', '#2563eb', '#7c3aed'];
  const EMOJI = { announcements: '📣', calendar: '📅' };

  // Nav
  const nav = document.getElementById('nav');
  window.addEventListener('scroll', () => nav?.classList.toggle('scrolled', window.scrollY > 8), { passive: true });

  const hamb = document.getElementById('hamb');
  const links = document.getElementById('links');
  hamb?.addEventListener('click', () => {
    const open = links.classList.toggle('open');
    hamb.setAttribute('aria-expanded', String(open));
  });
  links?.addEventListener('click', e => {
    if (e.target.tagName === 'A') {
      links.classList.remove('open');
      hamb.setAttribute('aria-expanded', 'false');
    }
  });

  let allItems = [];   // { title, detail, created_at, unitSlug, unitName, module }

  function render(filter) {
    const grid = document.getElementById('newsGrid');
    const empty = document.getElementById('emptyMsg');
    if (!grid) return;

    const show = filter === 'all' ? allItems : allItems.filter(x => x.unitSlug === filter);

    grid.replaceChildren();
    empty.style.display = show.length ? 'none' : 'block';

    for (const [i, item] of show.entries()) {
      const card = document.createElement('article');
      card.className = 'news-card reveal';
      card.style.setProperty('--nc', COLORS[i % COLORS.length]);

      const bar = document.createElement('div');
      bar.className = 'news-card__bar';
      bar.setAttribute('aria-hidden', 'true');
      bar.textContent = EMOJI[item.module] ?? '📣';

      const body = document.createElement('div');
      body.className = 'news-card__body';

      const meta = document.createElement('span');
      meta.className = 'news-card__meta';
      meta.textContent = `${item.unitName} · ${(item.created_at ?? '').slice(0, 10)}`;

      const h3 = document.createElement('h3');
      h3.textContent = item.title;

      const p = document.createElement('p');
      p.textContent = item.detail;

      body.append(meta, h3, p);
      card.append(bar, body);
      grid.append(card);

      requestAnimationFrame(() => card.classList.add('in'));
    }
  }

  // Tabs (built after units load)
  function buildTabs(units) {
    const tabs = document.getElementById('unitTabs');
    if (!tabs) return;
    for (const u of units) {
      const b = document.createElement('button');
      b.className = 'tab';
      b.dataset.unit = u.slug;
      b.setAttribute('role', 'tab');
      b.setAttribute('aria-selected', 'false');
      b.textContent = u.name.replace(' Baituljannah', '');
      tabs.append(b);
    }
    tabs.addEventListener('click', e => {
      const btn = e.target.closest('.tab');
      if (!btn) return;
      tabs.querySelectorAll('.tab').forEach(t => {
        t.classList.toggle('active', t === btn);
        t.setAttribute('aria-selected', String(t === btn));
      });
      render(btn.dataset.unit);
    });
  }

  // Boot
  (async () => {
    let units = [];
    try { units = await getJson('/public/units'); } catch { /* empty */ }
    buildTabs(units);

    // Fetch announcements + calendar from all units
    await Promise.allSettled(
      units.map(async u => {
        const [ann, cal] = await Promise.allSettled([
          getJson(`/public/units/${encodeURIComponent(u.slug)}/content?module=announcements`),
          getJson(`/public/units/${encodeURIComponent(u.slug)}/content?module=calendar`),
        ]);
        if (ann.status === 'fulfilled') {
          for (const r of ann.value) allItems.push({ ...r, unitSlug: u.slug, unitName: u.name, module: 'announcements' });
        }
        if (cal.status === 'fulfilled') {
          for (const r of cal.value) allItems.push({ ...r, unitSlug: u.slug, unitName: u.name, module: 'calendar' });
        }
      }),
    );

    allItems.sort((a, b) => (b.created_at ?? '').localeCompare(a.created_at ?? ''));
    render('all');
  })();

})();
