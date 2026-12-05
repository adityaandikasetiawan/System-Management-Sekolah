/**
 * cms-site.js — CMS site settings panel: branding, nav, articles
 * Depends on: cms.js (api(), msg() in scope)
 * Pattern: IIFE, explicit loaded-unit guard to prevent stale saves
 */

'use strict';

(function initCmsSite() {

  const $ = id => document.getElementById(id);

  // Track which unit's settings are currently loaded
  let loadedUnit = null;
  let articleRows = [];

  function getUnitId() {
    return $('unit')?.value ?? '';
  }

  function unitPath() {
    return `/cms/units/${getUnitId()}`;
  }

  function guardLoaded() {
    if (loadedUnit !== getUnitId()) {
      throw new Error('Muat ulang pengaturan unit terlebih dahulu');
    }
  }

  /** Populate a <select> with media options */
  function fillMediaSelect(selectId, mediaItems) {
    const sel = $(selectId);
    if (!sel) return;
    sel.replaceChildren(new Option('Tidak ada', ''));
    for (const m of mediaItems) {
      sel.append(new Option(m.name, m.id));
    }
  }

  /** Sync article form fields from selected article row */
  function syncArticleForm() {
    const selectedId = $('articleSelect')?.value;
    const article = articleRows.find(r => String(r.id) === selectedId) ?? {};
    for (const [fieldId, key] of [
      ['articleTitle', 'title'],
      ['articleSlug', 'slug'],
      ['articleCategory', 'category'],
      ['articleDesc', 'description'],
      ['articleBody', 'body'],
      ['articleThumbnail', 'thumbnail_id'],
      ['articleStatus', 'status'],
    ]) {
      const el = $(fieldId);
      if (el) el.value = article[key] ?? (key === 'status' ? 'draft' : '');
    }
  }

  /** Load all site settings + media + articles for current unit */
  async function loadSettings() {
    const uid = getUnitId();
    const path = `/cms/units/${uid}`;

    const [settings, media, articles] = await Promise.all([
      api(`${path}/site-settings`),
      api(`${path}/media`),
      api(`${path}/articles`),
    ]);

    // Guard: unit may have changed during async load
    if (getUnitId() !== uid) return;

    loadedUnit = uid;
    articleRows = articles;

    // Populate media selects
    for (const id of ['siteLogo', 'siteFavicon', 'articleThumbnail']) {
      fillMediaSelect(id, media);
    }

    // Populate settings fields
    for (const [fieldId, key] of [
      ['siteName', 'name'],
      ['sitePrimary', 'primary'],
      ['siteSecondary', 'secondary'],
      ['siteLogo', 'logo_id'],
      ['siteFavicon', 'favicon_id'],
      ['siteContact', 'contact'],
    ]) {
      const el = $(fieldId);
      if (el) el.value = settings[key] ?? '';
    }

    const menuEl = $('siteMenu');
    if (menuEl) menuEl.value = (settings.menu ?? []).map(m => `${m.label} | ${m.page_slug}`).join('\n');

    // Populate article selector
    const articleSelect = $('articleSelect');
    if (articleSelect) {
      articleSelect.replaceChildren(new Option('Artikel baru', ''));
      for (const a of articles) {
        articleSelect.append(new Option(`${a.title} · ${a.status}`, a.id));
      }
    }

    syncArticleForm();
    $('sitePanel').hidden = false;
  }

  /** Parse menu textarea into array of {label, page_slug} */
  function parseMenu() {
    const raw = $('siteMenu')?.value ?? '';
    return raw.split('\n').filter(line => line.trim()).map(line => {
      const parts = line.split('|').map(s => s.trim());
      if (parts.length !== 2) throw new Error('Gunakan format: label | slug');
      return { label: parts[0], page_slug: parts[1] };
    });
  }

  /** Wrap async action with error message display */
  function run(fn) {
    return async () => {
      try {
        await fn();
      } catch (err) {
        msg(err.message);
      }
    };
  }

  // ── Event bindings ─────────────────────────────────────────────────────

  $('siteOpen')?.addEventListener('click', run(loadSettings));

  $('siteClose')?.addEventListener('click', () => {
    $('sitePanel').hidden = true;
  });

  $('unit')?.addEventListener('change', () => {
    loadedUnit = null;
    $('sitePanel').hidden = true;
  });

  $('articleSelect')?.addEventListener('change', syncArticleForm);

  $('siteSave')?.addEventListener('click', run(async () => {
    guardLoaded();
    const menu = parseMenu();
    await api(`${unitPath()}/site-settings`, 'PUT', {
      name:        $('siteName')?.value ?? '',
      primary:     $('sitePrimary')?.value ?? '',
      secondary:   $('siteSecondary')?.value ?? '',
      logo_id:     Number($('siteLogo')?.value) || null,
      favicon_id:  Number($('siteFavicon')?.value) || null,
      contact:     $('siteContact')?.value ?? '',
      menu,
    });
    msg('Pengaturan publik tersimpan');
  }));

  $('articleSave')?.addEventListener('click', run(async () => {
    guardLoaded();
    const id = $('articleSelect')?.value;
    const payload = {
      title:        $('articleTitle')?.value ?? '',
      slug:         $('articleSlug')?.value ?? '',
      category:     $('articleCategory')?.value ?? '',
      description:  $('articleDesc')?.value ?? '',
      body:         $('articleBody')?.value ?? '',
      thumbnail_id: Number($('articleThumbnail')?.value) || null,
      status:       $('articleStatus')?.value ?? 'draft',
    };
    await api(`${unitPath()}/articles${id ? '/' + id : ''}`, id ? 'PUT' : 'POST', payload);
    await loadSettings();
    msg('Artikel tersimpan');
  }));

  $('articleDelete')?.addEventListener('click', run(async () => {
    guardLoaded();
    const id = $('articleSelect')?.value;
    if (!id || !confirm('Hapus artikel ini?')) return;
    await api(`${unitPath()}/articles/${id}`, 'DELETE');
    await loadSettings();
    msg('Artikel dihapus');
  }));

  // Unpublish button — inserted next to status select
  const statusSel = $('articleStatus');
  if (statusSel) {
    const unpublishBtn = document.createElement('button');
    unpublishBtn.textContent = 'Tarik publikasi';
    unpublishBtn.type = 'button';
    unpublishBtn.addEventListener('click', run(async () => {
      guardLoaded();
      const id = $('articleSelect')?.value;
      if (!id) return;
      await api(`${unitPath()}/articles/${id}/unpublish`, 'POST');
      await loadSettings();
      msg('Publikasi ditarik');
    }));
    statusSel.insertAdjacentElement('afterend', unpublishBtn);
  }

})();
