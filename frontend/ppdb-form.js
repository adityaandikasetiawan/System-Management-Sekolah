/**
 * ppdb-form.js — PPDB page: application form, status tracking, documents
 */

'use strict';

(function ppdbPage() {

  async function apiPost(path, body, extraHeaders = {}) {
    const r = await fetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...extraHeaders },
      body: JSON.stringify(body),
    });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(typeof d.detail === 'string' ? d.detail : `HTTP ${r.status}`);
    return d;
  }

  async function apiGet(path) {
    const r = await fetch(path);
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(typeof d.detail === 'string' ? d.detail : `HTTP ${r.status}`);
    return d;
  }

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

  // Scroll reveal
  const io = new IntersectionObserver(entries => {
    for (const en of entries) {
      if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); }
    }
  }, { threshold: 0.12 });
  document.querySelectorAll('.reveal').forEach(el => io.observe(el));

  // ── Application form ──────────────────────────────────────────────────

  const applyForm = document.getElementById('applyForm');
  const applyResult = document.getElementById('applyResult');
  const periodSelect = applyForm?.elements.period_id;
  const submitBtn = applyForm?.querySelector('button[type="submit"]');

  // Load periods
  (async () => {
    try {
      const periods = await apiGet('/api/v1/ppdb/public/periods');
      if (!periodSelect) return;
      periodSelect.replaceChildren();
      const ph = document.createElement('option');
      ph.value = '';
      ph.textContent = periods.length ? 'Pilih periode…' : 'Belum ada periode terbuka';
      periodSelect.append(ph);
      for (const p of periods) {
        const o = document.createElement('option');
        o.value = p.id;
        o.textContent = `${p.unit_name} · ${p.name}`;
        periodSelect.append(o);
      }
      if (submitBtn) submitBtn.disabled = !periods.length;
    } catch (err) {
      if (applyResult) {
        applyResult.textContent = `Gagal memuat periode: ${err.message}`;
        applyResult.className = 'form-msg err';
      }
    }
  })();

  applyForm?.addEventListener('submit', async e => {
    e.preventDefault();
    if (!submitBtn) return;
    submitBtn.disabled = true;
    submitBtn.textContent = 'Mendaftarkan…';
    applyResult.textContent = '';
    applyResult.className = 'form-msg';

    try {
      const r = await apiPost('/api/v1/ppdb/public/applications', {
        period_id: Number(periodSelect.value),
        name: applyForm.elements.name.value,
        parent_phone: applyForm.elements.parent_phone.value,
        consent: applyForm.elements.consent.checked,
      });
      applyResult.className = 'form-msg ok';
      applyResult.textContent = `✓ Terdaftar! ID: ${r.application_id} — simpan kode pelacakan: ${r.tracking_code}`;
      applyForm.reset();
    } catch (err) {
      applyResult.className = 'form-msg err';
      applyResult.textContent = err.message;
    } finally {
      submitBtn.disabled = false;
      submitBtn.innerHTML = 'Daftar <span class="arr" aria-hidden="true">→</span>';
    }
  });

  // ── Status tracking ───────────────────────────────────────────────────

  const trackForm = document.getElementById('trackForm');
  const trackResult = document.getElementById('trackResult');

  trackForm?.addEventListener('submit', async e => {
    e.preventDefault();
    const btn = trackForm.querySelector('button[type="submit"]');
    btn.disabled = true;
    trackResult.textContent = 'Memeriksa…';
    trackResult.className = 'form-msg';
    try {
      const r = await apiPost('/api/v1/ppdb/public/status', {
        tracking_code: trackForm.elements.tracking_code.value,
      });
      trackResult.className = 'form-msg ok';
      trackResult.textContent = `Status pendaftaran: ${r.status}`;
    } catch (err) {
      trackResult.className = 'form-msg err';
      trackResult.textContent = err.message;
    } finally {
      btn.disabled = false;
    }
  });

  // ── Documents ─────────────────────────────────────────────────────────

  const docForm = document.getElementById('docForm');
  const docResult = document.getElementById('docResult');

  docForm?.addEventListener('submit', async e => {
    e.preventDefault();
    const aid = Number(docForm.elements.aid.value);
    const code = docForm.elements.code.value;
    docResult.replaceChildren();

    const loading = document.createElement('p');
    loading.className = 'form-msg';
    loading.textContent = 'Memuat persyaratan…';
    docResult.append(loading);

    try {
      const rows = await apiPost(`/api/v1/ppdb/public/applications/${aid}/documents`, { tracking_code: code });
      docResult.replaceChildren();

      if (!rows.length) {
        const p = document.createElement('p');
        p.className = 'form-msg';
        p.textContent = 'Belum ada persyaratan dokumen.';
        docResult.append(p);
        return;
      }

      for (const r of rows) {
        const p = document.createElement('p');
        p.className = 'form-msg';
        p.textContent = `${r.name} · ${r.required ? 'Wajib' : 'Opsional'} · ${r.status}${r.reason ? ' — ' + r.reason : ''}`;
        docResult.append(p);

        if (['missing', 'rejected'].includes(r.status)) {
          const fileInput = document.createElement('input');
          fileInput.type = 'file';
          fileInput.accept = 'image/jpeg,image/png';
          fileInput.style.cssText = 'width:100%';

          const upBtn = document.createElement('button');
          upBtn.className = 'btn btn--ghost';
          upBtn.type = 'button';
          upBtn.style.width = '100%';
          upBtn.textContent = `Upload ${r.name}`;

          upBtn.addEventListener('click', async () => {
            const file = fileInput.files[0];
            if (!file || file.size > 2097152) {
              p.textContent = 'Pilih JPEG/PNG maksimal 2 MiB';
              p.className = 'form-msg err';
              return;
            }
            upBtn.disabled = true;
            upBtn.textContent = 'Mengunggah…';
            try {
              const res = await fetch(`/api/v1/ppdb/public/applications/${aid}/documents/${r.requirement_id}`, {
                method: 'PUT',
                headers: { 'X-Tracking-Code': code, 'Content-Type': 'application/octet-stream' },
                body: file,
              });
              if (!res.ok) {
                const d = await res.json().catch(() => ({}));
                throw new Error(d.detail ?? 'Upload gagal');
              }
              p.textContent = `${r.name} · pending`;
              p.className = 'form-msg ok';
              fileInput.remove();
              upBtn.remove();
            } catch (err) {
              p.textContent = err.message;
              p.className = 'form-msg err';
              upBtn.disabled = false;
              upBtn.textContent = `Upload ${r.name}`;
            }
          });

          docResult.append(fileInput, upBtn);
        }
      }
    } catch (err) {
      docResult.replaceChildren();
      const p = document.createElement('p');
      p.className = 'form-msg err';
      p.textContent = err.message;
      docResult.append(p);
    }
  });

})();
