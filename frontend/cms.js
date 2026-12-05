/**
 * cms.js — Unit CMS: page builder, media library, site settings
 * Pattern: Module IIFE, async/await, explicit state object, DOM-first rendering
 */

'use strict';

(function initCMS() {

  // ── State ───────────────────────────────────────────────────────────────

  const state = {
    csrf: '',
    units: [],
    pages: [],
    current: null,   // current page object
    blocks: [],      // current page blocks (deep clone)
    dragIndex: null,
    mediaRows: [],
    mediaTarget: null, // block index to receive media pick
  };

  // ── DOM refs ────────────────────────────────────────────────────────────

  const $ = id => document.getElementById(id);
  const statusEl = $('message');

  function setMsg(text) {
    if (statusEl) statusEl.textContent = text;
  }

  function getUnitId() {
    return $('unit')?.value ?? '';
  }

  // ── API ──────────────────────────────────────────────────────────────────

  async function api(path, method = 'GET', body) {
    const headers = { 'Content-Type': 'application/json' };
    if (method !== 'GET') {
      headers['X-CSRF-Token'] = state.csrf
        || decodeURIComponent((document.cookie.match(/(?:^|; )sms_csrf=([^;]*)/) ?? [])[1] ?? '');
    }
    const res = await fetch(path, {
      method,
      headers,
      credentials: 'same-origin',
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail ?? `HTTP ${res.status}`);
    return data;
  }

  function mediaBase() {
    return `/cms/units/${getUnitId()}/media`;
  }

  // ── Init ─────────────────────────────────────────────────────────────────

  async function init() {
    try {
      const me = await api('/auth/me');
      if (!['admin', 'admin_unit'].includes(me.role)) {
        throw new Error('Hanya Admin Pusat dan Admin Unit yang dapat mengakses CMS');
      }
      $('login').hidden = true;
      $('editor').hidden = false;

      const mine = await api('/admin/units/mine');
      state.units = Array.isArray(mine) ? mine : (mine.units ?? [mine]);
      state.units = state.units.filter(u => u?.id);

      const unitSelect = $('unit');
      unitSelect.innerHTML = '';
      for (const u of state.units) {
        const opt = document.createElement('option');
        opt.value = u.id;
        opt.textContent = u.name;
        unitSelect.append(opt);
      }
      if (!state.units.length) throw new Error('Belum ada unit yang ditugaskan');

      $('operationalPanel').hidden = me.role !== 'admin';
      renderOperational();
      await loadPages();
    } catch (err) {
      $('login').hidden = false;
      $('editor').hidden = true;
      setMsg(err.message);
    }
  }

  // ── Pages ─────────────────────────────────────────────────────────────────

  async function loadPages() {
    state.pages = await api(`/cms/units/${getUnitId()}/pages`);
    const pagesEl = $('pages');
    pagesEl.replaceChildren();
    if (!state.pages.length) {
      const hint = document.createElement('p');
      hint.className = 'hint';
      hint.textContent = 'Belum ada halaman.';
      pagesEl.append(hint);
      return;
    }
    for (const p of state.pages) {
      const btn = document.createElement('button');
      btn.className = 'pagebtn';
      btn.dataset.id = p.id;
      btn.textContent = `${p.title} · ${p.status}`;
      btn.addEventListener('click', () => selectPage(p.id));
      pagesEl.append(btn);
    }
  }

  function selectPage(id) {
    $('revisionList').replaceChildren();
    state.current = id != null ? (state.pages.find(p => p.id === id) ?? null) : null;
    $('title').value = state.current?.title ?? '';
    $('slug').value = state.current?.slug ?? '';
    $('description').value = state.current?.description ?? '';
    $('color').value = state.current?.theme_color ?? '#2563eb';
    state.blocks = structuredClone(state.current?.blocks ?? []);
    const liveStatus = state.current?.live && state.current?.status === 'draft'
      ? 'Draft · versi lama live'
      : (state.current?.status ?? 'Draft');
    $('status').textContent = liveStatus;
    renderBlocks();
  }

  // ── Blocks ────────────────────────────────────────────────────────────────

  function renderBlocks() {
    const container = $('blocks');
    container.replaceChildren();

    for (let i = 0; i < state.blocks.length; i++) {
      container.append(buildBlockEl(i));
    }

    livePreview();
  }

  function buildBlockEl(i) {
    const b = state.blocks[i];

    // Helper: labelled text field
    function field(labelText, key, tagName = 'input', extra = {}) {
      const label = document.createElement('label');
      label.textContent = labelText;
      const input = document.createElement(tagName);
      input.dataset.key = key;
      if (tagName === 'input') input.maxLength = 160;
      if (tagName === 'textarea') {
        input.maxLength = 6000;
        input.textContent = b[key] ?? '';
      } else {
        input.value = key === 'items' ? (b.items ?? []).join('\n') : (b[key] ?? '');
      }
      Object.assign(input, extra);
      input.addEventListener('input', () => {
        state.blocks[i][key] = key === 'items'
          ? input.value.split('\n').map(x => x.trim()).filter(Boolean).slice(0, 20)
          : input.value;
        livePreview();
      });
      label.append(input);
      return label;
    }

    // Layout select
    function layoutSelect() {
      const label = document.createElement('label');
      label.textContent = 'Layout';
      const sel = document.createElement('select');
      sel.dataset.key = 'layout';
      for (const opt of ['default', 'compact', 'wide']) {
        const o = document.createElement('option');
        o.value = opt;
        o.textContent = opt;
        if (opt === (b.layout ?? 'default')) o.selected = true;
        sel.append(o);
      }
      sel.addEventListener('change', () => { state.blocks[i].layout = sel.value; livePreview(); });
      label.append(sel);
      return label;
    }

    const wrapper = document.createElement('div');
    wrapper.className = 'block';
    wrapper.dataset.i = i;

    // Header row with controls
    const head = document.createElement('div');
    head.className = 'blockhead';

    const handle = document.createElement('strong');
    handle.className = 'drag-handle';
    handle.draggable = true;
    handle.title = 'Geser untuk mengatur urutan';
    handle.textContent = `☰ ${i + 1}. ${b.type}`;

    const controls = document.createElement('div');

    function ctrlBtn(label, action) {
      const btn = document.createElement('button');
      btn.className = 'secondary';
      btn.type = 'button';
      btn.textContent = label;
      btn.addEventListener('click', action);
      return btn;
    }

    controls.append(
      ctrlBtn('↑', () => { if (i > 0) { [state.blocks[i], state.blocks[i - 1]] = [state.blocks[i - 1], state.blocks[i]]; renderBlocks(); } }),
      ctrlBtn('↓', () => { if (i < state.blocks.length - 1) { [state.blocks[i], state.blocks[i + 1]] = [state.blocks[i + 1], state.blocks[i]]; renderBlocks(); } }),
      ctrlBtn('Duplikasi', () => {
        if (state.blocks.length >= 30) { setMsg('Maksimal 30 section'); return; }
        state.blocks.splice(i + 1, 0, structuredClone(state.blocks[i]));
        renderBlocks();
      }),
      ctrlBtn('Hapus', () => { state.blocks.splice(i, 1); renderBlocks(); }),
    );

    head.append(handle, controls);

    // Media button
    const mediaBtnEl = document.createElement('button');
    mediaBtnEl.className = 'secondary';
    mediaBtnEl.type = 'button';
    mediaBtnEl.textContent = 'Pilih media';
    mediaBtnEl.addEventListener('click', () => openMedia(i));

    wrapper.append(
      head,
      field('Judul', 'heading'),
      field('Deskripsi / konten', 'body', 'textarea'),
      layoutSelect(),
      mediaBtnEl,
      field('URL gambar (HTTPS atau media unit)', 'image_url'),
      field('Daftar item (satu per baris)', 'items', 'textarea'),
      field('Label tombol', 'button_label'),
      field('Link tombol', 'button_url'),
    );

    // Drag-and-drop reorder
    handle.addEventListener('dragstart', e => {
      state.dragIndex = i;
      e.dataTransfer.effectAllowed = 'move';
      e.dataTransfer.setData('text/plain', String(i));
    });
    wrapper.addEventListener('dragover', e => { if (state.dragIndex !== null) e.preventDefault(); });
    wrapper.addEventListener('drop', e => {
      e.preventDefault();
      if (state.dragIndex === null) return;
      const [moved] = state.blocks.splice(state.dragIndex, 1);
      state.blocks.splice(i, 0, moved);
      state.dragIndex = null;
      renderBlocks();
    });
    wrapper.addEventListener('dragend', () => { state.dragIndex = null; });

    return wrapper;
  }

  // ── Live preview ──────────────────────────────────────────────────────────

  function livePreview() {
    const host = $('livePreview');
    if (!host) return;
    host.replaceChildren();

    const title = document.createElement('h3');
    title.textContent = $('title')?.value?.trim() || 'Judul halaman';
    title.style.color = $('color')?.value ?? '#2563eb';

    const desc = document.createElement('p');
    desc.textContent = $('description')?.value?.trim() || 'Deskripsi halaman akan terlihat di sini.';
    host.append(title, desc);

    for (const block of state.blocks) {
      const section = document.createElement('section');
      section.className = `bj-preview-section layout-${['compact', 'wide'].includes(block.layout) ? block.layout : 'default'}`;

      const tag = document.createElement('span');
      tag.className = 'bj-preview-tag';
      tag.textContent = block.type || 'section';

      const h = document.createElement('h4');
      h.textContent = block.heading || 'Judul section';

      const body = document.createElement('p');
      body.textContent = block.body || '';

      section.append(tag, h, body);

      if (/^\/public\/cms-media\/\d+\/\d+$/.test(block.image_url ?? '')) {
        const img = document.createElement('img');
        img.src = block.image_url
          .replace('/public/cms-media/', '/cms/units/')
          .replace(/(\d+)\/(\d+)$/, '$1/media/$2');
        img.alt = block.heading || '';
        section.append(img);
      }

      if (Array.isArray(block.items) && block.items.length) {
        const list = document.createElement('ul');
        for (const item of block.items) {
          const li = document.createElement('li');
          li.textContent = item;
          list.append(li);
        }
        section.append(list);
      }

      host.append(section);
    }
  }

  // ── Save / publish ────────────────────────────────────────────────────────

  function getPayload() {
    return {
      title: $('title').value.trim(),
      slug: $('slug').value.trim(),
      description: $('description').value.trim(),
      theme_color: $('color').value,
      blocks: state.blocks,
    };
  }

  async function savePage() {
    const uid = getUnitId();
    const payload = getPayload();
    if (!payload.title || !payload.slug) throw new Error('Judul dan slug wajib diisi');
    const result = state.current
      ? await api(`/cms/units/${uid}/pages/${state.current.id}`, 'PUT', payload)
      : await api(`/cms/units/${uid}/pages`, 'POST', payload);
    await loadPages();
    selectPage(result.id);
    setMsg('Draft tersimpan. Versi publik sebelumnya tetap tersedia.');
  }

  async function setStatus(value) {
    if (!state.current) throw new Error('Simpan halaman terlebih dahulu');
    await api(`/cms/units/${getUnitId()}/pages/${state.current.id}/status`, 'PATCH', { status: value });
    await loadPages();
    selectPage(state.current.id);
    setMsg(value === 'published' ? 'Halaman sudah dipublikasikan.' : 'Halaman kembali menjadi draft.');
  }

  // ── Media library ─────────────────────────────────────────────────────────

  async function openMedia(blockIndex) {
    state.mediaTarget = blockIndex;
    $('mediaPanel').hidden = false;
    try {
      await refreshMedia();
    } catch (err) {
      setMsg(err.message);
    }
  }

  async function refreshMedia() {
    state.mediaRows = await api(mediaBase());
    renderMedia();
  }

  function renderMedia() {
    const q = $('mediaSearch')?.value?.toLowerCase() ?? '';
    const container = $('mediaRows');
    container.replaceChildren();

    for (const r of state.mediaRows.filter(m => m.name.toLowerCase().includes(q))) {
      const box = document.createElement('div');
      box.className = 'media-card';

      const img = document.createElement('img');
      img.src = `${mediaBase()}/${r.id}`;
      img.alt = r.name;
      img.loading = 'lazy';

      const label = document.createElement('p');
      label.textContent = r.name;

      const pickBtn = document.createElement('button');
      pickBtn.textContent = 'Gunakan';
      pickBtn.type = 'button';
      pickBtn.addEventListener('click', () => {
        if (state.mediaTarget === null || !state.blocks[state.mediaTarget]) {
          setMsg('Pilih section terlebih dahulu');
          return;
        }
        state.blocks[state.mediaTarget].image_url = r.url;
        $('mediaPanel').hidden = true;
        renderBlocks();
      });

      const delBtn = document.createElement('button');
      delBtn.className = 'secondary';
      delBtn.textContent = 'Hapus';
      delBtn.type = 'button';
      delBtn.addEventListener('click', async () => {
        if (!confirm('Hapus media ini?')) return;
        try {
          await api(`${mediaBase()}/${r.id}`, 'DELETE');
          await refreshMedia();
        } catch (err) {
          setMsg(err.message);
        }
      });

      box.append(img, label, pickBtn, delBtn);
      container.append(box);
    }
  }

  // ── Operational status ────────────────────────────────────────────────────

  function renderOperational() {
    const u = state.units.find(x => String(x.id) === getUnitId());
    const active = u?.operational_active === 1 || u?.operational_active === true;
    const statusP = $('operationalStatus');
    const toggle = $('operationalToggle');
    if (statusP) statusP.textContent = u ? (active ? 'Operasional aktif' : 'Operasional nonaktif') : 'Pilih unit';
    if (toggle) {
      toggle.disabled = !u;
      toggle.textContent = active ? 'Nonaktifkan akses akun unit' : 'Aktifkan akses akun unit';
    }
  }

  // ── Revisions ─────────────────────────────────────────────────────────────

  async function loadRevisions() {
    if (!state.current) throw new Error('Pilih halaman');
    const rows = await api(`/cms/units/${getUnitId()}/pages/${state.current.id}/revisions`);
    const list = $('revisionList');
    list.replaceChildren();
    for (const r of rows) {
      const li = document.createElement('li');
      li.textContent = `${r.created_at} · ${r.action} · #${r.id}`;
      const btn = document.createElement('button');
      btn.textContent = 'Pulihkan sebagai draft';
      btn.type = 'button';
      const capturedUid = getUnitId();
      const capturedPid = state.current.id;
      btn.addEventListener('click', async () => {
        try {
          if (getUnitId() !== capturedUid || state.current?.id !== capturedPid) return;
          if (!confirm('Pulihkan revisi dan ganti draft saat ini?')) return;
          await api(`/cms/units/${capturedUid}/pages/${capturedPid}/revisions/${r.id}/restore`, 'POST');
          await loadPages();
          selectPage(capturedPid);
          setMsg('Revisi dipulihkan sebagai draft');
        } catch (err) {
          setMsg(err.message);
        }
      });
      li.append(btn);
      list.append(li);
    }
  }

  // ── Template ──────────────────────────────────────────────────────────────

  function applyTemplate() {
    if (state.blocks.length && !confirm('Ganti susunan blok saat ini?')) return;
    state.blocks = [
      ['hero', 'Selamat datang'],
      ['profile', 'Profil sekolah'],
      ['programs', 'Program pendidikan'],
      ['facilities', 'Fasilitas'],
      ['gallery', 'Galeri kegiatan'],
      ['news', 'Berita'],
      ['contact', 'Kontak'],
    ].map(([type, heading]) => ({ type, heading, body: '', image_url: '', items: [], button_label: '', button_url: '' }));
    renderBlocks();
  }

  // ── Event bindings ────────────────────────────────────────────────────────

  $('loginForm')?.addEventListener('submit', async e => {
    e.preventDefault();
    try {
      const r = await api('/auth/browser/login', 'POST', {
        username: $('username').value,
        password: $('password').value,
      });
      state.csrf = r.csrf_token;
      await init();
    } catch (err) {
      setMsg(err.message);
    }
  });

  $('unit')?.addEventListener('change', async () => {
    state.current = null;
    selectPage(null);
    renderOperational();
    $('mediaPanel').hidden = true;
    state.mediaTarget = null;
    state.mediaRows = [];
    await loadPages();
  });

  $('new')?.addEventListener('click', () => selectPage(null));

  $('addBlock')?.addEventListener('click', () => {
    state.blocks.push({
      type: $('blockType').value,
      heading: '', body: '', image_url: '',
      items: [], button_label: '', button_url: '',
    });
    renderBlocks();
  });

  $('save')?.addEventListener('click', async () => {
    try { await savePage(); } catch (err) { setMsg(err.message); }
  });

  $('publish')?.addEventListener('click', async () => {
    try { await setStatus('published'); } catch (err) { setMsg(err.message); }
  });

  $('unpublish')?.addEventListener('click', async () => {
    try { await setStatus('draft'); } catch (err) { setMsg(err.message); }
  });

  $('preview')?.addEventListener('click', () => {
    sessionStorage.setItem('bj_preview', JSON.stringify(getPayload()));
    const win = window.open('page-preview', '_blank');
    if (!win) setMsg('Izinkan pop-up untuk pratinjau');
  });

  $('logout')?.addEventListener('click', async () => {
    try { await api('/auth/browser/logout', 'POST'); } catch (_) {}
    location.reload();
  });

  $('template')?.addEventListener('click', applyTemplate);

  $('revisions')?.addEventListener('click', async () => {
    try { await loadRevisions(); } catch (err) { setMsg(err.message); }
  });

  $('mediaSearch')?.addEventListener('input', renderMedia);

  $('mediaOpen')?.addEventListener('click', () => openMedia(null));

  $('mediaClose')?.addEventListener('click', () => { $('mediaPanel').hidden = true; });

  $('mediaUpload')?.addEventListener('click', async () => {
    try {
      const file = $('mediaFile')?.files[0];
      if (!file || file.size > 2097152) throw new Error('Pilih JPEG/PNG maksimal 2 MiB');
      const uid = getUnitId();
      const content = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result.split(',')[1]);
        reader.onerror = reject;
        reader.readAsDataURL(file);
      });
      await api(`/cms/units/${uid}/media`, 'POST', { name: file.name.slice(0, 120), content });
      if (getUnitId() === uid) await refreshMedia();
      setMsg('Media tersimpan');
    } catch (err) {
      setMsg(err.message);
    }
  });

  $('previewSize')?.addEventListener('change', e => {
    const preview = $('livePreview');
    preview?.classList.remove('preview-desktop', 'preview-tablet', 'preview-mobile');
    preview?.classList.add(`preview-${e.target.value}`);
  });

  $('operationalToggle')?.addEventListener('click', async () => {
    const u = state.units.find(x => String(x.id) === getUnitId());
    if (!u) return;
    const willActivate = !(u.operational_active === 1 || u.operational_active === true);
    const msg = willActivate
      ? 'Aktifkan kembali akses akun unit?'
      : 'Nonaktifkan akses akun unit dan cabut sesi aktif?';
    if (!confirm(msg)) return;
    const btn = $('operationalToggle');
    btn.disabled = true;
    try {
      const result = await api(`/admin/units/${u.id}/operational-status`, 'PATCH', { active: willActivate });
      u.operational_active = result.operational_active;
      setMsg('Status operasional diperbarui. Status publikasi website tidak berubah.');
    } catch (err) {
      setMsg(err.message);
    } finally {
      renderOperational();
    }
  });

  // Live preview on title/description/color change
  for (const id of ['title', 'description', 'color']) {
    $(id)?.addEventListener('input', livePreview);
  }

  // ── Boot ──────────────────────────────────────────────────────────────────

  init();

})();
