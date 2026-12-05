/**
 * cms-contact.js — CMS inbox: view and mark unit contact messages as read
 * Depends on: cms.js (api() function in same scope via shared module), msg()
 * Pattern: IIFE, event delegation
 */

'use strict';

(function initCmsContact() {

  const $ = id => document.getElementById(id);

  function getUnitId() {
    return $('unit')?.value ?? '';
  }

  function contactBase(uid) {
    return `/cms/units/${uid}/contacts`;
  }

  /** Render contact messages into #contactRows */
  function renderMessages(uid, rows) {
    const container = $('contactRows');
    if (!container) return;
    container.replaceChildren();

    if (!rows.length) {
      container.append(Object.assign(document.createElement('p'), {
        className: 'hint',
        textContent: 'Belum ada pesan masuk.',
      }));
      return;
    }

    for (const r of rows) {
      const p = document.createElement('p');
      p.textContent = `${r.name} · ${r.email} · ${r.created_at}: ${r.message}`;

      if (!r.read_at) {
        const readBtn = document.createElement('button');
        readBtn.textContent = 'Tandai dibaca';
        readBtn.type = 'button';
        readBtn.addEventListener('click', async () => {
          try {
            if ($('unit')?.value !== uid) return;
            await api(`${contactBase(uid)}/${r.id}/read`, 'POST');
            readBtn.remove();
          } catch (err) {
            msg(err.message);
          }
        });
        container.append(p, readBtn);
      } else {
        container.append(p);
      }
    }
  }

  // Open contact panel via "Tema, navigasi & berita" button
  $('siteOpen')?.addEventListener('click', () => {
    const panel = $('contactPanel');
    if (panel) panel.hidden = false;
  });

  // Clear contact panel when unit changes
  $('unit')?.addEventListener('change', () => {
    const container = $('contactRows');
    if (container) container.replaceChildren();
    const panel = $('contactPanel');
    if (panel) panel.hidden = true;
  });

  // Load messages on demand
  $('contactRefresh')?.addEventListener('click', async () => {
    const uid = getUnitId();
    if (!uid) return;
    try {
      const rows = await api(contactBase(uid));
      if ($('unit')?.value !== uid) return; // unit changed while loading
      renderMessages(uid, rows);
    } catch (err) {
      msg(err.message);
    }
  });

})();
