/**
 * unit-contact.js — Public contact form submission for a unit
 * Pattern: IIFE, explicit busy state, CSRF from cookie
 */

'use strict';

(function initUnitContact() {

  const form = document.getElementById('contactForm');
  const result = document.getElementById('contactResult');
  if (!form || !result) return;

  const params = new URLSearchParams(location.search);
  const slug = params.get('unit') ?? '';

  function getCsrf() {
    return decodeURIComponent(
      (document.cookie.match(/(?:^|; )sms_csrf=([^;]*)/) ?? [])[1] ?? ''
    );
  }

  form.addEventListener('submit', async e => {
    e.preventDefault();
    const submitBtn = form.querySelector('button[type="submit"]');
    if (submitBtn) submitBtn.disabled = true;
    result.textContent = '';

    try {
      const res = await fetch(`/public/units/${encodeURIComponent(slug)}/contact`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': getCsrf(),
        },
        body: JSON.stringify(Object.fromEntries(new FormData(form))),
      });

      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(typeof data.detail === 'string' ? data.detail : 'Pesan gagal dikirim');
      }

      form.reset();
      result.textContent = 'Pesan diterima. Terima kasih!';
    } catch (err) {
      result.textContent = err.message;
    } finally {
      if (submitBtn) submitBtn.disabled = false;
    }
  });

})();
