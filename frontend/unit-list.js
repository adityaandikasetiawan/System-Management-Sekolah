/**
 * unit-list.js — Unit listing page with interactive level filter tabs
 */

'use strict';

(function unitListPage() {

  async function getJson(path) {
    const r = await fetch(path);
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  }

  const UNIT_META = {
    tk:  { emoji: '🧸', color: '#f59e0b', level: 'Taman Kanak-kanak', programs: ['Kelas Kreatif', 'Literasi Awal', 'Eksplorasi Alam'], facilities: ['Ruang bermain', 'Perpustakaan mini', 'Area seni'] },
    sd:  { emoji: '🎒', color: '#0d7a4f', level: 'Sekolah Dasar', programs: ['Literasi & Numerasi', 'Klub Sains', 'Bahasa Inggris', 'Pendidikan Karakter'], facilities: ['Lab komputer', 'Perpustakaan', 'Lapangan olahraga', 'Mushola'] },
    smp: { emoji: '🔬', color: '#2563eb', level: 'Sekolah Menengah Pertama', programs: ['STEM Club', 'Bahasa & Seni', 'Kepemimpinan'], facilities: ['Lab sains', 'Studio seni', 'Ruang multimedia'] },
    smk: { emoji: '🔧', color: '#7c3aed', level: 'Sekolah Menengah Kejuruan', programs: ['Teknik Komputer Jaringan', 'Pemrograman', 'PKL Industri'], facilities: ['Lab jaringan', 'Lab komputer', 'Bengkel'] },
  };

  function levelFromUnit(u) {
    const s = `${u.slug} ${u.name}`.toLowerCase();
    if (s.includes('tk') || s.includes('taman')) return 'tk';
    if (s.includes('smk') || s.includes('kejuruan')) return 'smk';
    if (s.includes('smp')) return 'smp';
    return 'sd';
  }

  // Nav behaviour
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

  // Scroll reveal
  const io = new IntersectionObserver(entries => {
    for (const en of entries) {
      if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); }
    }
  }, { threshold: 0.12 });

  let allUnits = [];

  function renderGrid(filter) {
    const grid = document.getElementById('unitGrid');
    const empty = document.getElementById('emptyMsg');
    if (!grid) return;

    const show = filter === 'all' ? allUnits : allUnits.filter(u => levelFromUnit(u) === filter);

    grid.replaceChildren();
    empty.style.display = show.length ? 'none' : 'block';

    for (const u of show) {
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

      // Program chips
      const chips = document.createElement('div');
      chips.style.cssText = 'display:flex;flex-wrap:wrap;gap:6px';
      for (const prog of meta.programs) {
        const chip = document.createElement('span');
        chip.style.cssText = `font:500 12px/1 var(--font-t);padding:6px 12px;border-radius:999px;background:color-mix(in srgb,${meta.color} 10%,white);color:${meta.color}`;
        chip.textContent = prog;
        chips.append(chip);
      }

      const link = document.createElement('span');
      link.className = 'unit-card__link';
      link.append('Kunjungi portal ', Object.assign(document.createElement('span'), { className: 'arr', textContent: '→' }));

      card.append(emoji, tag, h3, p, chips, link);
      grid.append(card);
      io.observe(card);
      requestAnimationFrame(() => card.classList.add('in'));
    }
  }

  // Filter tabs
  const tabs = document.getElementById('levelTabs');
  tabs?.addEventListener('click', e => {
    const btn = e.target.closest('.tab');
    if (!btn) return;
    tabs.querySelectorAll('.tab').forEach(t => {
      t.classList.toggle('active', t === btn);
      t.setAttribute('aria-selected', String(t === btn));
    });
    renderGrid(btn.dataset.level);
  });

  // Boot
  (async () => {
    try {
      allUnits = await getJson('/public/units');
    } catch {
      allUnits = [];
    }
    renderGrid('all');
  })();

})();
