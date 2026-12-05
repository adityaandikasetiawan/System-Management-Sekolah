/**
 * portal.js — Public school portal SPA
 * Pattern: Module IIFE, DOM-first rendering (createElement), hash router
 * No string HTML injection — all DOM nodes built programmatically
 */

'use strict';

// ─── Data ────────────────────────────────────────────────────────────────────

const UNITS = [
  {
    id: 'tk',
    name: 'TK Baituljannah',
    level: 'Taman Kanak-kanak',
    emoji: '🧸',
    desc: 'Belajar melalui bermain, eksplorasi, dan pembentukan karakter.',
    program: ['Kelas Kreatif', 'Literasi Awal', 'Eksplorasi Alam'],
    facilities: ['Ruang bermain', 'Perpustakaan mini', 'Area seni'],
  },
  {
    id: 'sd',
    name: 'SD Baituljannah',
    level: 'Sekolah Dasar',
    emoji: '🎒',
    desc: 'Membangun dasar akademik, karakter, dan kreativitas anak.',
    program: ['Literasi & Numerasi', 'Klub Sains', 'Bahasa Inggris'],
    facilities: ['Laboratorium komputer', 'Perpustakaan', 'Lapangan olahraga'],
  },
  {
    id: 'smp',
    name: 'SMP Baituljannah',
    level: 'Sekolah Menengah Pertama',
    emoji: '🔬',
    desc: 'Pembelajaran kolaboratif dan eksplorasi minat siswa.',
    program: ['STEM Club', 'Bahasa & Seni', 'Kepemimpinan'],
    facilities: ['Lab sains', 'Studio seni', 'Ruang multimedia'],
  },
];

const ARTICLES = [
  { title: 'Pekan Literasi Sekolah', date: '12 November 2026', unit: 'sd', summary: 'Rangkaian aktivitas membaca, diskusi buku, dan karya kreatif.' },
  { title: 'Festival Karya dan Seni', date: '9 November 2026', unit: 'tk', summary: 'Pameran hasil karya dan aktivitas kreatif anak.' },
  { title: 'Kompetisi Sains Internal', date: '4 November 2026', unit: 'smp', summary: 'Ajang eksplorasi eksperimen dan pemecahan masalah.' },
  { title: 'Pertemuan Orang Tua', date: '20 November 2026', unit: 'sd', summary: 'Agenda komunikasi dan kolaborasi sekolah dengan keluarga.' },
];

// ─── Utilities ────────────────────────────────────────────────────────────────

/**
 * Create a DOM element with optional properties.
 * @param {string} tag
 * @param {Record<string,any>} [props]
 * @param {...(Node|string)} children
 */
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, val] of Object.entries(props)) {
    if (key === 'class') node.className = val;
    else if (key === 'style') Object.assign(node.style, val);
    else if (key.startsWith('on') && typeof val === 'function') node.addEventListener(key.slice(2), val);
    else if (key === 'text') node.textContent = val;
    else node.setAttribute(key, val);
  }
  for (const child of children) {
    if (child == null) continue;
    node.append(typeof child === 'string' ? document.createTextNode(child) : child);
  }
  return node;
}

/** Show a toast notification */
function toast(message) {
  const t = document.getElementById('toast');
  if (!t) return;
  t.textContent = message;
  t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 2800);
}

// ─── API ──────────────────────────────────────────────────────────────────────

async function fetchJson(path) {
  const res = await fetch(path);
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new Error(typeof data.detail === 'string' ? data.detail : `HTTP ${res.status}`);
  }
  return res.json();
}

// ─── Component builders ───────────────────────────────────────────────────────

function buildUnitCard(unit) {
  const article = el('article', { class: 'card' });
  article.append(
    el('div', { class: 'emoji', 'aria-hidden': 'true' }, unit.emoji),
    el('span', { class: 'tag', style: { marginTop: '18px' } }, unit.level),
    el('h3', { text: unit.name }),
    el('p', { text: unit.desc }),
    el('a', { href: `#/unit/${unit.id}` }, 'Jelajahi unit →'),
  );
  return article;
}

function buildArticleCard(article) {
  const unit = UNITS.find(u => u.id === article.unit);
  const node = el('article', { class: 'card' });
  node.append(
    el('span', { class: 'tag' }, unit?.level ?? ''),
    el('h3', { text: article.title }),
    el('p', { text: article.summary }),
    el('small', { text: article.date }),
  );
  return node;
}

// ─── Pages ────────────────────────────────────────────────────────────────────

function renderHome(app) {
  app.replaceChildren();

  // Hero
  const hero = el('section', { class: 'hero', id: 'beranda' });
  const heroInner = el('div', { class: 'container hero-grid' });
  const heroText = el('div');
  heroText.append(
    el('span', { class: 'pill' }, '✨ Welcome to Baituljannah School Network'),
    el('h1', {},
      document.createTextNode('Tempat tumbuh, '),
      el('span', { text: 'belajar, dan bermimpi.' }),
    ),
    el('p', { text: 'Temukan program sekolah, kegiatan, pengumuman, dan informasi pendaftaran dari setiap unit pendidikan dalam satu portal yang ramah keluarga.' }),
    el('div', { class: 'actions' },
      el('a', { class: 'btn', href: '#unit' }, 'Jelajahi Sekolah →'),
      el('a', { class: 'btn alt', href: '#layanan' }, 'Lihat Layanan'),
    ),
  );
  const heroVisual = el('div', { class: 'visual', 'aria-label': 'Ilustrasi sekolah' });
  heroVisual.append(
    el('div', { class: 'blob', 'aria-hidden': 'true' }, '🏫'),
    el('div', { class: 'float one' }, '🌟 Belajar menyenangkan'),
    el('div', { class: 'float two' }, '📚 Komunitas inspiratif'),
    el('div', { class: 'float three' }, '💜 Bertumbuh bersama'),
  );
  heroInner.append(heroText, heroVisual);
  hero.append(heroInner);

  // Stats strip
  const statsWrap = el('div', { class: 'container' });
  const strip = el('div', { class: 'strip', role: 'list' });
  for (const [val, label] of [['3','Unit pendidikan contoh'],['1','Portal terintegrasi'],['24/7','Akses informasi publik'],['100%','Konten demo']]) {
    const item = el('div', { role: 'listitem' });
    item.append(el('strong', { text: val }), el('span', { text: label }));
    strip.append(item);
  }
  statsWrap.append(strip);

  // Unit section
  const unitSection = el('section', { class: 'block', id: 'unit' });
  const unitContainer = el('div', { class: 'container' });
  const unitHead = el('div', { class: 'section-head' });
  const unitHeadLeft = el('div');
  unitHeadLeft.append(
    el('div', { class: 'kicker' }, 'Our schools'),
    el('h2', { text: 'Pilih unit pendidikan' }),
    el('p', { class: 'section-intro', text: 'Setiap unit memiliki halaman profil, program, fasilitas, berita, dan informasi PPDB sendiri.' }),
  );
  const unitSearch = el('input', {
    class: 'search',
    id: 'unitSearch',
    placeholder: 'Cari unit pendidikan...',
    'aria-label': 'Cari unit pendidikan',
    type: 'search',
  });
  unitHead.append(unitHeadLeft, unitSearch);

  const unitCards = el('div', { class: 'cards', id: 'unitCards', role: 'list' });
  for (const u of UNITS) unitCards.append(buildUnitCard(u));

  unitSearch.addEventListener('input', () => {
    const q = unitSearch.value.toLowerCase();
    unitCards.replaceChildren(
      ...UNITS
        .filter(u => `${u.name}${u.level}${u.desc}`.toLowerCase().includes(q))
        .map(buildUnitCard),
    );
    if (!unitCards.children.length) {
      unitCards.append(el('p', { class: 'empty', text: 'Tidak ada unit yang cocok.' }));
    }
  });

  unitContainer.append(unitHead, unitCards);
  unitSection.append(unitContainer);

  // Services section
  const servicesSection = el('section', { class: 'block soft', id: 'layanan' });
  const servicesContainer = el('div', { class: 'container' });
  servicesContainer.append(
    el('div', { class: 'kicker' }, 'School services'),
    el('h2', { text: 'Layanan untuk semua' }),
  );
  const servicesCards = el('div', { class: 'cards' });
  for (const [emoji, title, desc, href, linkText] of [
    ['📝', 'PPDB Online', 'Informasi pendaftaran dan persyaratan berdasarkan unit.', '#/ppdb', 'Lihat alur pendaftaran →'],
    ['👨‍👩‍👧', 'Portal Orang Tua', 'Nilai, absensi, dan tagihan hanya tersedia setelah autentikasi.', 'workspace-v09', 'Masuk workspace →'],
    ['📆', 'Kalender & Pengumuman', 'Agenda dan informasi terbaru dari masing-masing unit.', '#berita', 'Lihat kegiatan →'],
  ]) {
    const card = el('article', { class: 'card' });
    card.append(
      el('div', { class: 'emoji' }, emoji),
      el('h3', { text: title }),
      el('p', { text: desc }),
      el('a', { href }, linkText),
    );
    servicesCards.append(card);
  }
  servicesContainer.append(servicesCards);
  servicesSection.append(servicesContainer);

  // News section
  const newsSection = el('section', { class: 'block', id: 'berita' });
  const newsContainer = el('div', { class: 'container' });
  const newsHead = el('div', { class: 'section-head' });
  const newsHeadLeft = el('div');
  newsHeadLeft.append(
    el('div', { class: 'kicker' }, 'School stories'),
    el('h2', { text: 'Berita & kegiatan terbaru' }),
  );
  const newsFilter = el('select', { class: 'search', id: 'newsFilter', 'aria-label': 'Filter berita' });
  newsFilter.append(el('option', { value: 'all', text: 'Semua unit' }));
  for (const u of UNITS) newsFilter.append(el('option', { value: u.id, text: u.name }));
  newsHead.append(newsHeadLeft, newsFilter);

  const newsCards = el('div', { class: 'cards', id: 'newsCards', role: 'list' });
  for (const a of ARTICLES) newsCards.append(buildArticleCard(a));

  newsFilter.addEventListener('change', () => {
    const val = newsFilter.value;
    newsCards.replaceChildren(
      ...ARTICLES.filter(a => val === 'all' || a.unit === val).map(buildArticleCard),
    );
  });

  newsContainer.append(newsHead, newsCards);
  newsSection.append(newsContainer);

  // CTA banner
  const ctaSection = el('section', { class: 'block' });
  const ctaContainer = el('div', { class: 'container' });
  const banner = el('div', { class: 'banner' });
  banner.append(
    el('h2', { text: 'Siap mengenal sekolah lebih dekat?' }),
    el('p', { text: 'Jelajahi profil unit dan alur pendaftaran calon siswa.' }),
    el('a', { class: 'btn alt', href: '#/ppdb' }, 'Informasi PPDB →'),
  );
  ctaContainer.append(banner);
  ctaSection.append(ctaContainer);

  app.append(hero, statsWrap, unitSection, servicesSection, newsSection, ctaSection);
}

function renderUnitPage(app, unitId) {
  const unit = UNITS.find(u => u.id === unitId);
  if (!unit) {
    app.replaceChildren(
      el('section', { class: 'block container' },
        el('h2', { text: 'Unit tidak ditemukan' }),
        el('a', { class: 'btn', href: 'portal' }, 'Kembali'),
      ),
    );
    return;
  }

  app.replaceChildren();

  // Detail hero
  const detailHero = el('section', { class: 'detail-hero' });
  const detailInner = el('div', { class: 'container detail-grid' });
  const detailText = el('div');
  detailText.append(
    el('a', { href: 'portal', class: 'kicker' }, '← Semua unit'),
    el('h1', { style: { font: "800 clamp(34px,4vw,54px)/1.1 'Plus Jakarta Sans'" }, text: unit.name }),
    el('span', { class: 'tag' }, unit.level),
    el('p', { class: 'section-intro', text: unit.desc }),
    el('div', { class: 'actions' },
      el('a', { href: `#/ppdb?unit=${unit.id}`, class: 'btn' }, 'Informasi PPDB →'),
      el('a', { href: '#unit-content', class: 'btn alt' }, 'Lihat profil'),
    ),
  );
  detailInner.append(detailText, el('div', { class: 'illustration', 'aria-hidden': 'true' }, unit.emoji));
  detailHero.append(detailInner);

  // Content with tabs
  const contentSection = el('section', { class: 'block' });
  const contentContainer = el('div', { class: 'container', id: 'unit-content' });
  contentContainer.append(
    el('div', { class: 'kicker' }, 'Explore this unit'),
    el('h2', { text: `Kenali ${unit.name}` }),
  );

  const TABS = ['profil', 'program', 'fasilitas', 'berita'];
  const TAB_LABELS = { profil: 'Profil', program: 'Program', fasilitas: 'Fasilitas', berita: 'Berita & Agenda' };

  const tabList = el('div', { class: 'tabs', role: 'tablist', 'aria-label': 'Informasi unit' });
  const tabContent = el('div', { id: 'tabContent', class: 'card', 'aria-live': 'polite' });

  const PANELS = {
    profil: () => {
      tabContent.replaceChildren(
        el('h3', { text: 'Profil Sekolah' }),
        el('p', { text: unit.desc }),
        el('p', { text: 'Visi, misi, alamat, nomor telepon, dan profil resmi dapat diatur oleh Admin Unit.' }),
      );
    },
    program: () => {
      const list = el('div');
      list.append(el('h3', { text: 'Program Unggulan' }));
      for (const p of unit.program) list.append(el('div', { class: 'item' }, `✨ ${p}`));
      tabContent.replaceChildren(list);
    },
    fasilitas: () => {
      const list = el('div');
      list.append(el('h3', { text: 'Fasilitas' }));
      for (const f of unit.facilities) list.append(el('div', { class: 'item' }, `🏫 ${f}`));
      tabContent.replaceChildren(list);
    },
    berita: () => {
      const list = el('div');
      list.append(el('h3', { text: 'Berita & Agenda' }));
      const unitArticles = ARTICLES.filter(a => a.unit === unitId);
      if (unitArticles.length === 0) {
        list.append(el('p', { text: 'Belum ada berita.' }));
      } else {
        for (const a of unitArticles) {
          const item = el('div', { class: 'item' });
          item.append(el('b', { text: a.title }), el('small', { text: `${a.date} · ${a.summary}` }));
          list.append(item);
        }
      }
      tabContent.replaceChildren(list);
    },
  };

  let activeTab = 'profil';
  const tabButtons = {};

  for (const id of TABS) {
    const btn = el('button', {
      'data-tab': id,
      role: 'tab',
      'aria-selected': id === activeTab ? 'true' : 'false',
      class: id === activeTab ? 'active' : '',
    }, TAB_LABELS[id]);
    btn.addEventListener('click', () => {
      activeTab = id;
      for (const [tid, tb] of Object.entries(tabButtons)) {
        const isActive = tid === id;
        tb.classList.toggle('active', isActive);
        tb.setAttribute('aria-selected', String(isActive));
      }
      PANELS[id]();
    });
    tabButtons[id] = btn;
    tabList.append(btn);
  }

  PANELS[activeTab]();

  contentContainer.append(tabList, tabContent);

  // Load published pages from API
  fetchJson(`/public/units/${encodeURIComponent(unitId)}/pages`)
    .then(pages => {
      if (!pages.length) return;
      const section = el('div', { class: 'card' });
      section.append(el('h3', { text: 'Halaman resmi unit' }));
      for (const p of pages) {
        const item = el('div', { class: 'item' });
        item.append(el('a', {
          href: `unit-page?unit=${encodeURIComponent(unitId)}&page=${encodeURIComponent(p.slug)}`,
          text: p.title,
        }));
        section.append(item);
      }
      contentContainer.append(section);
    })
    .catch(() => { /* silently ignore — public endpoint, offline ok */ });

  contentSection.append(contentContainer);
  app.append(detailHero, contentSection);
}

function renderPPDB(app) {
  app.replaceChildren();

  const detailHero = el('section', { class: 'detail-hero' });
  const heroInner = el('div', { class: 'container' });
  heroInner.append(
    el('div', { class: 'kicker' }, 'Admissions'),
    el('h1', { text: 'Penerimaan Peserta Didik Baru' }),
    el('p', { text: 'Formulir terhubung ke backend development. Jangan gunakan data pribadi nyata sebelum persetujuan operasional.' }),
  );
  detailHero.append(heroInner);

  const contentSection = el('section', { class: 'block' });
  const contentContainer = el('div', { class: 'container feature' });

  // Registration form
  const applyForm = buildPPDBForm();

  // Tracking form
  const trackForm = buildTrackingForm();

  // Document & registration forms
  const docForm = buildDocumentForm();
  const regForm = buildRegistrationForm();

  contentContainer.append(applyForm, trackForm, docForm, regForm);
  contentSection.append(contentContainer);
  app.append(detailHero, contentSection);
}

function buildPPDBForm() {
  const result = el('p', { id: 'applyResult', role: 'status', 'aria-live': 'polite' });
  const periodSelect = el('select', { name: 'period_id', required: true });
  periodSelect.append(el('option', { value: '', text: 'Memuat periode...' }));
  const nameInput = el('input', { name: 'name', required: true, maxlength: '120', type: 'text' });
  const phoneInput = el('input', { name: 'parent_phone', type: 'tel', required: true, maxlength: '16' });
  const consent = el('input', { type: 'checkbox', name: 'consent', required: true });
  const submit = el('button', { class: 'btn', type: 'submit', disabled: true, text: 'Daftar' });

  const form = el('form', { class: 'form', id: 'managedApply' });
  form.append(el('h2', { text: 'Pendaftaran' }));

  const periodLabel = el('label');
  periodLabel.append(document.createTextNode('Periode PPDB'), periodSelect);
  const nameLabel = el('label');
  nameLabel.append(document.createTextNode('Nama calon siswa'), nameInput);
  const phoneLabel = el('label');
  phoneLabel.append(document.createTextNode('Nomor HP orang tua'), phoneInput);
  const consentLabel = el('label');
  consentLabel.append(consent, document.createTextNode(' Saya setuju data uji digunakan untuk proses pendaftaran development.'));

  form.append(periodLabel, nameLabel, phoneLabel, consentLabel, submit, result);

  // Load periods
  fetchJson('/api/v1/ppdb/public/periods')
    .then(rows => {
      periodSelect.replaceChildren();
      const placeholder = el('option', { value: '', text: rows.length ? 'Pilih periode' : 'Belum ada periode terbuka' });
      periodSelect.append(placeholder);
      for (const r of rows) {
        periodSelect.append(el('option', { value: r.id, text: `${r.unit_name} · ${r.name} · ${r.school_year}` }));
      }
      submit.disabled = !rows.length;
    })
    .catch(e => { result.textContent = e.message; });

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    submit.disabled = true;
    result.textContent = '';
    try {
      const data = await postJson('/api/v1/ppdb/public/applications', {
        period_id: Number(periodSelect.value),
        name: nameInput.value,
        parent_phone: phoneInput.value,
        consent: consent.checked,
      });
      result.textContent = `Pendaftaran diterima. ID: ${data.application_id} · Kode pelacakan: ${data.tracking_code}`;
      nameInput.value = '';
      phoneInput.value = '';
      consent.checked = false;
    } catch (err) {
      result.textContent = err.message;
    } finally {
      submit.disabled = false;
    }
  });

  return form;
}

function buildTrackingForm() {
  const result = el('p', { id: 'trackResult', role: 'status', 'aria-live': 'polite' });
  const codeInput = el('input', { name: 'tracking_code', required: true, autocomplete: 'off', type: 'text' });
  const form = el('form', { class: 'form', id: 'managedTrack' });
  const label = el('label');
  label.append(document.createTextNode('Kode pelacakan'), codeInput);
  form.append(el('h2', { text: 'Cek status' }), label, el('button', { class: 'btn', type: 'submit', text: 'Periksa status' }), result);

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    result.textContent = '';
    try {
      const r = await postJson('/api/v1/ppdb/public/status', { tracking_code: codeInput.value });
      result.textContent = `Status: ${r.status}`;
    } catch (err) {
      result.textContent = err.message;
    }
  });

  return form;
}

function buildDocumentForm() {
  const out = el('div', { id: 'docResult', role: 'status', 'aria-live': 'polite' });
  const aidInput = el('input', { name: 'aid', type: 'number', required: true });
  const codeInput = el('input', { name: 'code', type: 'password', required: true, autocomplete: 'off' });
  const form = el('form', { class: 'form', id: 'docApply' });
  const aidLabel = el('label');
  aidLabel.append(document.createTextNode('ID pendaftaran'), aidInput);
  const codeLabel = el('label');
  codeLabel.append(document.createTextNode('Kode pelacakan'), codeInput);
  form.append(el('h2', { text: 'Dokumen pendaftaran' }), aidLabel, codeLabel, el('button', { type: 'submit', text: 'Lihat persyaratan' }), out);

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    out.replaceChildren();
    const aid = Number(aidInput.value);
    const code = codeInput.value;
    try {
      const rows = await postJson(`/api/v1/ppdb/public/applications/${aid}/documents`, { tracking_code: code });
      if (!rows.length) { out.textContent = 'Belum ada persyaratan dokumen'; return; }
      for (const r of rows) {
        const p = el('p', { text: `${r.name} · ${r.required ? 'Wajib' : 'Opsional'} · ${r.status}${r.reason ? ' · ' + r.reason : ''}` });
        out.append(p);
        if (['missing', 'rejected'].includes(r.status)) {
          const fileInput = el('input', { type: 'file', accept: 'image/jpeg,image/png' });
          const uploadBtn = el('button', { type: 'button', text: 'Upload' });
          uploadBtn.addEventListener('click', async () => {
            const file = fileInput.files[0];
            if (!file || file.size > 2097152) { p.textContent = 'Pilih JPEG/PNG maksimal 2 MiB'; return; }
            uploadBtn.disabled = true;
            try {
              await fetchWithBody(`/api/v1/ppdb/public/applications/${aid}/documents/${r.requirement_id}`, 'PUT', file, { 'X-Tracking-Code': code, 'Content-Type': 'application/octet-stream' });
              p.textContent = `${r.name} · pending`;
              fileInput.remove();
              uploadBtn.remove();
            } catch (err) {
              p.textContent = err.message;
              uploadBtn.disabled = false;
            }
          });
          out.append(fileInput, uploadBtn);
        }
      }
    } catch (err) {
      out.textContent = err.message;
    }
  });

  return form;
}

function buildRegistrationForm() {
  const out = el('div', { id: 'regResult', role: 'status', 'aria-live': 'polite' });
  const aidInput = el('input', { name: 'aid', type: 'number', required: true });
  const codeInput = el('input', { name: 'code', type: 'password', required: true, autocomplete: 'off' });
  const form = el('form', { class: 'form', id: 'regApply' });
  const aidLabel = el('label');
  aidLabel.append(document.createTextNode('ID pendaftaran'), aidInput);
  const codeLabel = el('label');
  codeLabel.append(document.createTextNode('Kode pelacakan'), codeInput);
  form.append(el('h2', { text: 'Registrasi ulang' }), aidLabel, codeLabel, el('button', { type: 'submit', text: 'Lihat tagihan registrasi' }), out);

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    out.replaceChildren();
    const aid = Number(aidInput.value);
    const code = codeInput.value;
    try {
      const r = await fetchJson(`/api/v1/ppdb/public/applications/${aid}/registration`);
      const p = el('p', { text: r.bill ? `Biaya Rp ${r.bill.amount.toLocaleString('id-ID')} · Batas ${r.bill.due}` : 'Belum ada tagihan registrasi' });
      out.append(p);
      for (const x of r.payments) {
        const q = el('p', { text: `${x.status}${x.receipt_no ? ' · Kuitansi ' + x.receipt_no : ''}${x.reason ? ' · ' + x.reason : ''}` });
        out.append(q);
      }
    } catch (err) {
      out.textContent = err.message;
    }
  });

  return form;
}

// ─── HTTP helpers ─────────────────────────────────────────────────────────────

async function postJson(path, body) {
  const res = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : `HTTP ${res.status}`);
  return data;
}

async function fetchWithBody(path, method, body, headers = {}) {
  const res = await fetch(path, { method, headers, body });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : `HTTP ${res.status}`);
  return data;
}

// ─── Router ───────────────────────────────────────────────────────────────────

function route() {
  const app = document.getElementById('app');
  if (!app) return;

  const hash = decodeURIComponent(location.hash);

  if (hash.startsWith('#/unit/')) {
    const unitId = hash.split('/')[2]?.split('?')[0] ?? '';
    renderUnitPage(app, unitId);
  } else if (hash.startsWith('#/ppdb')) {
    renderPPDB(app);
  } else {
    renderHome(app);
  }

  // Scroll to top on hash navigation
  if (hash.startsWith('#/')) window.scrollTo(0, 0);
}

// ─── Navigation ───────────────────────────────────────────────────────────────

function initNav() {
  const hamb = document.getElementById('hamb');
  const links = document.getElementById('links');
  if (!hamb || !links) return;

  hamb.addEventListener('click', () => {
    const isOpen = links.classList.toggle('open');
    hamb.setAttribute('aria-expanded', String(isOpen));
  });

  links.addEventListener('click', () => {
    links.classList.remove('open');
    hamb.setAttribute('aria-expanded', 'false');
  });
}

// ─── Boot ─────────────────────────────────────────────────────────────────────

initNav();
window.addEventListener('hashchange', route);
route();
