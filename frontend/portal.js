/**
 * portal.js — Homepage: unit grid, latest news, scroll reveal, nav behaviour
 * Multi-page: this file only runs on portal.html
 */

'use strict';

(function portalHome() {

  // ── Helpers ───────────────────────────────────────────────────────────

  async function getJson(path) {
    const r = await fetch(path);
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  }

  const UNIT_META = {
    tk:  { emoji: '🧸', color: '#f59e0b', level: 'Taman Kanak-kanak' },
    sd:  { emoji: '🎒', color: '#0d7a4f', level: 'Sekolah Dasar' },
    smp: { emoji: '🔬', color: '#2563eb', level: 'Sekolah Menengah Pertama' },
    smk: { emoji: '🔧', color: '#7c3aed', level: 'Sekolah Menengah Kejuruan' },
  };

  function levelFromUnit(u) {
    const s = `${u.slug} ${u.name}`.toLowerCase();
    if (s.includes('tk') || s.includes('taman')) return 'tk';
    if (s.includes('smk') || s.includes('kejuruan')) return 'smk';
    if (s.includes('smp')) return 'smp';
    return 'sd';
  }

  // ── Nav: scrolled state ───────────────────────────────────────────────

  const nav = document.getElementById('nav');
  window.addEventListener('scroll', () => {
    nav?.classList.toggle('scrolled', window.scrollY > 8);
  }, { passive: true });

  // Hamburger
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

  // ── Scroll reveal ─────────────────────────────────────────────────────

  const io = new IntersectionObserver(entries => {
    for (const en of entries) {
      if (en.isIntersecting) {
        en.target.classList.add('in');
        io.unobserve(en.target);
      }
    }
  }, { threshold: 0.12 });

  function observeReveals() {
    document.querySelectorAll('.reveal:not(.in)').forEach(el => io.observe(el));
  }

  // ── Unit grid ─────────────────────────────────────────────────────────

  async function renderUnits() {
    const grid = document.getElementById('unitGrid');
    if (!grid) return;

    let units;
    try {
      units = await getJson('/public/units');
    } catch {
      grid.innerHTML = '';
      const p = document.createElement('p');
      p.style.cssText = 'grid-column:1/-1;text-align:center;color:var(--muted);padding:40px 0';
      p.textContent = 'Gagal memuat unit. Muat ulang halaman.';
      grid.append(p);
      return;
    }

    grid.replaceChildren();
    for (const u of units) {
      const lv = levelFromUnit(u);
      const meta = UNIT_META[lv];

      const card = document.createElement('a');
      card.className = 'unit-card reveal';
      card.href = `unit-live?unit=${encodeURIComponent(u.slug)}`;
      card.style.setProperty('--unit-color', meta.color);

      const emoji = document.createElement('div');
      emoji.className = 'unit-card__emoji';
      emoji.setAttribute('aria-hidden', 'true');
      emoji.textContent = meta.emoji;

      const tag = document.createElement('span');
      tag.className = 'unit-card__tag';
      tag.textContent = meta.level;

      const h3 = document.createElement('h3');
      h3.textContent = u.name;

      const p = document.createElement('p');
      p.textContent = u.description || `${meta.level} Baituljannah.`;

      const link = document.createElement('span');
      link.className = 'unit-card__link';
      link.append('Kunjungi portal ', Object.assign(document.createElement('span'), { className: 'arr', textContent: '→' }));

      card.append(emoji, tag, h3, p, link);
      grid.append(card);
    }
    observeReveals();
  }

  // ── Latest news (announcements) ────────────────────────────────────────

  const NEWS_COLORS = ['#f59e0b', '#0d7a4f', '#2563eb', '#7c3aed'];
  const NEWS_EMOJI = ['📣', '📅', '🎉', '🏆', '📚', '🔬'];

  async function renderNews() {
    const grid = document.getElementById('newsGrid');
    if (!grid) return;

    let units;
    try {
      units = await getJson('/public/units');
    } catch { units = []; }

    const all = [];
    await Promise.allSettled(
      units.map(async u => {
        const rows = await getJson(`/public/units/${encodeURIComponent(u.slug)}/content?module=announcements`);
        rows.forEach(r => all.push({ ...r, unitName: u.name }));
      }),
    );

    grid.replaceChildren();
    if (!all.length) {
      const p = document.createElement('p');
      p.style.cssText = 'grid-column:1/-1;text-align:center;color:var(--muted);padding:40px 0';
      p.textContent = 'Belum ada pengumuman.';
      grid.append(p);
      return;
    }

    all.sort((a, b) => (b.created_at ?? '').localeCompare(a.created_at ?? ''));

    for (const [i, item] of all.slice(0, 6).entries()) {
      const card = document.createElement('article');
      card.className = 'news-card reveal';
      card.style.setProperty('--nc', NEWS_COLORS[i % NEWS_COLORS.length]);

      const bar = document.createElement('div');
      bar.className = 'news-card__bar';
      bar.setAttribute('aria-hidden', 'true');
      bar.textContent = NEWS_EMOJI[i % NEWS_EMOJI.length];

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
    }
    observeReveals();
  }

  // ── Boot ───────────────────────────────────────────────────────────────

  renderUnits();
  renderNews();
  observeReveals();

})();
