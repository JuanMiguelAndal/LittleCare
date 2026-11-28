/* LC.ui: escaping, dates, modal, loading/empty/error states. All text from the API goes through esc(). */
(function () {
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const fmtDate = (d, o) => d ? new Date(/^\d{4}-\d{2}-\d{2}$/.test(d) ? d + 'T00:00:00' : d).toLocaleDateString('en-PH', o || { month: 'short', day: 'numeric', year: 'numeric' }) : '';
  const fmtTime = d => d ? new Date(d).toLocaleTimeString('en-PH', { hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Manila' }) : '';
  /* Age is always calculated from the date of birth. */
  function ageLabel(birth) {
    if (!birth) return '';
    const b = new Date(birth + 'T00:00:00'), n = new Date();
    let m = (n.getFullYear() - b.getFullYear()) * 12 + n.getMonth() - b.getMonth();
    if (n.getDate() < b.getDate()) m--;
    if (m < 1) { const d = Math.max(0, Math.floor((n - b) / 864e5)); return d + (d === 1 ? ' day' : ' days'); }
    if (m < 24) return m + (m === 1 ? ' month' : ' months');
    return Math.floor(m / 12) + ' years' + (m % 12 ? ' ' + (m % 12) + ' mos' : '');
  }
  const loading = (n = 1) => '<div class="skel-wrap" aria-busy="true">' + '<div class="skel"></div>'.repeat(n) + '</div>';
  const empty = (icon, msg, action) => `<div class="empty"><div class="ico i-blue"><i data-icon="${icon}"></i></div>${esc(msg)}${action || ''}</div>`;
  const errorBox = (e, retry) => `<div class="empty err" role="alert"><div class="ico i-red"><i data-icon="triangle-exclamation"></i></div>${esc(e.message || 'Something went wrong.')}${retry ? '<br><button class="btn ghost sm" data-retry>Try again</button>' : ''}</div>`;

  function modal(title, bodyHtml, { wide } = {}) {
    const wrap = document.createElement('div');
    wrap.className = 'modal-back';
    wrap.innerHTML = `<div class="modal${wide ? ' wide' : ''}" role="dialog" aria-modal="true" aria-label="${esc(title)}"><div class="modal-head"><h2>${esc(title)}</h2><button class="x" type="button" aria-label="Close"><i data-icon="xmark"></i></button></div><div class="modal-body">${bodyHtml}</div></div>`;
    document.body.appendChild(wrap); hydrateIcons(wrap);
    const close = () => { wrap.remove(); document.removeEventListener('keydown', onKey); };
    const onKey = e => { if (e.key === 'Escape') close(); };
    document.addEventListener('keydown', onKey);
    wrap.addEventListener('click', e => { if (e.target === wrap || e.target.closest('.x') || e.target.closest('[data-close]')) close(); });
    const first = wrap.querySelector('input,select,textarea,button:not(.x)'); first && first.focus();
    return { el: wrap, close };
  }
  /* Wire a form inside a modal/page: validates, disables the button, shows server errors inline. */
  function submitForm(form, handler) {
    form.setAttribute('data-live', '');
    form.addEventListener('submit', async e => {
      e.preventDefault();
      if (!validateForm(form)) return;
      const btn = form.querySelector('[type=submit]'), label = btn.textContent;
      btn.disabled = true; btn.textContent = 'Saving…';
      form.querySelector('.form-error')?.remove();
      try { await handler(Object.fromEntries(new FormData(form))); }
      catch (err) {
        const box = document.createElement('div'); box.className = 'field-error form-error'; box.setAttribute('role', 'alert');
        box.textContent = err.message || 'Could not save. Please try again.'; form.appendChild(box);
        btn.disabled = false; btn.textContent = label;
      }
    });
  }
  window.LC = window.LC || {};
  window.LC.ui = { esc, fmtDate, fmtTime, ageLabel, loading, empty, errorBox, modal, submitForm };
})();
